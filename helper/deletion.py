"""Persistent receipts for helper outputs and fail-closed local deletion."""
import hashlib
import os
import sqlite3
import stat
from contextlib import closing, contextmanager
from pathlib import Path

DATABASE = Path("/app/data/helper-files.sqlite3")
DENIED = "所选内容包含来源不明、已变更或无法验证的文件，不能删除"


def require(ok):
    if not ok:
        raise ValueError(DENIED)


def identity(info):
    return f"{info.st_dev}:{info.st_ino}:{info.st_ctime_ns}:{info.st_size}"


@contextmanager
def receipts():
    require(not DATABASE.is_symlink())
    with closing(sqlite3.connect(DATABASE)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS outputs (path TEXT PRIMARY KEY, identity TEXT, source TEXT)")
        yield db


def remember(db, path, source):
    info = path.lstat()
    require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
    db.execute("INSERT OR REPLACE INTO outputs VALUES (?, ?, ?)", (str(path), identity(info), source))


def record_extraction(db, output, entries):
    # Never grant permission to unrelated siblings already present in the directory.
    for name in entries:
        path = output / name
        require(path.is_relative_to(output) and path.resolve(strict=True) == path)
        if not path.is_dir():
            remember(db, path, "extract")


def unchanged_download(info, task):
    # The backend supplies completion times in whole Unix seconds.
    completed = task.get("completed_at")
    return (isinstance(completed, int) and completed > 0
            and info.st_ctime_ns < (completed + 1) * 1_000_000_000
            and info.st_size == task["total_size"])


def record_renames(db, moves, tasks):
    for source, target in moves.items():
        db.execute("DELETE FROM outputs WHERE path = ?", (str(source),))
        remember(db, target, tasks[source]["id"])


def plan(db, root, paths, tasks, verify):
    result = {}
    active_ids = {task["id"] for task in tasks.values()}

    def visit(path, depth=0):
        require(depth <= 100 and len(result) < 10000)
        require(path != root and path.is_relative_to(root) and path.resolve(strict=True) == path)
        if path in result:
            return
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            found = False
            with os.scandir(path) as children:
                for child in children:
                    found = True
                    visit(Path(child.path), depth + 1)
            require(found)  # Empty directories have no file provenance.
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
            row = db.execute("SELECT identity, source FROM outputs WHERE path = ?", (str(path),)).fetchone()
            if row and row[0] == identity(info):
                require(row[1] == "extract" or row[1] in active_ids)
            else:
                require(path in tasks and unchanged_download(info, tasks[path]))
                if verify:
                    verify(path)
        require(len(result) < 10000)
        result[path] = (identity(info), stat.S_ISDIR(info.st_mode))

    for path in paths:
        visit(path)
    return result


def remove(root, path, snapshot, directory):
    # Pin each parent without following links. Never pass a directory to recursive deletion.
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(root, flags)
    try:
        for name in path.relative_to(root).parts[:-1]:
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.stat(path.name, dir_fd=fd, follow_symlinks=False)
        if directory:
            # Removing children changes directory ctime and size.
            require(stat.S_ISDIR(info.st_mode) and snapshot.startswith(f"{info.st_dev}:{info.st_ino}:"))
            os.rmdir(path.name, dir_fd=fd)
        else:
            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and identity(info) == snapshot)
            os.unlink(path.name, dir_fd=fd)
    finally:
        os.close(fd)


def deletion(root, paths, tasks, verify, token=None):
    with receipts() as db:
        items = plan(db, root, paths, tasks, verify)
        snapshot = hashlib.sha256(repr(sorted(items.items())).encode()).hexdigest()
        if verify is None:
            return {"token": snapshot}
        require(token == snapshot)
        for path, (fingerprint, directory) in items.items():
            remove(root, path, fingerprint, directory)
            db.execute("DELETE FROM outputs WHERE path = ?", (str(path),))
        return {"deleted_count": len(paths), "failed_paths": []}
