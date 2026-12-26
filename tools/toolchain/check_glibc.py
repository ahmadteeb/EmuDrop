"""Fail if a PyInstaller binary needs a newer glibc than the devices have.

Usage: check_glibc.py BINARY MAX_VERSION
"""
import re
import sys

from PyInstaller.archive.readers import CArchiveReader


def newest(data: bytes) -> tuple:
    versions = re.findall(rb'GLIBC_(\d+)\.(\d+)', data)
    return max((tuple(map(int, v)) for v in versions), default=(0, 0))


binary, limit = sys.argv[1], tuple(map(int, sys.argv[2].split('.')))
archive = CArchiveReader(binary)
with open(binary, 'rb') as f:
    needed = {'bootloader': newest(f.read(archive._start_offset))}
needed.update({name: newest(archive.extract(name)) for name in archive.toc if '.so' in name})

too_new = {name: version for name, version in needed.items() if version > limit}
print(f"Newest glibc needed: {max(needed.values())}, allowed: {limit}")
if too_new:
    sys.exit(f"These files need a newer glibc: {too_new}")
