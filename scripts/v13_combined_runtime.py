"""T053 combined generated provenance with explicit Linux evidence boundaries."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import v13_combined_observer as combined
import v13_cuda_construction as construction
import v13_cuda_receipts as receipts
import v13_dynamic_modules as dynamic
import v13_generated_cuda as utility
import v13_generated_launchers as launchers
import v13_generated_runtime as base
import v13_launcher_construction as launcher
import v13_linux_mappings as mappings
import v13_provenance_probe as provenance


def linux_encode(major, minor):
    return (
        ((major & 0xFFF) << 8)
        | ((major & 0xFFFFF000) << 32)
        | (minor & 0xFF)
        | ((minor & 0xFFFFFF00) << 12)
    )


def native_mappings(parsed, loads):
    paths = {row["file"]["resolved_path"] for row in loads}
    return [
        {
            **row,
            "resolved_path": row["path"],
            "device": linux_encode(row["device_major"], row["device_minor"]),
        }
        for row in parsed["rows"]
        if row["path"] in paths
    ]


def bind_loads(witness, collected):
    """Every observed successful native load belongs to one source creation route."""
    successful = [
        row
        for row in witness.events
        if row["function"] == "_load_module_from_path" and row["event"] == "return"
    ]
    native = witness.native
    loads = [] if native is None else native.loads
    if len(successful) != len(loads):
        raise ValueError("Native load and transport census differs")
    links = []
    for event, load in zip(successful, loads, strict=True):
        native_event = native.events[load["event_index"]]
        matches = [
            row
            for row in collected["constructions"]
            if event["index"] in row.get("load_events", [])
        ]
        if (
            native_event["transport"] != combined.link(event)
            or len(matches) != 1
            or not matches[0]["accepted"]
            or not receipts.same_file(load["file"], matches[0]["file"])
        ):
            raise ValueError("Native load is not authenticated by its construction")
        if not any(
            receipts.same_file(load["file"], row["file"])
            and row["request"] == matches[0]["request"]
            for row in collected["creations"]
        ):
            raise ValueError("Native load lacks a captured or transferred creation")
        links.append(
            {
                "load_index": load["load_index"],
                "transport_index": event["index"],
                "construction_index": matches[0]["call_index"],
            }
        )
    return links


def bind_launchers(witness, loaded):
    """Bind retained launcher instances to original wrappers and lazy attempts."""
    result = []
    seen_retained = []
    for module, record in loaded:
        if record["request"]["name"] != launcher.NAME:
            continue
        call = witness.events[record["call_index"]]
        parent, events = launcher.constructor_events(witness, call)
        returned = receipts.only_return(events, "CudaLauncher.__init__")
        wrapper = receipts.only_return(events, "wrap_handle_tensordesc")
        wrapper_call = witness.events[wrapper["call_index"]]
        instance = witness.live[parent["index"]]["locals"]["self"]
        original = witness.live[parent["index"]]["locals"]
        final = witness.live[returned["index"]]["locals"]
        retained = [
            i
            for i, row in enumerate(witness.native.retained)
            if witness.native.events[row["event_index"]]["transport"]["index"]
            == wrapper["index"]
        ]
        if (
            len(retained) != 1
            or final.get("self") is not instance
            or final.get("mod") is not module
        ):
            raise ValueError("Launcher constructor/native return ownership differs")
        number = retained[0]
        seen_retained.append(number)
        retained_row = witness.native.retained[number]
        actual, native_export, signature, metadata = witness.native.live_retained[
            number
        ]
        load = witness.native.live_loads[retained_row["load_index"]]
        if (
            load["module"] is not module
            or load["exports"]["launch"] is not native_export
            or vars(instance).get("launch") is not actual
            or witness.live[wrapper["index"]]["result"] is not actual
            or wrapper_call.get("parent_call") != parent["index"]
            or launcher.typed_value(signature)
            != parent["launcher"]["source"]["signature"]
            or wrapper_call["launcher"]["tensordesc_meta"]
            != parent["launcher"]["source"]["tensordesc_meta"]
            or launcher.typed_value(metadata) != wrapper["launcher"]["tensordesc_meta"]
        ):
            raise ValueError("Launcher retained wrapper/source metadata differs")
        evidence = {
            "accepted": True,
            "constructor_index": parent["index"],
            "return_index": returned["index"],
            "construction_index": call["index"],
            "retained_index": number,
            "instance_id": id(instance),
        }
        launchers.bind_class(
            witness, instance, launcher.BACKEND, "CudaLauncher", parent, evidence
        )
        config = dynamic.dictionary(witness.modules.get(utility.DRIVER)).get("driver")
        active = dynamic.dictionary(config).get("_active")
        if (
            dynamic.dictionary(active).get("launcher_cls")
            is not vars(witness.modules[launcher.BACKEND])["CudaLauncher"]
        ):
            raise ValueError("Active driver launcher class differs")
        ancestor = parent.get("parent_call")
        if ancestor is not None:
            attempts = [] if witness.lazy is None else witness.lazy.attempts
            matches = [
                row
                for row in attempts
                if witness.lazy.events[row["call_event"]]["transport"]["index"]
                == ancestor
            ]
            if len(matches) != 1:
                raise ValueError(
                    "Launcher lacks its exact lazy initialization ancestor"
                )
            attempt = matches[0]
            live = witness.lazy.live_attempts[attempt["index"]]
            kernel = live["kernel"]
            if (
                live.get("launcher") is not instance
                or attempt.get("launcher_id") != id(instance)
                or vars(kernel).get("src") is not original["src"]
                or vars(kernel).get("metadata") is not original["metadata"]
            ):
                raise ValueError("Lazy launcher or source object differs")
            evidence["lazy_attempt"] = attempt["index"]
            evidence["lazy_classification"] = attempt["classification"]
            evidence["can_satisfy_success"] = attempt["can_satisfy_success"]
        else:
            evidence["scope"] = "direct source-defined constructor"
        result.append(evidence)
    if sorted(seen_retained) != list(range(len(witness.native.retained))):
        raise ValueError("Retained launcher constructor census differs")
    return result


class CombinedRuntime(base.GeneratedRuntime):
    witness_type = combined.CombinedWitness
    source_validator = staticmethod(combined.launcher_source)

    def observe(
        self, bind_file, maps, *, require_utility=False, require_launchers=False
    ):
        result = {"accepted": False, "modules": {}, "errors": [], "proof": {}}
        witness = self.witness
        try:
            self.verify_cache()
            witness.check_callback()
            if sys.platform != "linux":
                raise ValueError("Live combined runtime requires actual Linux maps")
            raw = maps.encode("utf-8") if type(maps) is str else maps
            # Retain exact bytes separately; the notebook already collects .log files.
            number = getattr(self, "boundary_count", 0)
            self.boundary_count = number + 1
            path = self.output / f"generated-maps-{number:04d}.log"
            with path.open("xb") as stream:
                stream.write(raw)
            mappings.parse(raw)
            result["maps_record"] = {
                "path": str(path),
                "sha256": base.file_hash(path),
                "bytes": len(raw),
            }
            registered = {name for name in base.NAMES if name in witness.modules}
            cache_modules = [
                name
                for name, module in list(witness.modules.items())
                if type(dynamic.dictionary(module).get("__file__")) is str
                and Path(dynamic.dictionary(module)["__file__"])
                .resolve()
                .is_relative_to(self.cache_root.resolve())
            ]
            if set(cache_modules) - set(base.NAMES):
                raise ValueError("Unknown generated module is registered")
            loads = [] if witness.native is None else witness.native.loads
            file_map = {
                row["file"]["resolved_path"]: construction.file_identity(
                    row["file"]["path"]
                )
                for row in loads
            }
            mapping = mappings.bind(
                raw, str(self.cache_root), loads, current_files=file_map
            )
            rows = native_mappings(mapping, loads)
            result["presence"] = {
                "registered": sorted(registered),
                "cache_modules": sorted(cache_modules),
                "construction_calls": [
                    row["index"]
                    for row in witness.events
                    if row["event"] == "call"
                    and row["function"] == "compile_module_from_src"
                ],
                "mapping_rows": rows,
                "require_utility": require_utility,
                "require_launchers": require_launchers,
            }
            if not witness.events and not registered and not rows:
                if require_utility or require_launchers or witness.errors:
                    raise ValueError("Required generated construction is absent")
                result.update(accepted=True, absence_verified=True)
                return result
            proof = result["proof"]
            proof["construction"], loaded = receipts.collect(
                witness,
                self.cache_root,
                prior_creations=self.prior,
                source_validator=self.source_validator,
            )
            self.remember_creations(proof)
            proof["sources"] = []
            utility.verify_sources(
                witness, bind_file, proof["sources"], members=launchers.SOURCES
            )
            proof["mapping"] = mapping
            proof["combined"] = witness.joined(rows)
            proof["load_links"] = bind_loads(witness, proof["construction"])
            proof["launchers"] = bind_launchers(witness, loaded)
            utility_loaded = [
                (mod, rec)
                for mod, rec in loaded
                if rec["request"]["name"] == utility.NAME
            ]
            proof["utility"] = {}
            utility.verify_driver(
                witness,
                witness.modules.get(utility.NAME),
                utility_loaded,
                proof["utility"],
            )
            if require_launchers and (
                not proof["launchers"]
                or any(
                    not row.get("can_satisfy_success", True)
                    for row in proof["launchers"]
                )
            ):
                raise ValueError(
                    "Completed numerical routes lack successful lazy launcher evidence"
                )
            if (
                not proof["construction"]["accepted"]
                or not proof["combined"]["accepted"]
            ):
                raise ValueError("Combined construction or consumer evidence refused")
            for name in registered:
                result["modules"][name] = {
                    "object_id": id(witness.modules[name]),
                    "raw": dynamic.describe(witness.modules[name]),
                    "accepted": True,
                }
            proof["accepted"] = True
            result["accepted"] = True
        except Exception as error:  # noqa: BLE001 - preserve all raw failure evidence
            result["errors"].append(provenance.error(error))
        finally:
            result.update(
                raw=witness.report(),
                cache_record_sha256=self.cache_sha,
                prior_transfer=self.transfer,
                pid=os.getpid(),
                mode=self.mode,
            )
            self.last = result
        return result
