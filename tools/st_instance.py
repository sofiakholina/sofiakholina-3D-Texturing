
# Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina
# SPDX-License-Identifier: GPL-3.0-only
"""Bind the local ComfyUI API to a Windows process and its actual directories."""

from dataclasses import dataclass
import http.client
import json
import os
import sys


def canonical(path):
    return os.path.normcase(os.path.realpath(path))


def option(args, name):
    values = []
    for index, arg in enumerate(args):
        if arg == name:
            values.append(args[index + 1])
        elif arg.startswith(name + "="):
            values.append(arg.split("=", 1)[1])
    return values[-1] if values else None


def local_json(host, port, route, timeout=6):
    with_connection = http.client.HTTPConnection(host, port, timeout=timeout)
    try:
        with_connection.request("GET", route)
        with with_connection.getresponse() as response:
            if response.status != 200:
                raise OSError(f"{route}: HTTP {response.status}")
            body = response.read(32 << 20)
        data = json.loads(body)
        if not isinstance(data, dict):
            raise ValueError(f"{route}: expected an object")
        return data
    finally:
        with_connection.close()


@dataclass
class Process:
    pid: int
    born: float
    root: str
    python: str
    cwd: str
    args: list


@dataclass
class Instance:
    process: Process
    host: str
    port: int
    base: str
    user: str
    folders: dict
    stats: dict

    @property
    def key(self):
        return [canonical(p) for p in (
            self.process.root, self.process.python, self.base, self.user,
            *self.folders["custom_nodes"],
        )]

    @property
    def device(self):
        devices = self.stats.get("devices") or []
        return devices[0] if devices else {}

    def api(self, route, timeout=6):
        return local_json(self.host, self.port, route, timeout)


def processes():
    import psutil

    result = []
    seen = set()
    for proc in psutil.process_iter(["name", "cmdline"]):
        try:
            cmd = proc.info["cmdline"]
            name = (proc.info["name"] or "").lower()
            if not name.startswith("python"):
                continue
            # A hidden Python process cannot be identified. The launcher uses
            # this same user account to run the selected interpreter.
            if not cmd:
                if proc.username().casefold() == psutil.Process().username().casefold():
                    raise OSError(f"Cannot inspect Python process {proc.pid}")
                continue
            start = next((i for i, arg in enumerate(cmd[1:], 1)
                          if os.path.basename(arg).lower() == "main.py"), None)
            if start is None:
                continue
            cwd = proc.cwd()
            root = canonical(os.path.join(cwd, os.path.dirname(cmd[start])))
            if not os.path.isfile(os.path.join(root, "folder_paths.py")):
                continue
            exe = canonical(proc.exe())
            # The Windows venv redirector is the parent of the real Python.
            # The listener belongs to the child, but sys.executable is the venv.
            possible = canonical(os.path.join(cwd, cmd[0]))
            if possible != exe:
                parent = proc.parent()
                if parent and canonical(parent.exe()) == possible and parent.cmdline() == cmd:
                    exe = possible
                elif os.path.isfile(possible):
                    raise OSError(f"Cannot verify Python executable for process {proc.pid}")
            result.append(Process(proc.pid, proc.create_time(), root, exe, cwd, cmd[start + 1:]))
            if exe != canonical(proc.exe()):
                seen.add(parent.pid)
        except psutil.NoSuchProcess:
            continue
        except psutil.AccessDenied as error:
            raise OSError("Process inventory is incomplete") from error
    return [proc for proc in result if proc.pid not in seen]


def listening_ports(pid):
    import psutil

    for conn in psutil.Process(pid).net_connections(kind="tcp"):
        if conn.status == psutil.CONN_LISTEN and conn.laddr:
            host = {"0.0.0.0": "127.0.0.1", "::": "::1"}.get(conn.laddr.ip, conn.laddr.ip)
            if host in ("127.0.0.1", "::1"):
                yield host, conn.laddr.port


def inspect(process, ports=None):
    """Return a verified server, or None while it is starting or unavailable."""
    cwd = process.cwd
    base = canonical(os.path.join(cwd, option(process.args, "--base-directory") or process.root))
    user = canonical(os.path.join(cwd, option(process.args, "--user-directory") or os.path.join(base, "user")))
    # Multi-user installations use a different workflow directory per login.
    if "--multi-user" in process.args:
        return None
    for host, port in dict.fromkeys(listening_ports(process.pid)):
        if ports and port not in ports:
            continue
        try:
            stats = local_json(host, port, "/api/system_stats")
            paths = local_json(host, port, "/internal/folder_paths")
            system = stats.get("system", {})
            if not system.get("comfyui_version") or not isinstance(stats.get("devices"), list):
                continue
            argv = system.get("argv") or []
            if argv and canonical(os.path.join(cwd, argv[0])) != canonical(os.path.join(process.root, "main.py")):
                continue
            paths = {
                name: list(dict.fromkeys(canonical(p) for p in values))
                for name, values in paths.items()
                if isinstance(values, list) and all(isinstance(p, str) and os.path.isabs(p) for p in values)
            }
            standard = canonical(os.path.join(base, "custom_nodes"))
            if standard not in paths.get("custom_nodes", []):
                continue
            # Recheck after both HTTP requests in case the owner has restarted.
            if (host, port) not in set(listening_ports(process.pid)):
                continue
            return Instance(process, host, port, base, user, paths, stats)
        except (OSError, ValueError, http.client.HTTPException):
            continue
    return None


def selected_server(env, ports=None):
    running = processes()
    if len(running) != 1:
        return None
    proc = running[0]
    if proc.root != canonical(env.comfy) or proc.python != canonical(sys.executable):
        return None
    return inspect(proc, ports)


def private_destination(root, path):
    root = canonical(root)
    lexical = os.path.normcase(os.path.abspath(path))
    path = canonical(path)
    if lexical != path:
        return False
    try:
        return path != root and os.path.commonpath([path, root]) == root
    except ValueError:
        return False
