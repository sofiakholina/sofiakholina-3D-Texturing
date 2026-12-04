
# Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina
# SPDX-License-Identifier: GPL-3.0-only
"""Windows installer for the 3D-Texturing workflows."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import traceback
import urllib.error
import urllib.request

# Embedded Python's ._pth file can omit the script directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import st_dependencies as deps
import st_files as files
import st_gpu as gpu
import st_instance as runtime
import st_s_tools

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
CONTACT = "https://t.me/sofiakholina"
PORTABLE_CU126 = ("https://github.com/Comfy-Org/ComfyUI/releases/latest/download/"
                  "ComfyUI_windows_portable_nvidia_cu126.7z")
AUTHOR = "Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina"
LEVEL = {"ok": ("Готово", "OK", 92), "action": ("Действие", "Action", 93),
         "error": ("Ошибка", "Error", 91), "step": ("Этап", "Step", 96), "cancel": ("Отмена", "Cancelled", 90)}


def version(value):
    match = re.match(r"^(\d+)\.(\d+)\.(\d+)", value)
    return tuple(map(int, match.groups())) if match else ()


def gib(size):
    return f"{size / 1024**3:.2f} GB"


def download_problem(error):
    if isinstance(error, PermissionError):
        return ("Нет доступа для записи в папку.", "The folder is not writable.")
    if isinstance(error, urllib.error.HTTPError):
        return (f"Не удалось скачать файл: сервер вернул ошибку HTTP {error.code}.", f"Could not download the file: the server returned HTTP {error.code}.")
    if isinstance(error, urllib.error.URLError):
        return ("Не удалось подключиться к источнику скачивания.", "Could not connect to the download source.")
    if "space" in str(error).lower() or getattr(error, "winerror", None) in (39, 112):
        return ("Недостаточно места на диске.", "There is not enough disk space.")
    if isinstance(error, ValueError):
        return ("Файл скачан не полностью или не прошёл проверку целостности.",
                "The file download is incomplete or failed integrity verification.")
    return ("Не удалось прочитать или записать файл. Подробности в диагностическом отчёте.", "Could not read or write the file. See the diagnostic report for details.")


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
        self.report_requested = False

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
            fd, name = tempfile.mkstemp(dir=ROOT, prefix=".3d-texturing-report-")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(report)
                os.replace(name, path)
            finally:
                Path(name).unlink(missing_ok=True)
        except OSError:
            path = Path(tempfile.mkdtemp(prefix="3d-texturing-report-")) / path.name
            path.write_text(report, encoding="utf-8")
        if status != "passed":
            if not self.report_requested:
                self.tell(f"Отправьте мне в Telegram файл diagnostic_report.txt: {CONTACT}",
                          f"Send me the file diagnostic_report.txt on Telegram: {CONTACT}")
            if os.name == "nt" and not self.args.yes:
                self.tell("Папка с файлом откроется автоматически.", "The folder containing the file will open automatically.")
                subprocess.Popen(["explorer.exe", f'/select,"{path}"'])
        elif self.args.command == "check":
            self.tell(f"Если проблема осталась, отправьте мне в Telegram файл diagnostic_report.txt: {CONTACT}",
                      f"If the problem persists, send me the file diagnostic_report.txt on Telegram: {CONTACT}")
            if path.parent == ROOT:
                self.tell("Файл находится в той же папке, что и Check.bat.", "The file is in the same folder as Check.bat.")
            else:
                self.tell("При отправке файла в Telegram вставьте путь ниже в поле «Имя файла».", "When attaching the file in Telegram, paste the path below into the File name field.")
        if status != "passed" or self.args.command == "check":
            self.tell(f"Путь к файлу: {path}", f"File path: {path}")


def recycle(path):
    """Ask the Windows Shell specifically for recycling, without a delete fallback."""
    if os.name != "nt" or ctypes.windll.kernel32.GetDriveTypeW(ctypes.c_wchar_p(path.anchor)) != 3:
        return False

    from uuid import UUID

    def guid(value):
        return ctypes.create_string_buffer(UUID(value).bytes_le)

    def call(obj, slot, result, *arg_types):
        vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        return ctypes.WINFUNCTYPE(result, ctypes.c_void_p, *arg_types)(vtable[slot])

    ole = ctypes.windll.ole32
    hresult = ctypes.c_long
    initialized = ole.CoInitializeEx(None, 2)  # COINIT_APARTMENTTHREADED
    if initialized < 0:
        return False
    operation = ctypes.c_void_p()
    item = ctypes.c_void_p()
    try:
        clsid = guid("3ad05575-8857-4850-9277-11b85bdb8e09")
        iid_operation = guid("947aab5f-0a5c-4c13-b4d6-4bf7836fc9f8")
        iid_item = guid("43826d1e-e718-42ee-bc55-a1e261c37bfe")
        if ole.CoCreateInstance(clsid, None, 1, iid_operation, ctypes.byref(operation)) < 0:
            return False
        if ctypes.windll.shell32.SHCreateItemFromParsingName(
                ctypes.c_wchar_p(str(path)), None, iid_item, ctypes.byref(item)) < 0:
            return False
        flags = 0x00080000 | 0x00004000 | 0x00000040  # recycle, warn, allow undo
        aborted = ctypes.c_int()
        return (
            call(operation, 5, hresult, ctypes.c_uint)(operation, flags) >= 0

            and call(operation, 18, hresult, ctypes.c_void_p, ctypes.c_void_p)(operation, item, None) >= 0
            and call(operation, 21, hresult)(operation) >= 0
            and call(operation, 22, hresult, ctypes.POINTER(ctypes.c_int))(operation, ctypes.byref(aborted)) >= 0
            and not aborted.value and not path.exists()
        )
    finally:
        for obj in (item, operation):
            if obj.value:
                call(obj, 2, ctypes.c_ulong)(obj)  # IUnknown::Release
        ole.CoUninitialize()


class Setup:
    def __init__(self, args, console, manifest):
        self.args, self.ui, self.man = args, console, manifest
        self.comfy = args.comfy
        self.instance = None
        self.graphs = {}
        self.previous_e04_routes = set()
        self.state = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "SofiaKholina" / "3D-Texturing"

    def bind(self, previous=None):
        while True:
            running = runtime.processes()
            self.ui.record(f"Processes: {[(p.pid, p.root, p.python) for p in running]}")
            instance = None
            if len(running) == 1:
                proc = running[0]
                if proc.root == runtime.canonical(self.comfy) and proc.python == runtime.canonical(sys.executable):
                    instance = runtime.inspect(proc, self.args.port)
            if instance and (not previous or (instance.key == previous.key and
                             (instance.process.pid, instance.process.born) !=
                             (previous.process.pid, previous.process.born))):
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

    def reopen(self, previous):
        if not self.args.yes and not self.ui.wait(
                "Снова откройте тот же ComfyUI.\nДождитесь его полной загрузки и нажмите здесь Enter.\nДля выхода из установщика введите 0.",
                "Reopen the same ComfyUI installation.\nWait for it to finish loading, then press Enter here.\nEnter 0 to exit the installer."):
            return False
        return self.bind(previous)

    def guard(self):
        if runtime.processes():
            raise RuntimeError("ComfyUI is still running or restarted before a write")
        return True

    def close(self, dedicated):
        if not dedicated:
            self.ui.tell("Если вы редактировали workflow, сохраните изменения.",
                         "If you edited a workflow, save your changes.")
        while self.ui.wait("Закройте ComfyUI и нажмите здесь Enter. Для выхода из установщика введите 0.",
                           "Close ComfyUI and press Enter here. Enter 0 to exit the installer."):
            try:
                return self.guard()
            except RuntimeError:
                self.ui.tell("ComfyUI ещё работает. Необходимо полностью закрыть его.", "ComfyUI is still running. It needs to be closed completely.", "action", "E02")
        return False

    def workflows(self):
        return Path(self.instance.user) / "default" / "workflows"

    def known(self):
        return list(dict.fromkeys(name for group in self.man["groups"] for name in group["workflows"]))

    def select(self, check):
        return self.known()

    def relevant(self, group, selected):
        return [item for item in self.man[group] if set(item["workflows"]) & set(selected)]

    def dedicated(self):
        i = self.instance
        if (not runtime.private_destination(i.base, i.user) or not runtime.private_destination(i.base, sys.prefix)
                or sys.prefix == sys.base_prefix or len(i.folders["custom_nodes"]) != 1):
            return False
        config = Path(sys.prefix) / "pyvenv.cfg"
        if not config.is_file() or not re.search(r"(?im)^\s*include-system-site-packages\s*=\s*false\s*$",
                                                config.read_text(encoding="utf-8")):
            return False
        root = Path(i.user)
        if (root / "sofiakholina_install.json").exists():
            return False
        for parent in map(Path, i.folders["custom_nodes"]):
            if parent.is_dir():
                for path in parent.iterdir():
                    if path.name in ("__pycache__", "example_node.py.example"):
                        continue
                    own = self.journal.owned(path, "node")
                    if not own or files.tree(path) != own["snapshot"]:
                        return False
        for path in root.rglob("*.json"):
            if path.name == "comfy.settings.json":
                continue
            own = self.journal.owned(path, "workflow")
            if not own or files.signature(path) != own["snapshot"]:
                return False
        return True


    def isolation(self, *, e04_route=None):
        if e04_route == "portable-cu126":
            self.ui.tell(
                "Установленная версия PyTorch не поддерживает вашу видеокарту.\n\n"
                "Рекомендуется использовать специальную версию ComfyUI для старых видеокарт NVIDIA.\n\n"
                f"1. Скачайте ComfyUI Portable с CUDA 12.6:\n   {PORTABLE_CU126}\n"
                "2. Распакуйте архив в отдельную папку.\n"
                "3. Закройте текущий ComfyUI.\n"
                "4. Запустите run_nvidia_gpu.bat из новой папки.\n"
                "5. Снова запустите Install.bat.\n\n"
                "Удалять текущий ComfyUI не нужно.",
                "The installed version of PyTorch does not support your graphics card.\n\n"
                "We recommend using a special version of ComfyUI for older NVIDIA graphics cards.\n\n"
                f"1. Download ComfyUI Portable with CUDA 12.6:\n   {PORTABLE_CU126}\n"
                "2. Extract the archive to a separate folder.\n"
                "3. Close your current ComfyUI.\n"
                "4. Run run_nvidia_gpu.bat from the new folder.\n"
                "5. Run Install.bat again.\n\n"
                "You do not need to remove your current ComfyUI installation.", "action", "E04")
        elif self.args.kind == "comfy-desktop":
            self.ui.tell("Чтобы не нарушить работу ваших других workflow, рекомендуется создать отдельную установку в Comfy Desktop.\n\nВыберите NVIDIA. Название установки — например, 3D-Texturing.\n\nПереустанавливать Comfy Desktop не нужно. Потребуется дополнительное место на диске. Уже имеющиеся модели можно использовать из общей папки.",
                         "To keep your other workflows working, we recommend creating a separate installation in Comfy Desktop.\n\nSelect NVIDIA. You can name the installation 3D-Texturing, for example.\n\nYou do not need to reinstall Comfy Desktop. Allow extra disk space. Existing models can be used from the shared models folder.",
                         "action")
        else:
            self.ui.tell("Чтобы сохранить ваш рабочий ComfyUI:\n\n1. Скачайте NVIDIA Portable:\n   https://github.com/Comfy-Org/ComfyUI/releases\n2. Распакуйте его в отдельную папку.\n3. Запустите run_nvidia_gpu.bat.",
                         "To keep your existing ComfyUI installation:\n\n1. Download NVIDIA Portable:\n   https://github.com/Comfy-Org/ComfyUI/releases\n2. Extract it to a separate folder.\n3. Run run_nvidia_gpu.bat.", "action")
        if self.ui.confirm("isolated_install", "Продолжить установку workflow в отдельном ComfyUI при следующем запуске?",
                           "Continue installing workflows in a separate ComfyUI installation the next time you run the installer?"):
            ticket = self.state / "awaiting-separate-instance"
            details = ticket.with_suffix(".e04")
            identity = self.instance_id()
            # Preserve the identity-only marker used by earlier installer versions.
            if e04_route:
                pending = details.with_suffix(".e04-pending")
                routes = sorted(self.previous_e04_routes | {e04_route})
                pending.write_text("\n".join([identity, *routes]), encoding="ascii")
                os.replace(pending, details)
            else:
                details.unlink(missing_ok=True)
            temp = ticket.with_suffix(".pending")
            temp.write_text(identity, encoding="ascii")
            os.replace(temp, ticket)
        if e04_route != "portable-cu126":
            self.ui.tell("Если решили перейти на отдельную установку, закройте прежний ComfyUI, откройте новый ComfyUI и снова запустите этот установщик.",
                         "If you decide to switch to a separate installation, close the old ComfyUI, open the new one, and run this installer again.")

    def instance_id(self):
        process = self.instance.process
        identity = [process.root, process.python, self.instance.base]
        return hashlib.sha256(json.dumps(identity).encode("utf-8")).hexdigest()

    def verify_separate_instance(self):
        self.previous_e04_routes.clear()
        ticket = self.state / "awaiting-separate-instance"
        if not ticket.is_file():
            return True
        origin = ticket.read_text(encoding="ascii")
        details = ticket.with_suffix(".e04")
        if origin == self.instance_id():
            self.ui.tell("Сейчас открыт прежний ComfyUI. Для продолжения с отдельной установкой закройте его и откройте новый ComfyUI.",
                         "The previous ComfyUI installation is open. To continue with a separate installation, close it and open the new ComfyUI.",
                         "action", "E02")
            if not self.ui.confirm("cancel_isolation", "Отменить переход к отдельной установке и продолжить с прежним ComfyUI?",
                                   "Cancel the switch to a separate installation and continue with the previous ComfyUI?"):
                return False
        elif details.is_file():
            recorded_origin, _, history = details.read_text(encoding="ascii", errors="replace").partition("\n")
            routes = set(history.splitlines())
            if recorded_origin == origin and routes and routes <= {"desktop", "portable-cu126"}:
                self.previous_e04_routes.update(routes)
                self.ui.record(f"Checking a different instance after E04 guidance: {sorted(routes)}")
                return True
        ticket.unlink()
        details.unlink(missing_ok=True)
        return True

    def environment(self, selected, repair=True):
        instance = self.instance
        system = instance.stats["system"]
        v = version(str(system["comfyui_version"]))
        self.ui.record(f"ComfyUI system: { {k: system.get(k) for k in ('os','ram_total','ram_free','python_version','pytorch_version','comfyui_version')} }")
        self.ui.record(f"Disk free at base: {shutil.disk_usage(instance.base).free}")
        minimum = self.man["comfyui_min"]
        if v < version(minimum):
            self.ui.tell(f"Для этого workflow необходим ComfyUI версии {minimum} или новее.\nОбновите ComfyUI.",
                         f"This workflow requires ComfyUI {minimum} or later.\nUpdate ComfyUI.", "error", "E03")
            if self.args.kind == "portable":
                self.ui.tell("В папке Portable запустите update\\update_comfyui_stable.bat.",
                             "In the Portable folder, run update\\update_comfyui_stable.bat.")
            elif self.args.kind.startswith("comfy-desktop"):
                self.ui.tell("Установите обновление через Comfy Desktop.", "Install the update through Comfy Desktop.")
            if self.ui.wait("После обновления ComfyUI нажмите здесь Enter. Для выхода из установщика введите 0.",
                            "After updating ComfyUI, press Enter here. Enter 0 to exit the installer."):
                return self.bind(instance) and self.environment(selected, repair)
            return False
        if v > version(self.man["comfyui_tested"]):
            self.ui.tell("У вас более новая версия ComfyUI.\nПроверяем совместимость workflow.",
                         "Your ComfyUI version is newer than the tested version.\nChecking workflow compatibility.", "step")
        hardware = gpu.adapters()
        try:
            result = gpu.probe(instance)
        except (OSError, subprocess.TimeoutExpired) as error:
            result = {"error": str(error)}
        device = instance.device.get("type")
        forced = "--cpu" in instance.process.args
        self.ui.record(f"Adapters: {hardware}; ComfyUI device: {instance.device}; Torch probe: {result}")
        if device == "cuda" and not forced and result.get("ok") and result.get("matches_server") and result.get("cuda"):
            if self.previous_e04_routes:
                ticket = self.state / "awaiting-separate-instance"
                ticket.unlink(missing_ok=True)
                ticket.with_suffix(".e04").unlink(missing_ok=True)
                self.previous_e04_routes.clear()
            for name in selected:
                limit = self.man["recommended_vram_gib"][name]
                if result["vram"] < (limit - 0.05) * 1024**3:
                    self.ui.tell(f"Для {Path(name).stem} рекомендуется {limit} GB видеопамяти.\n"
                                 f"У вашей видеокарты — {gib(result['vram'])}.\n\n"
                                 "Установка продолжится, но при генерации возможна нехватка видеопамяти.",
                                 f"{Path(name).stem} recommends {limit} GB of video memory.\n"
                                 f"Your graphics card has {gib(result['vram'])}.\n\n"
                                 "Installation will continue, but generation may run out of video memory.", "action")
            detail = f"{result.get('name', instance.device.get('name'))} ({gib(result['vram'])})"
            self.ui.tell(f"Видеокарта: {detail}.\nПроверка совместимости пройдена.", f"Graphics card: {detail}.\nGPU compatibility check passed.", "ok")
            return True
        cpu_only = device == "cpu" and result.get("torch", "").endswith("+cpu")
        if forced:
            self.ui.record("E04 guidance: restart ComfyUI without --cpu")
            self.ui.tell("ComfyUI использует процессор (CPU), а не видеокарту. Если у вас есть подходящая NVIDIA, запустите ComfyUI с поддержкой NVIDIA (без --cpu).",
                         "ComfyUI is using the CPU instead of the graphics card. If you have a supported NVIDIA GPU, start ComfyUI with NVIDIA support (without --cpu).",
                         "action", "E04")
        elif cpu_only:
            self.ui.tell("Установлена версия PyTorch для процессора (CPU). Для этого workflow нужна совместимая видеокарта.",
                         "The CPU-only version of PyTorch is installed. This workflow needs a compatible graphics card.", "action", "E04")
        if not hardware["nvidia"] and repair:
            self.ui.record("E04 guidance: no NVIDIA adapter detected")
            self.ui.tell("В этом окружении не найдена видеокарта NVIDIA. Можно арендовать подходящую видеокарту или проверить, доступны ли нужные ноды и модели в Comfy Cloud: https://cloud.comfy.org",
                         "No NVIDIA GPU was found in this environment. You can rent a suitable GPU or check whether the required nodes and models are available in Comfy Cloud: https://cloud.comfy.org",
                         "action", None if forced or cpu_only else "E04")
            return False
        if forced:
            return False

        capability = gpu.selected_capability(hardware, instance, result)
        pascal_mismatch = capability == "6.1" and not result.get("ok") and (
            "no kernel image" in result.get("error", "").lower())
        if capability is None and device == "cuda":
            self.ui.record("E04: selected NVIDIA GPU identity could not be confirmed")
        if pascal_mismatch:
            self.ui.record("E04: PyTorch CUDA kernel is incompatible with the confirmed NVIDIA sm_61 GPU")

        candidate = None
        if repair:
            table = json.loads((TOOLS / "torch_compatibility.json").read_text(encoding="utf-8"))
            candidate = gpu.repair_candidate(table, hardware, instance, result, v, record=self.ui.record)
        else:
            self.ui.record("E04: automatic repair and switching are disabled for the repeat check")
        if candidate and self.args.kind != "comfy-desktop":
            self.ui.record(f"PyTorch repair unavailable in the selected environment type: {self.args.kind}")
            candidate = None
        if candidate and not self.dedicated():
            self.ui.record("PyTorch repair unavailable: the current Desktop installation is not safe to modify")
            if "desktop" not in self.previous_e04_routes:
                self.ui.record("E04 guidance: separate Comfy Desktop")
                self.ui.tell("Установщик не может безопасно исправить PyTorch в текущем ComfyUI.",
                             "The installer cannot safely repair PyTorch in the current ComfyUI installation.",
                             "action", None if cpu_only else "E04")
                self.isolation(e04_route="desktop")
                return False
            self.ui.record("E04: a separate Desktop was already recommended")
            candidate = None
        if not candidate:
            # An embedded installation may also have been selected via a manual path.
            portable = self.args.kind == "portable" or Path(sys.prefix).name.casefold() == "python_embeded"
            already_cu126 = portable and (result.get("cuda") == "12.6" or
                                          str(system.get("pytorch_version", "")).endswith("+cu126"))
            if already_cu126:
                self.ui.record("E04: the selected Portable already uses CUDA 12.6")
            elif "portable-cu126" in self.previous_e04_routes:
                self.ui.record("E04: Portable CUDA 12.6 was already recommended")
            if (repair and pascal_mismatch and sysconfig.get_platform() == "win-amd64"
                    and not already_cu126 and "portable-cu126" not in self.previous_e04_routes):
                self.ui.record("E04 guidance: official ComfyUI Portable CUDA 12.6")
                self.isolation(e04_route="portable-cu126")
            else:
                self.ui.record("E04 guidance: diagnostic report")
                if not cpu_only:
                    self.ui.tell("Установщик не может автоматически исправить проблему с PyTorch в вашей конфигурации.\n\n"
                                 f"Пришлите файл diagnostic_report.txt автору workflow в Telegram: {CONTACT}",
                                 "The installer cannot automatically fix the PyTorch issue in your configuration.\n\n"
                                 f"Send the diagnostic_report.txt file to the workflow author on Telegram: {CONTACT}", "action", "E04")
                    self.ui.report_requested = True
            return False
        if not cpu_only:
            self.ui.tell("Проверка PyTorch на выбранной видеокарте не пройдена.",
                         "PyTorch failed the check on the selected graphics card.", "action", "E04")
        self.ui.record(f"E04 guidance: repair PyTorch in place; candidate: {candidate}")
        if not self.ui.confirm("repair_torch", "Для работы workflow необходимо проверить и установить совместимую версию PyTorch.\nПотребуется несколько GB на диске. При сбое может потребоваться создать эту отдельную установку заново.\n\nВыполнить проверку и замену PyTorch?",
                               "To run the workflows, a compatible PyTorch version needs to be checked and installed.\nThis requires several GB of disk space. If it fails, you may need to recreate this separate installation.\n\nCheck and replace PyTorch?"):
            return False
        if not self.close(True):
            return False
        try:
            outcome = gpu.repair(instance.process.root, candidate, self.guard, self.ui.record)
        except (OSError, ValueError, RuntimeError, subprocess.TimeoutExpired) as error:
            self.ui.record(f"PyTorch repair error: {error}")
            outcome = "exception"
        if outcome != "restart":
            self.ui.record(f"Repair stopped at: {outcome}")
            self.ui.tell("Не удалось завершить исправление PyTorch. Если установка пакетов уже началась, восстановите эту отдельную установку или создайте её заново.\nПодробности в диагностическом отчёте.",
                         "Could not finish repairing PyTorch. If package installation had already started, restore or recreate this separate installation.\nSee the diagnostic report for details.", "error", "E05")
            return False
        return self.reopen(instance) and self.environment(selected, repair=False)

    def schemas(self):
        instance = self.instance
        verified = runtime.selected_server(self, self.args.port)
        if (not verified or verified.key != instance.key or verified.process != instance.process
                or (verified.host, verified.port) != (instance.host, instance.port)):
            raise RuntimeError("Selected process or listener changed during diagnostics")
        info = instance.api("/api/object_info", timeout=45)
        if (instance.host, instance.port) not in set(runtime.listening_ports(instance.process.pid)):
            raise RuntimeError("Listener changed during schema diagnostics")
        return info

    def check_graph(self, name, schemas, installed=False):
        graph = self.graphs[name]
        path = self.workflows() / name
        if installed and path.is_file():
            try:
                graph = json.loads(path.read_text(encoding="utf-8-sig"))
                if not isinstance(graph.get("nodes"), list):
                    raise ValueError("Expected workflow nodes")
            except (OSError, ValueError, AttributeError) as error:
                self.ui.record(f"{path}: {error}")
                return [("JSON", "invalid", "")]
        return files.workflow_issues(graph, schemas, [m["name"] for m in self.relevant("models", [name])])

    def graph_message(self, name, issue, missing_models=()):
        kind, change, param = issue
        messages = {"output": ("несовместимый выход", "incompatible output"), "invalid": ("файл workflow не читается", "workflow file cannot be read"),
                    "node": ("нода отсутствует или не загрузилась", "node is missing or failed to load"), "type": ("несовместимый тип входа", "incompatible input type"),
                    "input": ("отсутствует вход", "input missing"), "new": ("новый обязательный вход", "new required input"),
                    "model": ("модель отсутствует в списке ноды", "model missing from node options")}
        ru, en = messages[change]
        code = "E06" if kind in self.man["custom_classes"] else "E07"
        if code == "E07" and change == "model" and param in missing_models:
            self.ui.record(f"{code}: {name} / {kind}: {en} {param}")
        else:
            self.ui.tell(f"{name} / {kind}: {ru} {param}", f"{name} / {kind}: {en} {param}", "action", code)

    def verify(self, selected, schemas):
        ready = True
        pack_ok = st_s_tools.Pack(self).ready(schemas)
        reported_missing = set()
        for name in selected:
            correct = (self.workflows() / name).is_file()
            if not correct:
                self.ui.tell(f"{name}: файл workflow отсутствует. Запустите Install.bat из папки с Check.bat.",
                             f"{name}: the workflow file is missing. Run Install.bat from the folder containing Check.bat.", "action", "E07")
            issues = self.check_graph(name, schemas, installed=True)
            correct &= not issues
            for node in self.relevant("nodes", [name]):
                found, conflicts = files.node_locations(self.instance, node)
                self.ui.record(f"{node['name']} pin={node['ref']}; found={found}; conflicts={conflicts}")
                node_ok = pack_ok if node["folder"] == "s_tools" else not (len(found) != 1 or conflicts or self.shadowed(node, found, schemas) or not self.pinned(node, found[0]) or deps.missing(node["pip"]))
                if not node_ok:
                    self.ui.tell(f"{name}: проблема с пакетом нод {node['name']}. Подробности в диагностическом отчёте.",
                                 f"{name}: there is a problem with the {node['name']} node pack. See the diagnostic report for details.", "action", "E06")
                    correct = False
            missing_models = set()
            for model in self.relevant("models", [name]):
                status, path = files.available_model(self.instance, model, self.journal)
                self.ui.record(f"{name}: {model['name']} {status} at {path}")
                if status != "ok":
                    correct = False
                    if status == "missing":
                        missing_models.add(model["name"])
                        model_key = (model["folder"], model["name"])
                        if model_key in reported_missing:
                            self.ui.record(f"E08: {name}: check model {model['name']}.")
                            continue
                        reported_missing.add(model_key)
                    self.ui.tell(f"{name}: проверьте модель {model['name']}.",
                                 f"{name}: check model {model['name']}.", "action", "E08")
            for issue in issues:
                self.graph_message(name, issue, missing_models)
            if correct:
                self.ui.tell(name, name, "ok")
            ready &= correct
        return ready

    @staticmethod
    def pinned(node, path):
        root = Path(path)
        return all((root / f).is_file() and files.digest(root / f) == sha
                   for f, sha in node["sources"].items())

    @staticmethod
    def shadowed(node, found, schemas):
        owners = {"custom_nodes." + Path(path).name.casefold() for path in found}
        for kind in node["custom_classes"]:
            module = schemas.get(kind, {}).get("python_module")
            if module and module.casefold() not in owners:
                return True
        return False

    def locations(self, node):
        found, conflicts = files.node_locations(self.instance, node)
        target = Path(self.instance.base) / "custom_nodes" / node["folder"]
        key = runtime.canonical(target)
        if not found and conflicts == [key] and target.is_dir() and self.journal.owned(target, "node"):
            return [key], []
        return found, conflicts

    def node_plan(self, selected, schemas):
        changes = []
        for node in self.relevant("nodes", selected):
            if node["folder"] == "s_tools":
                continue
            found, conflicts = self.locations(node)
            if self.shadowed(node, found, schemas):
                self.ui.tell(f"Конфликт классов {node['name']}. Перезапустите ComfyUI или выберите отдельный экземпляр.",
                             f"Conflicting classes for {node['name']}. Restart ComfyUI or choose a separate installation.", "error", "E06")
                return None
            if len(found) == 1 and not conflicts and self.pinned(node, found[0]):
                self.journal.data["used_nodes"][node["name"]] = found[0]
                continue
            target = Path(self.instance.base) / "custom_nodes" / node["folder"]
            current = files.tree(target) if found and found == [runtime.canonical(target)] else None
            owned = self.journal.owned(target, "node")
            repair = owned and current is not None and current.items() <= owned["snapshot"].items()
            if conflicts or len(found) > 1 or (found and (
                    self.journal.possibly_shared(target) or not repair)):
                self.ui.record(f"{node['name']}: {found}; {conflicts}")
                self.ui.tell(f"Не удалось безопасно заменить {node['name']}. Используйте отдельный экземпляр ComfyUI.",
                             f"Cannot safely replace {node['name']}. Use a separate ComfyUI installation.", "error", "E06")
                return None
            if found and not self.ui.confirm("replace_nodes",
                                             f"Сделать резервную копию и установить проверенную версию {node['name']}?",
                                             f"Back up and install the tested version of {node['name']}?"):
                return None
            changes.append((node, target, current))
        return changes

    def install_node(self, node, target, current):
        self.guard()
        if not runtime.private_destination(self.instance.base, target) or deps.missing(node["pip"]):
            raise ValueError("Node destination or dependency change is outside the allowed scope")
        target.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=target.parent, prefix=".3d-texturing-node-") as temp:
            temp = Path(temp)
            archive = temp / "node.zip"
            url = node["url"]
            with urllib.request.urlopen(url, timeout=45) as response:
                data = response.read((32 << 20) + 1)
            if len(data) > (32 << 20):
                raise ValueError("Node archive exceeds 32 MB")
            archive.write_bytes(data)
            if files.digest(archive) != node["sha256"]:
                raise ValueError("Node ZIP SHA-256 differs from the pinned archive")
            source = files.extract_node(archive, temp / "unpacked", node)
            snapshot = files.tree(source)
            self.guard()
            found, conflicts = self.locations(node)
            if conflicts or found != ([runtime.canonical(target)] if current is not None else []):
                raise ValueError("Node locations changed")
            backup = None
            if current is not None:
                if files.tree(target) != current:
                    raise ValueError("Node files changed after confirmation")
                root = Path(self.instance.base) / "sofiakholina_backup"
                if not runtime.private_destination(self.instance.base, root):
                    raise ValueError("Backup destination is outside ComfyUI")
                root.mkdir(exist_ok=True)
                backup = Path(tempfile.mkdtemp(dir=root, prefix=node["folder"] + "-")) / target.name
                os.rename(target, backup)
                self.ui.record(f"Node backup: {backup}")
            try:
                os.rename(source, target)
            except OSError:
                if backup and not target.exists():
                    os.rename(backup, target)
                raise
            self.journal.data["used_nodes"][node["name"]] = str(target)
            if current is not None and not self.journal.owned(target, "node"):
                self.journal.save()
            else:
                self.journal.claim(target, "node", snapshot)


    def apply(self, selected, schemas, check):
        allowed = []
        for name in selected:
            issues = [item for item in self.check_graph(name, schemas)
                      if item[0] not in self.man["custom_classes"] and item[1] != "model"]
            if issues:
                for issue in issues:
                    self.graph_message(name, issue)
            else:
                allowed.append(name)
        if allowed != selected:
            return 2
        if not check:
            self.journal.data.update(selected=selected, version=self.man["version"])
        nodes = self.node_plan(selected, schemas)
        if nodes is None:
            return 2
        missing = deps.missing([spec for n in self.man["nodes"] for spec in n["pip"]])
        if missing:
            names = ", ".join(missing)
            self.ui.tell("Необходимо установить дополнительные библиотеки Python. Установщик сделает это автоматически.\n" + names,
                         "Additional Python libraries are required. The installer will install them automatically.\n" + names, "action")
        pack = st_s_tools.Pack(self)
        pack_plan = pack.plan(schemas)
        if pack_plan and pack_plan[1] is None:
            self.ui.tell("Необходимо установить пакет нод: s_tools", "Node pack to install: s_tools", "action")
        for node, dest, _ in nodes:
            self.ui.tell(f"Необходимо установить пакет нод: {node['name']}\nПапка: {dest}", f"Node pack to install: {node['name']}\nFolder: {dest}", "action")
        models = []
        for model in self.relevant("models", selected):
            status, target = files.available_model(self.instance, model, self.journal)
            if status == "ok":
                self.journal.data["used_models"][model["name"]] = str(target)
            elif status == "missing":
                self.ui.tell(f"Требуется {model['name']} ({gib(model['size'])}) → {target}",
                             f"Required {model['name']} ({gib(model['size'])}) → {target}", "action")
                models.append((model, target))
            else:
                self.ui.tell(f"Модель {model['name']} не прошла проверку. Проверьте файл и путь к нему: {target}",
                             f"Model {model['name']} did not pass verification. Check the file and its path: {target}", "action", "E08")
        if models and not self.ui.confirm("models", "Скачать недостающие модели?",
                                          "Download missing models?", default_yes=True):
            models = []
            self.ui.tell("Для загрузки моделей снова запустите Install.bat или Check.bat из той же папки.",
                         "Run Install.bat or Check.bat again from the same folder to download the models.")
        workflows = []
        had_conflicts = False
        if not check:
            for name in selected:
                path = self.workflows() / name
                reference = ROOT / "workflows" / name
                if not path.exists() and not path.is_symlink():
                    workflows.append((name, path, reference))
                elif path.is_file() and files.digest(path) == files.digest(reference):
                    if name not in self.journal.data["installed"]:
                        self.journal.data["installed"].append(name)
                else:
                    had_conflicts = True
                    self.ui.tell(f"Workflow с таким именем уже существует: {name}.\nВаш файл оставлен без изменений.\n\nПереименуйте его в списке Workflows в ComfyUI и снова запустите Install.bat.",
                                 f"A workflow with this name already exists: {name}.\nYour file has been left unchanged.\n\nRename it in the ComfyUI Workflows list and run Install.bat again.", "action", "E09")
        self.journal.save()
        if not (nodes or models or workflows or missing or pack_plan):
            return 0 if self.verify(selected, schemas) and not had_conflicts else 2
        pack_confirmed = pack_plan and pack_plan[1] is not None
        if check and (nodes or models or workflows or missing or not pack_confirmed) and not self.ui.confirm(
                "repair_files", "Выполнить перечисленные исправления?", "Apply the listed fixes?"):
            return 2
        previous = self.instance
        if pack_plan:
            closed = False
            try:
                with pack.stage() as source:
                    if not self.close(self.dedicated()):
                        return 3
                    closed = True
                    pack.install(pack_plan, source)
            except (OSError, ValueError, RuntimeError) as error:
                self.ui.record(f"s_tools: {error}")
                self.ui.tell("Не удалось обновить s_tools. Проверьте отчёт и снова запустите Check.bat.",
                             "Could not update s_tools. Check the report and run Check.bat again.", "error", "E06")
                if closed:
                    self.reopen(previous)
                return 2
        elif not self.close(self.dedicated()):
            return 3
        if missing:
            with tempfile.TemporaryDirectory() as temp:
                work = Path(temp)
                plan = deps.stage(previous, missing, work, self.ui.record)
                self.ui.tell("Устанавливаем необходимые библиотеки Python. Не закрывайте это окно.",
                             "Installing the required Python libraries. Do not close this window.", "action")
                deps.install(previous, plan, work, self.guard, self.ui.record)
                if deps.missing(missing):
                    raise ValueError("Missing Python packages after installation")
                self.ui.tell("Необходимые библиотеки установлены.",
                             "The required libraries have been installed.", "ok")
        errors = had_conflicts
        for node, path, current in nodes:
            try:
                self.install_node(node, path, current)
            except (OSError, ValueError) as error:
                self.ui.record(f"{node['name']}: {error}")
                self.ui.tell(f"Не удалось установить пакет нод {node['name']}.\nПодробности в диагностическом отчёте.",
                             f"Could not install the {node['name']} node pack.\nSee the diagnostic report for details.", "error", "E06")
                errors = True
        for model, path in models:
            try:
                files.download_model(model, path, self.journal, self.guard,
                                     lambda done, total: print(f"  {gib(done)} / {gib(total)}", flush=True))
            except (OSError, ValueError, EOFError) as error:
                self.ui.record(f"{model['name']}: {error}")
                ru, en = download_problem(error)
                self.ui.tell(f"{model['name']}: {ru} Источник: {model['urls'][0]}",
                             f"{model['name']}: {en} Source: {model['urls'][0]}", "error", "E08")
                errors = True
        for name, path, ref in workflows:
            self.guard()
            if not runtime.private_destination(previous.base, path):
                raise ValueError("Workflow path is outside the selected installation")
            files.publish_bytes(path, ref.read_bytes())
            if name not in self.journal.data["installed"]:
                self.journal.data["installed"].append(name)
            self.journal.claim(path, "workflow", files.signature(path))
        if not self.reopen(previous):
            return 2
        if pack_plan and not st_s_tools.Pack(self).settle(self.schemas()):
            return 2
        environment_ok = self.environment(selected, repair=False)
        files_ok = self.verify(selected, self.schemas())
        return 0 if environment_ok and files_ok and not errors else 2

    def removable(self, kind, path, snapshot):
        i = self.instance
        if not path.exists() or not runtime.private_destination(i.base, path) or files.linked(path):
            return False
        if kind == "workflow":
            return (path.parent == self.workflows() and path.name.casefold() in {name.casefold() for name in self.known()}
                    and files.signature(path) == snapshot)
        if self.journal.possibly_shared(path):
            return False
        if kind == "node":
            return (path.parent == Path(i.base) / "custom_nodes" and
                    path.name in {item["folder"] for item in self.man["nodes"]} and files.tree(path) == snapshot)
        if kind == "model":
            return any(path == Path(i.base) / "models" / m["folder"] / m["name"]
                       and [runtime.canonical(path.parent)] == i.folders.get(m["folder"])
                       for m in self.man["models"]) and files.signature(path) == snapshot
        return False

    def uninstall(self):
        owned = self.journal.data["files"]
        if not owned:
            self.ui.tell("Не найдено файлов, которые установщик может безопасно удалить. Ваши файлы оставлены без изменений.", "No files were found that the installer can safely remove. Your files have been left unchanged.")
            return 0
        dedicated = self.dedicated()
        kinds = {"workflow"}
        for kind, ru, en in (("node", "пакеты нод", "node packs"), ("model", "модели", "models")):
            if dedicated and any(item["kind"] == kind for item in owned.values()):
                if self.ui.confirm(f"remove_{kind}s", f"Включить {ru} в список на удаление?",
                                   f"Include {en} in the list of files to remove?"):
                    kinds.add(kind)
        plan = []
        shared_with_generation = False
        for name, item in owned.items():
            path = Path(name)
            generation_use = self.journal.generation_use(path) if path.exists() else False
            shared_with_generation |= generation_use is True
            remove = (generation_use is False and item["kind"] in kinds
                      and self.removable(item["kind"], path, item["snapshot"]))
            plan.append((path, item, remove))
        if shared_with_generation:
            self.ui.tell("Некоторые файлы также используются в 3D-Generation. Они не будут удалены.",
                         "Some files are also used by 3D-Generation. They will not be removed.")
        targets = []
        for path, item, remove in plan:
            if remove:
                self.ui.tell(f"Предлагается переместить в Корзину: {path}", f"Proposed for the Recycle Bin: {path}")
                targets.append((path, item))
            elif path.exists():
                self.ui.tell(f"Не будет удалён: {path}", f"Will be kept: {path}")
        if not targets:
            self.ui.tell("Нет файлов, которые можно безопасно переместить в Корзину.",
                         "There are no files that can safely be moved to the Recycle Bin.")
            return 0
        if not self.ui.confirm("remove_files", "Переместить перечисленные файлы в Корзину?",
                               "Move the listed files to the Recycle Bin?") or not self.close(dedicated):
            return 3
        errors = False
        for path, item in targets:
            self.guard()
            if (self.removable(item["kind"], path, item["snapshot"])
                    and self.journal.generation_use(path) is False and recycle(path)):
                del owned[runtime.canonical(path)]
                if item["kind"] == "workflow":
                    self.journal.data["installed"] = [name for name in self.journal.data["installed"]
                                                      if name.casefold() != path.name.casefold()]
                self.journal.save()
            else:
                errors = True
                self.ui.tell(f"Не удалось безопасно переместить в Корзину. Файл не удалён: {path}", f"Could not safely move to the Recycle Bin. The file was not deleted: {path}", "action", "E09")
        if not errors:
            self.ui.tell("Перечисленные файлы перемещены в Корзину.", "The listed files have been moved to the Recycle Bin.", "ok")
        return 2 if errors else 0

    def run(self):
        if not self.bind():
            if self.args.command != "uninstall" and os.path.lexists(st_s_tools.pending_path(self.state)):
                with files.locked(self.state.parent / "3D-Generation"), files.locked(self.state):
                    st_s_tools.recover_without_api(self)
            return 2
        with files.locked(self.state.parent / "3D-Generation"), files.locked(self.state):
            self.journal = files.Journal(self.state / "instances", self.instance)
            pack = st_s_tools.Pack(self)
            if self.args.command == "uninstall":
                if os.path.lexists(pack.pending):
                    pack.notice("Сначала завершите обновление s_tools через Check.bat.",
                                "Finish the s_tools update with Check.bat first.")
                    return 2
                return self.uninstall()
            if os.path.lexists(pack.pending) and not pack.settle(self.schemas()):
                return 2
            if not self.verify_separate_instance():
                return 2
            check = self.args.command == "check"
            selected = self.select(check)
            if not selected:
                return 3
            self.graphs = {name: json.loads((ROOT / "workflows" / name).read_text(encoding="utf-8"))
                           for name in selected}
            if not self.environment(selected):
                if check and runtime.selected_server(self, self.args.port):
                    self.verify(selected, self.schemas())
                return 2
            schemas = self.schemas()
            if check and not pack.update_available(schemas) and self.verify(selected, schemas):
                self.journal.save()
                return 0
            return self.apply(selected, schemas, check)


def args_for(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["install", "check", "uninstall"])
    parser.add_argument("--comfy", required=True)
    parser.add_argument("--base")
    parser.add_argument("--kind", default="manual")
    parser.add_argument("--extra-yaml", action="append")
    parser.add_argument("--lang", choices=("ru", "en"), default="en")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--set", action="append", default=[])
    parser.add_argument("--port", action="append", type=int)
    parser.add_argument("--no-pause", action="store_true")
    args = parser.parse_args(argv)
    args.answers = {}
    for entry in args.set:
        key, separator, value = entry.partition("=")
        if separator and value.lower() in ("y", "n"):
            args.answers[key] = value.lower() == "y"
    return args


def update_check(console, man):
    if not console.confirm("check_update", "Проверить, доступна ли новая версия установщика?",
                           "Check if a newer installer version is available?"):
        return True
    try:
        with urllib.request.urlopen(man["update_url"], timeout=6) as response:
            remote = json.loads(response.read(1 << 20))
        if version(remote["version"]) > version(man["version"]):
            console.tell(f"Доступна новая версия установщика: {remote['version']}.\nСкачайте архив: {man['repo_url']}\nCode → Download ZIP. Распакуйте архив и запустите нужный BAT-файл из новой папки.",
                         f"A newer installer version is available: {remote['version']}.\nDownload the archive: {man['repo_url']}\nCode → Download ZIP. Extract the archive and run the required BAT file from the new folder.", "action")
            return console.confirm("continue_update", "Продолжить с текущей версией установщика?", "Continue with the current installer version?")
    except (OSError, ValueError, KeyError, TypeError) as error:
        console.record(f"Update check unavailable: {error}")
    return True


def main():
    if os.name == "nt":
        os.system("")
    args = args_for()
    console = Console(args)
    console.record(f"Mode: {args.command}; OS: {platform.platform()}; Python: {sys.version}, {sys.executable}")
    setup = None
    try:
        manifest = json.loads((TOOLS / "manifest.json").read_text(encoding="utf-8"))
        setup = Setup(args, console, manifest)
        console.record(f"Installer: {manifest['version']}")
        modes = {"install": "Установка", "check": "Проверка", "uninstall": "Удаление"}
        title = f"{manifest['name']}"
        console.tell(f"{modes[args.command]} · {title}", f"{args.command.capitalize()} · {title}", "step")
        result = setup.run() if args.command == "uninstall" or update_check(console, manifest) else 3
    except (KeyboardInterrupt, EOFError):
        result = 3
    except Exception:
        console.record(traceback.format_exc())
        console.tell("Не удалось завершить работу установщика. Подробности в диагностическом отчёте." if args.command != "uninstall" else
                     "Не удалось завершить удаление. Запустите Check.bat из той же папки для проверки.",
                     "The installer could not finish. See the diagnostic report for details." if args.command != "uninstall" else
                     "Could not finish removal. Run Check.bat from the same folder for diagnostics.", "error", "E10")
        result = 1
    status = {0: "passed", 1: "failed", 2: "action required", 3: "cancelled"}[result]
    if result == 0 and args.command != "uninstall":
        console.tell("Все обязательные проверки пройдены. Ошибки при генерации всё ещё возможны.",
                     "All required checks passed. Errors are still possible during generation.", "ok")
        if args.command == "install":
            console.tell(f"В ComfyUI откройте список Workflows.\n\nЕсли возникнут проблемы, при открытом ComfyUI запустите Check.bat. Он находится в той же папке, что и Install.bat.\n\nЕсли вы удалили эту папку, скачайте архив заново: {manifest['repo_url']}\nCode → Download ZIP. Распакуйте архив.",
                         f"In ComfyUI, open the Workflows list.\n\nIf you encounter problems, run Check.bat while ComfyUI is open. It is in the same folder as Install.bat.\n\nIf you deleted that folder, download the archive again: {manifest['repo_url']}\nCode → Download ZIP. Extract the archive.")
    elif result == 2:
        console.tell("Работа не завершена. Выполните указанные выше действия.", "The operation is not complete. Follow the instructions above.", "action")
    elif result == 3:
        console.tell("Работа остановлена.", "Operation stopped.", "cancel")
    if args.command != "uninstall":
        user = setup.instance.user if setup and setup.instance else None
        if user is None and args.base:
            user = Path(args.base) / "user"
        try:
            console.report(status, user)
        except OSError:
            console.tell("Не удалось сохранить или открыть диагностический отчёт.", "Could not save or open the diagnostic report.", "error", "E10")
            result = 1
    return result


if __name__ == "__main__":
    raise SystemExit(main())
