import hashlib
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

import server
import bz2
import gzip
import lzma
import lz4.frame
import zstandard

STREAMS = {
    ".gz": gzip.open, ".gzip": gzip.open, ".bz2": bz2.open, ".bzip2": bz2.open,
    ".xz": lzma.open, ".zst": zstandard.open, ".zstd": zstandard.open, ".lz4": lz4.frame.open,
}


class Operations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.enterContext(patch.object(server.deletion, "DATABASE", self.root / "receipts.db"))
        self.enterContext(patch.object(server, "SETTINGS", self.root / "helper.json"))
        server.update_settings({"enabled": True})
        self.client = server.app.test_client()
        self.tasks = []
        self.archive = self.root / "test.zip"
        with zipfile.ZipFile(self.archive, "w") as z:
            z.writestr("dir/file", b"ok")
        self.record(self.archive)
        self.enterContext(patch.object(server, "ROOT", self.root))
        self.enterContext(patch.object(server, "upstream", lambda endpoint:
            self.tasks if endpoint == "/downloads" else {"currentPath": str(self.root)}))
        if sys.platform != "linux":
            self.enterContext(patch.object(server, "move", os.rename))

    def record(self, path):
        self.tasks.append(dict(id=str(len(self.tasks)), completed_at=int(time.time()), local_path=str(path), total_size=path.stat().st_size,
                               status="completed", sha256=hashlib.sha256(path.read_bytes()).hexdigest()))

    def post(self, action, *paths, **params):
        return self.client.post("/helper/" + action, json=dict(paths=list(map(str, paths)), **params))

    def test_removed(self):
        self.assertTrue(self.post("eligible", self.archive).json["files"][str(self.archive)])
        self.tasks.clear()
        for action in ("preview", "extract", "plan", "rename"):
            self.assertEqual(self.post(action, self.archive).status_code, 400)

    def test_integrity(self):
        for key, value in (("total_size", 1), ("sha256", "bad")):
            original = self.tasks[0][key]
            self.tasks[0][key] = value
            self.assertEqual(self.post("preview", self.archive).json["entries"], ["dir/file"])
            self.assertEqual(self.post("extract", self.archive).status_code, 400)
            self.assertEqual(self.post("rename", self.archive, names={str(self.archive): "new"}).status_code, 400)
            self.tasks[0][key] = original

    def test_extract(self):
        for name in ("..", "a/b", "a..b", "a$"):
            self.assertEqual(self.post("extract", self.archive, folder=name).status_code, 400)
        for folder in ("解压_1", ""):
            response = self.post("extract", self.archive, folder=folder)
            self.assertEqual(response.status_code, 200, response.json)
            self.assertEqual((self.root / folder / "dir/file").read_bytes(), b"ok")
            self.assertEqual(self.post("extract", self.archive, folder=folder).status_code, 400)

    def test_escape(self):
        with zipfile.ZipFile(self.archive, "w") as z:
            z.writestr("../bad", b"bad")
        self.record(self.archive)
        self.assertEqual(self.post("extract", self.archive).status_code, 400)
        link = self.root / "link.zip"
        link.symlink_to(self.archive)
        self.record(link)
        self.assertEqual(self.post("preview", link).status_code, 400)

    def test_directory(self):
        directory = self.root / "batch"
        directory.mkdir()
        a, b = directory / "a", directory / "b"
        a.touch()
        b.touch()
        self.record(a)
        self.assertEqual(self.post("plan", a, b).status_code, 400)
        self.assertEqual(self.post("plan", directory).status_code, 400)
        self.record(b)
        self.assertEqual(self.post("rename", directory, names={str(a): "b", str(b): "c"}).status_code, 400)
        self.assertTrue(a.exists())
        self.assertEqual(self.post("rename", directory, names={str(a): "c", str(b): "d"}).json["count"], 2)

    def test_streams(self):
        for ext, opener in STREAMS.items():
            source = self.root / ("item" + ext)
            with opener(source, "wb") as out:
                out.write(b"test")
            self.record(source)
            self.assertEqual(self.post("extract", source, folder=ext[1:]).status_code, 200, ext)
            self.assertEqual((self.root / ext[1:] / "item").read_bytes(), b"test")

    def test_encrypted_split(self):
        subprocess.run(["7zz", "a", "-v80b", "-ppass", "-mhe=on", "a.7z", "test.zip"],
                       cwd=self.root, check=True, stdout=subprocess.DEVNULL)
        first = self.root / "a.7z.001"
        self.record(first)
        self.assertEqual(self.post("preview", first, password="pass").status_code, 400)
        for p in self.root.glob("a.7z.*"):
            self.record(p)
        self.assertEqual(self.post("preview", first, password="wrong").status_code, 400)
        result = self.post("extract", first, password="pass", folder="ok")
        self.assertEqual(result.status_code, 200, result.json)
        self.assertEqual((self.root / "ok/test.zip").read_bytes(), self.archive.read_bytes())

    def test_tar_and_cpio(self):
        for fmt in ("tar", "tar.gz", "cpio"):
            name = "files." + fmt
            args = ["--format=cpio"] if fmt == "cpio" else []
            subprocess.run(["bsdtar", *args, "-czf" if fmt.endswith(".gz") else "-cf", name, "test.zip"],
                           cwd=self.root, check=True)
            path = self.root / name
            self.record(path)
            self.assertEqual(self.post("preview", path).json["entries"], ["test.zip"])
            self.assertEqual(self.post("extract", path, folder=fmt.replace(".", "_")).status_code, 200)

    def test_unauthorized_series(self):
        first, second = self.root / "a.7z.001", self.root / "a.7z.002"
        first.touch()
        second.touch()
        self.record(first)
        self.assertFalse(self.post("eligible", first).json["files"].get(str(first)))
        self.tasks[0]["status"] = "skipped"
        self.assertEqual(self.post("preview", self.archive).status_code, 400)

    def test_direct_split_tar(self):
        import io
        import tarfile
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as tar:
            tar.add(self.archive, arcname="folder/example.zip")
        payload = data.getvalue()
        first = self.root / "bundle.tar.gz.001"
        second = self.root / "bundle.tar.gz.002"
        for path, block in ((first, payload[:30]), (second, payload[30:])):
            path.write_bytes(block)
            self.record(path)
        with patch("tempfile.TemporaryDirectory", side_effect=AssertionError("unexpected staging")), \
                patch("os.rename", side_effect=AssertionError("unexpected move")):
            self.assertEqual(self.post("preview", first).json["entries"], ["folder/example.zip"])
            self.assertEqual(self.post("extract", first).status_code, 200)
        self.assertEqual((self.root / "folder/example.zip").read_bytes(), self.archive.read_bytes())
        self.assertEqual(set(self.root.iterdir()), {first, second, self.archive, self.root / "folder", self.root / "receipts.db", server.SETTINGS})

    def test_direct_tar_conflict(self):
        import tarfile
        source = self.root / "conflict.tar"
        with tarfile.open(source, "w") as tar:
            tar.add(self.archive, arcname="new/file")
            tar.add(self.archive, arcname="test.zip")
        self.record(source)
        original = self.archive.read_bytes()
        self.assertEqual(self.post("extract", source).status_code, 400)
        self.assertEqual(self.archive.read_bytes(), original)
        self.assertFalse((self.root / "new").exists())

    def test_bad_password_leaves_no_output(self):
        subprocess.run(["7zz", "a", "-ppass", "secure.zip", "test.zip"],
                       cwd=self.root, check=True, stdout=subprocess.DEVNULL)
        secure = self.root / "secure.zip"
        self.record(secure)
        self.assertEqual(self.post("extract", secure, password="bad", folder="result").status_code, 400)
        self.assertFalse((self.root / "result").exists())
        self.assertEqual(self.post("extract", secure, password="pass", folder="result").status_code, 200)

    def test_compressed_tar_streams(self):
        import io
        import tarfile
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w") as tar:
            tar.add(self.archive, arcname="file.zip")
        for ext in (".gz", ".bz2", ".xz", ".lz4", ".zst"):
            source = self.root / ("set.tar" + ext)
            with STREAMS[ext](source, "wb") as stream:
                stream.write(data.getvalue())
            self.record(source)
            result = self.post("extract", source, folder=ext[1:])
            self.assertEqual(result.status_code, 200, (ext, result.json))
            self.assertEqual((self.root / ext[1:] / "file.zip").read_bytes(), self.archive.read_bytes())

    def test_delete_requires_complete_selection_and_live_records(self):
        private = self.root / "private.txt"
        private.write_text("keep")
        self.assertEqual(self.post("delete-check", self.archive, private).status_code, 400)
        token = self.post("delete-check", self.archive).json["token"]
        for paths in ((self.root,), (private,), (self.archive, private)):
            self.assertEqual(self.post("delete", *paths, token=token).status_code, 400)
        self.tasks.clear()
        self.assertEqual(self.post("delete", self.archive, token=token).status_code, 400)
        self.assertTrue(self.archive.exists())
        self.assertTrue(private.exists())

    def test_delete_extraction_and_mixed_directory(self):
        self.assertEqual(self.post("extract", self.archive, folder="out").status_code, 200)
        out = self.root / "out"
        token = self.post("delete-check", out).json["token"]
        private = out / "dir/private"
        private.write_text("keep")
        self.assertEqual(self.post("delete", out, token=token).status_code, 400)
        self.assertEqual(self.post("delete-check", out).status_code, 400)
        self.assertEqual(private.read_text(), "keep")
        self.assertTrue((out / "dir/file").exists())
        private.unlink()
        token = self.post("delete-check", out, self.archive).json["token"]
        self.assertEqual(self.post("delete", out, self.archive, token=token).json["deleted_count"], 2)
        self.assertFalse(out.exists())
        self.assertFalse(self.archive.exists())

    def test_replaced_extraction(self):
        self.assertEqual(self.post("extract", self.archive).status_code, 200)
        file = self.root / "dir/file"
        token = self.post("delete-check", file).json["token"]
        replacement = self.root / "new"
        replacement.write_bytes(b"no")
        replacement.replace(file)
        self.assertEqual(self.post("delete-check", file).status_code, 400)
        self.assertEqual(self.post("delete", file, token=token).status_code, 400)
        self.assertEqual(file.read_bytes(), b"no")

    def test_delete_rejects_links_stale_records_and_changed_selection(self):
        check = self.post("delete-check", self.archive)
        self.assertEqual(check.status_code, 200)
        link = self.root / "fake"
        link.symlink_to(self.archive)
        self.assertEqual(self.post("delete-check", link).status_code, 400)
        link.unlink()
        os.link(self.archive, link)
        self.assertEqual(self.post("delete-check", self.archive).status_code, 400)
        link.unlink()
        self.tasks[0]["completed_at"] = int(time.time()) - 3600
        self.assertEqual(self.post("delete-check", self.archive).status_code, 400)
        self.assertTrue(self.archive.exists())

    def test_deletion_checks_hash_and_token(self):
        token = self.post("delete-check", self.archive).json["token"]
        self.assertEqual(self.post("delete", self.archive, token="wrong").status_code, 400)
        self.tasks[0]["sha256"] = "bad"
        self.assertEqual(self.post("delete", self.archive, token=token).status_code, 400)
        self.assertTrue(self.archive.exists())

    def test_delete_renamed_download(self):
        self.assertEqual(self.post("rename", self.archive, names={str(self.archive): "new.zip"}).status_code, 200)
        path = self.root / "new.zip"
        token = self.post("delete-check", path).json["token"]
        self.assertEqual(self.post("delete", path, token=token).status_code, 200)
        self.assertFalse(path.exists())

    def test_preview_is_bounded_but_extraction_is_complete(self):
        import tarfile
        for name in ("large.zip", "large.tar.gz"):
            path = self.root / name
            if name.endswith(".zip"):
                with zipfile.ZipFile(path, "w") as output:
                    for i in range(501):
                        output.writestr(f"item{i}", b"")
            else:
                with tarfile.open(path, "w:gz") as output:
                    for i in range(501):
                        output.addfile(tarfile.TarInfo(f"item{i}"))
            self.record(path)
            preview = self.post("preview", path).json
            self.assertTrue(preview["truncated"])
            self.assertEqual(len(preview["entries"]), 500)
            folder = name.replace(".", "_")
            self.assertEqual(self.post("extract", path, folder=folder).json["count"], 501)
            self.assertTrue((self.root / folder / "item500").exists())

    def test_eligible_scans_once_and_checks_all_parts(self):
        paths = [self.root / f"{i}.zip" for i in range(50)]
        for path in paths:
            path.touch()
            self.record(path)
        (self.root / "1.z01").touch()
        with patch("os.scandir", wraps=os.scandir) as scan:
            files = self.post("eligible", *paths).json["files"]
            self.assertEqual(scan.call_count, 1)
            self.assertFalse(files[str(paths[1])])
            self.assertTrue(files[str(paths[2])])

    def test_global_settings(self):
        server.SETTINGS.unlink()
        other = server.app.test_client()
        self.assertEqual(other.post("/helper/status", json={}).json["settings"], server.DEFAULTS)
        self.assertEqual(self.post("preview", self.archive).status_code, 400)
        self.assertEqual(self.post("delete-check", self.archive).status_code, 200)
        self.client.post("/helper/settings", json={"enabled": True})
        other.post("/helper/settings", json={"rename": False})
        self.assertEqual(self.post("plan", self.archive).status_code, 400)
        self.assertEqual(self.post("preview", self.archive).status_code, 200)
        self.client.post("/helper/settings", json={"archive": False})
        self.assertEqual(self.post("extract", self.archive).status_code, 400)
        self.assertEqual(other.post("/helper/status", json={}).json["settings"],
                         {"enabled": True, "rename": False, "archive": False})

    def test_settings_reject_invalid_or_unauthenticated_writes(self):
        before = server.SETTINGS.read_bytes()
        for patch_data in ({"enabled": "false"}, {"unknown": True}, {"enabled": 1}):
            self.assertEqual(self.client.post("/helper/settings", json=patch_data).status_code, 400)
        with patch.object(server, "upstream", side_effect=server.requests.HTTPError):
            self.assertEqual(self.client.post("/helper/settings", json={"enabled": False}).status_code, 403)
        self.assertEqual(server.SETTINGS.read_bytes(), before)
