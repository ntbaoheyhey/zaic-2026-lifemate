import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import repeat_best_audio as repeat


class RepeatBestAudioTests(unittest.TestCase):
    def test_replicates_never_reuse_worker_or_run_e5_and_restore_on_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reference = root / "reference.json"
            reference.write_text('{"pinned": true}')
            previous = sys.argv, repeat.entry.HardWatchdog, repeat.entry.CudaAudioSample
            instances = []

            class Factory:
                def __init__(self, arms):
                    self.arms, self.arm, self.closed = arms, None, False
                    instances.append(self)

                def close(self):
                    self.closed = True

            def execute():
                args = sys.argv
                self.assertEqual(args[args.index("--dev-a-limit") + 1], "152")
                self.assertEqual(repeat.entry.HardWatchdog.arm, repeat.ARM)
                self.assertIs(repeat.entry.CudaAudioSample, repeat.RetrievalSample)
                prediction = Path(args[args.index("--output") + 1])
                prediction.with_suffix(".summary.json").write_text(
                    json.dumps({"timeouts": 2, "execution_errors": 0})
                )

            with (
                patch.object(repeat, "digest", return_value="pin"),
                patch.object(repeat, "SharedFactory", Factory),
                patch.object(repeat, "check_summary", return_value={"pinned": True}),
                patch.object(repeat.entry, "main", side_effect=execute),
            ):
                for index in (1, 2):
                    result = repeat.run_replicate(
                        root, root, root / str(index), reference, "pin"
                    )
                    self.assertEqual(result["timeouts"], 2)
                    self.assertEqual(
                        previous,
                        (
                            sys.argv,
                            repeat.entry.HardWatchdog,
                            repeat.entry.CudaAudioSample,
                        ),
                    )
                with self.assertRaises(FileExistsError):
                    repeat.run_replicate(root, root, root / "1", reference, "pin")
                with (
                    patch.object(repeat.entry, "main", side_effect=RuntimeError),
                    self.assertRaises(RuntimeError),
                ):
                    repeat.run_replicate(root, root, root / "3", reference, "pin")
            self.assertEqual(len(instances), 3)
            self.assertTrue(all(x.closed and x.arms == [repeat.ARM] for x in instances))
            self.assertEqual(
                previous,
                (sys.argv, repeat.entry.HardWatchdog, repeat.entry.CudaAudioSample),
            )

    def test_wrong_package_pin_stops_before_worker_creation(self):
        with (
            patch.object(repeat, "digest", return_value="wrong"),
            patch.object(repeat, "SharedFactory") as factory,
        ):
            with self.assertRaisesRegex(ValueError, "manifest changed"):
                repeat.run_replicate("unused", "unused", "unused", "unused", "pin")
            factory.assert_not_called()


if __name__ == "__main__":
    unittest.main()
