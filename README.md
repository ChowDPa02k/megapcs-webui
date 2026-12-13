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
      BACKEND_URL: http://backend:18888
    ports:
      - "${FRONTEND_BIND:-0.0.0.0}:${FRONTEND_PORT:-4888}:80"
```
