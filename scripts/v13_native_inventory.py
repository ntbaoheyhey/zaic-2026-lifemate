"""T038 bounded native provenance; observation never grants runtime acceptance.

Reuse the frozen T037 selectors and owner checks without changing them. Attempt
every requested observation independently, retaining collisions and failures.
No tensors, models, preload, runtime repair or binary export is performed.
"""

from __future__ import annotations

import argparse
import copy
import re
import sys
from email.parser import HeaderParser
from importlib import metadata
from pathlib import Path

import v13_provenance_probe as p
import v13_reviewed_image as r

DEPENDENCIES = (
    "torch",
    "nvidia-cudnn-cu12",
    "nvidia-cudnn-cu13",
    "nvidia-nccl-cu12",
    "nvidia-nccl-cu13",
)
METADATA_LIMIT = 1024 * 1024
FIXED_CUDNN = Path("/usr/local/lib/python3.13/dist-packages") / (
    "nvidia/cudnn/lib/libcudnn.so.9"
)
SHARED_LIBRARY = re.compile(r".+\.so(?:\.[0-9]+)*")


def attempt(operation, *args, **kwargs):
    """A failed evidence item must not prevent attempts on later items."""
    try:
        return {"observed": True, "value": operation(*args, **kwargs)}
    except Exception as exc:  # noqa: BLE001 - independent durable evidence
        return {"observed": False, "error": p.error(exc)}


def dependency_fields(dist):
    path = p.metadata_path(dist, "METADATA")
    captured = p.bounded_text(path, METADATA_LIMIT)
    result = {k: v for k, v in captured.items() if k != "text"}
    if captured["status"] != "ok":
        return result
    headers = HeaderParser().parsestr(captured["text"], headersonly=True)
    values = headers.get_all("Requires-Dist", [])
    if len(values) > 256 or any(len(value) > 8192 for value in values):
        raise ValueError("Requires-Dist field bounds exceeded")
    result.update(
        name=headers.get("Name"), version=headers.get("Version"), requires_dist=values
    )
    result["final"] = p.fingerprint(path)
    result["stable"] = (
        result["final"].get("status") == "ok"
        and result["final"].get("sha256") == result["sha256"]
        and result["final"].get("bytes") == result["bytes"]
    )
    return result


def inventory(required, distributions):
    """Handle each distribution independently, preserving enumeration errors."""
    rows, handles, errors = [], [], []
    iterator = iter(distributions)
    enumeration_complete = False
    while True:
        try:
            dist = next(iterator)
        except StopIteration:
            enumeration_complete = True
            break
        except Exception as exc:  # noqa: BLE001
            errors.append(p.error(exc))
            break
        result = attempt(p.inventory, required, [dist])
        if result["observed"]:
            subrows, subhandles = result["value"]
            rows.extend(subrows)
            handles.extend(subhandles)
        else:
            errors.append(result["error"])
    return rows, handles, errors, enumeration_complete


def overlaps(rows, handles):
    paths, errors = {}, []
    for index, (dist, entries) in enumerate(handles):
        row = rows[index]
        if not row.get("normalized", "").startswith("nvidia-"):
            continue
        for entry in entries:
            if "error" in entry:
                errors.append({"metadata_origin": row["metadata_origin"], **entry})
                continue
            if not SHARED_LIBRARY.fullmatch(Path(entry["relative_path"]).name):
                continue
            value = attempt(p.decode_record, entry)
            if not value["observed"]:
                errors.append({"metadata_origin": row["metadata_origin"], **value})
                continue
            candidate = value["value"]
            candidate.update(
                distribution=row["normalized"],
                version=row["version"],
                version_status=row["version_status"],
                metadata_origin=row["metadata_origin"],
                record_sha256=row.get("record", {}).get("sha256"),
            )
            paths.setdefault(candidate["resolved_path"], []).append(candidate)
    result = []
    for path, candidates in sorted(paths.items()):
        if len(candidates) < 2:
            continue
        valid = all(
            c.get("hash_format_status") == c.get("size_format_status") == "ok"
            for c in candidates
        )
        identities = {
            (c.get("decoded_sha256"), c.get("expected_bytes")) for c in candidates
        }
        result.append(
            {
                "resolved_path": path,
                "candidates": candidates,
                "conflicting": not valid or len(identities) != 1,
                "record_format_valid": valid,
            }
        )
    return result, errors


