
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


def stat_signature(path):
    info = path.stat()
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns]

def signature(path, sha256=None):
    return stat_signature(path) + [sha256 or digest(path)]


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


def publish_bytes(destination, data):
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=destination.parent, prefix=".3d-texturing-")
    pending = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
        create_file(pending, destination)
    finally:
        pending.unlink(missing_ok=True)


class Journal:
    def __init__(self, root, instance):
        self.instance = instance
        key = json.dumps(instance.key, ensure_ascii=False).encode("utf-8")
        self.path = root / (hashlib.sha256(key).hexdigest() + ".json")
        self.data = {"instance": instance.key, "files": {}, "partial": {}, "selected": [],
                     "installed": [], "used_nodes": {}, "used_models": {}}
        if self.path.exists():
            saved = json.loads(self.path.read_text(encoding="utf-8"))
            if saved["instance"] != instance.key:
                raise ValueError("Journal identity differs from selected ComfyUI")
            self.data.update(saved)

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

    def owned(self, path, kind):
        item = self.data["files"].get(canonical(path))
        return item if item and item["kind"] == kind else None

    def possibly_shared(self, path):
        key = canonical(path)
        for journal in self.path.parent.glob("*.json"):
            if journal == self.path:
                continue
            try:
                data = json.loads(journal.read_text(encoding="utf-8"))
                used = list(data.get("used_models", {}).values()) + list(data.get("used_nodes", {}).values())
                if key in data.get("files", {}) or any(canonical(item) == key for item in used):
                    return True
            except (OSError, ValueError, TypeError):
                return True
        return False

    def generation_use(self, path):
        """Return True for a journal match, None for uncertain use, or False."""
        if path.name.casefold() not in {"s_tools", "birefnet.safetensors"}:
            return False

        key = canonical(path)
        sibling = self.path.parent.parent.parent / "3D-Generation" / "instances"
        try:
            journals = list(sibling.iterdir())
        except FileNotFoundError:
            journals = []
        except OSError:
            return None

        uncertain = False
        for journal in journals:
            if journal.suffix.casefold() != ".json":
                continue
            try:
                data = json.loads(journal.read_text(encoding="utf-8"))
                claimed = data["files"]
                models = data["used_models"]
                nodes = data["used_nodes"]
                paths = [*claimed.keys(), *models.values(), *nodes.values()]
                if not all(isinstance(item, str) and os.path.isabs(item) for item in paths):
                    raise ValueError("Invalid journal path")
                if any(canonical(item) == key for item in paths):
                    return True
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                uncertain = True
        if uncertain or self.generation_installation_traces():
            return None
        return False

    def generation_installation_traces(self):
        # Check the selected instance and the Desktop profiles the launcher knows.
        user = Path(self.instance.user)
        profiles = [(user, list(map(Path, self.instance.folders["custom_nodes"])))]
        appdata = os.environ.get("APPDATA")
        try:
            if appdata:
                for base in self.desktop_bases(Path(appdata)):
                    other = base / "user"
                    if canonical(other) != canonical(user):
                        profiles.append((other, [base / "custom_nodes"]))
            return any(self.generation_markers(user, nodes) for user, nodes in profiles)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            return True

    @staticmethod
    def desktop_bases(appdata):
        try:
            path = appdata / "Comfy Desktop" / "installations.json"
            installs = json.loads(path.read_text(encoding="utf-8-sig"))
        except FileNotFoundError:
            installs = []
        for item in installs:
            location = item.get("installPath")
            if location and item.get("status") in (None, "installed"):
                yield Path(location) / "ComfyUI"
        try:
            path = appdata / "ComfyUI" / "config.json"
            legacy = json.loads(path.read_text(encoding="utf-8-sig")).get("basePath")
        except FileNotFoundError:
            return
        if legacy:
            yield Path(legacy)

    @staticmethod
    def generation_markers(user, node_roots):
        # Use markers conservatively: they do not identify a shared file by path.
        try:
            state = json.loads((user / "sofiakholina_install.json").read_text(encoding="utf-8-sig"))
            if not isinstance(state["packs"], dict) or "3d-generation" in state["packs"]:
                return True
        except FileNotFoundError:
            pass
        def raise_walk_error(error):
            raise error

        markers = {"3d-gen_triposplat.json", "3d-gen_trellis.json", "3d-gen_pixal_mv.json"}
        try:
            user.stat()
        except FileNotFoundError:
            return False
        return any(name.casefold() in markers for _, _, names in os.walk(user, onerror=raise_walk_error)
                   for name in names)

    def claim(self, path, kind, snapshot):
        self.data["files"][canonical(path)] = {"kind": kind, "snapshot": snapshot}
        self.save()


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


def available_model(instance, model, journal=None):
    paths = instance.folders.get(model["folder"], [])
    if not paths:
        return "unknown", None
    # ComfyUI searches the first registered occurrence of this relative name.
    for root in paths:
        path = Path(root) / model["name"]
        if path.is_file():
            owned = journal.owned(path, "model") if journal else None
            wrong = path.stat().st_size != model["size"]
            if not wrong and owned and stat_signature(path) != owned["snapshot"][:4]:
                wrong = digest(path) != model.get("sha256")
            return ("bad" if wrong else "ok"), path
        if path.exists() or path.is_symlink():
            return "bad", path
    # Prefer the first actual folder, which Desktop may place in shared storage.
    return "missing", Path(paths[0]) / model["name"]


