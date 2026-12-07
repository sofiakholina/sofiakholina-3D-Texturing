
# Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina
# SPDX-License-Identifier: GPL-3.0-only
"""Windows installer for the 3D-Generation workflows."""
import argparse
import http.client
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile
import traceback
import urllib.error
import urllib.request
import zipfile
import zlib

# Embedded Python's ._pth file can omit the script directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import st_files as files
import st_dependencies as deps
import st_instance as runtime

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
CONTACT = "https://t.me/sofiakholina"
AUTHOR = "Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina"
LEVEL = {"ok": ("Готово", "OK", 92), "action": ("Действие", "Action", 93),
         "warning": ("Внимание", "Warning", 93),
         "error": ("Ошибка", "Error", 91), "step": ("Этап", "Step", 96), "cancel": ("Отмена", "Cancelled", 90)}


def version(value):
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", value)
    return tuple(map(int, match.groups())) if match else ()


def gib(size):
    return f"{size / 1024**3:.2f} GB"


def model_size(size):
    if size < 1_000_000_000:
        return f"{size / 1_000_000:.2f} MB"
    return f"{size / 1_000_000_000:.2f} GB"


def download_problem(error):
    if isinstance(error, PermissionError):
        return ("Нет доступа для записи в папку.", "The folder is not writable.")
    if isinstance(error, urllib.error.HTTPError):
        return ("Не удалось скачать модель. Повторите установку позже.",
                "Could not download the model. Try running the installer again later.")
    if isinstance(error, urllib.error.URLError):
        return ("Не удалось скачать модель. Проверьте подключение к интернету и повторите установку.",
                "Could not download the model. Check your internet connection and run the installer again.")
    if "space" in str(error).lower() or getattr(error, "winerror", None) in (39, 112):
        return ("Недостаточно места на диске. Освободите место и снова запустите Install.bat.",
                "There is not enough disk space. Free up some space and run Install.bat again.")
    if isinstance(error, (ValueError, EOFError)):
        return ("Не удалось скачать модель полностью или без ошибок. Снова запустите Install.bat.",
                "The model download is incomplete or damaged. Run Install.bat again.")
    return ("Не удалось прочитать или записать файл. Подробности в отчёте об установке.", "Could not read or write the file. See the installation report for details.")


def redact(text):
    text = re.sub(r"(?i)(\b[a-z]:[\\/]+(?:Users|Documents and Settings)[\\/]+)[^\\/\r\n\"':]+", r"\1<user>", text)
    username = os.environ.get("USERNAME")
    if username:
        text = re.sub(rf"(?i)(?<![\w]){re.escape(username)}(?![\w])", "<user>", text)
    text = re.sub(r"(?i)(https?://)([^/\s]+)@", r"\1<redacted>@", text)
    text = re.sub(r"(https?://[^\s?#]+)[?#][^\s]+", r"\1?<redacted>", text)
    text = re.sub(r"\b(?:hf_|gh[pousr]_|github_pat_|sk-)[\w-]+\b", "<redacted>", text)
    return re.sub(r"(?im)\b((?:access[_ -]?token|token|password|passwd|secret|credential|authorization|"
                  r"api[_ -]?key|cookie)['\"]?\s*[:=]).*$", r"\1 <redacted>", text)


