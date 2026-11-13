"""Keep public-adopted augmentation pinned and out of held-out evaluation."""

import ast
import base64
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from v22_asr_export import validate_final
from v22_asr_followup import (
    commands,
    final_continuation_command,
    first_stage_epochs,
    prepare,
    validate,
)
from v23_asr_augmentation import PROFILE, SPEC_AUGMENT

from tests.test_v22_asr_export import ExportTests
from tests.test_v22_asr_sanity import SanityTests


def selected():
    sources = {name: b"# pinned fixture\n" for name in ("c_train_augmentation.py", "c_audio_preproc.py")}
    profile = {
        "id": PROFILE, "seed": 231113, "training_scope": "ASR_ALL5036",
        "leak_check": "pass", "specaugment": SPEC_AUGMENT,
        "files_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in sources.items()},
    }
    recipe = {
        "candidate": "W-PM", "epochs": 4, "public_selected_epoch": 4,
        "revision": "original", "promoted": True, "decision_sha256": "public-selection",
        "v23_all_train": True, "augmentation_public_adopted": True,
        "augmentation_profile": profile,
    }
    return recipe, sources


class AugmentedFinalTests(unittest.TestCase):
    def test_early_public_winner_uses_its_exact_epoch_count(self):
        recipe, _ = selected()
        for epoch in (1, 2, 3):
            with self.subTest(epoch=epoch):
                winner = {**recipe, "epochs": epoch, "public_selected_epoch": epoch}
                first = commands("root", winner, "final", "out", 21600)[0][1]
                self.assertEqual(first[first.index("--epochs") + 1], str(epoch))
                self.assertEqual(first_stage_epochs(winner), epoch)
                self.assertNotIn("--resume-checkpoint", first)
                with self.assertRaises(ValueError):
                    final_continuation_command("root", "out", winner, 9000)
                with self.assertRaisesRegex(ValueError, "public-selected W-PM"):
                    validate({**winner, "augmentation_profile": None}, "final", 21600)
                with self.assertRaisesRegex(ValueError, "public-adopted"):
                    validate({**winner, "augmentation_public_adopted": False}, "final", 21600)

    def test_selection_required_and_same_profile_across_both_stages(self):
        recipe, _ = selected()
        first = commands("root", recipe, "final", "out", 21600)[0][1]
        self.assertIn("root/augmentation-profile.json", first)
        self.assertNotIn("--resume-checkpoint", first)
        continuation = final_continuation_command("root", "out", {**recipe, "epochs": 6, "public_selected_epoch": 6}, 9000)[0]
        self.assertIn("root/augmentation-profile.json", continuation)
        for changes in ({"augmentation_public_adopted": False}, {"v23_all_train": False}):
            with self.assertRaisesRegex(ValueError, "public-adopted"):
                validate({**recipe, **changes}, "final", 7200)

    def test_prepared_notebook_embeds_exact_c_code_and_separate_scope(self):
        recipe, sources = selected()
        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            SanityTests().public(root)
            parent = root / "parent"
            (parent / "kernel").mkdir(parents=True)
            (parent / "preflight.json").write_text(json.dumps({"source_sha256": "original-training"}))
            (parent / "kernel/kernel-metadata.json").write_text(json.dumps({"dataset_sources": ["original-private-audio"]}))
            result = prepare(repo, parent, recipe, "final", root / "fit", 21600,
                             public_root=root, augmentation_sources=sources)
            self.assertFalse(result["public_or_private_test_used_for_training"])
            self.assertEqual(result["source_dataset"], "original-private-audio")
            notebook = json.loads((root / "fit/kernel/notebook.ipynb").read_text())
            source = "".join(notebook["cells"][0]["source"])
            updates = ast.literal_eval(next(n.value for n in ast.parse(source).body if isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "updates" for t in n.targets)))
            for name, raw in sources.items():
                self.assertEqual(base64.b64decode(updates["scripts/" + name]), raw)
            profile = json.loads(base64.b64decode(updates["augmentation-profile.json"]))
            self.assertEqual(profile["training_scope"], "ASR_ALL5036")
            with self.assertRaisesRegex(ValueError, "implementation changed"):
                prepare(repo, parent, recipe, "final", root / "bad", 21600, public_root=root,
                        augmentation_sources={**sources, "c_train_augmentation.py": b"changed"})

    def test_export_rejects_plain_or_changed_augmentation_identity(self):
        identity, complete, best, selection = copy.deepcopy(ExportTests().records())
        profile = selected()[0]["augmentation_profile"]
        selection["augmentation_profile"] = profile
        with self.assertRaisesRegex(ValueError, "augmentation differs"):
            validate_final(identity, complete, best, selection)
        expected = {key: value for key, value in profile.items() if key != "leak_check"}
        identity["augmentation_profile"] = expected
        best["augmentation_profile"] = expected
        validate_final(identity, complete, best, selection)
        best["augmentation_profile"] = {**expected, "seed": 1}
        with self.assertRaisesRegex(ValueError, "augmentation differs"):
            validate_final(identity, complete, best, selection)


if __name__ == "__main__":
    unittest.main()
