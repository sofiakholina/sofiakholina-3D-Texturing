
# Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina
# SPDX-License-Identifier: GPL-3.0-only
"""Read-only GPU probes and a bounded repair plan for dedicated environments."""

import csv
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from urllib.parse import unquote, urlparse


PROBE = """
import json
r = {}
try:
    import torch
    r.update(torch=torch.__version__, cuda=torch.version.cuda, hip=torch.version.hip)
    if torch.cuda.is_available():
        import sys
        i = int(sys.argv[1])
        p = torch.cuda.get_device_properties(i)
        r.update(name=p.name, vram=p.total_memory, capability=f'{p.major}.{p.minor}',
                 architectures=torch.cuda.get_arch_list(), count=torch.cuda.device_count())
        d = torch.device('cuda', i)
        x = torch.ones((2, 2), dtype=torch.float32, device=d)
        y = x + x
        torch.cuda.synchronize(d)
        if y.sum().item() != 8.0:
            raise RuntimeError('Unexpected FP32 CUDA result')
        r['ok'] = True
except Exception as error:
    r['error'] = str(error)
print(json.dumps(r))
"""


def run(args, timeout=60, **kwargs):
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=timeout, **kwargs)


def adapters():
    details = {"nvidia": [], "windows": []}
    try:
        command = ["nvidia-smi", "--query-gpu=index,uuid,name,memory.total,driver_version,compute_cap",
                   "--format=csv,noheader,nounits"]
        result = run(command, timeout=12)
        if result.returncode == 0:
            keys = ("index", "uuid", "name", "vram_mib", "driver", "capability")
            details["nvidia"] = [dict(zip(keys, row)) for row in
                                 csv.reader(result.stdout.splitlines(), skipinitialspace=True)
                                 if len(row) == len(keys)]
    except (OSError, subprocess.TimeoutExpired):
        pass
    try:
        result = run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command",
                      "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
                      "Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion | ConvertTo-Json -Compress"],
                     timeout=12)
        if result.returncode == 0:
            value = json.loads(result.stdout)
            details["windows"] = value if isinstance(value, list) else [value]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    return details


def probe(instance):
    import psutil

    device = instance.device
    index = device.get("index", 0)
    if not isinstance(index, int) or index < 0:
        index = 0
    selected = psutil.Process(instance.process.pid).environ()
    allowed = ("CUDA_VISIBLE_DEVICES", "CUDA_DEVICE_ORDER", "HIP_VISIBLE_DEVICES",
               "ROCR_VISIBLE_DEVICES", "PYTORCH_NVML_BASED_CUDA_CHECK")
    env = os.environ.copy()
    for name in allowed:
        env.pop(name, None)
        if name in selected:
            env[name] = selected[name]
    result = run([sys.executable, "-I", "-B", "-c", PROBE, str(index)], env=env)
    try:
        data = json.loads(result.stdout.splitlines()[-1])
    except (ValueError, IndexError):
        data = {"error": f"Probe exited with {result.returncode}: {result.stderr[-1000:]}"}
    device_name = device.get("name", "")
    running_torch = instance.stats.get("system", {}).get("pytorch_version")
    same_gpu = (data.get("name") and data["name"].casefold() in device_name.casefold()
                and device.get("vram_total") in (None, data.get("vram")))
    data["matches_server"] = bool(same_gpu and running_torch and data.get("torch") == running_torch)
    return data


def selected_capability(hardware, instance, result=None):
    """Identify a single NVIDIA adapter without assuming CUDA and nvidia-smi order match."""
    gpus = hardware["nvidia"]
    if (len(gpus) != 1 or instance.device.get("type") != "cuda"
            or "--cpu" in instance.process.args or "--directml" in instance.process.args):
        return None
    adapter = gpus[0]
    name = adapter.get("name", "").strip().casefold()
    server_name = re.sub(r"^cuda:\d+\s+", "", instance.device.get("name", ""), flags=re.I)
    server_name = server_name.partition(" : ")[0].strip().casefold()
    capability = adapter.get("capability", "")
    if not name or name != server_name:
        return None
    reported = capability if re.fullmatch(r"\d+\.\d+", capability) else None
    if result is None:
        return reported
    probed = result.get("capability", "")
    if (result.get("matches_server") and result.get("count") == 1
            and result.get("name", "").strip().casefold() == name
            and re.fullmatch(r"\d+\.\d+", probed)
            and reported in (None, probed)):
        return probed
    return None


def repair_candidate(table, hardware, instance, result, version, *, record=None):
    def unavailable(reason):
        if record is not None:
            record(f"PyTorch repair unavailable: {reason}")
        return None

    gpus = hardware["nvidia"]
    if (instance.device.get("type") not in ("cuda", "cpu")
            or "--cpu" in instance.process.args or "--directml" in instance.process.args):
        return unavailable("ComfyUI is not running in an eligible device mode")
    if len(gpus) != 1:
        return unavailable("a single NVIDIA adapter could not be identified")
    if sysconfig.get_config_var("Py_GIL_DISABLED") == 1:
        return unavailable("unsupported Python ABI")
    gpu = gpus[0]
    if instance.device["type"] == "cuda":
        if (not result.get("matches_server") or result.get("count") != 1
                or gpu["capability"] != result.get("capability")):
            return unavailable("GPU identity or probe match with the selected server was not verified")
        error = result.get("error", "").lower()
        if not any(message in error for message in
                   ("no kernel image", "not compatible", "invalid device function")):
            return unavailable("the CUDA probe did not report an eligible compatibility error")
    elif not result.get("torch", "").endswith("+cpu"):
        return unavailable("a CPU-only PyTorch build was not detected")
    if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", gpu["driver"]):
        return unavailable("unknown NVIDIA driver version")
    driver = tuple(map(int, gpu["driver"].split(".")))
    for combo in table["combinations"]:
        if (combo["platform"] == sysconfig.get_platform() and combo["python"] ==
                f"{sys.version_info.major}.{sys.version_info.minor}" and combo["compute_capability"] == gpu["capability"]
                and driver >= tuple(map(int, combo["min_driver"].split(".")))):
            minimum = tuple(map(int, combo["min_comfyui"].split(".")))
            maximum = tuple(map(int, combo["max_comfyui"].split(".")))
            if minimum <= version <= maximum:
                return combo
            if record is not None:
                record(f"PyTorch repair: ComfyUI version {version} outside "
                       f"the approved range {combo['min_comfyui']}–{combo['max_comfyui']}")
    return unavailable("no approved combination for the detected configuration")


