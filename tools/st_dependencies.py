# Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina
# SPDX-License-Identifier: GPL-3.0-only
"""Plan additive wheel installs for the selected ComfyUI interpreter."""

import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import sys
import sysconfig
from urllib.parse import urlsplit

import st_gpu as gpu
from st_instance import canonical, private_destination


def installed_distributions():
    # An embedded interpreter on removable media can see an unchanged directory
    # timestamp after pip adds wheels in a separate process.
    importlib.invalidate_caches()
    return importlib.metadata.distributions()


def inventory():
    from pip._vendor.packaging.utils import canonicalize_name

    return {canonicalize_name(d.metadata["Name"]): d.version
            for d in installed_distributions()}


def missing(requirements):
    from pip._vendor.packaging.requirements import Requirement
    from pip._vendor.packaging.utils import canonicalize_name

    present = inventory()
    needed = []
    for spec in requirements:
        req = Requirement(spec)
        if req.url or req.extras or req.marker:
            raise ValueError(f"Unsupported node requirement: {spec}")
        version = present.get(canonicalize_name(req.name))
        if version is None or version not in req.specifier:
            needed.append(spec)
    return needed


def portable(instance):
    prefix = Path(sys.prefix)
    executable = Path(sys.executable)
    return (sys.prefix == sys.base_prefix and prefix.name.casefold() == "python_embeded"
            and canonical(executable.parent) == canonical(prefix)
            and canonical(Path(instance.process.root).parent) == canonical(prefix.parent)
            and (prefix.parent / "run_nvidia_gpu.bat").is_file())


def private_python(instance):
    from importlib.util import find_spec

    prefix = Path(sys.prefix)
    if sys.prefix == sys.base_prefix:
        if not portable(instance):
            return False
    else:
        cfg = prefix / "pyvenv.cfg"
        if (not private_destination(instance.base, prefix) or not cfg.is_file()
                or not re.search(r"(?im)^\s*include-system-site-packages\s*=\s*false\s*$",
                                 cfg.read_text(encoding="utf-8"))):
            return False
    pip = find_spec("pip")
    sites = (Path(sysconfig.get_path(key)) for key in ("purelib", "platlib"))
    return (pip is not None and pip.origin and private_destination(prefix, pip.origin)
            and all(private_destination(prefix, path) for path in sites)
            and all(private_destination(prefix, d.locate_file(""))
                    for d in installed_distributions()))


def pip_result(args, work, record):
    command = [sys.executable, "-I", "-B", "-m", "pip", "--isolated",
               "--disable-pip-version-check", "--no-cache-dir", *args]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PIP_")}
    result = gpu.run(command, timeout=900, cwd=work, env=env | {"PIP_CONFIG_FILE": os.devnull})
    record(f"pip {args[0]} exit={result.returncode}\n{result.stdout[-4500:]}\n{result.stderr[-4500:]}")
    return result


def pip(args, work, record):
    return pip_result(args, work, record).returncode == 0


def check(instance, work, record):
    result = pip_result(["check"], work, record)
    if result.returncode == 0:
        return True
    # The v0.45.0 official Windows release removes these three preview bundles.
    expected = {f"comfyui-workflow-templates 0.11.105 requires comfyui-workflow-templates-media-{media}, "
                "which is not installed." for media in ("image", "video", "other")}
    lines = set(result.stdout.strip().splitlines())
    marker = Path(instance.process.root) / ".comfy_environment"
    if (result.returncode == 1 and not result.stderr.strip() and lines and lines <= expected
            and instance.stats["system"].get("comfyui_version") == "0.45.0" and portable(instance)
            and marker.is_file() and marker.read_text(encoding="utf-8").strip() == "local-portable"):
        record("pip check: only preview bundles omitted by the stock Portable release are missing.")
        return True
    return False


def stage(instance, requirements, work, record):
    from pip._vendor.packaging.utils import canonicalize_name

    if not private_python(instance):
        raise ValueError("Selected Python is not private to this ComfyUI installation")
    if any(shutil.disk_usage(p).free < (1 << 30) for p in (work, sys.prefix)):
        raise ValueError("Not enough space for the wheel plan")
    before = inventory()
    if not check(instance, work, record):
        raise ValueError("Existing Python dependency conflict")
    constraints = work / "installed.txt"
    constraints.write_text("\n".join(f"{n}=={v}" for n, v in sorted(before.items())), encoding="utf-8")
    report = work / "plan.json"
    if not pip(["install", "--dry-run", "--report", str(report), "--only-binary=:all:",
                "--index-url", "https://pypi.org/simple", "-c", str(constraints), *requirements], work, record):
        raise ValueError("No compatible additive wheel plan")
    pins = []
    seen = set()
    for item in json.loads(report.read_text(encoding="utf-8"))["install"]:
        name = canonicalize_name(item["metadata"]["name"])
        download = item["download_info"]
        url = urlsplit(download["url"])
        sha = download.get("archive_info", {}).get("hashes", {}).get("sha256", "")
        if (name in before or name in seen or name in {"torch", "torchvision", "torchaudio", "triton", "pytorch-triton"}
                or url.scheme != "https" or url.netloc != "files.pythonhosted.org"
                or not url.path.endswith(".whl") or not re.fullmatch(r"[0-9a-f]{64}", sha)):
            raise ValueError(f"Unexpected wheel in Python plan: {name}")
        seen.add(name)
        pins.append(f"{name} @ {url._replace(fragment='').geturl()} --hash=sha256:{sha}")
    if not pins:
        return before, []
    downloads = work / "downloads.txt"
    downloads.write_text("\n".join(pins), encoding="utf-8")
    if not pip(["download", "--no-deps", "--require-hashes", "-d", str(work), "-r", str(downloads)], work, record):
        raise ValueError("Could not stage the approved wheels")
    wheels = sorted(str(path) for path in work.glob("*.whl"))
    if len(wheels) != len(pins):
        raise ValueError("Staged wheel count differs from the plan")
    return before, wheels


def install(instance, plan, work, guard, record):
    before, wheels = plan
    if not private_python(instance) or inventory() != before or not guard():
        raise ValueError("Selected Python changed after planning")
    if wheels and not pip(["install", "--no-index", "--no-deps", *wheels], work, record):
        raise RuntimeError("pip install failed after starting changes")
    if not check(instance, work, record):
        raise RuntimeError("pip check failed after installation")