class Console:
    def __init__(self, args):
        self.args = args
        self.lines = []
        self.support_requested = False

    def text(self, ru, en):
        return ru if self.args.lang == "ru" else en

    def tell(self, ru, en, level=None, code=None):
        self.record((f"{code}: " if code else "") + en)
        message = self.text(ru, en)
        if level:
            title_ru, title_en, color = LEVEL[level]
            message = f"[{self.text(title_ru, title_en)}{(' ' + code) if code else ''}] {message}"
            if sys.stdout.isatty():
                message = f"\033[{color}m{message}\033[0m"
        print(message, flush=True)

    def record(self, text):
        self.lines.append(str(text))

    def confirm(self, key, ru, en, *, default_yes=False):
        if key in self.args.answers:
            answer = self.args.answers[key]
        elif self.args.yes:
            answer = False
        else:
            suffix = (self.text(" (Enter — да, n — нет): ", " (Enter — yes, n — no): ") if default_yes
                      else self.text(" (y — да, Enter — нет): ", " (y — yes, Enter — no): "))
            while True:
                value = input(self.text(ru, en) + suffix).strip().casefold()
                if value in ("", "n", "no", "н", "нет", "y", "yes", "д", "да"):
                    answer = value in ("y", "yes", "д", "да") or (value == "" and default_yes)
                    break
        self.record(f"Decision {key}: {answer}")
        return answer

    def wait(self, ru, en):
        return not self.args.yes and input(self.text(ru, en) + " ").strip() == ""

    def report(self, status, user=None):
        if user:
            try:
                with (Path(user) / "comfyui.log").open("rb") as stream:
                    stream.seek(max(0, stream.seek(0, 2) - (96 << 10)))
                    lines = stream.read().decode("utf-8", errors="replace").splitlines()
                relevant = [line for line in lines if re.search(
                    r"(?i)import failed|cannot import|ModuleNotFoundError|no kernel image|"
                    r"out of memory|WinError \d+|DLL load failed|Device:|VRAM|pytorch version", line)
                    and not re.search(r"(?i)prompt|token|key|password|cookie|secret|authorization", line)]
                self.record("comfyui.log diagnostics:\n" + "\n".join(relevant[-20:]))
            except OSError:
                pass
        report = redact(f"{AUTHOR}\nStatus: {status}\n" + "\n".join(self.lines) + "\n")
        path = ROOT / "diagnostic_report.txt"
        try:
            fd, name = tempfile.mkstemp(dir=ROOT, prefix=".3d-generation-report-")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(report)
                os.replace(name, path)
            finally:
                Path(name).unlink(missing_ok=True)
        except OSError:
            path = Path(tempfile.mkdtemp(prefix="3d-generation-report-")) / path.name
            path.write_text(report, encoding="utf-8")
        if self.support_requested or status == "failed":
            self.tell(f"Если проблема осталась, отправьте файл {path.name} разработчику в Telegram: {CONTACT}",
                      f"If the problem persists, send {path.name} to the developer on Telegram: {CONTACT}")
        if status != "passed":
            self.tell(f"Файл отчёта об установке: {path}", f"Installation report file: {path}")


