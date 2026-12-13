import os
import re
import shutil
import subprocess
from contextlib import ExitStack, closing, contextmanager, suppress
from pathlib import Path
from threading import Timer

import libarchive

# Bound decoder memory on hosts with a large number of cores.
THREADS = str(min(8, len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1))
DECODERS = {
    "gz": ["rapidgzip", "-d", "-c", "--verify", "-P", THREADS],
    "bz2": ["lbzip2", "-dc", "-n", THREADS],
    "xz": ["xz", "-dc", "-T" + THREADS],
    "zst": ["pzstd", "-d", "-c", "-p", THREADS],
    "lz4": ["lz4", "-dc"],
}
ALIASES = {"gzip": "gz", "bzip2": "bz2", "zstd": "zst", "tgz": "gz",
           "tbz": "bz2", "tbz2": "bz2", "txz": "xz", "tzst": "zst"}
FORMATS = r"7z|rar|zip|tar|gz|gzip|bz2|bzip2|cpio|xz|zst|zstd|lz4|tgz|tbz2?|txz|tzst"


def is_archive(path):
    name = path.name.lower()
    part = re.search(r"\.part(\d+)\.rar$", name)
    if part:
        return int(part[1]) == 1
    return bool(re.search(rf"\.({FORMATS})(?:\.0+1)?$", name))


def volume_key(name):
    stem, _, ext = name.lower().rpartition(".")
    if ext.isdecimal():
        return ("numeric", stem), int(ext), 1
    if ext == "rar":
        base, sep, number = stem.rpartition(".part")
        if sep and number.isdecimal():
            return ("part", base), int(number), 1
    if ext.startswith(("z", "r")) and ext[1:].isdecimal():
        return (ext[0], stem), int(ext[1:]), int(ext[0] == "z")
    return None


def volumes(path, cache=None):
    key = volume_key(path.name)
    if key:
        group, _, first = key
    elif path.suffix.lower() in (".rar", ".zip"):
        group, first = (path.suffix[1].lower(), path.stem.lower()), int(path.suffix.lower() == ".zip")
    else:
        return [path]
    if cache is None:
        cache = {}
    if path.parent not in cache:
        # Cache only candidate volumes, never every sibling or a partial index.
        cache[path.parent] = None
        groups = {}
        count = 0
        with os.scandir(path.parent) as siblings:
            for index, entry in enumerate(siblings):
                if index >= 250000:
                    raise ValueError("目录过大，无法核对分卷")
                candidate = volume_key(entry.name)
                if candidate:
                    count += 1
                    if count > 20000:
                        raise ValueError("分卷候选文件过多")
                    groups.setdefault(candidate[0], []).append((candidate[1], entry.name))
        cache[path.parent] = groups
    groups = cache[path.parent]
    if groups is None:
        raise ValueError("分卷索引不可用")
    parts = sorted(groups.get(group, ()))
    if any(i != expected for expected, (i, _) in enumerate(parts, first)):
        raise ValueError("分卷不连续")
    return [path] + [path.parent / name for _, name in parts if name != path.name]


class PreviewLimit(Exception):
    pass


class Entries(list):
    def __init__(self, preview):
        super().__init__()
        self.preview = preview
        self.remaining = 128 * 1024 if preview else 16 * 1024 * 1024

    def append(self, item):
        self.remaining -= len(item.encode())
        if self.preview and (len(self) >= 500 or self.remaining < 0):
            raise PreviewLimit(self)
        if len(self) >= 50000 or self.remaining < 0:
            raise ValueError("压缩包超过 50000 个条目或路径总长度超限")
        super().append(item)


