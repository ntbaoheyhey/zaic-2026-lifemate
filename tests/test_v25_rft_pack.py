import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_v25_r_gate import pool
from v25_card_training import supervised_tokens
from v25_r_gate import combine
from v25_r_score import select_task, trajectory_length
from v25_rft_pack import (
    cards_choice,
    checked_gate,
    render_weighted,
    selected_messages,
)
from v25_sampling import rollout_seed, sampling_options


def state_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


class Environment:
    def __init__(self):
        self.state = {"invented": {"value": 0}, "hidden": "HIDDEN_STATE_SENTINEL"}
        self.calls = []

    def get_state(self):
        return self.state

    def get_state_hash(self):
        return state_hash(self.state)

    def validate(self, name, arguments):
        return {"ok": name == "invented.write" and type(arguments.get("value")) is int}

    def call(self, name, arguments):
        self.state["invented"]["value"] = arguments["value"]
        self.calls.append({"name": name, "arguments": copy.deepcopy(arguments)})
        return {"ok": True, "observed": arguments["value"]}

    def get_tool_calls(self):
        return self.calls


def fixture(kind="synth", status="fixable"):
    task = {
        "id": "invented_source:r-noisy",
        "source_id": "invented_source",
        "pool": kind,
        "view": "noisy",
    }
    sid = task["id"]
    visible = {
        "id": sid,
        "audio_text": "The noisy current request.",
        "context": {"installed_apps": {"invented": {"tools": ["invented.write"]}}},
        "history": [
            {"role": "user", "audio_text": "The noisy earlier request."},
            {"role": "assistant", "text": "Historical prose."},
        ],
    }
    calls = [{"name": "invented.write", "arguments": {"value": 1}}]
    label = {
        "id": sid,
        "label": {"tool_calls": calls, "final_state": {"invented": {"value": 1}}},
    }
    final = copy.deepcopy(Environment().get_state())
    final.update(label["label"]["final_state"])
    prediction = {"id": sid, "tool_calls": calls, "state_hash": state_hash(final)}
    sampling = {"index": 2, "seed": rollout_seed(sid, 2), **sampling_options(2)}
    trace = {
        "id": sid,
        "timed_out": False,
        "execution_error": False,
        "sampling": sampling,
        "sampling_requested": sampling,
        "trace": [
            {
                "step": 0,
                "executed": calls[0],
                "model_output": "GENERATED_PROSE_SENTINEL",
            }
        ],
    }
    rewards = {
        "fixable": [0, 1, 1, 0],
        "all_fail": [0, 0, 0, 0],
        "solved": [1, 1, 1, 1],
    }[status]
    group = {
        str(i): {
            "reward": reward,
            "calls": 1,
            "trajectory_bytes": trajectory_length(trace, calls) + (i != 2),
            "seed": rollout_seed(sid, i),
        }
        for i, reward in enumerate(rewards)
    }
    catalog = {
        "invented.write": {
            "name": "invented.write",
            "description": "Set the invented value.",
            "parameters": {
                "type": "object",
                "required": ["value"],
                "properties": {"value": {"type": "integer"}},
            },
        }
    }
    return [
        task,
        visible,
        label,
        group,
        select_task(task, group),
        prediction if status != "all_fail" else None,
        trace if status != "all_fail" else None,
        catalog,
        lambda _: Environment(),
        state_hash,
        Environment().get_state_hash(),
    ]