class Setup:
    def __init__(self, args, console, manifest):
        self.args, self.ui, self.man = args, console, manifest
        self.comfy = args.comfy
        self.instance = None
        self.restart = False

    def bind(self):
        while True:
            running = runtime.processes()
            self.ui.record(f"Processes: {[(p.pid, p.root, p.python) for p in running]}")
            instance = None
            if len(running) == 1:
                proc = running[0]
                if proc.root == runtime.canonical(self.comfy) and proc.python == runtime.canonical(sys.executable):
                    instance = runtime.inspect(proc, self.args.port)
            if instance:
                self.instance = instance
                flags = [a.split("=", 1)[0] for a in instance.process.args if a.startswith("--")]
                self.ui.record(f"PID={proc.pid}; endpoint={instance.host}:{instance.port}; cwd={proc.cwd}; "
                               f"base={instance.base}; user={instance.user}; flags={flags}; paths={instance.folders}")
                return True
            if running:
                self.ui.tell(f"Оставьте открытым только нужный ComfyUI:\n{self.comfy}\nДождитесь его полной загрузки.",
                             f"Leave only the selected ComfyUI open:\n{self.comfy}\nWait for it to finish loading.", "action", "E02")
            else:
                self.ui.tell(f"Не удалось подключиться к выбранному ComfyUI:\n{self.comfy}",
                             f"Could not connect to the selected ComfyUI:\n{self.comfy}", "action", "E01")
            if not self.ui.wait("Откройте его и нажмите здесь Enter. Для выхода из установщика введите 0.",
                                "Open it and press Enter here. Enter 0 to exit the installer."):
                return False

    def guard(self):
        if runtime.processes():
            raise RuntimeError("ComfyUI is still running or restarted before a write")
        return True

    def close(self):
        if not runtime.processes():
            return True
        self.ui.tell("Сохраните изменения в открытых workflow.",
                     "Save changes to any open workflows.")
        while self.ui.wait("Закройте ComfyUI и нажмите здесь Enter. Для выхода из установщика введите 0.",
                           "Close ComfyUI and press Enter here. Enter 0 to exit the installer."):
            try:
                return self.guard()
            except RuntimeError:
                self.ui.tell("ComfyUI ещё открыт. Закройте его полностью.", "ComfyUI is still open. Close it completely.", "action", "E02")
        return False

    def workflows(self):
        return Path(self.instance.user) / "default" / "workflows"

    def known(self):
        return self.man["workflows"]

    def select(self):
        known = self.known()
        if len(known) == 1:
            return known
        saved = self.downloads.data["selected"]
        default = [name for name in saved if name in known] or known
        print(self.ui.text("Выберите, какие workflow установить:", "Choose which workflows to install:"))
        for index, name in enumerate(known, 1):
            size = model_size(sum(model["size"] for model in self.relevant("models", [name])))
            label = self.ui.text(f"модели: {size}", f"models: {size}")
            description = self.man["workflow_descriptions"][name][self.args.lang]
            print(f"  {index}. {Path(name).stem} — {description} ({label})")
        print(self.ui.text("\nУказан общий размер моделей каждого workflow. Общие модели скачиваются только один раз.",
                           "\nThe total model size is shown for each workflow. Shared models are downloaded only once."))
        if not saved:
            print(self.ui.text("\nEnter — установить все.",
                               "\nEnter — install all."))
        else:
            numbers = ", ".join(str(known.index(name) + 1) for name in default)
            print(self.ui.text(f"\nEnter — установить ранее выбранные: {numbers}.",
                               f"\nEnter — install the previous selection: {numbers}."))
        choice = self.args.workflows
        while True:
            if choice is None:
                choice = "" if self.args.yes else input(self.ui.text(
                    ("0 — установить все.\n" if saved else "") +
                    "Номера через пробел (например, 1 3) — установить выбранные.\n\nВаш выбор: ",
                    ("0 — install all.\n" if saved else "") +
                    "Numbers separated by spaces (e.g. 1 3) — install selected workflows.\n\nYour choice: "))
            try:
                indices = sorted({int(i) for i in choice.replace(",", " ").split()})
                if indices == [0]:
                    return known
                if all(1 <= i <= len(known) for i in indices):
                    return [known[i - 1] for i in indices] if indices else default
            except ValueError:
                pass
            self.ui.tell("Введите номер или номера из списка и нажмите Enter.", "Enter one or more numbers from the list, then press Enter.", "action")
            if self.args.workflows is not None:
                return []
            choice = None

    def relevant(self, group, selected):
        return [item for item in self.man[group] if set(item["workflows"]) & set(selected)]

    def environment(self):
        installed = self.instance.stats["system"]["comfyui_version"]
        minimum = self.man["comfyui_min"]
        device = self.instance.device
        self.ui.record(f"ComfyUI: {installed}; device: {device}")
        if version(str(installed)) < version(minimum):
            self.ui.tell(f"Обновите ComfyUI до версии {minimum} или новее и снова запустите Install.bat.",
                         f"Update ComfyUI to version {minimum} or later and run Install.bat again.", "error", "E03")
            return False
        name = device.get("name", "")
        total = device.get("vram_total")
        known_vram = device.get("type") == "cuda" and isinstance(total, int) and total > 0
        if known_vram:
            gpu = re.sub(r"^cuda:\d+\s+", "", name).partition(" : ")[0]
            self.ui.tell(f"Видеокарта: {gpu} ({gib(total)})",
                         f"Graphics card: {gpu} ({gib(total)})")
            if total < 6 * 1024**3:
                self.ui.tell("Видеопамяти меньше 6 GB. Workflow может не запуститься. Установка продолжится.",
                             "Less than 6 GB of video memory. The workflow may not run. Installation will continue.",
                             "warning", "E04")
        if device.get("type") == "cpu":
            self.ui.tell("ComfyUI работает на процессоре, а не на видеокарте. Workflow может не запуститься. Установка продолжится.",
                         "ComfyUI is running on the CPU instead of the GPU. The workflow may not run. Installation will continue.",
                         "warning", "E04")
        elif not known_vram or not re.search(r"NVIDIA|GeForce|RTX|GTX|Tesla|Quadro", name, re.I):
            self.ui.tell("Не удалось подтвердить совместимость видеокарты. Workflow может не запуститься. Установка продолжится.",
                         "Could not confirm GPU compatibility. The workflow may not run. Installation will continue.",
                         "warning", "E04")
        return True

    def plan_models(self, selected):
        needed = []
        complete = True
        for model in self.relevant("models", selected):
            status, target = files.available_model(self.instance, model)
            if status == "missing":
                self.ui.record(f"Model destination: {target}")
                self.ui.tell(f"Нужно скачать: {model['name']} ({model_size(model['size'])}).",
                             f"Download needed: {model['name']} ({model_size(model['size'])}).")
                needed.append((model, target))
            elif status == "wrong_size":
                self.ui.tell(f"Неверный размер файла модели: {target}. Переместите файл за пределы папок моделей ComfyUI и снова запустите Install.bat.",
                             f"Wrong model file size: {target}. Move the file out of the ComfyUI model folders and run Install.bat again.",
                             "action", "E08")
                complete = False
            elif status != "ok":
                self.ui.tell(f"Не удалось найти подходящую папку или файл модели: {target or Path(model['folder']) / model['name']}. Проверьте указанный путь.",
                             f"Could not find a suitable model folder or file: {target or Path(model['folder']) / model['name']}. Check this path.",
                             "action", "E08")
                complete = False
        if not complete:
            return None
        if needed:
            size = model_size(sum(model["size"] for model, _ in needed))
            self.ui.tell(f"Общий размер недостающих моделей: {size}",
                         f"Total size of missing models: {size}")
        if needed and not self.ui.confirm("models", "Скачать недостающие модели?",
                                          "Download missing models?", default_yes=True):
            self.ui.tell("Скачивание отменено.", "Download cancelled.", "action")
            return None
        return needed

    def install_models(self, needed):
        failed = False
        for model, target in needed:
            self.ui.tell(f"Скачивание модели {model['name']}…", f"Downloading model {model['name']}…")
            try:
                files.download_model(model, target, self.downloads,
                                     lambda done, total: print(
                                         f"  {done * 100 // total}% ({model_size(done)} / {model_size(total)})", flush=True))
            except (OSError, ValueError, EOFError) as error:
                self.ui.record(f"{model['name']}: {error}; sources: {model['urls']}")
                ru, en = download_problem(error)
                self.ui.tell(f"{model['name']}: {ru}", f"{model['name']}: {en}", "error", "E08")
                failed = True
        return 1 if failed else 0

    def stage_node(self, node, work):
        archive = work / (node["folder"] + ".zip")
        if node["folder"] != "s_tools":
            self.ui.tell(f"Скачивание нод {node['name']}…", f"Downloading the {node['name']} node pack…")
        with urllib.request.urlopen(node["url"], timeout=45) as response:
            data = response.read((32 << 20) + 1)
        if len(data) > (32 << 20):
            raise ValueError("Node archive exceeds 32 MB")
        archive.write_bytes(data)
        if "sha256" in node and files.digest(archive) != node["sha256"]:
            raise ValueError("Node ZIP SHA-256 differs from the pinned archive")
        return files.extract_node(archive, work / node["folder"], node)

    def node_plan(self, selected, work):
        changes = []
        complete = True
        for node in self.relevant("nodes", selected):
            found, conflicts = files.node_locations(self.instance, node)
            if conflicts or len(found) > 1:
                self.ui.record(f"{node['name']}: {found}; {conflicts}")
                self.ui.support_requested = True
                self.ui.tell(f"Обнаружен конфликт папок с нодами {node['name']}.",
                             f"Conflicting folders found for the {node['name']} nodes.",
                             "action", "E06")
                complete = False
                continue
            target = Path(found[0]) if found else Path(self.instance.base) / "custom_nodes" / node["folder"]
            current = files.tree(target) if found else None
            usable = current is not None and all(name in current for name in node["signature"])
            pinned = node.get("sources")
            if usable and pinned and all(current.get(name) == sha for name, sha in pinned.items()):
                continue
            source = None
            if pinned is None:
                try:
                    source = self.stage_node(node, work)
                except (OSError, ValueError, RuntimeError, EOFError, http.client.HTTPException,
                        zipfile.BadZipFile, zlib.error) as error:
                    self.ui.record(f"{node['name']}: {error}")
                    self.ui.support_requested = True
                    self.ui.tell("Не удалось скачать или проверить архив s_tools. Снова запустите Install.bat.",
                                 "Could not download or verify the s_tools archive. Run Install.bat again.",
                                 "error", "E06")
                    return [], False
                documents = set(node.get("documentation", []))
                if usable and ({n: h for n, h in current.items() if n not in documents and not n.startswith(".git/")}
                               == {n: h for n, h in files.tree(source).items() if n not in documents}):
                    continue
            if found and pinned:
                self.ui.tell(f"Установленные ноды {node['name']} отличаются от проверенной версии.",
                             f"The installed {node['name']} nodes differ from the tested version.",
                             "action", "E06")
                if not self.ui.confirm("replace_nodes",
                                       f"Установить проверенную версию {node['name']}, сохранив копию текущей?",
                                       f"Install the tested version of {node['name']} and keep a backup of the current version?"):
                    self.ui.tell(f"Ноды {node['name']} оставлены без изменений.",
                                 f"The {node['name']} nodes were left unchanged.", "cancel")
                    complete = False
                    continue
            if source is None:
                source = self.stage_node(node, work)
            changes.append((node, source, target, current))
        return changes, complete

    def install_node(self, node, source, target, current):
        self.guard()
        found, conflicts = files.node_locations(self.instance, node)
        expected = [runtime.canonical(target)] if current is not None else []
        if conflicts or [runtime.canonical(path) for path in found] != expected:
            raise ValueError("Node locations changed")
        roots = [Path(p) for p in self.instance.folders["custom_nodes"]]
        if Path(runtime.canonical(target.parent)) not in roots or not runtime.private_destination(target.parent, target):
            raise ValueError("Invalid node destination")
        parent = target.parent.parent
        automatic = node["folder"] == "s_tools"
        if automatic:
            if any(Path(runtime.canonical(parent)).is_relative_to(root) for root in roots):
                raise ValueError("s_tools staging would be inside a custom_nodes folder")
        else:
            backups = parent / "sofiakholina_backup"
            if any(Path(runtime.canonical(backups)).is_relative_to(root) for root in roots):
                raise ValueError("Node backups would be inside a custom_nodes folder")
            if not runtime.private_destination(parent, backups):
                raise ValueError("Invalid node backup path")
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=parent, prefix=".sofiakholina-node-") as temp:
            staged = Path(temp) / target.name
            shutil.copytree(source, staged)
            self.guard()
            if automatic:
                if current is None:
                    os.rename(staged, target)
                else:
                    if files.tree(target) != current:
                        raise ValueError("Node files changed before replacement")
                    self.replace_s_tools(staged, target, parent)
                return
            backup = None
            if current is not None:
                if files.tree(target) != current:
                    raise ValueError("Node files changed after confirmation")
                backups.mkdir(exist_ok=True)
                backup = Path(tempfile.mkdtemp(dir=backups, prefix=node["folder"] + "-")) / target.name
                self.ui.tell(f"Резервная копия {node['name']}: {backup}", f"Backup for {node['name']}: {backup}")
            try:
                if backup:
                    os.rename(target, backup)
                self.guard()
                os.rename(staged, target)
            except BaseException:
                if backup and backup.is_dir() and not os.path.lexists(target):
                    os.rename(backup, target)
                raise
        self.ui.tell(f"Ноды установлены: {node['name']}", f"Installed nodes: {node['name']}", "ok")

    def replace_s_tools(self, staged, target, parent):
        # Keep recovery separate from staging so its automatic cleanup cannot
        # delete the old pack if restoring it fails.
        recovery = Path(tempfile.mkdtemp(dir=parent, prefix=".sofiakholina-recovery-"))
        backup = recovery / target.name
        self.ui.record(f"s_tools temporary recovery path: {backup}")
        try:
            os.rename(target, backup)
            self.guard()
            os.rename(staged, target)
        except BaseException:
            if backup.is_dir() and not os.path.lexists(target):
                os.rename(backup, target)
            raise
        else:
            if not runtime.private_destination(recovery, backup):
                raise ValueError(f"Invalid s_tools recovery path: {backup}")
            shutil.rmtree(backup)
        finally:
            if not os.path.lexists(backup):
                recovery.rmdir()

    def install_workflows(self, selected):
        complete = True
        for name in selected:
            path = self.workflows() / name
            data = (ROOT / "workflows" / name).read_bytes()
            if not runtime.private_destination(self.instance.user, path):
                raise ValueError("Workflow destination is outside the selected user directory")
            if not path.exists():
                files.publish_bytes(path, data)
                continue
            if not path.is_file() or files.linked(path):
                raise ValueError(f"Invalid workflow file: {path}")
            previous = path.read_bytes()
            if previous == data:
                continue
            self.ui.tell(Path(name).stem, Path(name).stem)
            if not self.ui.confirm("replace_workflow",
                                   "У вас уже есть другая версия этого workflow. Сохранить копию и заменить её?",
                                   "You already have a different version of this workflow. Back it up and replace it?"):
                self.ui.tell("Ваш workflow оставлен без изменений.", "Your workflow was left unchanged.", "cancel")
                complete = False
                continue
            backup = Path(self.instance.user) / "sofiakholina_backup"
            if not runtime.private_destination(self.instance.user, backup):
                raise ValueError("Invalid workflow backup path")
            backup.mkdir(exist_ok=True)
            saved = Path(tempfile.mkdtemp(dir=backup, prefix="workflow-")) / name
            files.publish_bytes(saved, previous)
            if path.read_bytes() != previous or not runtime.private_destination(self.instance.user, path):
                raise ValueError("Workflow changed after confirmation")
            files.publish_bytes(path, data, replace=True)
            self.ui.tell(f"Резервная копия workflow: {saved}", f"Workflow backup: {saved}")
        return complete

    def run(self):
        if not self.bind():
            return 2 if self.args.yes else 3
        state = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "SofiaKholina"
        with files.locked(state):
            if not self.environment():
                return 2
            self.downloads = files.DownloadState(state / self.man["product"], self.instance)
            selected = self.select()
            if not selected:
                return 3
            if self.downloads.data["selected"] != selected:
                self.downloads.data["selected"] = selected
                self.downloads.save()
            requirements = [spec for node in self.relevant("nodes", selected) for spec in node["pip"]]
            missing = deps.missing(requirements)
            needed = self.plan_models(selected)
            if needed is None:
                return 2
            with tempfile.TemporaryDirectory(prefix="sofiakholina-install-") as temp:
                work = Path(temp)
                changes, complete = self.node_plan(selected, work)
                if not complete:
                    return 2
                if changes or missing:
                    if not self.close():
                        return 3
                    self.restart = True
                    if missing:
                        self.ui.record("Missing Python dependencies: " + ", ".join(missing))
                        self.ui.tell("Установка необходимых библиотек… Это может занять несколько минут.",
                                     "Installing required libraries… This may take a few minutes.", "step")
                        try:
                            deps.install(self.instance, requirements, work, self.guard, self.ui.record)
                        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
                            self.ui.record(f"Python dependency installation: {error}")
                            self.ui.support_requested = True
                            ru, en = error.args if isinstance(error, deps.DependencyError) else (
                                "Не удалось завершить установку дополнительных библиотек.",
                                "Could not finish installing the additional libraries.")
                            self.ui.tell(ru, en, "error", "E06")
                            return 1
                    for node, source, target, current in changes:
                        self.install_node(node, source, target, current)
            if self.install_models(needed):
                return 1
            return 0 if self.install_workflows(selected) else 2


