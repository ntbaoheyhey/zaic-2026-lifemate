"""T036 fixed reviewed-image contract and read-only CUDA mapping evidence.

The known root RECORD mismatch remains a mismatch. Acceptance is a separate,
exact source/image contract, never a general hash override or runtime repair.
"""

from __future__ import annotations

import re
import subprocess
from importlib import metadata
from pathlib import Path

import v13_provenance_probe as p

ROOT = {
    "version": "2.11.0+cu130",
    "image_commit": "6a20e87c19bd8cca659798152419cb785795461e",
    "image_build": "20261030-181552",
    "record_sha256": "0387d8b811b289287479c8bfdf4e1dac3a71b246f938d82da1331cf2dc8bf001",
    "record_bytes": 107845,
    "actual_sha256": "f30968f8aeabc2e5b5530a65de2de412ef7e29e3193de9cda2118a033fb3745c",
    "actual_bytes": 107872,
}
MARKUPSAFE = {
    "version": "3.0.4",
    "source_sha256": "1f512743b0ba6e96c1d7a9450e425889e9978eb3d2d15e72dd57c8c47f518686",
    "source_bytes": 13354,
}
DRIVER_NAMES = re.compile(
    r"lib(?:cuda|nvidia-(?:ml|ptxjitcompiler|nvvm|fatbinaryloader|gpucomp))"
    r"\.so(?:\.[0-9]+)*"
)
DRIVER_ROOTS = ("/usr/lib", "/lib", "/usr/local/nvidia/lib", "/usr/local/nvidia/lib64")
CUDA_NAMES = re.compile(
    r"lib(?:cuda|cublas|cudnn|cufft|cufile|curand|cusolver|cusparse|cupti|"
    r"nv[a-zA-Z0-9_-]*|nccl|accinj)[a-zA-Z0-9_-]*\.so(?:\.[0-9]+)*"
)


def required_candidates(binding, selected=None):
    candidates = [c for c in binding["candidates"] if c["version_status"] == "match"]
    if selected is not None:
        candidates = [c for c in candidates if c["metadata_origin"] == selected]
    return candidates


def require_record(binding, selected=None):
    """Ignore inactive metadata diagnostically; require all active owner rows."""
    candidates = required_candidates(binding)
    if (
        not binding["stable"]
        or not binding.get("stable_through_boundary", True)
        or binding["actual"].get("status") != "ok"
        or not candidates
        or (selected is not None and not required_candidates(binding, selected))
        or any(
            c.get(key) != "match"
            for c in candidates
            for key in ("path_status", "version_status", "hash_status", "size_status")
        )
        or any(
            c.get(key) != "ok"
            for c in candidates
            for key in ("hash_format_status", "size_format_status")
        )
    ):
        raise ValueError("Unresolved required-version active RECORD binding")
    return True


def reviewed_root(module, image, selected):
    """Only this literal source/image pair; no runtime-configurable exception."""
    binding = module["binding"]
    actual = binding["actual"]
    candidates = binding["candidates"]
    if len(candidates) != 1:
        raise ValueError("Reviewed root requires exactly one original RECORD row")
    candidate = candidates[0]
    origin = Path(actual["resolved_path"])
    metadata_origin = Path(selected["metadata_origin"])
    image_values = {
        "/etc/git_commit": ROOT["image_commit"],
        "/etc/build_date": ROOT["image_build"],
    }
    if any(
        image.get(name, {}).get("status") != "ok"
        or image[name].get("text") != value + "\n"
        for name, value in image_values.items()
    ):
        raise ValueError("Reviewed image commit/build differs")
    if (
        module.get("origin_status") != "match"
        or module.get("module_version") != ROOT["version"]
        or selected.get("version") != ROOT["version"]
        or selected.get("version_status") != "match"
        or candidate.get("metadata_origin") != str(metadata_origin)
        or metadata_origin.name != "torch-" + ROOT["version"] + ".dist-info"
        or origin != metadata_origin.parent / "torch" / "__init__.py"
        or Path(module["file"]).resolve() != origin
        or Path(module["spec_origin"]).resolve() != origin
        or candidate.get("relative_path") != "torch/__init__.py"
        or candidate.get("raw_record_line")
        != "torch/__init__.py,sha256=A4fYuBGyiSh0eci_304drDpxskb5ONgtoTMc8tyL8AE,107845\n"
        or candidate.get("resolved_path") != str(origin)
        or candidate.get("version") != ROOT["version"]
        or candidate.get("version_status") != "match"
        or candidate.get("hash_format_status") != "ok"
        or candidate.get("size_format_status") != "ok"
        or candidate.get("decoded_sha256") != ROOT["record_sha256"]
        or candidate.get("expected_bytes") != ROOT["record_bytes"]
        or candidate.get("hash_status") != "mismatch"
        or candidate.get("size_status") != "mismatch"
        or actual.get("sha256") != ROOT["actual_sha256"]
        or actual.get("bytes") != ROOT["actual_bytes"]
        or actual.get("status") != "ok"
        or not binding["stable"]
        or not binding.get("stable_through_boundary", True)
        or binding["record_format_status"] != "ok"
        or binding["record_statuses"] != ["ok"]
        or binding["integrity"]
    ):
        raise ValueError("Reviewed root contract differs; RECORD remains mismatched")
    return {"accepted_reviewed_image_variant": True, "record_integrity": False}


