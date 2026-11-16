"""T048 generated-extension lifecycle and same-pair receipt transport."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import v13_cuda_receipts as receipts
import v13_dynamic_modules as dynamic
import v13_generated_cuda as utility
import v13_generated_launchers as launchers
import v13_launcher_construction as launcher
import v13_provenance_probe as provenance

NAMES = (utility.NAME, launcher.NAME)


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def cache_identity(path):
    path = Path(path)
    stat = path.stat()
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Pair cache must be a regular directory")
    return {
        "path": str(path.absolute()),
        "resolved_path": str(path.resolve()),
        "device": stat.st_dev,
        "inode": stat.st_ino,
        "permissions": stat.st_mode & 0o777,
    }


def create_cache(output):
    output = Path(output)
    path = output / "generated-cache"
    path.mkdir(mode=0o700)
    record = {
        "identity": cache_identity(path),
        "empty_at_creation": not any(path.iterdir()),
    }
    if not record["empty_at_creation"]:
        raise ValueError("Pair cache was populated before its first child")
    target = output / "generated-cache.json"
    provenance.atomic(target, record)
    return target


def read_transfer(output, mode, cache_sha):
    """Bind a child's retained creations to its exact final journal and identity."""
    output = Path(output)
    path = output / "generated-creations.json"
    final_path = output / "generated-final.json"
    journal = output / "generated-events.jsonl"
    document = json.loads(path.read_text())
    final = json.loads(final_path.read_text())
    journal_sha = file_hash(journal)
    if (
        any(member.is_symlink() for member in (path, final_path, journal))
        or document["mode"] != mode
        or final["mode"] != mode
        or document["cache_record_sha256"] != cache_sha
        or final["cache_record_sha256"] != cache_sha
        or type(document["pid"]) is not int
        or document["pid"] <= 0
        or document["pid"] != final["pid"]
        or Path(document["journal"]) != journal
        or document["journal_sha256"] != journal_sha
        or final["journal_sha256"] != journal_sha
        or not isinstance(document["creations"], list)
    ):
        raise ValueError("Child creation transfer or journal binding differs")
    return {
        "path": str(path),
        "sha256": file_hash(path),
        "final_sha256": file_hash(final_path),
        "journal_sha256": journal_sha,
        "pid": document["pid"],
        "prior_transfer": final["prior_transfer"],
    }


