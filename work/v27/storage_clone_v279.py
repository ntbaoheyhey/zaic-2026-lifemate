"""Native APFS cloning and metadata inspection; never write through model links."""
import ctypes
import hashlib
import os
import subprocess
from pathlib import Path

META_KEYS = ('st_mode', 'st_uid', 'st_gid', 'st_mtime_ns', 'st_flags')
COPYFILE_METADATA_NOFOLLOW = 7 | (1 << 18) | (1 << 19)
assert not COPYFILE_METADATA_NOFOLLOW & (1 << 3), 'No data-copy flag'

def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()

def metadata(path):
    path = Path(path)
    assert path.is_file() and not path.is_symlink()
    stat = path.stat()
    attributes = {}
    names = subprocess.check_output(['xattr', str(path)], text=True, timeout=10).splitlines()
    for name in sorted(names):
        raw = subprocess.check_output(['xattr', '-px', name, str(path)], text=True, timeout=10)
        attributes[name] = hashlib.sha256(bytes.fromhex(raw)).hexdigest()
    acl = subprocess.check_output(['ls', '-lde', str(path)], text=True, timeout=10).splitlines()[1:]
    return {'stat': {key: getattr(stat, key) for key in META_KEYS}, 'xattrs_sha256': attributes, 'acl': acl}

def identity(path):
    stat = Path(path).stat()
    return {'device': stat.st_dev, 'inode': stat.st_ino, 'size': stat.st_size, 'nlink': stat.st_nlink}

def native_clone(source, target):
    source, target = Path(source), Path(target)
    assert source.is_file() and not source.is_symlink() and not target.exists()
    assert source.stat().st_dev == target.parent.stat().st_dev
    library = ctypes.CDLL('/usr/lib/libSystem.B.dylib', use_errno=True)
    call = library.clonefile
    call.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint32]
    call.restype = ctypes.c_int
    if call(os.fsencode(source), os.fsencode(target), 0) != 0:
        number = ctypes.get_errno()
        raise OSError(number, os.strerror(number), str(target))
    assert source.stat().st_ino != target.stat().st_ino

def copy_metadata_only(source, target):
    source, target = Path(source), Path(target)
    assert source.is_file() and not source.is_symlink()
    assert target.is_file() and not target.is_symlink() and target.stat().st_nlink == 1
    assert source.stat().st_ino != target.stat().st_ino
    library = ctypes.CDLL('/usr/lib/libSystem.B.dylib', use_errno=True)
    call = library.copyfile
    call.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_uint32]
    call.restype = ctypes.c_int
    if call(os.fsencode(source), os.fsencode(target), None, COPYFILE_METADATA_NOFOLLOW) != 0:
        number = ctypes.get_errno()
        raise OSError(number, os.strerror(number), str(target))