def check_archived_mappings(report):
    """Re-evaluate each existing binding without touching archived observations."""
    result = []
    for item in report["mappings"]:
        owners = []
        for binding in item.get("owners", []):
            selected = report["selected_metadata"].get(binding["distribution"], {})
            check = attempt(r.require_record, binding, selected.get("metadata_origin"))
            owners.append({"distribution": binding["distribution"], **check})
        result.append({"path": item["path"], "owners": owners})
    return result


def native_observation(
    required,
    target,
    *,
    collect_maps=False,
    distributions=None,
    selector=metadata.distribution,
    maps_reader=None,
    driver_reader=r.driver_version,
    fixed_cudnn=FIXED_CUDNN,
):
    """Freeze selections first; always finish independent bindings and rechecks."""
    target = Path(target)
    if target.exists():
        raise ValueError("Never overwrite an observation boundary")
    required = {p.normalize(k): v for k, v in required.items()}
    report = {
        "started": p.now(),
        "complete_observation": False,
        "all_bindings_accepted": False,
        "scope_valid": True,
        "selected_metadata": {},
        "dependencies": {},
        "mappings": [],
        "requested_mappings": [],
        "record_rechecks": [],
        "mapped_rechecks": [],
        "errors": [],
        "numerical_operations": False,
        "readiness_granted": False,
    }
    p.atomic(target, report)
    rows, handles = [], []
    selected_complete = False
    maps_complete = not collect_maps
    inventory_complete = False
    try:
        rows, handles, errors, inventory_complete = inventory(
            required,
            metadata.distributions() if distributions is None else distributions,
        )
        report["distributions"] = rows
        report["errors"].extend(errors)
        for name, expected in required.items():
            if not name.startswith("nvidia-") and name not in DEPENDENCIES:
                continue
            result = {"expected_version": expected}
            report["selected_metadata"][name] = result
            try:
                dist = selector(name)
                origin = p.metadata_path(dist, "RECORD").parent
                result.update(
                    version=dist.version,
                    metadata_origin=str(origin),
                    name=dist.metadata.get("Name"),
                    version_matches=dist.version == expected,
                )
                if p.normalize(result["name"] or "") != name:
                    raise ValueError("Selected distribution name differs")
                if name in DEPENDENCIES:
                    report["dependencies"][name] = attempt(dependency_fields, dist)
            except Exception as exc:  # noqa: BLE001
                result["error"] = p.error(exc)
                report["scope_valid"] = False
            p.atomic(target, report)
        selected_complete = True
        report["overlaps"], report["overlap_errors"] = overlaps(rows, handles)
        report["fixed_cudnn"] = {"actual": p.fingerprint(fixed_cudnn), "owners": []}
        for name in ("nvidia-cudnn-cu12", "nvidia-cudnn-cu13"):
            report["fixed_cudnn"]["owners"].append(
                {
                    "distribution": name,
                    **attempt(
                        p.bind_file, fixed_cudnn, name, required[name], rows, handles
                    ),
                }
            )
        if collect_maps:
            roots = {
                str(Path(dist._path).parent) for dist, _ in handles if dist is not None
            }
            text = (
                Path("/proc/self/maps").read_text()
                if maps_reader is None
                else maps_reader()
            )
            # The selector is imported unchanged from the exact T037 source.
            requested = r.selected_mappings(text, roots)
            report["requested_mappings"] = copy.deepcopy(requested)
            p.atomic(target, report)
            report["driver"] = attempt(driver_reader)
            for item in requested:
                item = dict(item)
                report["mappings"].append(item)
                try:
                    path = Path(item["resolved_path"])
                    item["actual"] = p.fingerprint(path)
                    names = sorted(
                        {
                            rows[i]["normalized"]
                            for i, (_, entries) in enumerate(handles)
                            if rows[i].get("normalized", "").startswith("nvidia-")
                            and any(
                                e.get("resolved_path") == str(path) for e in entries
                            )
                        }
                    )
                    item["owners"] = []
                    item["classification"] = (
                        "required_nvidia_wheel" if names else "unbound_cuda"
                    )
                    if (
                        not names
                        and r.DRIVER_NAMES.fullmatch(path.name)
                        and any(
                            path.is_relative_to(Path(root).resolve())
                            for root in r.DRIVER_ROOTS
                        )
                    ):
                        item["classification"] = "system_nvidia_driver"
                    for name in names:
                        owner = {"distribution": name}
                        item["owners"].append(owner)
                        bound = attempt(
                            p.bind_file, path, name, required[name], rows, handles
                        )
                        owner.update(bound)
                        if bound["observed"]:
                            selected = report["selected_metadata"].get(name, {})
                            owner["acceptance"] = attempt(
                                r.require_record,
                                bound["value"],
                                selected.get("metadata_origin"),
                            )
                    item["after_collection"] = p.fingerprint(path)
                    item["stable"] = p.same_file(
                        item["actual"], item["after_collection"]
                    )
                except Exception as exc:  # noqa: BLE001
                    item["error"] = p.error(exc)
                p.atomic(target, report)
            maps_complete = len(report["mappings"]) == len(requested)
    except Exception as exc:  # noqa: BLE001
        report["errors"].append(p.error(exc))
    finally:
        for row in rows:
            if "record" not in row:
                continue
            original = row["record"]
            check = {"metadata_origin": row["metadata_origin"]}
            result = attempt(p.fingerprint, original["path"])
            check.update(result)
            check["same_file"] = (
                result["observed"]
                and all(
                    original.get(k) == result["value"].get(k)
                    for k in ("sha256", "bytes")
                )
                and original.get("status") == result["value"].get("status") == "ok"
            )
            report["record_rechecks"].append(check)
        for item in report["mappings"]:
            result = attempt(p.fingerprint, item["resolved_path"])
            report["mapped_rechecks"].append(
                {
                    "path": item["resolved_path"],
                    **result,
                    "same_file": result["observed"]
                    and p.same_file(item.get("actual", {}), result["value"]),
                }
            )
        if "fixed_cudnn" in report:
            report["fixed_cudnn"]["final"] = p.fingerprint(fixed_cudnn)
            report["fixed_cudnn"]["stable"] = p.same_file(
                report["fixed_cudnn"]["actual"], report["fixed_cudnn"]["final"]
            )
        report["complete_observation"] = (
            inventory_complete
            and selected_complete
            and maps_complete
            and not report["errors"]
        )
        report["counts"] = {
            "requested_mappings": len(report["requested_mappings"]),
            "observed_mappings": len(report["mappings"]),
            "mapping_rechecks": len(report["mapped_rechecks"]),
            "record_rechecks": len(report["record_rechecks"]),
            "overlaps": len(report.get("overlaps", [])),
            "conflicting_overlaps": sum(
                x["conflicting"] for x in report.get("overlaps", [])
            ),
        }
        # No changed acceptance policy: every original owner check must succeed.
        report["all_bindings_accepted"] = bool(
            report["complete_observation"]
            and report["scope_valid"]
            and collect_maps
            and report["mappings"]
            and report.get("driver", {}).get("observed")
            and any(
                x.get("classification") == "system_nvidia_driver"
                for x in report["mappings"]
            )
            and all(
                x.get("version_matches") for x in report["selected_metadata"].values()
            )
            and not report.get("overlap_errors")
            and not report["counts"]["conflicting_overlaps"]
            and all(x["same_file"] for x in report["record_rechecks"])
            and all(x["same_file"] for x in report["mapped_rechecks"])
            and all(
                x.get("stable")
                and not x["deleted_mapping"]
                and x.get("classification") != "unbound_cuda"
                and "error" not in x
                and all(
                    o.get("acceptance", {}).get("observed") for o in x.get("owners", [])
                )
                for x in report["mappings"]
            )
        )
        report["finished"] = p.now()
        p.atomic(target, report)
    return report