def download_model(model, target, journal, guard, progress):
    parent = target.parent
    if canonical(parent) != os.path.normcase(os.path.abspath(parent)):
        raise ValueError("Model search folder has changed since discovery")
    guard()
    parent.mkdir(parents=True, exist_ok=True)
    key = canonical(target)
    pending = journal.data["partial"].get(key)
    part = Path(pending) if pending else None
    if part is not None and (canonical(part.parent) != canonical(parent) or
                             not re.fullmatch(r"\.3d-texturing-[\w-]+\.part", part.name)):
        raise ValueError("Partial download path is outside its destination")
    if not part or not part.is_file() or linked(part):
        fd, name = tempfile.mkstemp(dir=parent, prefix=".3d-texturing-", suffix=".part")
        os.close(fd)
        part = Path(name)
        journal.data["partial"][key] = str(part)
        journal.save()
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
    guard()
    create_file(part, target)
    journal.data["partial"].pop(key)
    journal.claim(target, "model", signature(target, checksum))


def transfer(url, part, expected, progress):
    have = part.stat().st_size
    headers = {"User-Agent": "sofiakholina-3D-Texturing"}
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
        with part.open("ab" if resume else "wb") as stream:
            for chunk in iter(lambda: response.read(1 << 20), b""):
                done += len(chunk)
                if done > expected:
                    raise ValueError("Download exceeds expected size")
                stream.write(chunk)
                if done - displayed >= (64 << 20):
                    displayed = done
                    progress(done, expected)
    if done != expected:
        raise ValueError(f"Incomplete download ({done} of {expected} bytes)")


def graph_nodes(graph):
    definitions = {item["id"]: item for item in graph.get("definitions", {}).get("subgraphs", [])}

    def visit(current, parents):
        for node in current["nodes"]:
            kind = node["type"]
            if kind in {"Note", "MarkdownNote", "Reroute", "PrimitiveNode"}:
                continue
            if kind in definitions:
                if kind in parents:
                    raise ValueError("Cyclic workflow subgraph")
                yield from visit(definitions[kind], (*parents, kind))
            else:
                yield node
    yield from visit(graph, ())


def workflow_issues(graph, schemas, models):
    problems = []
    model_names = set(models)
    for node in graph_nodes(graph):
        kind = node["type"]
        schema = schemas.get(kind)
        if not schema:
            problems.append((kind, "node", ""))
            continue
        outputs = schema.get("output", [])
        for i, slot in enumerate(node.get("outputs") or []):
            expected = slot.get("type", "*")
            if i >= len(outputs) or not (outputs[i] == "COMFY_MATCHTYPE_V3" or expected == outputs[i] or "*" in (expected, outputs[i])
                    or set(str(expected).split(",")) & set(str(outputs[i]).split(","))):
                problems.append((kind, "output", slot.get("name", str(i))))
        inputs = schema.get("input", {})
        required = inputs.get("required", {})
        declared = required | inputs.get("optional", {})
        existing = {item["name"]: item for item in node.get("inputs", [])}
        for name, item in existing.items():
            old = item.get("type")
            new = declared.get(name)
            if old == "IMAGEUPLOAD" and name == "upload":
                # Frontend widget created from image_upload on the image input.
                image = declared.get("image")
                if image and len(image) > 1 and image[1].get("image_upload"):
                    continue
            if new is None:
                # A dynamic schema may flatten a dotted widget into its parent.
                parent = declared.get(name.split(".", 1)[0])
                if not parent or "." not in name or parent[0] not in ("COMFY_DYNAMICCOMBO_V3", "COMFY_AUTOGROW_V3"):
                    problems.append((kind, "input", name))
            elif old and new:
                value = new[0]
                if isinstance(value, str) and not ({old, value} & {"*", "COMFY_MATCHTYPE_V3", "COMFY_DYNAMICCOMBO_V3"}
                                                   or set(old.split(",")) & set(value.split(","))):
                    problems.append((kind, "type", name))
        for name, spec in required.items():
            if name not in existing and not any(s.startswith(name + ".") for s in existing):
                problems.append((kind, "new", name))
        widgets = node.get("widgets_values", [])
        values = list(widgets.values()) if isinstance(widgets, dict) else widgets or []
        combos = []
        for spec in declared.values():
            if spec and isinstance(spec[0], list):
                combos.append(spec[0])
            elif spec and spec[0] == "COMBO" and len(spec) > 1:
                combos.append(spec[1].get("options", []))
        for value in values:
            if isinstance(value, str) and value in model_names and not any(value in options for options in combos):
                problems.append((kind, "model", value))
    return list(dict.fromkeys(problems))


def node_locations(instance, node):
    found = set()
    collisions = set()
    for root in map(Path, instance.folders["custom_nodes"]):
        if not root.is_dir():
            continue
        for entry in root.iterdir():
            if entry.name.endswith(".disabled") or entry.name.startswith("."):
                continue
            if entry.is_dir() and all((entry / name).is_file() for name in node["signature"]):
                found.add(canonical(entry))
            elif entry.name.casefold() == node["folder"].casefold():
                collisions.add(canonical(entry))
    return sorted(found), sorted(collisions)


def extract_node(archive, parent, node):
    with zipfile.ZipFile(archive) as zipped:
        root_names = set()
        for member in zipped.infolist():
            name = member.filename.replace("\\", "/").rstrip("/")
            parts = name.split("/")
            if (any(p in ("", ".", "..") or ":" in p or p.endswith((".", " ")) for p in parts)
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