class GeneratedRuntime:
    """Compose accepted observers while retaining creations after later failures."""

    witness_type = launcher.LauncherWitness
    source_validator = staticmethod(launcher.launcher_source)

    def __init__(
        self,
        site,
        source_pins,
        output,
        cache_record,
        cache_sha,
        *,
        prior_receipts=None,
        prior_sha=None,
        mode,
        modules=None,
    ):
        self.output = Path(output)
        self.mode = mode
        self.cache_record = Path(cache_record)
        self.cache_sha = cache_sha
        if file_hash(self.cache_record) != cache_sha:
            raise ValueError("Pair cache record hash differs")
        self.cache_document = json.loads(self.cache_record.read_text())
        self.cache_root = Path(self.cache_document["identity"]["path"])
        self.prior = []
        self.transfer = None
        if prior_receipts is not None:
            if file_hash(prior_receipts) != prior_sha:
                raise ValueError("Prior creation transfer hash differs")
            document = json.loads(Path(prior_receipts).read_text())
            if (
                document["cache_record_sha256"] != cache_sha
                or document["mode"] != "default"
                or mode != "strict"
                or document["pid"] == os.getpid()
                or file_hash(document["journal"]) != document["journal_sha256"]
            ):
                raise ValueError("Creation transfer belongs to another pair or mode")
            self.prior = document["creations"]
            self.transfer = {"path": str(prior_receipts), "sha256": prior_sha}
        self.creations = list(self.prior)
        self.witness = self.witness_type(
            site, source_pins, self.output / "generated-events.jsonl", modules=modules
        )
        self.started = False
        self.last = None

    def verify_cache(self):
        if (
            file_hash(self.cache_record) != self.cache_sha
            or cache_identity(self.cache_root) != self.cache_document["identity"]
            or self.cache_document["empty_at_creation"] is not True
            or os.environ.get("TRITON_CACHE_DIR") != str(self.cache_root)
        ):
            raise ValueError("Shared pair cache identity or environment changed")

    def start(self):
        self.verify_cache()
        self.witness.start()
        self.started = True

    def remember_creations(self, report):
        for row in report.get("construction", {}).get("creations", []):
            if row not in self.creations:
                self.creations.append(row)

    def observe(
        self, bind_file, maps, *, require_utility=False, require_launchers=False
    ):
        result = {"accepted": False, "modules": {}, "errors": [], "proof": {}}
        try:
            self.verify_cache()
            self.witness.check_callback()
            events = self.witness.events
            generated_calls = [
                row
                for row in events
                if row["event"] == "call"
                and row["function"] == "compile_module_from_src"
            ]
            registered = {name for name in NAMES if name in self.witness.modules}
            cache_modules = []
            for name, module in list(self.witness.modules.items()):
                origin = dynamic.dictionary(module).get("__file__")
                if type(origin) is str and Path(origin).resolve().is_relative_to(
                    self.cache_root.resolve()
                ):
                    cache_modules.append(name)
            mappings = utility.mapped_files(maps, self.cache_root)
            result["presence"] = {
                "registered": sorted(registered),
                "cache_modules": sorted(cache_modules),
                "construction_calls": [row["index"] for row in generated_calls],
                "mapping_rows": mappings,
                "require_utility": require_utility,
                "require_launchers": require_launchers,
            }
            if set(cache_modules) - set(NAMES):
                raise ValueError("Unknown generated module is registered")
            if not events and not registered and not mappings:
                result["absence_verified"] = True
                if require_utility or require_launchers:
                    raise ValueError("Required generated construction is absent")
                if self.witness.errors:
                    raise ValueError("Construction observation has retained errors")
                result["accepted"] = True
                return result
            proof = launchers.observe(
                self.witness,
                self.cache_root,
                maps,
                bind_file,
                prior_creations=self.prior,
            )
            result["proof"] = proof
            self.remember_creations(proof)
            if require_launchers and not proof.get("launchers"):
                raise ValueError("Completed numerical routes lack launcher evidence")
            for name in registered:
                module = self.witness.modules[name]
                result["modules"][name] = {
                    "object_id": id(module),
                    "raw": dynamic.describe(module),
                    "accepted": proof["accepted"],
                }
            result["accepted"] = proof["accepted"]
        except Exception as error:  # noqa: BLE001 - preserve raw failure evidence
            result["errors"].append(provenance.error(error))
        finally:
            result["raw"] = self.witness.report()
            result["cache_record_sha256"] = self.cache_sha
            result["prior_transfer"] = self.transfer
            result["pid"] = os.getpid()
            result["mode"] = self.mode
            self.last = result
        return result

    def finish(self):
        """Always publish the journal and valid creations, including partial runs."""
        result = {"accepted": False, "errors": []}
        try:
            if self.started:
                self.witness.stop()
            self.verify_cache()
            collected, _ = receipts.collect(
                self.witness,
                self.cache_root,
                prior_creations=self.prior,
                source_validator=self.source_validator,
            )
            result["construction"] = collected
            self.remember_creations(result)
            result["accepted"] = (
                self.started
                and self.witness.restored
                and not self.witness.errors
                and (not self.witness.events or collected["accepted"])
            )
        except Exception as error:  # noqa: BLE001 - durable transfer survives errors
            result["errors"].append(provenance.error(error))
        finally:
            result["raw"] = self.witness.report()
            result["last_boundary"] = self.last
            result["cache_record_sha256"] = self.cache_sha
            result["prior_transfer"] = self.transfer
            result["pid"] = os.getpid()
            result["mode"] = self.mode
            journal = self.witness.journal
            result["journal_sha256"] = file_hash(journal) if journal.is_file() else None
            transfer = {
                "mode": self.mode,
                "pid": os.getpid(),
                "journal": str(journal),
                "cache_record_sha256": self.cache_sha,
                "journal_sha256": result["journal_sha256"],
                "creations": self.creations,
            }
            provenance.atomic(self.output / "generated-creations.json", transfer)
            provenance.atomic(self.output / "generated-final.json", result)
        if not result["accepted"]:
            raise ValueError("Generated observation finalization failed")
        return result
