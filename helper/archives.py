import os
import re
import shutil
import subprocess
from contextlib import ExitStack, contextmanager
from pathlib import Path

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


def volumes(path):
    name = path.name
    numbered = re.search(r"\.(0+1)$", name)
    rar = re.search(r"\.part(0*1)\.rar$", name, re.I)
    if numbered or rar:
        match = numbered or rar
        pattern = re.escape(name[:match.start(1)]) + r"(\d+)" + re.escape(name[match.end(1):])
        first = 1
    elif path.suffix.lower() in (".rar", ".zip"):
        pattern = re.escape(path.stem) + (r"\.r(\d+)" if path.suffix.lower() == ".rar" else r"\.z(\d+)")
        first = 0 if path.suffix.lower() == ".rar" else 1
    else:
        return [path]
    parts = sorted((int(m[1]), p) for p in path.parent.iterdir()
                   if (m := re.fullmatch(pattern, p.name, re.I)))
    if [i for i, p in parts] != list(range(first, first + len(parts))):
        raise ValueError("分卷不连续")
    return [path] + [p for i, p in parts if p != path]


def safe_name(name):
    if not isinstance(name, str) or re.search(r"[\\:\x00-\x1f]", name):
        raise ValueError("压缩包中含有不安全的路径")
    path = Path(name)
    if path.is_absolute() or ".." in path.parts or len(path.parts) > 100:
        raise ValueError("压缩包中含有不安全的路径")
    return path


@contextmanager
def decoded(parts, codec):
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

    entries = []
    with decoded(parts, codec) as src, libarchive.stream_reader(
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

    entries = []
    roots = set()
    encrypted = False
    for block in invoke("l", "-slt", "-ba").split("\n\n"):
        fields = dict(line.split(" = ", 1) for line in block.splitlines() if " = " in line)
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
