"""Run the existing suite and proposed tests without changing live source."""

import sys
import unittest
from pathlib import Path

stage = Path(__file__).resolve().parent
sys.path[:0] = [str(stage / "src"), str(stage / "scripts"), "tests", "scripts"]

import lifemate  # noqa: E402
import submission_entrypoint  # noqa: E402

assert Path(lifemate.__file__).is_relative_to(stage)
assert Path(submission_entrypoint.__file__).is_relative_to(stage)

if __name__ == "__main__":
    suite = unittest.TestSuite(
        [
            unittest.TestLoader().discover("tests"),
            unittest.TestLoader().discover(str(stage / "tests")),
        ]
    )
    result = unittest.TextTestRunner(verbosity=0).run(suite)
    print(
        {
            "tests": result.testsRun,
            "failures": len(result.failures),
            "errors": len(result.errors),
            "staged_source": True,
        }
    )
    raise SystemExit(not result.wasSuccessful())
