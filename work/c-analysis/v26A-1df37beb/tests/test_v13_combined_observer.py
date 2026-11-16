"""Adversarial transport-consumer joins preserve exact source/frame ownership."""

from __future__ import annotations

import copy
import unittest

import v13_combined_observer as combined


def fixture():
    common = {
        "member": "triton/runtime/build.py",
        "function": "_load_module_from_path",
        "frame_id": 41,
        "code_id": 42,
        "globals_id": 43,
        "thread_token": 0,
        "thread_id": 44,
        "native_thread_id": 45,
        "accepted": True,
    }
    events = [
        {**common, "index": 0, "event": "call", "parent_call": None},
        {**common, "index": 1, "event": "return", "call_index": 0},
    ]
    dispositions = [
        {"transport": combined.link(event), "consumers": [], "errors": []}
        for event in events
    ]
    dispositions[1]["consumers"] = [{"consumer": "native", "index": 0}]
    native = {
        "events": [
            {
                "index": 0,
                "source": "_load_module_from_path",
                "code_id": 42,
                "globals_id": 43,
                "transport": combined.link(events[1]),
            }
        ]
    }
    return events, dispositions, native


class CombinedObserverTests(unittest.TestCase):
    def test_complete_consumer_census(self):
        events, dispositions, native = fixture()
        combined.validate_links(events, dispositions, native, None)

    def test_missing_duplicate_foreign_and_negative_links(self):
        for mutate in (
            lambda e, d, n: d.pop(),
            lambda e, d, n: d[1]["consumers"].clear(),
            lambda e, d, n: d[1]["consumers"].append(
                copy.deepcopy(d[1]["consumers"][0])
            ),
            lambda e, d, n: d[1]["consumers"][0].update(index=-1),
            lambda e, d, n: d[1]["consumers"][0].update(index=True),
            lambda e, d, n: d[1]["consumers"][0].update(consumer="lazy"),
            lambda e, d, n: d[1]["errors"].append({"message": "observer failed"}),
            lambda e, d, n: n["events"].append(copy.deepcopy(n["events"][0])),
        ):
            events, dispositions, native = fixture()
            mutate(events, dispositions, native)
            with self.assertRaises(ValueError):
                combined.validate_links(events, dispositions, native, None)

    def test_cross_thread_frame_code_and_global_substitutions(self):
        for field in combined.LINK_FIELDS:
            events, dispositions, native = fixture()
            native["events"][0]["transport"][field] = "foreign"
            with self.subTest(field=field), self.assertRaises(ValueError):
                combined.validate_links(events, dispositions, native, None)
        for field in ("code_id", "globals_id", "source"):
            events, dispositions, native = fixture()
            native["events"][0][field] = "foreign"
            with self.subTest(field=field), self.assertRaises(ValueError):
                combined.validate_links(events, dispositions, native, None)


if __name__ == "__main__":
    unittest.main()
