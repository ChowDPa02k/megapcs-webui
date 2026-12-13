FROM python:3.12-slim-trixie
RUN apt-get update && apt-get install -y --no-install-recommends -o Dpkg::Options::=--force-unsafe-io libarchive-tools lbzip2 xz-utils zstd lz4 \
 && rm -rf /var/lib/apt/lists/*
ARG PIP_INDEX_URL=https://pypi.org/simple
RUN --mount=type=bind,target=/build <<'SH'
set -eu
if [ -d /build/wheels ]; then
  export PIP_NO_INDEX=1 PIP_FIND_LINKS=/build/wheels
fi
pip install --no-cache-dir docker==7.1.0 flask==3.1.3 waitress==3.0.2 rapidgzip==0.16.2 libarchive-c==5.3 lz4==4.4.5 zstandard==0.26.0
python - <<'PY'
import hashlib, pathlib, platform, tarfile, urllib.request
arch = {"x86_64": "x64", "aarch64": "arm64"}[platform.machine()]
name = f"7z2606-linux-{arch}.tar.xz"
path = pathlib.Path("/tmp", name)
local = pathlib.Path("/build", name)
url = local.as_uri() if local.exists() else f"https://github.com/ip7z/7zip/releases/download/26.06/{name}"
urllib.request.urlretrieve(url, path)
digest = hashlib.sha256(path.read_bytes()).hexdigest()
if f"{digest}  {name}" not in pathlib.Path("/build/checksums").read_text().splitlines():
    raise ValueError("7-Zip checksum mismatch")
with tarfile.open(path) as archive:
    for member in ("7zz", "License.txt"):
        archive.extract(member, "/usr/local/bin", filter="data")
path.unlink()
PY
SH
RUN for tool in 7zz rapidgzip lbzip2 xz pzstd lz4; do command -v "$tool" || exit 1; done
WORKDIR /opt/helper
COPY server.py archives.py deletion.py ./
ENV HELPER_PORT=18889
EXPOSE 18889
CMD ["python", "server.py"]
