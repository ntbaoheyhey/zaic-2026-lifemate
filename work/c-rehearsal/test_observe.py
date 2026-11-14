"""Negative controls for the rehearsal's process-local isolation evidence."""

import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path


class ObservationBoundaryTests(unittest.TestCase):
    def test_file_mutations_and_symlink_escapes_are_blocked(self):
        script = """
import os
import tempfile
from pathlib import Path
from observe import install
with tempfile.TemporaryDirectory() as tmp:
    base = Path(tmp)
    root = base / 'case'
    result, scratch = root / 'result', root / 'temp'
    result.mkdir(parents=True)
    scratch.mkdir()
    outside = base / 'original'
    outside.write_text('preserve')
    alias = result / 'alias'
    alias.symlink_to(outside)
    seen = install(root)
    for action in [lambda: outside.write_text('bad'), lambda: outside.unlink(),
                   lambda: outside.rename(scratch / 'moved'),
                   lambda: outside.chmod(0o600),
                   lambda: (base / 'new').mkdir(),
                   lambda: alias.write_text('bad')]:
        try:
            action()
        except PermissionError:
            pass
        else:
            raise AssertionError('Mutation escaped the audit boundary')
    safe = result / 'safe'
    safe.write_text('allowed')
    safe.replace(result / 'renamed')
    (result / 'renamed').unlink()
    assert outside.read_text() == 'preserve'
    assert len(seen['forbidden_writes']) == 6
    # Audit hooks cannot be removed; leave no temporary artifacts or cleanup
    # attempt outside the declared boundary in this subprocess.
    os._exit(0)
"""
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-c", textwrap.dedent(script)],
                cwd=Path(__file__).resolve().parent,
                env=dict(os.environ, TMPDIR=tmp, PYTHONDONTWRITEBYTECODE="1"),
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_network_attempt_is_recorded_before_connection(self):
        script = """
import socket
import tempfile
from observe import install
with tempfile.TemporaryDirectory() as tmp:
    seen = install(tmp)
    try:
        socket.getaddrinfo('invalid.example', 443)
    except PermissionError:
        pass
    else:
        raise AssertionError('Network call escaped the audit boundary')
    assert seen['network_attempts'] == ['socket.getaddrinfo']
    import os
    os._exit(0)
"""
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run(
                [sys.executable, "-c", textwrap.dedent(script)],
                cwd=Path(__file__).resolve().parent,
                env=dict(os.environ, TMPDIR=tmp, PYTHONDONTWRITEBYTECODE="1"),
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
