"""Shared release selection and recoverable replacement of s_tools."""
from contextlib import contextmanager
import hashlib
from importlib.metadata import PackageNotFoundError, distribution
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
from types import SimpleNamespace
import urllib.request

import st_files as files
import st_instance as runtime


PROJECTS = {"3d-generation": "3D-Generation", "3d-texturing": "3D-Texturing"}


def pending_path(state):
    return state.parent / "3D-Generation" / "s_tools_pending.json"


class PackConflict(ValueError):
    pass


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".s-tools-")
    pending = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def snapshot(path):
    if not os.path.lexists(path):
        return None
    if files.linked(path) or not path.is_dir():
        raise ValueError(f"Unsafe node directory: {path}")

    def fail(error):
        raise error

    result = {}
    for parent, dirs, names in os.walk(path, onerror=fail, followlinks=False):
        for name in dirs + names:
            item = Path(parent) / name
            if files.linked(item):
                raise ValueError(f"Linked item in s_tools: {item}")
            if name in names:
                if not item.is_file():
                    raise ValueError(f"Special file in s_tools: {item}")
                if not (item.parent.name == "__pycache__" and item.suffix == ".pyc"):
                    result[item.relative_to(path).as_posix()] = files.digest(item)
    return result


class Pack:
    def __init__(self, setup):
        self.setup = setup
        self.ui = setup.ui
        self.instance = setup.instance
        self.project = setup.man["id"]
        self.state = setup.state.parent
        self.pending = pending_path(setup.state)
        catalog = setup.man["s_tools_releases"]
        self.releases = catalog["releases"]
        self.contracts = catalog["workflows"]
        self.minimums = catalog["minimums"]
        if self.minimums[self.project] != setup.man["comfyui_min"]:
            raise ValueError("Inconsistent project minimum in s_tools catalog")
        self.node = next(n for n in setup.man["nodes"] if n["folder"] == "s_tools")
        refs = [r["ref"] for r in self.releases]
        if len(set(refs)) != len(refs):
            raise ValueError("Duplicate s_tools release")
        self.target_index = refs.index(self.node["ref"])
        self.release = self.releases[self.target_index]
        if any(self.release[k] != self.node[k] for k in ("url", "sha256")):
            raise ValueError("Inconsistent s_tools archive pin")

    def notice(self, ru, en, detail=None):
        if detail is not None:
            self.ui.record(f"s_tools: {detail}")
        self.ui.tell(ru, en, "action", "E06")

    def identify(self, tree):
        if tree is None:
            return None
        for index, release in enumerate(self.releases):
            official = release["files"]
            if tree == official:
                return index
            if (tree.keys() == official.keys()
                    and all(tree[name] == sha for name, sha in official.items() if name != "README.md")
                    and any(tree.get("README.md") == variant["sha256"]
                            for variant in release.get("readme_variants", []))):
                return index
        return None

    def locations(self):
        found = {}
        for folder in dict.fromkeys(map(Path, self.instance.folders["custom_nodes"])):
            if not folder.is_dir():
                continue
            for path in folder.iterdir():
                if path.name.startswith(".") or path.name.casefold().endswith(".disabled"):
                    continue
                named = path.name.casefold() == "s_tools" or path.name.casefold().startswith("s_tools-")
                signature = path.is_dir() and all((path / name).is_file()
                                                 for name in self.node["signature"])
                if named or signature:
                    found[os.path.normcase(os.path.abspath(path))] = path
        return list(found.values())

    def schema_issue(self, projects, path, schemas):
        if not schemas.get("KSampler"):
            return "API catalog unavailable"
        owner = "custom_nodes." + path.name.casefold()
        for project in projects:
            for name, contract in self.contracts[project].items():
                schema = schemas.get(name, {})
                if schema.get("python_module", "").casefold() != owner:
                    return f"{project}: {name} is missing or supplied by another folder"
                inputs = schema.get("input", {})
                declared = inputs.get("required", {}) | inputs.get("optional", {})
                for field, expected in contract["inputs"].items():
                    actual = declared.get(field, [None])[0]
                    if isinstance(actual, list):
                        actual = "COMBO"
                    if actual not in (expected, "*") and expected != "*":
                        return f"{project}: {name}.{field} has type {actual!r}, expected {expected}"
                    if field not in declared:
                        return f"{project}: {name}.{field} is missing"
                extra = set(inputs.get("required", {})) - contract["inputs"].keys()
                if extra:
                    return f"{project}: {name} has additional required inputs {sorted(extra)}"
                if schema.get("output") != contract["outputs"]:
                    return f"{project}: {name} outputs differ"
        return None

    def compatible(self, release, projects):
        match = re.match(r"^(\d+)\.(\d+)\.(\d+)", self.instance.stats["system"]["comfyui_version"])
        if not match:
            return False
        version = tuple(map(int, match.groups()))
        for project in projects:
            rule = release["compatibility"].get(project)
            if not rule or version < tuple(map(int, rule["comfyui_min"].split("."))):
                return False
            if rule.get("comfyui_max") and version > tuple(map(int, rule["comfyui_max"].split("."))):
                return False
            for name in rule.get("requires", []):
                try:
                    distribution(name)
                except PackageNotFoundError:
                    return False
        return True

    def read_journal(self, path):
        if files.linked(path):
            raise ValueError(f"Linked installer journal: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        instance = data["instance"]
        if (not isinstance(instance, list) or not instance
                or not all(isinstance(p, str) and os.path.isabs(p) for p in instance)
                or path.stem != hashlib.sha256(json.dumps(instance, ensure_ascii=False).encode("utf-8")).hexdigest()):
            raise ValueError(f"Invalid installer journal identity: {path}")
        for field in ("files", "used_nodes", "used_models"):
            if not isinstance(data[field], dict):
                raise ValueError(f"Invalid {field} in installer journal: {path}")
        paths = [*data["files"], *data["used_nodes"].values(), *data["used_models"].values()]
        if not all(isinstance(p, str) and os.path.isabs(p) for p in paths):
            raise ValueError(f"Invalid paths in installer journal: {path}")
        return data

    def receipts(self, target, before):
        """Collect every relevant receipt under the existing cross-project lock."""
        key = runtime.canonical(target)
        current_path = self.setup.journal.path
        projects = {self.project}
        receipts = []
        for project, name in PROJECTS.items():
            root = self.state / name / "instances"
            if os.path.lexists(root) and (files.linked(root) or not runtime.private_destination(self.state, root)):
                raise ValueError(f"Linked journal directory: {root}")
            paths = {p for p in root.iterdir() if p.suffix.casefold() == ".json"} if root.exists() else set()
            if project == self.project:
                paths.add(current_path)
            for path in sorted(paths):
                data = self.read_journal(path) if os.path.lexists(path) else self.setup.journal.data
                owned = data["files"].get(key)
                used = data["used_nodes"].get("s_tools")
                uses_target = used is not None and runtime.canonical(used) == key
                if path != current_path and not owned and not uses_target:
                    continue
                projects.add(project)
                if owned:
                    if not isinstance(owned, dict):
                        raise ValueError(f"Invalid s_tools ownership receipt: {path}")
                    old = owned.get("snapshot")
                    if (owned.get("kind") != "node" or not isinstance(old, dict)
                            or (before is not None and not (before.items() <= old.items()
                                or (self.identify(before) is not None and self.identify(before) == self.identify(old))))):
                        raise ValueError(f"Conflicting s_tools ownership receipt: {path}")
                receipts.append({"path": path.relative_to(self.state).as_posix(),
                                 "instance": data["instance"], "owned": owned, "used": used,
                                 "claim": bool(owned or (before is None and path == current_path)),
                                 "record_use": path == current_path or uses_target})
        # Desktop markers and unjournaled uses still warrant shared-version protection.
        for other in PROJECTS.keys() - {self.project}:
            marker = (self.setup.journal.texturing_markers if other == "3d-texturing"
                      else self.setup.journal.generation_markers)
            roots = list(map(Path, self.instance.folders["custom_nodes"]))
            if marker(Path(self.instance.user), roots):
                projects.add(other)
        return sorted(projects), receipts

    def inspect(self, schemas):
        found = self.locations()
        if len(found) > 1:
            raise PackConflict(f"Multiple s_tools folders: {found}")
        target = found[0] if found else Path(self.instance.base) / "custom_nodes" / "s_tools"
        tree = snapshot(target)
        owners = {"custom_nodes." + target.name.casefold()} if found else set()
        for name in set().union(*(c.keys() for c in self.contracts.values())):
            module = schemas.get(name, {}).get("python_module")
            if module and module.casefold() not in owners:
                raise PackConflict(f"s_tools class conflict: {name} from {module}")
        return target, tree, self.identify(tree)

    def ready(self, schemas):
        try:
            target, _, index = self.inspect(schemas)
            if index is None:
                return False
            issue = self.schema_issue([self.project], target, schemas)
            if issue or not self.compatible(self.releases[index], [self.project]):
                self.ui.record(f"s_tools compatibility: {issue or 'release requirements are not met'}")
                return False
            self.setup.journal.data["used_nodes"]["s_tools"] = str(target)
            return True
        except (OSError, ValueError, TypeError) as error:
            self.ui.record(f"s_tools: {error}")
            return False

    def update_available(self, schemas):
        try:
            _, _, index = self.inspect(schemas)
            return index is not None and index < self.target_index
        except (OSError, ValueError, TypeError):
            # Verification reports missing, modified or conflicting packages.
            return False

    def plan(self, schemas):
        try:
            if not schemas.get("KSampler"):
                raise ValueError("ComfyUI API catalog unavailable")
            target, before, index = self.inspect(schemas)
            if index is not None and index >= self.target_index:
                if not self.ready(schemas):
                    self.notice("Не удалось подтвердить совместимость s_tools. Перезапустите ComfyUI и запустите актуальный Check.bat.",
                                "s_tools compatibility could not be verified. Restart ComfyUI and run the current Check.bat.")
                return None
            if (runtime.canonical(target.parent) != runtime.canonical(Path(self.instance.base) / "custom_nodes")
                    or not runtime.private_destination(self.instance.base, target)):
                self.notice("s_tools подключён из другой папки. Для обновления используйте экземпляр ComfyUI, которому принадлежит пакет.",
                            "s_tools is loaded from another folder. Run the update in the ComfyUI installation that owns the package.", target)
                return None
            projects, receipts = self.receipts(target, before)
            rules = self.release["compatibility"]
            other_instance = any(entry["instance"] != self.instance.key for entry in receipts)
            universally_supported = all(
                project in rules
                and tuple(map(int, rules[project]["comfyui_min"].split("."))) <= tuple(map(int, self.minimums[project].split(".")))
                and not (rules[project].get("comfyui_max") or rules[project].get("requires"))
                for project in projects)
            if not self.compatible(self.release, projects) or (other_instance and not universally_supported):
                self.notice("Закреплённая версия s_tools не подтверждена для этого ComfyUI и всех использующих её проектов. Используйте актуальный установщик или отдельную установку ComfyUI.",
                            "The pinned s_tools is not verified for this ComfyUI and all projects using it. Use the current installer or a separate ComfyUI installation.")
                return None
            if before is not None and index is None:
                owners = [entry["owned"]["snapshot"] for entry in receipts if entry["owned"]]
                known = [self.identify(old) for old in owners if before.items() < old.items()]
                if not any(i is not None and i <= self.target_index for i in known):
                    self.notice("Версия s_tools неизвестна или файлы изменены. Пакет сохранён. Запустите актуальный установщик. Если конфликт останется, используйте отдельную установку ComfyUI.",
                                "s_tools is unknown or its files have changed. The package was kept. Run the current installer. If the conflict persists, use a separate ComfyUI installation.", target)
                    return None
            if before is not None:
                if index is not None and index < self.target_index:
                    consent = self.ui.confirm(
                        "update_s_tools",
                        "Установлена предыдущая версия s_tools.\n\nОбновить ноды? Резервная копия будет создана автоматически.",
                        "An older version of s_tools is installed.\n\nUpdate the nodes? A backup will be created automatically.",
                        default_yes=True)
                else:
                    consent = self.ui.confirm("replace_nodes",
                                              "Сделать резервную копию и восстановить s_tools?",
                                              "Back up and repair s_tools?")
                if not consent:
                    return None
            return target, before, projects, receipts
        except PackConflict as error:
            self.notice("Обнаружен конфликт нод s_tools. Перезапустите ComfyUI и снова запустите установщик. Если проблема осталась, используйте отдельную установку ComfyUI.",
                        "Conflicting s_tools nodes were detected. Restart ComfyUI and run the installer again. If the problem persists, use a separate ComfyUI installation.", error)
            return None
        except (OSError, ValueError, TypeError, KeyError) as error:
            self.notice("Не удалось подтвердить состояние s_tools. Пакет сохранён. Проверьте отчёт. При конфликте перезапустите ComfyUI или используйте отдельную установку.",
                        "The state of s_tools could not be verified. The package was kept. Check the report. For a conflict, restart ComfyUI or use a separate installation.", error)
            return None

    @contextmanager
    def stage(self):
        with tempfile.TemporaryDirectory(prefix="s-tools-") as directory:
            work = Path(directory)
            archive = work / "s_tools.zip"
            with urllib.request.urlopen(self.release["url"], timeout=45) as response:
                data = response.read((32 << 20) + 1)
            if len(data) > (32 << 20):
                raise ValueError("s_tools archive exceeds 32 MB")
            archive.write_bytes(data)
            if files.digest(archive) != self.release["sha256"]:
                raise ValueError("s_tools archive checksum differs from the pinned checksum")
            source = files.extract_node(archive, work / "unpacked", self.node)
            if snapshot(source) != self.release["files"]:
                raise ValueError("s_tools archive contents differ from the official release")
            yield source

    def sync_receipts(self, change, forward, validate_only=False):
        """Update only the affected keys and preserve all other journal fields."""
        key = runtime.canonical(change["target"])
        updates = []
        for entry in change["receipts"]:
            rel = Path(entry["path"])
            if (len(rel.parts) != 3 or rel.parts[0] not in PROJECTS.values()
                    or rel.parts[1] != "instances" or rel.suffix != ".json"):
                raise ValueError("Invalid pending journal path")
            path = self.state / rel
            if not runtime.private_destination(self.state, path):
                raise ValueError("Invalid pending journal destination")
            data = self.read_journal(path)
            if data["instance"] != entry["instance"]:
                raise ValueError(f"s_tools journal identity changed: {path}")
            after = {"kind": "node", "snapshot": change["after"]} if entry["claim"] else None
            values = [(data["files"], key, entry["owned"], after)]
            if entry["record_use"]:
                values.append((data["used_nodes"], "s_tools", entry["used"], change["target"]))
            for mapping, field, before, updated in values:
                if mapping.get(field) not in (before, updated):
                    raise ValueError(f"s_tools journal changed during update: {path}")
                wanted = updated if forward else before
                if wanted is None:
                    mapping.pop(field, None)
                else:
                    mapping[field] = wanted
            updates.append((path, data))
        if validate_only:
            return
        for path, data in updates:
            atomic_json(path, data)
            if path == self.setup.journal.path:
                self.setup.journal.data = data

    def install(self, plan, source):
        target, before, projects, receipts = plan
        self.setup.guard()
        if not runtime.private_destination(self.instance.base, target):
            raise ValueError("s_tools destination changed")
        locations = self.locations()
        if (len(locations) != (0 if before is None else 1)
                or (locations and runtime.canonical(locations[0]) != runtime.canonical(target))
                or snapshot(target) != before):
            raise ValueError("s_tools files changed after confirmation")
        if self.receipts(target, before) != (projects, receipts):
            raise ValueError("s_tools journal changed after confirmation")
        parent = Path(self.instance.base) / "sofiakholina_backup"
        if not runtime.private_destination(self.instance.base, parent):
            raise ValueError("s_tools backup destination is outside this installation")
        parent.mkdir(exist_ok=True)
        backup = Path(tempfile.mkdtemp(dir=parent, prefix="s_tools-"))
        # Stage on the destination volume before making either directory rename.
        incoming = backup / "incoming"
        shutil.copytree(source, incoming)
        if snapshot(incoming) != self.release["files"]:
            raise ValueError("Staged s_tools files changed")
        change = {"instance": self.instance.key, "target": str(target), "backup": str(backup),
                  "before": before, "after": self.release["files"], "projects": projects,
                  "receipts": receipts, "ref": self.release["ref"], "rollback": False}
        atomic_json(self.pending, change)
        try:
            self.setup.guard()
            if not runtime.private_destination(self.instance.base, target) or snapshot(target) != before:
                raise ValueError("s_tools files changed before replacement")
            if before is not None:
                target.rename(backup / "previous")
            target.parent.mkdir(parents=True, exist_ok=True)
            incoming.rename(target)
            self.sync_receipts(change, True)
        except (OSError, ValueError, RuntimeError):
            self.rollback(change)
            raise
        self.ui.record(f"s_tools backup: {backup}")

    def rollback(self, change):
        self.setup.guard()
        self.sync_receipts(change, False, validate_only=True)
        target, backup = self.check_pending(change)
        previous, rejected = backup / "previous", backup / "rejected"
        before, after = change["before"], change["after"]
        current, saved = snapshot(target), snapshot(previous)
        if current == after and saved == before and not os.path.lexists(rejected):
            target.rename(rejected)
            current = None
        if current is None and before is not None and saved == before:
            previous.rename(target)
        if snapshot(target) != before or os.path.lexists(previous):
            raise ValueError("s_tools or its backup was changed. Automatic rollback is unsafe")
        self.sync_receipts(change, False)
        self.pending.unlink()

    def check_pending(self, change):
        release = next((r for r in self.releases if r["ref"] == change["ref"]), None)
        if not release or release["files"] != change["after"]:
            raise ValueError("Use the installer that started this s_tools update, or a later installer that knows the release")
        target, backup = Path(change["target"]), Path(change["backup"])
        base = Path(self.instance.base)
        if (target.parent != base / "custom_nodes" or backup.parent != base / "sofiakholina_backup"
                or not all(runtime.private_destination(base, p) for p in (target, backup))):
            raise ValueError("Pending s_tools paths are outside the selected installation")
        return target, backup

    def settle(self, schemas):
        if not os.path.lexists(self.pending):
            return True
        try:
            if files.linked(self.pending):
                raise ValueError("Linked pending update")
            change = json.loads(self.pending.read_bytes())
            if change["instance"] != self.instance.key:
                self.notice("Завершите обновление s_tools в том экземпляре ComfyUI, где оно началось. Откройте его и запустите Check.bat.",
                            "Finish the s_tools update in the ComfyUI installation where it started. Open it and run Check.bat.")
                return False
            target, backup = self.check_pending(change)
            current = snapshot(target)
            saved = snapshot(backup / "previous")
            if current == change["before"] and saved is None:
                self.sync_receipts(change, False)
                self.pending.unlink()
                return not change["rollback"]
            if current == change["after"] and saved == change["before"] and not change["rollback"]:
                if not schemas.get("KSampler"):
                    self.notice("Проверка обновления s_tools ожидает доступного API. Запустите Check.bat после загрузки ComfyUI.",
                                "The s_tools update is awaiting a usable API. Run Check.bat after ComfyUI has loaded.")
                    return False
                issue = self.schema_issue(change["projects"], target, schemas)
                if not issue:
                    self.sync_receipts(change, True)
                    self.pending.unlink()
                    return True
                self.ui.record(f"s_tools verification: {issue}")
            elif not (current in (None, change["after"]) and saved == change["before"]):
                raise ValueError("Pending s_tools or its backup no longer matches the recorded files")
            change["rollback"] = True
            atomic_json(self.pending, change)
            self.notice("Обновление s_tools не прошло проверку или было прервано. Восстанавливаем прежнее состояние.",
                        "The s_tools update failed verification or was interrupted. Restoring the previous state.")
            if not self.setup.close(False):
                return False
            instance = self.instance
            self.rollback(change)
            self.setup.reopen(instance)
            return False
        except (OSError, ValueError, RuntimeError, TypeError, KeyError) as error:
            self.notice("Обновление s_tools не завершено. Закройте лишние экземпляры ComfyUI, откройте нужный и запустите Check.bat. Если ошибка повторится, сохраните отчёт.",
                        "The s_tools update is incomplete. Close other ComfyUI instances, open the intended one and run Check.bat. If the error repeats, keep the report.", error)
            return False


def recover_without_api(setup):
    """Offer explicit rollback if the selected ComfyUI cannot be opened."""
    pending = pending_path(setup.state)
    if not os.path.lexists(pending):
        return
    try:
        if files.linked(pending):
            raise ValueError("Linked pending update")
        change = json.loads(pending.read_bytes())
        key = change["instance"]
        if (not isinstance(key, list) or len(key) < 5
                or key[:2] != [runtime.canonical(setup.comfy), runtime.canonical(sys.executable)]
                or (setup.args.base and key[2] != runtime.canonical(setup.args.base))
                or runtime.processes()):
            return
        setup.instance = SimpleNamespace(base=key[2], user=key[3], key=key)
        setup.journal = files.Journal(setup.state / "instances", setup.instance)
        pack = Pack(setup)
        pack.check_pending(change)
        if not setup.ui.confirm(
                "restore_s_tools",
                "Проверка обновления s_tools не завершена. Если ComfyUI не открывается, восстановить прежнее состояние из резервной копии?",
                "The s_tools update has not been verified. If ComfyUI cannot start, restore the previous state from backup?"):
            return
        change["rollback"] = True
        atomic_json(pending, change)
        pack.rollback(change)
        setup.ui.tell("Прежнее состояние s_tools восстановлено. Откройте ComfyUI.",
                      "The previous s_tools state was restored. Open ComfyUI.", "ok")
    except (OSError, ValueError, RuntimeError, TypeError, KeyError) as error:
        setup.ui.record(f"s_tools: {error}")
        setup.ui.tell("Не удалось безопасно восстановить s_tools. Сохраните диагностический отчёт.",
                      "s_tools could not be restored safely. Keep the diagnostic report.", "error", "E06")
