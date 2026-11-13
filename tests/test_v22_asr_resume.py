import json
import random
import tempfile
import unittest
from pathlib import Path

try:
    import torch
except ImportError:
    torch = None

from v22_asr_resume import read_parent, restore, save


class Model(torch.nn.Linear if torch else object):
    def save_pretrained(self, path, **kwargs):
        torch.save(self.state_dict(), Path(path) / "weights.pt")


class Processor:
    def save_pretrained(self, path):
        (Path(path) / "processor.json").write_text("{}")


class ResumeTests(unittest.TestCase):
    @unittest.skipIf(torch is None, "Torch state test runs in the pinned CPU container")
    def test_exact_state_matches_next_update_and_rng(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "checkpoint"
            model = Model(2, 1)
            optimizer = torch.optim.AdamW(model.parameters(), lr=0.01)
            scheduler = torch.optim.lr_scheduler.StepLR(optimizer, 1, gamma=0.9)
            scaler = torch.amp.GradScaler("cpu", enabled=False)
            rows = [{"clip": "b"}, {"clip": "a"}]
            def update():
                optimizer.zero_grad()
                model(torch.ones(1, 2)).sum().backward()
                optimizer.step()
                scheduler.step()
            update()
            identity = {"candidate": "W-PM", "mode": "screen",
                        "manifest_sha256": "fixture", "train_clips": 4502}
            save(path, model, Processor(), optimizer, scheduler, scaler, identity,
                 epoch=5, cursor=16, step=1129, best=0.0663, skipped=0,
                 order=rows, smoke_done=True, coverage={"encoder": True}, shuffled=True,
                 augmentation_state={"fixture": "dedicated generator state"})
            random_expected = random.random()
            tensor_expected = torch.rand(3)
            update()
            expected = {k: v.clone() for k, v in model.state_dict().items()}
            record = read_parent(path, "W-PM", "fixture")
            self.assertEqual(record["resume_mode"], "exact")
            self.assertTrue(record["shuffled"])
            model.load_state_dict(torch.load(path / "weights.pt", weights_only=True))
            reordered, state = restore(path, optimizer, scheduler, scaler, rows[::-1])
            self.assertEqual(reordered, rows)
            self.assertTrue(state["smoke_done"])
            self.assertEqual(state["augmentation_state"], {"fixture": "dedicated generator state"})
            self.assertEqual(random.random(), random_expected)
            self.assertTrue(torch.equal(torch.rand(3), tensor_expected))
            update()
            for key, value in model.state_dict().items():
                self.assertTrue(torch.equal(value, expected[key]))
            (path / "processor.json").write_text("changed")
            with self.assertRaises(ValueError):
                read_parent(path, "W-PM", "fixture")

    def test_legacy_checkpoint_requires_explicit_weights_only_choice(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "best"
            path.mkdir()
            record = {"candidate": "W-PM", "mode": "screen", "manifest_sha256": "x",
                      "train_clips": 4502, "epoch": 4, "step": 1128, "cer": 0.0663}
            (path.parent / "best.json").write_text(json.dumps(record))
            with self.assertRaises(ValueError):
                read_parent(path, "W-PM", "x")
            restored = read_parent(path, "W-PM", "x", True)
            self.assertEqual(restored["epoch"], 5)
            with self.assertRaises(ValueError):
                read_parent(path, "W-PL", "x", True)


if __name__ == "__main__":
    unittest.main()
