import copy
import json
import random
import unittest
from dataclasses import FrozenInstanceError

from completion_trainer import learning_rate
from multi_epoch_plan import (
    advance,
    build_plan,
    initial_cursor,
    next_group,
    restore_cursor,
    restore_plan,
)
from train_lora_cuda import lr_at


class MultiEpochPlanTests(unittest.TestCase):
    def plan(self, n=17, epochs=3, accumulation=8, **overrides):
        options = {
            "epochs": epochs,
            "accumulation": accumulation,
            "seed": 2026,
            "peak_lr": 1e-4,
            "pins": {k: c * 64 for k, c in zip(("data", "code", "render"), "abc")},
        }
        options.update(overrides)
        return build_plan(
            [{"id": f"p{i}", "source_id": f"s{i // 3}"} for i in range(n)], **options
        )

    def run_plan(self, plan, state=None, outcomes=None):
        cursor = initial_cursor(plan) if state is None else restore_cursor(plan, state)
        groups = []
        while (group := next_group(plan, cursor)) is not None:
            groups.append(group)
            applied = True if outcomes is None else outcomes[group.attempt]
            cursor = advance(plan, cursor, optimizer_applied=applied)
        return groups, cursor

    def test_one_epoch_matches_both_legacy_schedules_and_short_groups(self):
        for n in (1, 7, 8, 9, 17, 2450):
            for backend in ("cuda", "mlx"):
                with self.subTest(n=n, backend=backend):
                    plan = self.plan(n, epochs=1, lr_implementation=backend)
                    order = list(range(n))
                    random.Random(2026).shuffle(order)
                    groups, end = self.run_plan(plan)
                    self.assertEqual(
                        [list(g.indices) for g in groups],
                        [order[i : i + 8] for i in range(0, n, 8)],
                    )
                    for g in groups:
                        expected_lr = (
                            lr_at(g.attempt, len(groups), 1e-4)
                            if backend == "cuda"
                            else learning_rate(g.attempt, len(groups))
                        )
                        self.assertEqual(g.learning_rate, expected_lr)
                    self.assertEqual((end.epoch, end.position), (1, 0))
                    self.assertEqual(end.successful_updates, len(groups))

    def test_two_three_epochs_cover_every_pair_once_and_flush_each_tail(self):
        for epochs in (2, 3):
            plan = self.plan(17, epochs)
            groups, end = self.run_plan(plan)
            self.assertEqual(len(groups), epochs * 3)
            for epoch in range(epochs):
                selected = [g for g in groups if g.epoch == epoch]
                self.assertEqual([len(g.indices) for g in selected], [8, 8, 1])
                flattened = [i for g in selected for i in g.indices]
                self.assertEqual(sorted(flattened), list(range(17)))
                expected = list(range(17))
                random.Random(2026 + epoch).shuffle(expected)
                self.assertEqual(flattened, expected)
            self.assertEqual((end.epoch, end.position), (epochs, 0))
            self.assertEqual(plan, self.plan(17, epochs))

    def test_every_resume_boundary_matches_uninterrupted_with_amp_skips(self):
        plan = self.plan()
        outcomes = [True, False, True, False, True, True, False, False, True]
        expected, final = self.run_plan(plan, outcomes=outcomes)
        cursor = initial_cursor(plan)
        for boundary in range(plan.total_groups + 1):
            restored_plan = restore_plan(json.loads(json.dumps(plan.to_dict())))
            suffix, resumed_final = self.run_plan(
                restored_plan, json.loads(json.dumps(cursor.to_dict())), outcomes
            )
            self.assertEqual(suffix, expected[boundary:])
            self.assertEqual(resumed_final, final)
            if boundary < plan.total_groups:
                cursor = advance(plan, cursor, optimizer_applied=outcomes[boundary])
        self.assertEqual(
            (final.attempted_updates, final.successful_updates, final.skipped_updates),
            (9, 5, 4),
        )
        self.assertEqual(expected[1].optimizer_step, expected[2].optimizer_step)
        self.assertEqual(expected[1].learning_rate, expected[2].learning_rate)

    def test_completed_history_cannot_be_extended_as_exact_resume(self):
        old = self.plan(2450, epochs=1)
        _, terminal = self.run_plan(old)
        self.assertEqual(terminal.attempted_updates, 307)
        self.assertIsNone(next_group(old, terminal))
        with self.assertRaises(ValueError):
            restore_cursor(self.plan(2450, epochs=3), terminal.to_dict())
        with self.assertRaises(ValueError):
            restore_cursor(old, {"epoch": 0, "cursor": 2450, "step": 307})
        with self.assertRaises(ValueError):
            advance(old, terminal, optimizer_applied=True)

    def test_plan_changes_or_tampering_refuse_resume(self):
        plan = self.plan()
        cursor = initial_cursor(plan).to_dict()
        for key, value in (
            ("epochs", 2),
            ("seed", 7),
            ("accumulation", 4),
            ("peak_lr", 2e-4),
            ("lr_implementation", "mlx"),
            ("pins", {k: "d" * 64 for k in ("data", "code", "render")}),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                restore_cursor(self.plan(**{key: value}), cursor)
        for field in ("example_ids", "source_ids"):
            doc = plan.to_dict()
            doc[field][0] += "-changed"
            changed = restore_plan(doc)
            with self.assertRaises(ValueError):
                restore_cursor(changed, cursor)
        for field, value in (
            ("version", 2),
            ("lr_horizon", 3),
            ("amp_skip_policy", "retry"),
            ("orders", [[0] * 17] * 3),
        ):
            doc = plan.to_dict()
            doc[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                restore_plan(doc)

    def test_cursor_integrity_and_immutability(self):
        plan = self.plan()
        cursor = advance(plan, initial_cursor(plan), optimizer_applied=False)
        for field, value in (
            ("position", 1),
            ("epoch", 1),
            ("successful_updates", 1),
            ("skipped_updates", -1),
            ("attempted_updates", True),
            ("extra", 0),
        ):
            state = cursor.to_dict()
            state[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                restore_cursor(plan, state)
        with self.assertRaises(FrozenInstanceError):
            plan.epochs = 8
        for field in cursor.to_dict():
            incomplete = cursor.to_dict()
            incomplete.pop(field)
            with self.subTest(missing=field), self.assertRaises(ValueError):
                restore_cursor(plan, incomplete)
        with self.assertRaises(FrozenInstanceError):
            cursor.position = 9
        doc = plan.to_dict()
        doc["orders"][0][0] = 100
        self.assertNotEqual(doc, plan.to_dict())
        with self.assertRaises(ValueError):
            advance(plan, cursor, optimizer_applied=1)

    def test_invalid_plan_controls_and_identity(self):
        for options in (
            {"epochs": 0},
            {"epochs": True},
            {"accumulation": 0},
            {"seed": False},
            {"peak_lr": float("nan")},
            {"peak_lr": 0},
            {"pins": {}},
            {"pins": {k: "x" * 64 for k in ("data", "code", "render")}},
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.plan(**options)
        doc = self.plan().to_dict()
        for mutation in ("duplicate", "missing-source", "empty-id"):
            bad = copy.deepcopy(doc)
            if mutation == "duplicate":
                bad["example_ids"][1] = bad["example_ids"][0]
            elif mutation == "missing-source":
                bad["source_ids"].pop()
            else:
                bad["example_ids"][0] = ""
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                restore_plan(bad)


if __name__ == "__main__":
    unittest.main()
