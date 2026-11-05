import unittest
from types import SimpleNamespace

from r11_asr_alternatives import decode_pair, score_pairs, seed_for_audio


class FakeModel:
    def __init__(self, texts):
        self.texts = iter(texts)
        self.calls = []

    def generate(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        return SimpleNamespace(text=next(self.texts))


class SampledASRTests(unittest.TestCase):
    def pair(self, texts):
        model = FakeModel(texts)
        seeds = []
        result = decode_pair(
            model,
            "fake.wav",
            "audio/a.wav",
            seed_setter=seeds.append,
            deadline=30,
            clock=lambda: 0,
        )
        return result, model, seeds

    def test_primary_unchanged_and_no_reference_or_context_forwarded(self):
        record, model, seeds = self.pair(["Gọi Lan", "Gọi Nam"])
        self.assertEqual(record["primary"], "Gọi Lan")
        self.assertEqual(record["alternatives"], ["Gọi Nam"])
        self.assertEqual(seeds, [seed_for_audio("audio/a.wav")])
        self.assertEqual([c[1]["temperature"] for c in model.calls], [0.0, 0.7])
        self.assertEqual(
            set(model.calls[0][1]),
            {
                "language",
                "max_tokens",
                "temperature",
                "top_p",
                "top_k",
                "verbose",
            },
        )

    def test_empty_and_surface_duplicate_do_not_add_evidence(self):
        for text, expected in [("", "empty"), (" gọi  lan! ", "duplicate")]:
            with self.subTest(text=text):
                record, _, _ = self.pair(["Gọi Lan", text])
                self.assertEqual(record["alternatives"], [])
                self.assertEqual(record["alternative_status"], expected)
                self.assertEqual(record["primary"], "Gọi Lan")

    def test_empty_primary_has_no_fallback(self):
        with self.assertRaisesRegex(ValueError, "Empty primary"):
            self.pair(["", "Gọi Nam"])

    def test_deadline_before_and_after_generation(self):
        for times, calls in [([31], 0), ([0, 0, 31, 31], 1)]:
            model = FakeModel(["Gọi Lan"])
            values = iter(times)
            with self.assertRaises(TimeoutError):
                decode_pair(
                    model,
                    "fake.wav",
                    "audio/a.wav",
                    seed_setter=lambda _: None,
                    deadline=30,
                    clock=values.__next__,
                )
            self.assertEqual(len(model.calls), calls)

    def test_oracle_is_offline_only_and_does_not_mutate_primary(self):
        row, _, _ = self.pair(["Gọi Lan", "Gọi Nam"])
        row["id"] = "train_test"
        score = score_pairs([row], {"audio/a.wav": "Gọi Nam"})
        self.assertEqual(score["primary_wer"], 0.5)
        self.assertEqual(score["oracle_pair_wer"], 0.0)
        self.assertEqual(score["oracle_recovered_word_errors"], 1)
        self.assertEqual(row["primary"], "Gọi Lan")
        self.assertNotIn("selected_text", score["details"][0])

    def test_seed_is_order_independent_and_audio_specific(self):
        seed = seed_for_audio("audio/a.wav")
        self.assertNotEqual(seed, seed_for_audio("audio/b.wav"))
        self.assertEqual(seed, seed_for_audio("audio/a.wav"))

    def test_empty_alternative_cannot_improve_oracle(self):
        row, _, _ = self.pair(["rất nhiều từ thừa không liên quan", ""])
        row["id"] = "train_test"
        score = score_pairs([row], {"audio/a.wav": "Nam"})
        self.assertEqual(score["oracle_recovered_word_errors"], 0)
        self.assertEqual(score["alternative_better"], 0)


if __name__ == "__main__":
    unittest.main()