def verify_payload(bundle, approved):
    config = p.verify_payload(bundle, approved)
    expected = {
        "cuda_names": r.CUDA_NAMES.pattern,
        "driver_names": r.DRIVER_NAMES.pattern,
        "driver_roots": list(r.DRIVER_ROOTS),
        "fixed_cudnn": str(FIXED_CUDNN),
        "dependencies": list(DEPENDENCIES),
        "metadata_limit": METADATA_LIMIT,
    }
    if config.get("native_scope") != expected or config.get("ticket") != "T-038":
        raise ValueError("Frozen native provenance scope differs")
    return config


def execute_boundary(
    config,
    output,
    boundary,
    *,
    observe=p.observe,
    native=native_observation,
    guard=lambda: None,
):
    """Two child processes; post-install observation precedes all public imports."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=boundary == "after-install")
    summary = {
        "boundary": boundary,
        "observations": [],
        "complete_observation": False,
        "readiness_granted": False,
    }
    target = output / (boundary + "-summary.json")
    if target.exists():
        raise ValueError("Never overwrite a child summary")
    stages = (
        [("before-install", False)]
        if boundary == "before-install"
        else [("post-install-pre-import", False), ("post-import", True)]
    )
    try:
        for stage, imports in stages:
            guard()
            runtime = observe(stage, config["packages"], output, import_modules=imports)
            image_valid = all(
                runtime.get("image", {}).get(path, {}).get("status") == "ok"
                and runtime["image"][path].get("text") == expected + "\n"
                for path, expected in zip(
                    p.IMAGE_FILES,
                    [r.ROOT["image_commit"], r.ROOT["image_build"]],
                    strict=True,
                )
            )
            evidence = native(
                config["packages"],
                output / ("native-" + stage + ".json"),
                collect_maps=imports,
            )
            summary["observations"].append(
                {
                    "stage": stage,
                    "runtime_complete": runtime["complete"],
                    "native_complete": evidence["complete_observation"],
                    "native_bindings_accepted": evidence["all_bindings_accepted"],
                    "scope_valid": evidence["scope_valid"],
                    "image_valid": image_valid,
                }
            )
            if imports:
                p.atomic(output / "runtime-acceptance.json", r.accept_modules(runtime))
            if not image_valid or not evidence["scope_valid"]:
                raise ValueError(
                    "Fixed image or selected metadata scope failed; no further imports"
                )
            p.atomic(target, summary)
        summary["complete_observation"] = all(
            x["runtime_complete"] and x["native_complete"]
            for x in summary["observations"]
        )
    except Exception as exc:  # noqa: BLE001
        summary["error"] = p.error(exc)
    finally:
        summary["final_source"] = attempt(guard)
        summary["complete_observation"] = (
            summary["complete_observation"] and summary["final_source"]["observed"]
        )
        p.atomic(target, summary)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--approved-manifest-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--boundary", choices=("before-install", "after-install"), required=True
    )
    args = parser.parse_args()

    def guard():
        verify_payload(args.bundle, args.approved_manifest_sha)
        for module in (sys.modules[__name__], p, r):
            if (
                Path(module.__file__).resolve()
                != (args.bundle / Path(module.__file__).name).resolve()
            ):
                raise ValueError("Native observer import escaped frozen bundle")

    guard()
    config = verify_payload(args.bundle, args.approved_manifest_sha)
    result = execute_boundary(config, args.output, args.boundary, guard=guard)
    if not result["complete_observation"]:
        raise RuntimeError(
            "Incomplete native observation; all durable failures retained"
        )


if __name__ == "__main__":
    main()
