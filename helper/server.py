import ctypes
import hashlib
import json
import logging
import os
import re
import socket
import sqlite3
import tempfile
import threading
from datetime import datetime
from pathlib import Path

import docker
import requests
from flask import Flask, request
from waitress import serve

import deletion
from archives import archive, is_archive, volumes

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 4 << 20
lock = threading.Lock()
ROOT = Path("/app/downloads")


def require(condition, message="文件无有效下载记录或路径不安全"):
    if not condition:
        raise ValueError(message)


def discover():
    client = docker.from_env()
    try:
        project = client.containers.get(socket.gethostname()).labels["com.docker.compose.project"]
        backend, = client.containers.list(filters={"label": [
            f"com.docker.compose.project={project}", "com.docker.compose.service=backend"]})
        uid, gid = map(int, backend.attrs["Config"]["User"].split(":"))
        require(uid > 0 and gid > 0, "请为后端设置非 root UID 和 GID")
        name = backend.name
    finally:
        client.close()
    os.setgroups([])
    os.setgid(gid)
    os.setuid(uid)
    return f"http://{name}:18888/api/v1"


def upstream(endpoint):
    result = requests.get(app.config["BACKEND"] + endpoint, timeout=15,
                          headers={"Authorization": request.headers.get("Authorization", "")},
                          allow_redirects=False)
    result.raise_for_status()
    body = result.json()
    require(body["code"] == 0, "后端拒绝访问")
    return body["data"]


def records():
    root = Path(upstream("/local-files?page_size=1")["currentPath"])
    require(root.is_relative_to(ROOT) and root.resolve(strict=True) == root)
    tasks = {}
    for task in sorted(upstream("/downloads"), key=lambda t: t.get("created_at", 0)):
        path = Path("/app") / task["local_path"]
        if task["status"] == "completed":
            tasks[path] = task
        else:
            tasks.pop(path, None)
    return root, tasks


def checked(path, root, tasks, verify=False):
    require(path != root and path.is_relative_to(root) and path.resolve(strict=True) == path)
    require(path in tasks and path.is_file() and path.stat().st_nlink == 1)
    if verify:
        task = tasks[path]
        require(path.stat().st_size == task["total_size"], "文件大小与下载记录不符")
        for algorithm in ("sha256", "sha512", "sha1", "md5"):
            if task.get(algorithm):
                with path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, algorithm).hexdigest()
                require(digest == task[algorithm].lower(), "文件摘要与下载记录不符")


def expand(paths, root, tasks, verify=False):
    files = set()
    visited = set()

    def visit(path, depth):
        if path in visited:
            return
        require(depth <= 100 and len(visited) < 10000, "所选目录超过 100 层或 10000 项")
        visited.add(path)
        require(path.is_relative_to(root) and path != root and path.resolve(strict=True) == path)
        if path.is_dir():
            with os.scandir(path) as children:
                for child in children:
                    visit(Path(child.path), depth + 1)
        else:
            checked(path, root, tasks, verify)
            files.add(path)

    for path in paths:
        visit(path, 0)
    return files


def move(source, target):
    # Linux RENAME_NOREPLACE also rejects dangling symlink targets.
    if ctypes.CDLL(None).renameat2(-100, os.fsencode(source), -100, os.fsencode(target), 1):
        raise ValueError("目标已存在或无法写入")


def publish(moves):
    require(len(set(moves.values())) == len(moves) and
            all(not os.path.lexists(p) for p in moves.values()), "目标名称重复或已存在")
    done = []
    try:
        for source, target in moves.items():
            move(source, target)
            done.append((source, target))
    except Exception:
        for source, target in reversed(done):
            move(target, source)
        raise


SETTINGS = Path("/app/config/helper.json")
DEFAULTS = {"enabled": False, "archive": True, "rename": True}
settings_lock = threading.Lock()


def read_settings():
    try:
        values = json.loads(SETTINGS.read_text(encoding="utf8"))
    except FileNotFoundError:
        return DEFAULTS.copy()
    except json.JSONDecodeError:
        raise ValueError("helper.json 格式错误")
    require(isinstance(values, dict) and values.keys() == DEFAULTS.keys()
            and all(type(v) is bool for v in values.values()), "helper.json 配置无效")
    return values


def update_settings(patch):
    require(isinstance(patch, dict) and patch and patch.keys() <= DEFAULTS.keys()
            and all(type(v) is bool for v in patch.values()), "插件开关配置无效")
    with settings_lock:
        values = read_settings() | patch
        with tempfile.NamedTemporaryFile(dir=SETTINGS.parent, delete=False) as temp:
            try:
                temp.write((json.dumps(values, indent=2) + "\n").encode())
                temp.flush()
                os.fsync(temp.fileno())
                os.replace(temp.name, SETTINGS)
            finally:
                Path(temp.name).unlink(missing_ok=True)
        return values