def listing(command, password, preview):
    # Stop the child as soon as the caller has enough entries.
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL) as process:
        timer = Timer(30 if preview else 300, process.kill)
        timer.start()
        try:
            # Small unencrypted archives may finish before the password is written.
            with suppress(BrokenPipeError), process.stdin:
                if password:
                    process.stdin.write((password + "\n").encode())
            fields = {}
            remaining = 64 * 1024 * 1024
            while line := process.stdout.readline(65537):
                remaining -= len(line)
                if len(line) > 65536 or remaining < 0:
                    raise ValueError("压缩包清单过大")
                if not line.strip():
                    if fields:
                        yield fields
                        fields = {}
                elif b" = " in line:
                    key, value = line.rstrip(b"\r\n").split(b" = ", 1)
                    if key in (b"Path", b"Folder", b"Attributes", b"Encrypted", b"Symbolic Link", b"Hard Link", b"Copy Link"):
                        fields[key.decode()] = value.decode()
            if fields:
                yield fields
            if process.wait():
                raise ValueError("无法读取压缩包，请检查密码、分卷和文件完整性")
        finally:
            timer.cancel()
            if process.poll() is None:
                process.kill()


def safe_name(name):
    if not isinstance(name, str) or re.search(r"[\\:\x00-\x1f]", name):
        raise ValueError("压缩包中含有不安全的路径")
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or len(path.parts) > 100:
        raise ValueError("压缩包中含有不安全的路径")
    return path


@contextmanager
def decoded(parts, codec, preview=None):
    # Pipes impose backpressure. Even a multi-volume tar never needs a joined file.
    with ExitStack() as stack:
        processes = []
        stream = None
        try:
            if len(parts) == 1:
                stream = stack.enter_context(parts[0].open("rb"))
            else:
                reader = stack.enter_context(subprocess.Popen(["cat", *parts], stdout=subprocess.PIPE))
                processes.append(reader)
                stream = reader.stdout
            if codec:
                decoder = stack.enter_context(subprocess.Popen(
                    DECODERS[codec], stdin=stream, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL))
                processes.append(decoder)
                stream.close()
                stream = decoder.stdout
            if preview is not None and processes:
                # Stop even when the first tar member is huge or the decoder stalls.
                timer_expired = False

                def stop():
                    nonlocal timer_expired
                    timer_expired = True
                    for child in processes:
                        if child.poll() is None:
                            child.kill()

                timer = Timer(30, stop)
                timer.start()
                try:
                    yield stream
                finally:
                    timer.cancel()
                    if timer_expired:
                        raise PreviewLimit(preview)
                return
            yield stream
            # tar may end before the compressor trailer. Drain and check the checksum.
            while stream.read(1024 * 1024):
                pass
            if any(proc.wait() for proc in processes):
                raise ValueError("解压失败，请检查分卷和文件完整性")
        finally:
            for proc in processes:
                if proc.poll() is None:
                    proc.kill()


def directory(target, created):
    if target in created:
        return
    target.mkdir()
    created.add(target)


def write_stream(parts, codec, container, name, output, created):
    if not container:
        target = safe_name(name.stem)
        if not target.parts:
            raise ValueError("无效的压缩文件名")
        if output:
            with decoded(parts, codec) as src, (output / target).open("xb") as dst:
                created.add(output / target)
                shutil.copyfileobj(src, dst, 1024 * 1024)
        return [str(target)]

    entries = Entries(output is None)
    with decoded(parts, codec, entries if not output else None) as src, libarchive.stream_reader(
            src, format_name=container, filter_name="none", block_size=256 * 1024) as reader:
        for entry in reader:
            if entry.linkpath or not (entry.isfile or entry.isdir):
                raise ValueError("不允许解压链接或特殊文件")
            relative = safe_name(entry.pathname)
            if not relative.parts and entry.isdir:
                continue
            if not relative.parts or len(entries) >= 50000:
                raise ValueError("无效的路径或压缩包超过 50000 个条目")
            entries.append(str(relative) + ("/" if entry.isdir else ""))
            if output:
                parent = output
                for part in relative.parts if entry.isdir else relative.parts[:-1]:
                    parent /= part
                    directory(parent, created)
                if entry.isfile:
                    with (output / relative).open("xb") as dst:
                        created.add(output / relative)
                        for block in entry.get_blocks(256 * 1024):
                            dst.write(block)
    return entries


