import json
import re
import tempfile
import unittest
from pathlib import Path

from v22_collect import LIGHT_PATTERN, collect, light_output


class CollectionTests(unittest.TestCase):
    def test_collection_accepts_lane_a_versions_and_rejects_other_lanes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            claims = root / "outputs/handoff/kaggle-claims.json"
            claims.parent.mkdir(parents=True)
            receipt = root / "outputs/kaggle/fixture/collected/collection.json"
            receipt.parent.mkdir(parents=True)
            receipt.write_text(
                json.dumps({"job": "fixture", "remote_status": "COMPLETE"})
            )
            for session in ("V22A", "V23A", "V22B", "V23B", "V23C"):
                with self.subTest(session=session):
                    claims.write_text(
                        json.dumps({"claims": [{"job": "fixture", "session": session}]})
                    )
                    if session in {"V22A", "V23A"}:
                        self.assertEqual(
                            collect(root, "fixture")["remote_status"], "COMPLETE"
                        )
                    else:
                        with self.assertRaisesRegex(ValueError, "Only this session"):
                            collect(root, "fixture")

    def test_light_filter_keeps_evidence_and_excludes_model_tensors(self):
        for name in (
            "teacher/reasons.jsonl",
            "teacher/summary.json",
            "teacher.log",
            "A152.traces.jsonl",
            "public.jsonl",
            "public.traces.jsonl",
            "public.run.json",
            "public.log",
            "p0/public.jsonl",
            "p1/public.traces.jsonl",
            "p1/public.run.json",
            "p0/public.log",
            "fit/checkpoints/c00000048/resume-receipt.json",
            "fit/evaluation/c00000048/H20.summary.json",
        ):
            self.assertTrue(re.search(LIGHT_PATTERN, name), name)
        for name in (
            "fit/checkpoints/c00000048/optimizer.pt",
            "fit/checkpoints/c00000048/adapter/adapter_model.safetensors",
            "model/model-00001-of-00008.safetensors",
            "teacher/model.safetensors",
            "p0/model.safetensors",
        ):
            self.assertFalse(re.search(LIGHT_PATTERN, name), name)

    def test_collection_follows_every_page_and_rejects_repeated_cursor(self):
        class Api:
            def __init__(self, responses):
                self.responses = iter(responses)
                self.cursors = []

            def kernels_output(self, *args, **kwargs):
                self.cursors.append(kwargs["page_token"])
                return next(self.responses)

        api = Api([(["out/first.json"], "next"), (["out/second.json"], None)])
        paths = light_output(api, "private/notebook/1", "out")
        self.assertEqual([str(p) for p in paths], ["out/first.json", "out/second.json"])
        self.assertEqual(api.cursors, [None, "next"])
        with self.assertRaisesRegex(ValueError, "pagination repeated"):
            light_output(Api([([], "same"), ([], "same")]), "private/notebook/1", "out")


if __name__ == "__main__":
    unittest.main()
