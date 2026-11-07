"""T039 reviewed worker installer. No base-environment package is changed."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import sysconfig
import urllib.request
from importlib import metadata
from pathlib import Path

import v13_isolated_runtime as isolated
import v13_provenance_probe as p
import v13_startup_evidence as startup
from v13_runtime_lock import validate_closure, wheel_reference
from v13_sdpa_diagnostic import verify_payload


def installer_identity():
    """Bounded installer evidence, separate from isolated runtime acceptance."""
    import pip

    origin = Path(pip.__file__).resolve()
    if Path(pip.__spec__.origin).resolve() != origin:
        raise ValueError("Installer pip module/spec origins differ")
    distribution = metadata.distribution("pip")
    if distribution.version != pip.__version__:
        raise ValueError("Installer pip active/metadata versions differ")
    source = p.fingerprint(origin)
    if source.get("status") != "ok":
        raise ValueError("Installer pip source identity unavailable")
    return {
        "python_executable": sys.executable,
        "python_version": sys.version,
        "python_prefix": sys.prefix,
        "python_base_prefix": sys.base_prefix,
        "pip_version": pip.__version__,
        "pip_metadata_origin": str(distribution._path),
        "pip_active_source": source,
        "pip_spec_origin": pip.__spec__.origin,
        "runtime_acceptance_granted": False,
    }


def download_wheel(specification, directory):
    target = Path(directory) / specification["filename"]
    if target.exists():
        raise ValueError("Never reuse an unreviewed prior wheel download")
    digest, length = hashlib.sha256(), 0
    temporary = target.with_suffix(target.suffix + ".part")
    with (
        urllib.request.urlopen(specification["url"], timeout=180) as response,
        temporary.open("xb") as stream,
    ):
        while block := response.read(1024 * 1024):
            length += len(block)
            if length > specification["bytes"]:
                raise ValueError("Wheel download exceeds pinned size")
            digest.update(block)
            stream.write(block)
    if (
        length != specification["bytes"]
        or digest.hexdigest() != specification["sha256"]
    ):
        raise ValueError("Downloaded wheel identity differs")
    os.replace(temporary, target)
    return target


def bootstrap_command(interpreter, bundle, script, arguments):
    # Only this pinned payload root is added to the isolated child's path.
    code = (
        "import sys,runpy; "
        "root=sys.argv.pop(1); script=sys.argv.pop(1); "
        "sys.path.insert(0,root); "
        "runpy.run_path(root+'/'+script,run_name='__main__')"
    )
    return [
        str(interpreter),
        "-I",
        "-c",
        code,
        str(bundle),
        script,
        *map(str, arguments),
    ]


def check_installed_startup(site, references):
    isolated.check_startup(references)
    site = Path(site)
    expected = {"distutils-precedence.pth"}
    actual = {path.name for path in site.glob("*.pth")}
    if actual != expected or any(
        (site / name).exists() for name in ("sitecustomize.py", "usercustomize.py")
    ):
        raise ValueError("Unexpected installed startup files")
    checks = {
        "distutils-precedence.pth": isolated.STARTUP[
            "setuptools:distutils-precedence.pth"
        ],
        "_distutils_hack/__init__.py": isolated.STARTUP_IMPLEMENTATION,
    }
    result = {}
    for relative, identity in checks.items():
        path = site / relative
        value = p.fingerprint(path)
        if (
            path.is_symlink()
            or not path.resolve().is_relative_to(site.resolve())
            or any(value.get(key) != identity[key] for key in ("sha256", "bytes"))
        ):
            raise ValueError("Installed startup bytes differ")
        result[relative] = value
    return result


def install_commands(interpreter, venv, requirements):
    python = str(Path(venv) / "bin" / "python")
    prefix = [str(interpreter), "-I", "-m", "pip", "--python", python, "--isolated"]
    return {
        "create": [str(interpreter), "-I", "-m", "venv", "--without-pip", str(venv)],
        "install": prefix
        + [
            "install",
            "--no-deps",
            "--no-index",
            "--no-cache-dir",
            "--no-compile",
            "--require-hashes",
            "-r",
            str(requirements),
        ],
        "check": prefix + ["check"],
    }


def execute(
    bundle,
    approved,
    output,
    *,
    download=download_wheel,
    run=subprocess.run,
    child_script="v13_isolated_sdpa.py",
    child_arguments=(),
):
    bundle, output = Path(bundle).resolve(), Path(output).resolve()
    config = verify_payload(bundle, approved)
    if (
        config.get("ticket") != "T-039"
        or config.get("purpose") != "isolated-official-CUDA13-SDPA"
    ):
        raise ValueError("Wrong isolated-runtime ticket scope")
    if child_script not in {"v13_isolated_sdpa.py", "v13_fullmodel.py"}:
        raise ValueError("Unregistered isolated child entry point")
    if child_script == "v13_isolated_sdpa.py" and child_arguments:
        raise ValueError("Component entry point takes no extra arguments")
    output.mkdir(parents=True, exist_ok=False)
    from v13_outer_progress import Progress
    progress = Progress(echo=False, journal_path=output / "operational/installer.jsonl")
    state = {
        "ticket": "T-039",
        "complete": False,
        "events": [],
        "readiness_granted": False,
    }
    environment = isolated.child_environment(os.environ)
    state["child_loader"] = {
        key: value for key, value in environment.items() if key.startswith("LD_")
    }
    state["SETUPTOOLS_USE_DISTUTILS"] = environment.get("SETUPTOOLS_USE_DISTUTILS")
    venv, wheels = output / "venv", output / "wheels"
    site = venv / "lib" / "python3.13" / "site-packages"
    wheels.mkdir()

    def command(name, argv, *, require_success=True):
        verify_payload(bundle, approved)
        command_runner = run
        if run is subprocess.run:
            from functools import partial
            command_runner = partial(progress.run, stage=name)
        result = command_runner(
            argv,
            env=environment,
            cwd=output,
            capture_output=True,
            text=True,
            check=False,
        )
        (output / (name + ".log")).write_text(result.stdout + result.stderr)
        receipt = {
            "argv": argv,
            "returncode": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
        p.atomic(output / (name + ".json"), receipt)
        state["events"].append({"step": name, "returncode": result.returncode})
        p.atomic(output / "installer-summary.json", state)
        if require_success and result.returncode != 0:
            raise ValueError("Isolated subprocess failed: " + name)
        return receipt

    try:
        p.atomic(output / "installer-identity.json", installer_identity())
        closure = json.loads((bundle / "closure.json").read_text())
        state["closure"] = validate_closure(
            closure, (bundle / "requirements.txt").read_text()
        )
        references = {}
        for name, specification in closure["packages"].items():
            path = download(specification, wheels)
            references[name] = wheel_reference(path, specification)
            state["events"].append({"step": "wheel_verified", "distribution": name})
            p.atomic(output / "installer-summary.json", state)
        state["startup"] = isolated.check_startup(references)
        # No new-venv process is opened until every wheel startup entry is checked.
        references_file = output / "wheel-references.json"
        p.atomic(references_file, references)
        requirements = output / "wheel-requirements.txt"
        requirements.write_text(
            "".join(
                str(wheels / row["filename"]) + " --hash=sha256:" + row["sha256"] + "\n"
                for row in closure["packages"].values()
            )
        )
        commands = install_commands(sys.executable, venv, requirements)
        command("venv-create", commands["create"])
        command("venv-install", commands["install"])
        state["installed_startup"] = check_installed_startup(site, references)
        command("pip-check", commands["check"])
        argv = bootstrap_command(
            venv / "bin" / "python",
            bundle,
            child_script,
            [
                "--bundle",
                bundle,
                "--approved-manifest-sha",
                approved,
                "--references",
                references_file,
                "--references-sha",
                p.fingerprint(references_file)["sha256"],
                "--pip-check",
                output / "pip-check.json",
                "--pip-check-sha",
                p.fingerprint(output / "pip-check.json")["sha256"],
                "--venv",
                venv,
                "--output",
                output / "observation",
                *child_arguments,
            ],
        )
        child_receipt = command("component-child", argv, require_success=False)
        child_summary = json.loads(
            (output / "observation" / "summary.json").read_text()
        )
        state["actual_child_startup_witness"] = startup.validate_child_stderr(
            child_summary, child_receipt["stderr"]
        )
        if child_receipt["returncode"] != 0:
            raise ValueError("Isolated subprocess failed: component-child")
        if not child_summary.get("complete") or child_summary.get("readiness_granted"):
            raise ValueError("Child result incomplete or outside scoped evidence")
        state["component_classification"] = child_summary["classification"]
        state["complete"] = True
    except Exception as exc:  # noqa: BLE001 - retain installer/child errors
        state["error"] = p.error(exc)
    finally:
        p.atomic(output / "installer-summary.json", state)
    return state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--approved-manifest-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if (
        sys.version_info[:2] != (3, 13)
        or platform.system() != "Linux"
        or platform.machine() != "x86_64"
        or sysconfig.get_config_var("Py_GIL_DISABLED")
        or not Path.cwd().resolve().is_relative_to(Path("/kaggle"))
    ):
        raise ValueError("Approved CPython3.13 Linux Kaggle worker required")
    libc, version = platform.libc_ver()
    if libc != "glibc" or tuple(map(int, version.split(".")[:2])) < (2, 28):
        raise ValueError("Target manylinux2.28 baseline not satisfied")
    result = execute(args.bundle, args.approved_manifest_sha, args.output)
    if not result["complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