def execute(action, body):
    if action in ("status", "settings"):
        # Authenticate against a lightweight protected endpoint without listing downloads.
        upstream("/proxy/status")
        settings = update_settings(body) if action == "settings" else read_settings()
        return {"version": "0.3.0", "settings": settings}
    if action not in ("delete-check", "delete"):
        settings = read_settings()
        require(settings["enabled"], "插件已关闭")
        if action in ("preview", "extract"):
            require(settings["archive"], "本地解压已关闭")
        if action in ("plan", "rename"):
            require(settings["rename"], "文件重命名已关闭")
    root, tasks = records()
    require(isinstance(body, dict) and isinstance(body.get("paths"), list), "无效的文件列表")
    require(len(body["paths"]) <= (500 if action == "eligible" else 10000), "所选文件过多")
    paths = [Path(p) for p in body["paths"]]
    require(paths)
    if action in ("delete-check", "delete"):
        verify = None
        if action == "delete":
            def verify(path):
                checked(path, root, tasks, True)
        return deletion.deletion(root, paths, tasks, verify, body.get("token"))
    if action == "eligible":
        result = {}
        index = {}
        for path in paths:
            try:
                checked(path, root, tasks)
                result[str(path)] = False
                if settings["archive"] and is_archive(path):
                    for part in volumes(path, index):
                        checked(part, root, tasks)
                    result[str(path)] = True
            except (OSError, ValueError, RuntimeError):
                continue
        return {"files": result}
    if action in ("preview", "extract"):
        require(len(paths) == 1 and isinstance(body.get("password", ""), str), "无效的解压参数")
        path, = paths
        extracting = action == "extract"
        folder = body.get("folder", "")
        require(isinstance(folder, str) and (not folder or re.fullmatch(r"[\w-]{1,80}", folder)),
                "子目录名只能包含文字、数字、下划线和连字符")
        require(is_archive(path))
        checked(path, root, tasks)
        def validate(part):
            checked(part, root, tasks, extracting)

        if not extracting:
            return archive(path, body.get("password", ""), False, folder, validate)
        with deletion.receipts() as db:
            return archive(path, body.get("password", ""), True, folder, validate,
                           lambda output, entries: deletion.record_extraction(db, output, entries))
    require(action in ("plan", "rename"))
    files = expand(paths, root, tasks, action == "rename")
    missing = set(paths) - files
    for path in files:
        if not missing:
            break
        missing.difference_update(path.parents)
    require(files and not missing,
            "所选目录中没有可重命名的文件")
    if action == "plan":
        return {"paths": sorted(map(str, files))}
    names = body["names"]
    require(set(names) == set(map(str, files)), "目录内容已变更，请重新选择")
    moves = {}
    for path in files:
        name = names[str(path)]
        if name == path.name:
            continue
        require(isinstance(name, str) and name.strip() and name not in (".", "..")
                and not re.search(r'[/\\\x00-\x1f<>:"|?*]', name)
                and len(name.encode()) <= 255, "文件名无效")
        moves[path] = path.with_name(name)
    with deletion.receipts() as db:
        trusted = {src: dst for src, dst in moves.items()
                   if deletion.unchanged_download(src.stat(), tasks[src])}
        publish(moves)
        deletion.record_renames(db, trusted, tasks)
    return {"count": len(moves)}


@app.post("/helper/<action>")
def handle(action):
    if not request.is_json:
        return {"error": "需要 JSON 请求"}, 415
    try:
        if action in ("extract", "rename", "delete"):
            with lock:
                result = execute(action, request.get_json())
        else:
            result = execute(action, request.get_json())
        logging.info("%s completed", action)
        return result
    except requests.RequestException:
        return {"error": "无法访问后端，请检查登录状态和连接"}, 403
    except ValueError as error:
        logging.warning("%s rejected", action)
        return {"error": str(error)}, 400
    except (sqlite3.Error, OSError, TypeError, KeyError, RuntimeError):
        logging.warning("%s failed", action)
        return {"error": "文件不可用，请检查路径、权限和剩余空间"}, 400


if __name__ == "__main__":
    app.config["BACKEND"] = discover()
    logging.basicConfig(filename=datetime.now().strftime("/app/logs/helper.%Y-%m-%d-%H%M%S.log"),
                        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.info("Connected to %s", app.config["BACKEND"])
    serve(app, host="0.0.0.0", port=int(os.getenv("HELPER_PORT", "18889")), channel_timeout=7200)
