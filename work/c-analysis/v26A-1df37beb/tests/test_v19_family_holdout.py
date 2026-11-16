import unittest

from v19_family_holdout import family_partition, partition_tasks


class FamilyHoldoutTests(unittest.TestCase):
    def test_split_is_order_independent_and_covers_every_app(self):
        tasks = [
            {"app": f"app{i}", "template_id": f"app{i}-{j}"}
            for i in range(11)
            for j in range(5)
        ]
        result = family_partition(tasks)
        self.assertEqual(result, family_partition(list(reversed(tasks))))
        self.assertEqual(len(result["heldout_families"]), 11)
        self.assertEqual(len(result["train_families"]), 44)
        for app, names in result["by_app"].items():
            self.assertEqual(len(set(names) & set(result["heldout_families"])), 1, app)

    def test_composed_and_heldout_sources_cannot_leak(self):
        partition = {"train_families": ["train"], "heldout_families": ["held"]}
        tasks = [
            {"id": "keep", "template_id": "train"},
            {"id": "composed", "template_id": "train+held"},
            {"id": "frozen", "template_id": "train", "purpose": "heldout_never_train"},
        ]
        kept, excluded = partition_tasks(tasks, partition)
        self.assertEqual([t["id"] for t in kept], ["keep"])
        self.assertEqual([t["id"] for t in excluded], ["composed", "frozen"])
        for candidates in (
            tasks + [tasks[0]],
            [{"id": "new", "template_id": "unknown"}],
        ):
            with self.assertRaises(ValueError):
                partition_tasks(candidates, partition)


if __name__ == "__main__":
    unittest.main()