def seven_zip(path, name, password, output):
    kind = name.suffix.lower()[1:]
    if kind == "rar":
        with path.open("rb") as source:
            if source.read(8) == b"Rar!\x1a\x07\x01\x00":
                kind = "rar5"
    if name != path:
        kind += ".split"

    def invoke(*args):
        try:
            result = subprocess.run(["7zz", "-t" + kind, *args, "-mmt=" + THREADS, "--", path],
                                    cwd=output or path.parent, input=(password + "\n").encode(),
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=7000)
        except subprocess.TimeoutExpired:
            raise ValueError("压缩包处理超时")
        if result.returncode:
            raise ValueError("无法读取压缩包，请检查密码、分卷和文件完整性")
        return result.stdout.decode("utf8")

    entries = Entries(output is None)
    roots = set()
    encrypted = False
    command = ["7zz", "-t" + kind, "l", "-slt", "-ba", "-mmt=" + THREADS, "--", path]
    with closing(listing(command, password, output is None)) as records:
        for fields in records:
            if "Path" not in fields:
                continue
            encrypted |= fields.get("Encrypted") == "+"
            attributes = fields.get("Attributes", "")
            if (fields.get("Symbolic Link") or fields.get("Hard Link") or fields.get("Copy Link")
                    or re.search(r"(^|\s)[lbcpst][rwx-]{9}", attributes)):
                raise ValueError("不允许解压链接或特殊文件")
            relative = safe_name(fields["Path"])
            if not relative.parts:
                continue
            if len(entries) >= 50000:
                raise ValueError("压缩包超过 50000 个条目")
            roots.add(relative.parts[0])
            folder = fields.get("Folder") == "+" or attributes.startswith("D")
            entries.append(str(relative) + ("/" if folder else ""))
    if output:
        if any(os.path.lexists(output / root) for root in roots):
            raise ValueError("目标已存在")
        # Bad passwords can otherwise leave zero-byte files at the final paths.
        if encrypted:
            invoke("t", "-bd", "-bso0")
        invoke("x", "-y", "-aos", "-bd", "-bso0")
    return entries


def archive(path, password, extracting, folder, validate, record=None):
    parts = volumes(path)
    for part in parts:
        validate(part)
    name = path.with_suffix("") if re.search(r"\.0+1$", path.name) else path
    ext = name.suffix.lower()[1:]
    codec = ALIASES.get(ext, ext)
    container = None
    if ext in ("tar", "cpio"):
        container, codec = ext, None
    elif codec in DECODERS:
        if ext.startswith("t") or name.stem.lower().endswith(".tar"):
            container = "tar"
        elif name.stem.lower().endswith(".cpio"):
            container = "cpio"

    output = path.parent / folder if extracting else None
    created = set()
    completed = False
    try:
        if output and folder:
            directory(output, created)
        if container or codec in DECODERS:
            entries = write_stream(parts, codec, container, name, output, created)
        else:
            entries = seven_zip(path, name, password, output)
        if extracting:
            record(output, entries)
        completed = True
        return {"count": len(entries)} if extracting else {"entries": entries}
    except PreviewLimit as limit:
        return {"entries": limit.args[0], "truncated": True}
    except libarchive.ArchiveError:
        raise ValueError("无法读取压缩包，请检查格式和分卷")
    except FileExistsError:
        raise ValueError("目标已存在")
    finally:
        # Only remove paths exclusively created by this operation, never a pre-existing tree.
        if not completed:
            for item in sorted(created, key=lambda p: len(p.parts), reverse=True):
                try:
                    item.rmdir() if item.is_dir() else item.unlink()
                except OSError:
                    pass