class RewardPackTests(unittest.TestCase):
    def test_rewarded_calls_replay_with_no_hidden_state_or_generated_prose(self):
        args = fixture()
        before = copy.deepcopy(args[:8])
        row = selected_messages(*args)
        self.assertEqual(row["rft_rollout_index"], 2)
        text = json.dumps(row)
        self.assertNotIn("HIDDEN_STATE_SENTINEL", text)
        self.assertNotIn("GENERATED_PROSE_SENTINEL", text)
        self.assertIn("The noisy current request.", text)
        self.assertIn("The noisy earlier request.", text)
        self.assertEqual(
            json.loads(row["messages"][-2]["content"]), {"ok": True, "observed": 1}
        )
        self.assertEqual(args[:8], before)

    def test_reward_trace_timeout_seed_hash_and_initial_state_are_enforced(self):
        for field in ("timed_out", "execution_error", "sampling", "sampling_requested"):
            args = fixture()
            args[6][field] = True if field.endswith(("out", "error")) else {}
            with self.assertRaisesRegex(ValueError, "scored execution"):
                selected_messages(*args)
        for index, field, value in ((5, "state_hash", "wrong"), (6, "trace", [])):
            args = fixture()
            args[index][field] = value
            with self.assertRaises(ValueError):
                selected_messages(*args)
        args = fixture()
        args[-1] = "wrong-initial"
        with self.assertRaisesRegex(ValueError, "Initial"):
            selected_messages(*args)

    def test_all_fail_uses_gold_and_rejects_failed_sample_or_wrong_final_state(self):
        args = fixture(status="all_fail")
        row = selected_messages(*args)
        self.assertIsNone(row["rft_rollout_index"])
        args[5] = fixture()[5]
        with self.assertRaisesRegex(ValueError, "use gold"):
            selected_messages(*args)
        args = fixture(status="all_fail")
        args[2]["label"]["final_state"]["invented"]["value"] = 99
        with self.assertRaisesRegex(ValueError, "full reward"):
            selected_messages(*args)

    def test_unobserved_solved_changed_selection_and_test_ancestry_are_rejected(self):
        args = fixture(status="solved")
        with self.assertRaisesRegex(ValueError, "measured selected"):
            selected_messages(*args)
        args = fixture()
        del args[3]["3"]
        with self.assertRaises(ValueError):
            selected_messages(*args)
        args = fixture()
        args[4]["rollout_index"] = 1
        with self.assertRaises(ValueError):
            selected_messages(*args)
        args = fixture()
        args[0]["source_id"] = "public_invented"
        with self.assertRaisesRegex(ValueError, "Test data"):
            selected_messages(*args)

    def test_combined_gate_requires_exact_reports_and_a_pass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pools = [pool("train", 150), pool("synth", 150)]
            report, selections = combine(pools)
            (root / "report.json").write_text(json.dumps(report))
            (root / "selections.json").write_text(json.dumps(selections))
            with patch("v25_rft_pack.verify_pool", side_effect=pools):
                checked, _ = checked_gate(root, root, root, root, root)
            self.assertEqual(set(checked), {"train", "synth"})
            selections[0]["repeats"] = 99
            (root / "selections.json").write_text(json.dumps(selections))
            with (
                patch("v25_rft_pack.verify_pool", side_effect=pools),
                self.assertRaisesRegex(ValueError, "300-fixable"),
            ):
                checked_gate(root, root, root, root, root)
            pools = [pool("train", 149), pool("synth", 150)]
            report, selections = combine(pools)
            (root / "report.json").write_text(json.dumps(report))
            (root / "selections.json").write_text(json.dumps(selections))
            with (
                patch("v25_rft_pack.verify_pool", side_effect=pools),
                self.assertRaisesRegex(ValueError, "300-fixable"),
            ):
                checked_gate(root, root, root, root, root)

    def test_incomplete_or_failed_kp1_cannot_enable_cards(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "kp1.json"
            report = {
                "score_on": "Mac CPU",
                "panels": {},
                "gate": {"status": "INCOMPLETE", "value": None},
            }
            path.write_text(json.dumps(report))
            with self.assertRaisesRegex(ValueError, "complete measured"):
                cards_choice(path, None)
            report.update(
                panels={
                    "off": {"complete": True, "value": 50, "empty": 1},
                    "on": {"complete": True, "value": 51, "empty": 1},
                },
                gate={
                    "status": "COMPLETE",
                    "value": "fail",
                    "score_gain": 1,
                    "empty_delta": 0,
                },
            )
            path.write_text(json.dumps(report))
            self.assertEqual(cards_choice(path, None), ([], None))
            with self.assertRaisesRegex(ValueError, "without cards"):
                cards_choice(path, path)

    def test_native_renderer_keeps_noisy_turns_weights_and_history_mask(self):
        from transformers import AutoTokenizer

        path = Path(__file__).resolve().parents[1] / "data/tool_cards/tokenizer-native"
        if not path.exists():
            self.skipTest("Pinned native tokenizer is unavailable")
        tokenizer = AutoTokenizer.from_pretrained(path, local_files_only=True)
        for status, repeats in (("fixable", 3), ("all_fail", 2)):
            args = fixture(status=status)
            row = selected_messages(*args)
            messages, training, text = render_weighted(
                row, args[4], tokenizer, [], "synth"
            )
            self.assertEqual(len(training), repeats)
            self.assertEqual(len({r["id"] for r in training}), repeats)
            self.assertEqual({r["parent_id"] for r in training}, {args[0]["source_id"]})
            self.assertEqual(training[0]["masked_history_message_indices"], [2])
            self.assertEqual(messages[0]["messages"], row["messages"])
            self.assertIn("The noisy current request.", text)
            self.assertEqual(
                supervised_tokens(training[0]), supervised_tokens(training[-1])
            )


if __name__ == "__main__":
    unittest.main()
