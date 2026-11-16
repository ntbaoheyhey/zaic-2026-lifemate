import copy
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_trajectories import (
    distribution,
    render_pair,
    replay,
    step_examples,
    verify_selection,
)


class Tokenizer:
    def apply_chat_template(
        self, messages, *, add_generation_prompt, tools=None, **kwargs
    ):
        prefix = json.dumps(tools, ensure_ascii=False) if tools is not None else ""
        for message in messages:
            prefix += f"[{message['role']}]" + message.get("content", "")
            if message.get("tool_calls"):
                prefix += json.dumps(message["tool_calls"], ensure_ascii=False)
            prefix += "[end]"
        if add_generation_prompt:
            prefix += "[assistant]"
        return prefix

    def encode(self, text, **kwargs):
        return [ord(c) for c in text]


class Environment:
    def __init__(self):
        self.calls = []

    def validate(self, name, arguments):
        return {"ok": True}

    def call(self, name, arguments):
        self.calls.append({"name": name, "arguments": copy.deepcopy(arguments)})
        return {"ok": True, "observed": f"actual-result-{len(self.calls)}"}

    def get_tool_calls(self):
        return self.calls

    def get_state_hash(self):
        raise AssertionError("Training must not inspect hidden state")


def fixture():
    catalog = {
        name: {
            "name": name,
            "parameters": {
                "type": "object",
                "properties": {"text": {"type": "string"}},
            },
        }
        for name in ("notes.write", "sys.ask_missing_info")
    }
    row = {
        "id": "train-synthetic",
        "audio_text": "Lưu ghi chú",
        "audio": "current.wav",
        "context": {
            "current_time": "2026-01-01",
            "installed_apps": {
                "notes": {"tools": ["notes.write"], "hidden": "CONTEXT_SECRET"}
            },
        },
        "history": [],
        "label": {
            "tool_calls": [
                {"name": "notes.write", "arguments": {"text": "target-one"}},
                {"name": "sys.ask_missing_info", "arguments": {"text": "target-two"}},
            ]
        },
        "final_state": {"secret": "FINAL_SECRET_SENTINEL"},
    }
    return row, catalog


class TrajectoryTests(unittest.TestCase):
    def test_one_replay_per_sample_real_observations_and_no_hidden_state(self):
        row, catalog = fixture()
        envs = []

        def factory(sid):
            env = Environment()
            envs.append(env)
            return env

        result = replay(row, catalog, factory)
        self.assertEqual(len(envs), 1)
        self.assertEqual(len(envs[0].calls), 2)
        self.assertEqual(result["steps"][1]["result"]["observed"], "actual-result-2")
        for sentinel in ("CONTEXT_SECRET", "FINAL_SECRET_SENTINEL"):
            self.assertNotIn(sentinel, json.dumps(result))

    def test_each_completion_has_one_turn_and_future_targets_are_not_in_prompt(self):
        row, catalog = fixture()
        trajectory = replay(row, catalog, lambda _: Environment())
        for controller in ("baseline", "native"):
            with self.subTest(controller=controller):
                examples = list(
                    step_examples(trajectory, catalog, controller, Tokenizer())
                )
                self.assertEqual(len(examples), 3)
                self.assertNotIn("target-one", examples[0]["prompt"])
                self.assertNotIn("actual-result-1", examples[0]["prompt"])
                self.assertIn("target-one", examples[0]["completion"])
                self.assertNotIn("target-two", examples[1]["prompt"])
                self.assertIn("actual-result-1", examples[1]["prompt"])
                self.assertTrue(examples[-1]["terminal"])
                for example in examples:
                    self.assertEqual(
                        example["total_tokens"],
                        example["prompt_tokens"] + example["completion_tokens"],
                    )

    def test_empty_target_still_has_terminal_example(self):
        row, catalog = fixture()
        row["label"]["tool_calls"] = []
        result = replay(row, catalog, lambda _: Environment())
        examples = list(step_examples(result, catalog, "native", Tokenizer()))
        self.assertEqual(len(examples), 1)
        self.assertTrue(examples[0]["terminal"])
        self.assertEqual(examples[0]["completion"], "[end]")

    def test_selection_blocks_heldout_and_duplicated_rows_before_replay(self):
        original = {
            "dataset_sha256": "hash",
            "partitions": {"train": ["t1", "t2"], "dev": ["d"], "validation": ["v"]},
        }
        prepared = {
            "dataset_sha256": "hash",
            "partitions": {"train": ["t1"], "train-heldout": ["t2"]},
        }
        verify_selection(prepared, original, [{"id": "t1"}, {"id": "t2"}])
        prepared["partitions"]["train"] = ["d"]
        with self.assertRaisesRegex(ValueError, "dev/validation"):
            verify_selection(prepared, original, [{"id": "d"}, {"id": "t2"}])
        prepared["partitions"]["train"] = ["t1"]
        with self.assertRaisesRegex(ValueError, "differ"):
            verify_selection(
                prepared, original, [{"id": "t1"}, {"id": "t2"}, {"id": "t2"}]
            )

    def test_mismatched_template_prefix_fails_instead_of_wrong_loss_mask(self):
        class BadTokenizer(Tokenizer):
            def apply_chat_template(self, messages, **kwargs):
                result = super().apply_chat_template(messages, **kwargs)
                return result + "BAD" if kwargs["add_generation_prompt"] else result

        with self.assertRaisesRegex(ValueError, "prefixed"):
            render_pair(
                [{"role": "user", "content": "hi"}],
                {"role": "assistant", "content": "done"},
                None,
                BadTokenizer(),
            )

    def test_replay_rejects_unavailable_tools(self):
        row, catalog = fixture()
        row["label"]["tool_calls"][0]["name"] = "unknown.write"
        with self.assertRaisesRegex(ValueError, "unavailable"):
            replay(row, catalog, lambda _: Environment())

    def test_token_statistics_are_nearest_rank_and_count_long_examples(self):
        stats = distribution(list(range(1, 101)) + [9000])
        self.assertEqual(stats["p95"], 96)
        self.assertEqual(stats["above_8192"], 1)


if __name__ == "__main__":
    unittest.main()
