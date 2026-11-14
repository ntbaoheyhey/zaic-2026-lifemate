"""Process-local network and write boundaries for source rehearsal."""

import os
import sys
from pathlib import Path


def install(directory):
    base = Path(directory).resolve()
    allowed = [base / "result", base / "temp"]
    observations = {"network_attempts": [], "forbidden_writes": [], "state_opens": []}

    def check_write(name, *, dir_fd=None):
        if not isinstance(name, (str, bytes, os.PathLike)):
            return
        path = Path(os.fsdecode(name)).resolve()
        if dir_fd not in (None, -1) or not any(path.is_relative_to(p) for p in allowed):
            observations["forbidden_writes"].append(str(path))
            raise PermissionError("C rehearsal write outside result/temp")

    def audit(event, args):
        if event in {"socket.getaddrinfo", "socket.sendto"} or (
            event == "socket.connect" and isinstance(args[1], tuple)
        ):
            observations["network_attempts"].append(event)
            raise PermissionError("C rehearsal blocks Internet access")
        if event in {"os.remove", "os.rmdir"}:
            check_write(args[0], dir_fd=args[1])
        elif event in {"os.mkdir", "os.chmod", "os.chown", "os.utime"}:
            check_write(args[0], dir_fd=args[-1])
        elif event == "os.rename":
            check_write(args[0], dir_fd=args[2])
            check_write(args[1], dir_fd=args[3])
        elif event in {"os.link", "os.symlink"}:
            check_write(args[1], dir_fd=args[3] if event == "os.link" else args[2])
        if event != "open" or not isinstance(args[0], (str, bytes, os.PathLike)):
            return
        path = Path(os.fsdecode(args[0])).resolve()
        mode, flags = args[1:3]
        writing = (isinstance(mode, str) and any(c in mode for c in "wax+")) or (
            isinstance(flags, int)
            and bool(flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT))
        )
        if writing:
            check_write(path)
        if path.name == "state.json":
            frame = sys._getframe(1)
            caller = frame.f_code.co_filename
            observations["state_opens"].append(
                {
                    "via_kit": "zaic_tools" in Path(caller).parts,
                    "caller": Path(caller).name,
                }
            )

    sys.addaudithook(audit)
    return observations
