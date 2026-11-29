import tarfile
from pathlib import Path


def _components(path: str) -> list[str]:
    return [part for part in path.split('/') if part not in ('', '.')]


def _relocated(name: str, strip: int, subdir_parts: list[str]) -> str | None:
    parts = _components(name)
    if len(parts) <= strip:
        return None
    parts = parts[strip:]
    if subdir_parts:
        if parts[:len(subdir_parts)] != subdir_parts or len(parts) == len(subdir_parts):
            return None
        parts = parts[len(subdir_parts):]
    return '/'.join(parts)


def extract_tar(archive: str | Path, dest: str | Path, strip: int = 0, subdir: str = '') -> bool:
    subdir_parts = _components(subdir)
    with tarfile.open(archive) as tf:
        subdir_found = not subdir_parts
        members = []
        for member in tf.getmembers():
            parts = _components(member.name)[strip:]
            if parts[:len(subdir_parts)] == subdir_parts and (len(parts) > len(subdir_parts) or member.isdir()):
                subdir_found = True
            name = _relocated(member.name, strip, subdir_parts)
            if name is None:
                continue
            if member.islnk():
                member.linkname = _relocated(member.linkname, strip, subdir_parts) or member.linkname
            member.name = name
            members.append(member)
        tf.extractall(dest, members=members, filter='data')
    return subdir_found