def args_for(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--comfy", required=True)
    parser.add_argument("--kind", default="manual")
    parser.add_argument("--lang", choices=("ru", "en"), default="en")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--set", action="append", default=[])
    parser.add_argument("--port", action="append", type=int)
    parser.add_argument("--workflows")
    parser.add_argument("--no-pause", action="store_true")
    args = parser.parse_args(argv)
    args.answers = {}
    for entry in args.set:
        key, separator, value = entry.partition("=")
        if separator and value.lower() in ("y", "n"):
            args.answers[key] = value.lower() == "y"
    return args


def update_check(console, man):
    try:
        with urllib.request.urlopen(man["update_url"], timeout=6) as response:
            remote = json.loads(response.read(1 << 20))
        latest = version(remote["version"])
        if latest > version(man["version"]):
            number = ".".join(map(str, latest))
            console.tell(f"Новая версия установщика: {number}.\n{man['repo_url']}\nCode → Download ZIP. Распакуйте архив и запустите Install.bat из новой папки.",
                         f"New installer version: {number}.\n{man['repo_url']}\nCode → Download ZIP. Extract the archive and run Install.bat from the new folder.", "action")
            return console.confirm("continue_update", "Продолжить с текущей версией установщика?", "Continue with the current installer version?")
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException) as error:
        console.record(f"Update check unavailable: {error}")
    return True


