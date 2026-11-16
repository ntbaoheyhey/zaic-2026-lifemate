"""Measure the two v18 demo policies using visible installed apps and catalogs."""

import argparse
import json
import sys
from pathlib import Path

import submission_entrypoint as entry
from p11_mmr_quota import MMRQuotaBank
from paired_retrieval_audio import RetrievalSample
from wiseft_audio import BatchFactory, run_panel

from lifemate.run_io import atomic_json


def unseen_apps(item, train_apps):
    return set(item["context"]["installed_apps"]) - set(train_apps)


def group_relevant(row, installed, groups):
    installed_groups = {groups[app] for app in installed if app in groups}
    demo_groups = {
        groups[app]
        for name in row["tool_names"]
        for app in [name.split(".", 1)[0]]
        if app in groups
    }
    return bool(installed_groups & demo_groups)


class UnseenGroupBank(MMRQuotaBank):
    def __init__(self, *args, train_apps, app_groups, **kwargs):
        super().__init__(*args, **kwargs)
        self.train_apps, self.app_groups = set(train_apps), dict(app_groups)
        self.pin.update(v18_policy="unseen_app_group_filter")

    def candidates(self, item, allowed_tools, source_id):
        candidates = super().candidates(item, allowed_tools, source_id)
        if not unseen_apps(item, self.train_apps):
            return candidates
        installed = item["context"]["installed_apps"]
        return [
            row for row in candidates if group_relevant(row, installed, self.app_groups)
        ]


class DemoSample(RetrievalSample):
    def __init__(self, settings):
        super().__init__(settings)
        train_path = Path(settings["fewshot"]["directory"]).parent / "train-apps.json"
        self.train_apps = set(json.loads(train_path.read_text()))
        catalog_path = self.root / self.split / (self.split + "_tools_catalog.json")
        apps = json.loads(catalog_path.read_text())["apps"]
        groups = {app["id"]: app["group"] for app in apps}
        bank = settings["fewshot"]
        self.original_bank = self.banks["main-mmr-quota"]
        self.group_bank = UnseenGroupBank(
            bank["directory"],
            bank["original_manifest"],
            train_apps=self.train_apps,
            app_groups=groups,
        )
        self.configure(settings)

    def configure(self, settings):
        from lifemate.cuda_cache import CudaPrefixCache

        self.variant = settings["variant"]
        if self.variant not in {"group", "half"}:
            raise ValueError("Unregistered v18 demo policy")
        self.banks["main-mmr-quota"] = (
            self.group_bank if self.variant == "group" else self.original_bank
        )
        self.backend.prefix_cache = CudaPrefixCache(exact_boundary=True)
        return {"variant": self.variant, "train_app_count": len(self.train_apps)}

    def __call__(self, row, publish):
        novel = unseen_apps(row, self.train_apps)
        previous = self.config["fewshot_token_budget"]
        budget = 1024 if novel and self.variant == "half" else previous
        try:
            self.config["fewshot_token_budget"] = budget
            result = super().__call__(
                {**row, "_retrieval_arm": "main-mmr-quota"}, publish
            )
            result["trace"].update(
                demo_policy=self.variant,
                unseen_apps=sorted(novel),
                demo_token_budget=budget,
            )
            return result
        finally:
            self.config["fewshot_token_budget"] = previous


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text())
    package, output = Path(plan["package"]), Path(plan["output"])
    output.mkdir(parents=True, exist_ok=False)
    shared = BatchFactory({}, factory=DemoSample)
    previous = entry.HardWatchdog, sys.argv
    try:
        entry.HardWatchdog = shared
        for panel_name, panel in plan["panels"].items():
            variants = plan.get("variants", ["group", "half"])
            if variants not in (["group", "half"], ["group"]):
                raise ValueError("Unexpected demo measurement plan")
            if variants == ["group"]:
                if panel["split"] != "train":
                    raise ValueError("A common guard requires the train-derived panel")
                known = set(json.loads((package / "data/train-apps.json").read_text()))
                rows = [
                    json.loads(line)
                    for line in (Path(panel["input"]) / "train/train.jsonl")
                    .read_text()
                    .splitlines()
                ]
                if len(rows) != 152 or any(unseen_apps(row, known) for row in rows):
                    raise ValueError("Both policies must be disabled on all guard rows")
                atomic_json(
                    output / "common-guard.json",
                    {
                        "samples": 152,
                        "policies": ["group", "half"],
                        "unseen_app_samples": 0,
                        "token_budget": 2048,
                        "group_filter_active": False,
                    },
                )
            for variant in variants:
                shared.variant = variant
                target = output / variant / panel_name / "predictions.jsonl"
                target.parent.mkdir(parents=True)
                run_panel(package, panel, target)
                atomic_json(
                    output / "progress.json",
                    {
                        "variant": variant,
                        "panel": panel_name,
                        "receipts": shared.receipts,
                    },
                )
    finally:
        shared.close()
        entry.HardWatchdog, sys.argv = previous


if __name__ == "__main__":
    main()