def reviewed_markupsafe(module, selected):
    """Keep raw dictionary absence distinct from a declared version match (S62)."""
    version = MARKUPSAFE["version"]
    raw = module.get("module_version")
    status = module.get("version_status")
    absent = raw is None and status == "not_declared"
    declared = raw == version and status == "match"
    if "module_version" not in module or not (absent or declared):
        raise ValueError("Inconsistent or conflicting MarkupSafe raw version")
    binding = module["binding"]
    actual = binding["actual"]
    metadata_origin = Path(selected["metadata_origin"])
    origin = metadata_origin.parent / "markupsafe" / "__init__.py"
    if (
        selected.get("version") != version
        or selected.get("expected_version") != version
        or selected.get("version_status") != "match"
        or p.normalize(selected.get("name", "")) != "markupsafe"
        or metadata_origin.name != "markupsafe-" + version + ".dist-info"
        or module.get("origin_status") != "match"
        or Path(module["file"]).resolve() != origin
        or Path(module["spec_origin"]).resolve() != origin
        or actual.get("resolved_path") != str(origin)
        or binding.get("distribution") != "markupsafe"
        or binding.get("expected_version") != version
    ):
        raise ValueError("MarkupSafe selected version or active origin differs")
    require_record(binding, str(metadata_origin))
    if absent and (
        actual.get("sha256") != MARKUPSAFE["source_sha256"]
        or actual.get("bytes") != MARKUPSAFE["source_bytes"]
        or any(
            row.get("version") != version
            or row.get("relative_path") != "markupsafe/__init__.py"
            or row.get("resolved_path") != str(origin)
            or row.get("decoded_sha256") != MARKUPSAFE["source_sha256"]
            or row.get("expected_bytes") != MARKUPSAFE["source_bytes"]
            for row in required_candidates(binding, str(metadata_origin))
        )
    ):
        raise ValueError("Reviewed MarkupSafe absence source/RECORD differs")
    return {
        "raw_module_version": raw,
        "raw_version_status": status,
        "acceptance": "metadata_authoritative_absent" if absent else "declared_exact",
    }


def accept_modules(report):
    result = {"valid": False, "reviewed_root": None}
    try:
        if not report["complete"] or report.get("error"):
            raise ValueError("Incomplete public import observation")
        if list(report["modules"]) != list(p.MODULES):
            raise ValueError("Fixed ten-module import order differs")
        if any(
            v.get("version_status") != "match"
            for v in report["selected_metadata"].values()
        ):
            raise ValueError("Selected required distribution version differs")
        for name, distribution in p.MODULES.items():
            module = report["modules"][name]
            if module.get("error") or module.get("origin_status") != "match":
                raise ValueError("Unresolved active module origin: " + name)
            selected = report["selected_metadata"][distribution]
            if name == "markupsafe":
                result["markupsafe_version"] = reviewed_markupsafe(module, selected)
            elif name in p.ROOT_VERSIONS and module.get("version_status") != "match":
                raise ValueError("Active root version differs: " + name)
            active_rows = [
                row
                for row in report["distributions"]
                if row.get("metadata_origin") == selected["metadata_origin"]
            ]
            if len(active_rows) != 1 or not active_rows[0].get("record_stable"):
                raise ValueError("Required active RECORD is unstable or unresolved")
            if name == "torch":
                result["reviewed_root"] = reviewed_root(
                    module, report["image"], selected
                )
            else:
                require_record(module["binding"], selected["metadata_origin"])
        if not report.get("mapped_libraries", {}).get("complete"):
            raise ValueError("Incomplete Torch library mapping")
        for library in report["libraries"]:
            if library["deleted_mapping"]:
                raise ValueError("Deleted Torch library mapping")
            require_record(
                library["binding"],
                report["selected_metadata"]["torch"]["metadata_origin"],
            )
        result["valid"] = True
    except Exception as exc:  # noqa: BLE001 - durable refusal
        result["error"] = p.error(exc)
    return result


def selected_mappings(text, wheel_roots):
    """Fixed names or nvidia/CUDA roots; all matches retained, never preloaded."""
    found = set()
    for line in text.splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) != 6 or not fields[-1].startswith("/"):
            continue
        raw = fields[-1]
        path = Path(raw.removesuffix(" (deleted)"))
        resolved = path.resolve()
        if ".so" not in path.name:
            continue
        cuda_root = any(
            resolved.is_relative_to(Path(root).resolve() / "nvidia")
            for root in wheel_roots
        ) or any(re.fullmatch(r"cuda(?:-[0-9.]+)?", part) for part in resolved.parts)
        if CUDA_NAMES.fullmatch(path.name) or cuda_root:
            found.add((str(path), str(resolved), raw.endswith(" (deleted)")))
    return [
        {"path": path, "resolved_path": resolved, "deleted_mapping": deleted}
        for path, resolved, deleted in sorted(found)
    ]