def main():
    if os.name == "nt":
        os.system("")
    args = args_for()
    console = Console(args)
    console.record(f"Mode: install; OS: {platform.platform()}; Python: {sys.version}, {sys.executable}")
    setup = None
    try:
        manifest = json.loads((TOOLS / "manifest.json").read_text(encoding="utf-8"))
        setup = Setup(args, console, manifest)
        console.record(f"Installer: {manifest['version']}")
        title = manifest["name"]
        console.tell(f"Установка · {title}", f"Install · {title}", "step")
        result = setup.run() if update_check(console, manifest) else 3
    except (KeyboardInterrupt, EOFError):
        result = 3
    except Exception:
        console.record(traceback.format_exc())
        console.tell("Не удалось завершить установку. Подробности в отчёте об установке.",
                     "Installation failed. See the installation report for details.", "error", "E10")
        result = 1
    if result == 0:
        console.tell("Установка завершена.", "Installation complete.", "ok")
    elif result == 2:
        console.tell("Установка не завершена. Проверьте сообщения выше.",
                     "Installation is incomplete. See the messages above.", "action")
    elif result == 3:
        console.tell("Установка отменена.", "Installation cancelled.", "cancel")
    if result == 0:
        running = not setup.restart
        if setup.instance:
            process = setup.instance.process
            try:
                running = any(p.root == process.root and p.python == process.python for p in runtime.processes())
            except OSError as error:
                console.record(f"Could not check whether ComfyUI is still open: {error}")
        restart_ru = "Перезапустите ComfyUI." if running else "Откройте ComfyUI."
        restart_en = "Restart ComfyUI." if running else "Open ComfyUI."
        console.tell(f"\n{restart_ru} Нажмите W и выберите установленный workflow в панели „Рабочие процессы“.",
                     f"\n{restart_en} Press W and select the installed workflow in the Workflows panel.")
    elif setup and setup.restart:
        console.tell("Снова откройте выбранный ComfyUI.", "Reopen the selected ComfyUI.", "action")
    try:
        console.report({0: "passed", 1: "failed", 2: "action required", 3: "cancelled"}[result],
                       setup.instance.user if setup and setup.instance else None)
    except OSError:
        console.tell("Не удалось сохранить диагностический отчёт.",
                     "Could not save the diagnostic report.", "error", "E10")
        return 1
    return result


if __name__ == "__main__":
    raise SystemExit(main())


