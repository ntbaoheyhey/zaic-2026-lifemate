import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from completion_dataset import (
    RawCompletionDataset,
    completion_target_mask,
    load_completion_dataset,
)


class Tokenizer:
    def encode(self, text, *, add_special_tokens):
        if add_special_tokens:
            raise AssertionError("Already-rendered data must not add special tokens")
        return list(text.encode("utf-8"))

    def apply_chat_template(self, *args, **kwargs):
        raise AssertionError("A second chat template would corrupt the training prompt")


def example(ident="t:0", source="t", prompt="past:", completion="new<EOS>"):
    return {
        "id": ident,
        "source_id": source,
        "prompt": prompt,
        "completion": completion,
        "prompt_tokens": len(prompt.encode()),
        "completion_tokens": len(completion.encode()),
        "total_tokens": len((prompt + completion).encode()),
    }


class CompletionDatasetTests(unittest.TestCase):
    def test_mask_supervises_first_completion_token_through_eos_only(self):
        row = example()
        data = RawCompletionDataset([row], Tokenizer(), {"t"})
        tokens, offset = data.process(data[0])
        mask = completion_target_mask(offset, len(tokens), len(tokens))
        supervised = [
            token for token, active in zip(tokens[1:], mask, strict=True) if active
        ]
        self.assertEqual(bytes(supervised).decode(), row["completion"])
        self.assertEqual(bytes(tokens[:offset]).decode(), row["prompt"])

    def test_padding_and_prompt_tokens_are_never_supervised(self):
        # Token0/1 are prompt; token2/3 are completion incl EOS; token4+ are padding.
        self.assertEqual(
            completion_target_mask(2, 4, 8),
            [False, True, True, False, False, False, False],
        )
        self.assertEqual(sum(completion_target_mask(2, 4, 8)), 2)
        self.assertEqual(sum(completion_target_mask(2, 4, 4)), 2)
        for values in [(0, 4, 8), (4, 4, 8), (2, 8, 4)]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                completion_target_mask(*values)

    def test_long_examples_are_dropped_whole_without_touching_original(self):
        short = example()
        long = example("t:1", completion="z" * 100)
        before = copy.deepcopy([short, long])
        data = RawCompletionDataset(
            [short, long], Tokenizer(), {"t"}, max_seq_length=20
        )
        self.assertEqual(len(data), 1)
        self.assertEqual(data.dropped_long, 1)
        self.assertEqual(data.source_examples, 2)
        self.assertEqual([short, long], before)

    def test_length_filter_counts_gold_and_asr_without_truncating(self):
        rows = [
            example("t:0"),
            example("t:1", completion="x" * 40),
            example("t:2", completion="y" * 40),
        ]
        rows[1]["input_mode"], rows[2]["input_mode"] = "gold", "asr"
        original = copy.deepcopy(rows)
        data = RawCompletionDataset(rows, Tokenizer(), {"t"}, max_seq_length=20)
        self.assertEqual(data.dropped_long_by_input_mode, {"gold": 1, "asr": 1})
        self.assertEqual(len(data), 1)
        self.assertEqual(rows, original)

    def test_changed_tokenizer_cannot_silently_shift_mask(self):
        class Different(Tokenizer):
            def encode(self, text, **kwargs):
                return super().encode(text, **kwargs) + [99]

        row = example()
        data = RawCompletionDataset([row], Different(), {"t"})
        with self.assertRaisesRegex(ValueError, "prefix|Tokenizer"):
            data.process(data[0])

    def test_metadata_cannot_hide_actual_overlength_or_empty_target(self):
        row = example()
        row["prompt"] += "new prefix"
        data = RawCompletionDataset([row], Tokenizer(), {"t"}, max_seq_length=20)
        with self.assertRaisesRegex(ValueError, "Tokenizer"):
            data.process(data[0])
        row = example(completion="")
        with self.assertRaisesRegex(ValueError, "Positive"):
            RawCompletionDataset([row], Tokenizer(), {"t"})

    def test_wrong_subset_and_duplicate_example_ids_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            RawCompletionDataset([example(source="dev")], Tokenizer(), {"t"})
        with self.assertRaisesRegex(ValueError, "duplicate"):
            RawCompletionDataset([example(), example()], Tokenizer(), {"t"})

    def test_file_loader_rejects_dev_ids_and_train_heldout_leak(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            original = {
                "dataset_sha256": "h",
                "partitions": {"train": ["t", "h"], "dev": ["d"], "validation": ["v"]},
            }
            prepared = {
                "dataset_sha256": "h",
                "partitions": {"train": ["t"], "train-heldout": ["h"]},
            }
            orig, prep, data = (
                root / "original.json",
                root / "prepared.json",
                root / "data.jsonl",
            )
            orig.write_text(json.dumps(original))
            prep.write_text(json.dumps(prepared))
            data.write_text(json.dumps(example()) + "\n")
            loaded = load_completion_dataset(data, Tokenizer(), prep, orig, "train")
            self.assertEqual(len(loaded), 1)
            with self.assertRaisesRegex(ValueError, "outside"):
                load_completion_dataset(data, Tokenizer(), prep, orig, "train-heldout")
            prepared["partitions"]["train"] = ["d"]
            prep.write_text(json.dumps(prepared))
            with self.assertRaisesRegex(ValueError, "dev/validation"):
                load_completion_dataset(data, Tokenizer(), prep, orig, "train")


if __name__ == "__main__":
    unittest.main()
