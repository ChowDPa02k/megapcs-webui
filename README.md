A Custom WebUI for komorebiCarry/BaiduPCS-Rust

![Home](assets/home.png)

```yaml
name: megapcs-webui

services:
  backend:
    platform: linux/amd64
    user: "${PCS_UID:-1001}:${PCS_GID:-1001}"
    image: komorebicarry/baidupcs-rust:2.4.2
    restart: unless-stopped
    environment:
      TZ: Asia/Shanghai
      RUST_LOG: info
    volumes:
      - ${PCS_ROOT:-.}/config:/app/config
      - ${PCS_ROOT:-.}/downloads:/app/downloads
      - ${PCS_ROOT:-.}/data:/app/data
      - ${PCS_ROOT:-.}/logs:/app/logs
      - ${PCS_ROOT:-.}/wal:/app/wal
    healthcheck:
      test: ["CMD", "curl", "-fsS", "http://127.0.0.1:18888/health"]
      interval: 10s
      timeout: 5s
      retries: 5
      start_period: 30s

  helper:
    image: baidupcs-rust-helper:local
    build: https://github.com/ChowDPa02k/megapcs-webui.git#main:helper
    restart: unless-stopped
    depends_on:
      backend:
        condition: service_healthy
        restart: true
    volumes_from:
      - backend
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
    environment:
      TZ: Asia/Shanghai
      HELPER_PORT: ${HELPER_PORT:-18889}
    expose:
      - "${HELPER_PORT:-18889}"

  frontend:
    build:
      context: https://github.com/ChowDPa02k/megapcs-webui.git#main
      dockerfile: Dockerfile
      args:
        NODE_IMAGE: ${NODE_IMAGE:-public.ecr.aws/docker/library/node:24-bookworm-slim}
        NPM_REGISTRY: ${NPM_REGISTRY:-https://registry.npmmirror.com}
        NGINX_IMAGE: ${NGINX_IMAGE:-public.ecr.aws/docker/library/nginx:alpine}
    platform: linux/amd64
    restart: unless-stopped
    depends_on:
      backend:
        condition: service_healthy
        restart: true
    environment:
      HELPER_URL: ${HELPER_URL:-http://helper:${HELPER_PORT:-18889}}
      BACKEND_URL: http://backend:18888
    ports:
      - "${FRONTEND_BIND:-0.0.0.0}:${FRONTEND_PORT:-4888}:80"
```

## 启用本地文件插件

在仓库根目录运行 `docker compose up -d --build`。打开「设置 → 插件」，启用插件并确认页面显示已连接和版本号。可以分别关闭「本地解压」和「文件重命名」。总开关默认关闭。三个开关对连接同一 helper 实例的所有用户生效。关闭某项功能后，helper 立即拒绝该功能的新请求。已打开的「设置」和「本地文件」页面每 15 秒同步一次，切回标签页时也会刷新。

helper 将开关保存到 `/app/config/helper.json`。请确保后端运行用户可写入 `/app/config`，并保留该挂载目录。升级到 helper 0.3.0 时，浏览器中的旧开关不会导入全局配置。请在「设置 → 插件」重新启用所需功能。

- helper 通过 Docker 套接字查找同一 Compose 项目的 `backend` 容器，随后切换到后端的非 root UID 和 GID。请确认该用户可以写入 `/app/downloads` 和 `/app/logs`。日志名为 `helper.YYYY-MM-DD-HHMMSS.log`。
- helper 默认在容器内监听 `18889`。修改 `HELPER_PORT` 后，示例中的 WebUI 会同步调整 `HELPER_URL`。单独部署 WebUI 时，请将 `HELPER_URL` 设为 WebUI 容器可以访问的地址，例如 `http://helper:18889`。
- Docker 套接字允许访问宿主机的 Docker API。只读挂载仍允许发送 API 请求。请仅在可信环境中部署，开启后端访问认证，并将 helper 端口留在容器网络内。移除 helper 服务后，「本地文件」仍可浏览，但无法删除文件。

### 解压和重命名

在「本地文件」中点击压缩包即可预览文件树。支持 7z、RAR、ZIP、tar、gzip、bzip2、cpio、xz、Zstandard 和 LZ4。分卷文件请点击首卷（例如 `.7z.001`、`.part1.rar`）或分卷 ZIP 的 `.zip` 文件。如果压缩包加密了文件名，先输入密码再预览。解压时可选择当前目录或新建一层子目录。子目录名限 1 至 80 个文字、数字、下划线或连字符。目标已存在时操作会中止。

