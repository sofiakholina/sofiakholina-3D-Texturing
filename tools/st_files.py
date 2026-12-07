
# Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina
# SPDX-License-Identifier: GPL-3.0-only
"""Read workflow contracts and manage files claimed by a verified instance."""

from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
import urllib.request
import zipfile

from st_instance import canonical, private_destination


def digest(path):
    with open(path, "rb") as stream:
        sha = hashlib.sha256()
        for chunk in iter(lambda: stream.read(8 << 20), b""):
            sha.update(chunk)
        return sha.hexdigest()


def linked(path):
    info = path.lstat()
    return (path.is_symlink() or
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def tree(path):
    if linked(path):
        raise ValueError("Linked node folder")
    result = {}
    for item in path.rglob("*"):
        if linked(item):
            raise ValueError("Linked file in node folder")
        if item.is_file() and not (item.suffix == ".pyc" and item.parent.name == "__pycache__"):
            result[item.relative_to(path).as_posix()] = digest(item)
    return result


def create_file(temp, destination):
    """Publish a complete file without replacing an existing destination."""
    if os.name == "nt":
        os.rename(temp, destination)
    else:
        os.link(temp, destination)
        temp.unlink()


def publish_bytes(destination, data, *, replace=False):
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=destination.parent, prefix=".3d-generation-")
    pending = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        if replace:
            os.replace(pending, destination)
        else:
            create_file(pending, destination)
    finally:
        pending.unlink(missing_ok=True)


class DownloadState:
    def __init__(self, root, instance):
        key = hashlib.sha256(json.dumps(instance.key, ensure_ascii=False).encode("utf-8")).hexdigest()
        self.path = root / "downloads" / (key + ".json")
        legacy = root / "instances" / (key + ".json")
        source = self.path if self.path.is_file() else legacy
        saved = json.loads(source.read_text(encoding="utf-8")) if source.is_file() else {}
        self.data = {name: saved.get(name, default) for name, default in
                     (("partial", {}), ("selected", []))}

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, filename = tempfile.mkstemp(dir=self.path.parent, prefix=".state-")
        pending = Path(filename)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                json.dump(self.data, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(pending, self.path)
        finally:
            pending.unlink(missing_ok=True)

@contextmanager
def locked(root):
    """Serialize installer instances for this Windows account, including ZIP copies."""
    import msvcrt

    root.mkdir(parents=True, exist_ok=True)
    with (root / "installer.lock").open("a+b") as fd:
        fd.seek(0)
        msvcrt.locking(fd.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            yield
        finally:
            fd.seek(0)
            msvcrt.locking(fd.fileno(), msvcrt.LK_UNLCK, 1)


def available_model(instance, model):
    paths = instance.folders.get(model["folder"], [])
    if not paths:
        return "unknown", None
    # ComfyUI searches the first registered occurrence of this relative name.
    for root in paths:
        path = Path(root) / model["name"]
        if path.is_file():
            return ("ok" if path.stat().st_size == model["size"] else "wrong_size"), path
        if path.exists() or path.is_symlink():
            return "bad", path
    # Prefer the first actual folder, which Desktop may place in shared storage.
    return "missing", Path(paths[0]) / model["name"]


def download_model(model, target, state, progress):
    parent = target.parent
    if canonical(parent) != os.path.normcase(os.path.abspath(parent)):
        raise ValueError("Model search folder has changed since discovery")
    parent.mkdir(parents=True, exist_ok=True)
    key = canonical(target)
    pending = state.data["partial"].get(key)
    part = Path(pending) if pending else None
    if part is not None and (canonical(part.parent) != canonical(parent) or
                             not re.fullmatch(r"\.3d-generation-[\w-]+\.part", part.name)):
        raise ValueError("Partial download path is outside its destination")
    if not part or not part.is_file() or linked(part):
        fd, name = tempfile.mkstemp(dir=parent, prefix=".3d-generation-", suffix=".part")
        os.close(fd)
        part = Path(name)
        state.data["partial"][key] = str(part)
        state.save()
    if part.stat().st_size > model["size"]:
        with part.open("wb"):
            pass
    remaining = model["size"] - part.stat().st_size
    if shutil.disk_usage(parent).free < remaining:
        raise OSError("Insufficient space for the remaining model bytes")
    if remaining:
        error = None
        for url in model["urls"]:
            try:
                transfer(url, part, model["size"], progress)
                error = None
                break
            except (OSError, ValueError) as failure:
                error = failure
        if error:
            raise error
    checksum = digest(part)
    if checksum != model["sha256"]:
        with part.open("wb"):
            pass
        raise ValueError("Model SHA-256 differs from trusted source")
    if canonical(parent) != os.path.normcase(os.path.abspath(parent)):
        raise ValueError("Model search folder changed during download")
    create_file(part, target)
    state.data["partial"].pop(key)
    state.save()


def transfer(url, part, expected, progress):
    have = part.stat().st_size
    headers = {"User-Agent": "sofiakholina-3D-Generation"}
    if have:
        headers["Range"] = f"bytes={have}-"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=45) as response:
        resume = have and response.status == 206
        if response.status not in (200, 206):
            raise ValueError(f"Unexpected HTTP {response.status}")
        if response.status == 206:
            match = re.fullmatch(r"bytes (\d+)-(\d+)/(\d+)", response.headers.get("Content-Range", ""))
            if not resume or not match or tuple(map(int, match.groups())) != (have, expected - 1, expected):
                raise ValueError("Unexpected download range")
        done = have if resume else 0
        displayed = done
        progress(done, expected)
        with part.open("ab" if resume else "wb") as stream:
            for chunk in iter(lambda: response.read(1 << 20), b""):
                done += len(chunk)
                if done > expected:
                    raise ValueError("Download exceeds expected size")
                stream.write(chunk)
                if done == expected or done - displayed >= (64 << 20):
                    displayed = done
                    progress(done, expected)
    if done != expected:
        raise ValueError(f"Incomplete download ({done} of {expected} bytes)")


def node_locations(instance, node):
    found = {}
    collisions = set()
    folder_name = node["folder"].casefold()
    archive_name = node.get("archive_folder", folder_name).casefold()
    for root in map(Path, instance.folders["custom_nodes"]):
        if not root.is_dir():
            continue
        for entry in root.iterdir():
            name = entry.name.casefold()
            if name.endswith(".disabled") or name.startswith("."):
                continue
            named = name in (folder_name, archive_name) or name.startswith((folder_name + "-", archive_name + "-"))
            signature = entry.is_dir() and all((entry / name).is_file() for name in node["signature"])
            if not (named or signature):
                continue
            if entry.is_dir() and not linked(entry):
                found[canonical(entry)] = str(entry)
            else:
                collisions.add(str(entry))
    return list(found.values()), sorted(collisions)


def extract_node(archive, parent, node):
    with zipfile.ZipFile(archive) as zipped:
        root_names = set()
        for member in zipped.infolist():
            name = member.filename.replace("\\", "/").rstrip("/")
            parts = name.split("/")
            if (any(p in ("", ".", "..") or ":" in p or p.endswith((".", " ")) or Path(p).is_reserved() for p in parts)
                    or stat.S_ISLNK(member.external_attr >> 16)):
                raise ValueError("Unexpected path in node ZIP")
            root_names.add(parts[0])
        if len(root_names) != 1 or zipped.testzip() is not None:
            raise ValueError("Invalid node ZIP")
        zipped.extractall(parent)
    source = parent / root_names.pop()
    if not all((source / name).is_file() for name in node["signature"]):
        raise ValueError("Node ZIP does not match the pinned pack")
    return source
