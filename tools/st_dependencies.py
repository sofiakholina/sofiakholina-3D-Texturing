# Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina
# SPDX-License-Identifier: GPL-3.0-only
"""Install missing dependencies for the selected ComfyUI interpreter."""

import importlib.metadata
import os
from pathlib import Path
import re
import sys
import subprocess
import sysconfig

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
    if not requirements:
        return []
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
    result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8",
                            errors="replace", timeout=900, cwd=work,
                            env=env | {"PIP_CONFIG_FILE": os.devnull})
    record(f"pip {args[0]} exit={result.returncode}\n{result.stdout[-4500:]}\n{result.stderr[-4500:]}")
    return result


class DependencyError(RuntimeError):
    pass


def install(instance, requirements, work, guard, record):
    from pip._vendor.packaging.version import Version

    if not private_python(instance):
        raise DependencyError("Не удалось безопасно установить библиотеки в выбранный ComfyUI.",
                              "Could not safely install libraries in the selected ComfyUI.")
    before = inventory()
    constraints = work / "constraints.txt"
    with constraints.open("w", encoding="utf-8") as stream:
        for name, version in sorted(before.items()):
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
                raise ValueError(f"Invalid installed package name: {name!r}")
            print(f"{name}=={Version(version)}", file=stream)
    if not guard():
        raise RuntimeError("ComfyUI is running")
    result = pip_result(["install", "--only-binary=:all:", "--index-url", "https://pypi.org/simple",
                         "-c", str(constraints), *requirements], work, record)
    if result.returncode:
        if "ResolutionImpossible" in result.stderr:
            raise DependencyError("Не удалось установить библиотеки без изменения уже установленных.",
                                  "Could not install the libraries without changing the installed packages.")
        if "No matching distribution found" in result.stderr:
            raise DependencyError("Не найдена совместимая версия необходимой библиотеки.",
                                  "No compatible prebuilt version of a required library was found.")
        raise RuntimeError("pip install failed")
    if missing(requirements):
        raise DependencyError("Не все необходимые библиотеки установлены.",
                              "Some required libraries are still missing.")
