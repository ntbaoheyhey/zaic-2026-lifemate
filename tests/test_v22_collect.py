import re
import unittest

from v22_collect import LIGHT_PATTERN, light_output


class CollectionTests(unittest.TestCase):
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
            "fit/checkpoints/c00000048/resume-receipt.json",
            "fit/evaluation/c00000048/H20.summary.json",
        ):
            self.assertTrue(re.search(LIGHT_PATTERN, name), name)
        for name in (
            "fit/checkpoints/c00000048/optimizer.pt",
            "fit/checkpoints/c00000048/adapter/adapter_model.safetensors",
            "model/model-00001-of-00008.safetensors",
            "teacher/model.safetensors",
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