helper 直接向选定目录写入文件。预览和解压按顺序读取分卷，不生成合卷文件，也不在临时目录中展开压缩包。请为解压后的文件预留足够的目标磁盘空间。断电、磁盘写满或手动停止容器后，目标目录可能留有不完整的文件，重试前请先检查。加密包会先做完整性测试，再解压写入。

解码工具和库随 helper 镜像安装，宿主机无需安装解压软件。7-Zip、rapidgzip、lbzip2、xz 和 pzstd 默认按容器可用的 CPU 核数启用并行解码，最多使用 8 个解码线程。实际并行度取决于压缩算法和分块方式。例如，单块 xz 和普通单帧 Zstandard 文件仍可能串行解码。

右键点击文件可重命名。多选或选择目录后，批量重命名会递归处理文件，保留目录名。检查新文件名后再确认。批量匹配使用 [qBittorrent 的 MultiRename](public/powerrename/rename-files.js)，许可见 [COPYING](public/powerrename/COPYING)。

预览、解压和重命名要求下载目录中的普通文件有已完成的下载记录。删除记录后，这些操作会停用。上游下载列表最多补查 500 条已完成的历史记录，未返回的旧记录也无法使用。重命名后，上游仍保留原路径。新路径需要有对应的下载记录才能再次解压或重命名。

### 保护共享挂载目录中的文件

「本地文件」的删除保护始终生效。选择文件时，helper 会核对整批文件的来源。确认删除时，helper 会重新检查文件和目录内容。检查期间、helper 离线或任一项无法验证时，删除按钮不可用。目录中含有其他文件、链接或空目录时，请单独选择可删除的文件。

- 下载文件须有已完成的下载记录，大小须一致，文件状态变更时间不能晚于下载完成的那一秒。通过 helper 重命名的文件还须保留原下载记录。
- 从 helper 0.2.0 起，成功解压的文件会登记在 `/app/data/helper-files.sqlite3`。请保留该数据卷。旧版解压的文件、手动放入的文件和无法匹配登记信息的文件默认禁止删除。删除压缩包的下载记录不影响已登记的解压文件。
- 当前上游下载记录未提供文件摘要，无法完全识别同一秒内发生的同路径、同大小替换。批量删除会先核验整批，再逐项执行。磁盘故障或并发修改可能导致部分文件已删除。

部署时请一并更新 WebUI 和 helper。项目自带的 Nginx 和 Vite 会拦截上游的 `/api/v1/local-files/delete`。这项保护仅覆盖「本地文件」入口。请勿向共享用户开放 Rust 后端端口。建议将私人文件放在下载挂载目录之外，或使用只读挂载保护。

### 浏览大目录和压缩包

- 目录超过 500 项时，「本地文件」改为每页 100 项。翻页会清空选择。批量重命名预览每页显示 50 行，确认操作会应用到所有匹配项。
- 压缩包预览最多返回 500 条路径，路径文本合计最多 128 KiB。文件树最多显示 1,000 个节点。预览不完整时，仍可尝试解压整个压缩包。解压上限为 50,000 个条目，路径文本合计最多 16 MiB。
- 删除和重命名单次最多核验 10,000 项，文件和目录都计入。超过限制时，请进入子目录分批操作。目录超过 250,000 项或分卷候选超过 20,000 个时，helper 会停止扫描并禁用需要核对分卷的预览和解压。

### 复跑性能测试

在仓库根目录运行以下命令。前端测试需要本机安装 Chrome，使用模拟接口。helper 测试会在容器中生成 10 万个空文件和一个含 10 万项的 ZIP，使用模拟下载记录。测试不挂载实际下载目录，也不需要 Docker 套接字。

```sh
npm ci
node scripts/bench-local.mjs
docker build -t baidupcs-rust-helper:bench ./helper
docker run --rm --memory=768m --cpus=2 --read-only \
  --tmpfs /tmp:rw,size=256m,nr_inodes=130000,mode=1777 -u 1001:1001 \
  -v "$PWD/helper:/opt/helper:ro" baidupcs-rust-helper:bench python benchmark.py
```