def driver_version():
    result = subprocess.run(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    versions = result.stdout.splitlines()
    if (
        len(versions) != 2
        or versions[0] != versions[1]
        or not re.fullmatch(r"[0-9.]+", versions[0])
    ):
        raise ValueError("Unresolved T4x2 driver version")
    return {"version": versions[0], "gpu_versions": versions}


def cuda_evidence(
    required,
    target,
    *,
    previous=None,
    distributions=None,
    selector=metadata.distribution,
    maps_reader=None,
    driver_reader=driver_version,
):
    """Durable pre/post mappings, owners and rehash of every original mapping."""
    target = Path(target)
    if target.exists():
        raise ValueError("Never overwrite a CUDA evidence boundary")
    required = {p.normalize(k): v for k, v in required.items()}
    report = {
        "valid": False,
        "mappings": [],
        "new_mappings": [],
        "original_rechecks": [],
        "scope": "Fixed CUDA/NVIDIA basename or nvidia/CUDA-root selector; mapped files only",
        "limitations": [
            "No preload or library export",
            "No all-CUDA-behavior or upstream authenticity claim",
        ],
    }
    p.atomic(target, report)
    try:
        rows, handles = p.inventory(
            required,
            metadata.distributions() if distributions is None else distributions,
        )
        report["distributions"] = rows
        roots = {str(Path(d._path).parent) for d, _ in handles if d is not None}
        report["selected_metadata"] = {}
        for name, expected in required.items():
            if name.startswith("nvidia-"):
                dist = selector(name)
                report["selected_metadata"][name] = {
                    "version": dist.version,
                    "metadata_origin": str(dist._path),
                }
                if dist.version != expected:
                    raise ValueError("Required NVIDIA selected version differs")
        report["driver"] = driver_reader()
        maps = (
            Path("/proc/self/maps").read_text()
            if maps_reader is None
            else maps_reader()
        )
        items = selected_mappings(maps, roots)
        if not items:
            raise ValueError("No mapped CUDA/NVIDIA files observed")
        for item in items:
            report["mappings"].append(item)
            path = Path(item["resolved_path"])
            item["actual"] = p.fingerprint(path)
            item["owners"] = []
            owners = sorted(
                {
                    rows[i]["normalized"]
                    for i, (_, entries) in enumerate(handles)
                    if rows[i].get("normalized", "").startswith("nvidia-")
                    and any(e.get("resolved_path") == str(path) for e in entries)
                }
            )
            for name in owners:
                item["owners"].append(
                    p.bind_file(path, name, required[name], rows, handles)
                )
            item["classification"] = (
                "required_nvidia_wheel" if owners else "unbound_cuda"
            )
            if (
                not owners
                and DRIVER_NAMES.fullmatch(path.name)
                and any(
                    path.is_relative_to(Path(root).resolve()) for root in DRIVER_ROOTS
                )
            ):
                item["classification"] = "system_nvidia_driver"
            item["after_collection"] = p.fingerprint(path)
            item["stable"] = p.same_file(item["actual"], item["after_collection"])
            p.atomic(target, report)
            if item["deleted_mapping"] or not item["stable"]:
                raise ValueError("Deleted, unresolved or unstable mapped CUDA file")
            if item["classification"] == "unbound_cuda":
                raise ValueError("Unknown non-driver CUDA library")
            for binding in item["owners"]:
                require_record(
                    binding,
                    report["selected_metadata"][binding["distribution"]][
                        "metadata_origin"
                    ],
                )
                for candidate in required_candidates(binding):
                    fresh = p.fingerprint(Path(candidate["metadata_origin"]) / "RECORD")
                    if (
                        fresh.get("status") != "ok"
                        or fresh.get("sha256") != candidate["record_sha256"]
                    ):
                        raise ValueError(
                            "Active NVIDIA RECORD changed during observation"
                        )
        if not any(i["classification"] == "system_nvidia_driver" for i in items):
            raise ValueError("Actual system NVIDIA driver mapping is missing")
        old = (
            {}
            if previous is None
            else {i["resolved_path"]: i for i in previous["mappings"]}
        )
        report["new_mappings"] = [
            i["resolved_path"] for i in items if i["resolved_path"] not in old
        ]
        current = {i["resolved_path"]: i for i in items}
        for path, item in old.items():
            fresh = p.fingerprint(path)
            recheck = {
                "path": path,
                "actual": fresh,
                "still_mapped": path in current,
                "same_file": p.same_file(item["actual"], fresh),
            }
            report["original_rechecks"].append(recheck)
            p.atomic(target, report)
            if not recheck["still_mapped"] or not recheck["same_file"]:
                raise ValueError("Original CUDA mapping disappeared or changed")
        report["valid"] = True
    except Exception as exc:  # noqa: BLE001 - preserve independent stage evidence
        report["error"] = p.error(exc)
    finally:
        p.atomic(target, report)
    return report
