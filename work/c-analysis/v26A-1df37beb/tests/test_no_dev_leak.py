"""Static policy strings may not contain catalog-specific tool names."""

import importlib
import json
import os
import unittest
from pathlib import Path

import lifemate


def policy_tool_mentions(prompt, names):
    return sorted(
        name for name in names if name != "sys.ask_missing_info" and name in prompt
    )


class NoDevLeakTests(unittest.TestCase):
    def test_detector_rejects_specific_tools_but_allows_generic_missing_info(self):
        names = {"synthetic.write", "sys.ask_missing_info"}
        self.assertEqual(
            policy_tool_mentions("Call synthetic.write now", names), ["synthetic.write"]
        )
        self.assertEqual(
            policy_tool_mentions("Use sys.ask_missing_info if needed", names), []
        )

    def test_all_controller_system_prompts_against_train_and_public_catalogs(self):
        configured = os.getenv("LIFEMATE_DATA_ROOT")
        if not configured:
            self.skipTest(
                "Local gate requires LIFEMATE_DATA_ROOT; CI has no contest data"
            )
        root = Path(configured)
        names = set()
        for split in ("train", "public_test"):
            catalog = json.loads(
                (root / split / f"{split}_tools_catalog.json").read_text()
            )
            names.update(t["name"] for a in catalog["apps"] for t in a["tools"])
        self.assertTrue(names)
        modules = [
            p
            for p in Path(lifemate.__file__).parent.glob("*.py")
            if p.stem == "agent" or p.stem.endswith("_agent")
        ]
        for path in modules:
            module = importlib.import_module("lifemate." + path.stem)
            prompts = {
                k: v
                for k, v in vars(module).items()
                if k.startswith("SYSTEM") and isinstance(v, str)
            }
            self.assertTrue(prompts, f"Controller policy missing: {path.name}")
            for name, prompt in prompts.items():
                with self.subTest(module=path.name, prompt=name):
                    self.assertEqual(policy_tool_mentions(prompt, names), [])
