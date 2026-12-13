"""Run inside the helper image with a disposable writable TMPDIR."""
import json
import resource
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

COUNT = 100_000


def measure(root, action):
    import server
    server.SETTINGS = root / "helper.json"
    server.update_settings({"enabled": True})
    server.deletion.DATABASE = root / "bench.sqlite"
    folder = root / "files"
    archive = root / "large.zip"
    tasks = {archive: {"id": "test"}}
    paths = [folder]
    label = action
    if action.startswith("verified-"):
        action = action.removeprefix("verified-")
        tasks = {folder / f"{i}.zip": {"id": str(i), "total_size": 0, "completed_at": int(time.time())}
                 for i in range(COUNT)}
    if action == "preview":
        paths = [archive]
    elif action == "eligible":
        paths = [folder / f"{i}.zip" for i in range(100)]
        tasks = dict.fromkeys(paths, {})
    server.records = lambda: (root, tasks)
    start = time.perf_counter()
    try:
        response = server.execute(action, {"paths": list(map(str, paths))})
        size = len(json.dumps(response))
        result = f"{size} bytes, {len(response.get('entries', []))} preview entries"
    except ValueError as error:
        result = str(error)
    print(label, round(time.perf_counter() - start, 5), "s",
          resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, "peak RSS (Linux KiB)", result, flush=True)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        measure(Path(sys.argv[1]), sys.argv[2])
    else:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            folder = root / "files"
            folder.mkdir()
            with zipfile.ZipFile(root / "large.zip", "w") as archive:
                for i in range(COUNT):
                    (folder / f"{i}.zip").touch()
                    archive.writestr(f"file-{i}.txt", b"")
            for action in ("preview", "plan", "delete-check", "eligible", "verified-plan", "verified-delete-check"):
                subprocess.run([sys.executable, __file__, temp, action], check=True, timeout=90)