def requirements_ok(root, versions, *, dedicated=False):
    """Check ComfyUI requirements and reverse dependencies for the proposed pins."""
    from pip._vendor.packaging.requirements import Requirement
    from pip._vendor.packaging.utils import canonicalize_name

    distributions = {canonicalize_name(d.metadata["Name"]): d for d in metadata.distributions()}
    names = set(versions)
    pending = []
    root = Path(root)
    for file in (root / "requirements.txt", root / "manager_requirements.txt"):
        if file.is_file():
            pending.extend(Requirement(line.split("#", 1)[0].strip())
                           for line in file.read_text(encoding="utf-8").splitlines()
                           if line.split("#", 1)[0].strip())
        elif file.name == "requirements.txt":
            return False
    for dist in distributions.values():
        if canonicalize_name(dist.metadata["Name"]) not in names:
            for line in dist.requires or []:
                req = Requirement(line)
                if ((not req.marker or req.marker.evaluate())
                        and canonicalize_name(req.name) in names
                        and versions[canonicalize_name(req.name)] not in req.specifier):
                    return False
    allowed = {"pip", "wheel", "setuptools", *names}
    for name in names:
        if name in distributions:
            pending.extend(Requirement(line) for line in distributions[name].requires or [])
    visited = set()
    while pending:
        req = pending.pop()
        if req.marker and not req.marker.evaluate():
            continue
        name = canonicalize_name(req.name)
        if req.url:
            return False
        if name in names and versions[name] not in req.specifier:
            return False
        if name in visited:
            continue
        visited.add(name)
        if name in distributions:
            pending.extend(Requirement(line) for line in distributions[name].requires or [])
    if dedicated:
        if set(distributions) - allowed - visited:
            return False
        if any(d.read_text("direct_url.json") for n, d in distributions.items() if n not in names):
            return False
    return True


def verify_plan(plan, combo):
    packages = combo["packages"]
    changes = {}
    for item in plan["install"]:
        meta = item["metadata"]
        name, version = meta["name"].lower(), meta["version"]
        if name in changes or packages.get(name) != version:
            return False
        url = urlparse(item["download_info"]["url"])
        filename = f"{name}-{version}-{combo['abi']}-{combo['abi']}-win_amd64.whl"
        if (url.scheme != "https" or url.hostname not in ("download.pytorch.org", "download-r2.pytorch.org")
                or unquote(url.path).split("/")[-1] != filename
                or not url.path.startswith("/whl/cu118/")):
            return False
        changes[name] = version
    return changes.get("torch") == packages["torch"]


def repair(root, combo, guard, record):
    """Stage official wheels and verify the resolver plan before changing pip state."""
    pip = [sys.executable, "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check", "--no-cache-dir"]

    def call(args, timeout=90):
        result = run(pip + args, timeout=timeout, cwd=temp,
                     env={k: v for k, v in os.environ.items() if not k.startswith("PIP_")} |
                         {"PIP_CONFIG_FILE": os.devnull})
        record(f"pip {args[0]} exit={result.returncode}\n{result.stdout[-2500:]}\n{result.stderr[-2500:]}")
        return result.returncode == 0

    with tempfile.TemporaryDirectory(prefix="3d-texturing-pip-") as temp:
        if any(shutil.disk_usage(directory).free < (10 << 30) for directory in (temp, sys.prefix)):
            return "space"
        if not requirements_ok(root, combo["packages"], dedicated=True) or not call(["check"]):
            return "plan"
        report = str(Path(temp) / "plan.json")
        specs = [f"{name}=={version}" for name, version in combo["packages"].items()]
        if not call(["install", "--dry-run", "--report", report, "--only-binary=:all:",
                     "--index-url", combo["index"], *specs], timeout=900):
            return "plan"
        plan = json.loads(Path(report).read_text(encoding="utf-8"))
        if not verify_plan(plan, combo):
            return "plan"
        staged = []
        for item in plan["install"]:
            name = item["metadata"]["name"].lower()
            url = item["download_info"]["url"]
            hash_value = item["download_info"].get("archive_info", {}).get("hashes", {}).get("sha256", "")
            if not re.fullmatch(r"[0-9a-f]{64}", hash_value):
                return "plan"
            staged.append(f"{name} @ {url.split('#')[0]} --hash=sha256:{hash_value}")
        pins = Path(temp) / "wheels.txt"
        pins.write_text("\n".join(staged), encoding="utf-8")
        if not call(["download", "--no-deps", "--require-hashes", "-d", temp, "-r", str(pins)], timeout=900):
            return "plan"
        wheels = sorted(str(p) for p in Path(temp).glob("*.whl"))
        if len(wheels) != len(staged) or not guard():
            return "plan"
        if not call(["install", "--no-index", "--no-deps", *wheels], timeout=900) or not call(["check"]):
            return "pip"
        return "restart"
