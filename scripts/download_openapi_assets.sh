#!/usr/bin/env bash
# 下载 Swagger UI / ReDoc 静态资源到 backend/static，解决 CDN 不可达时 /docs、/redoc 空白页
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SWAGGER_DIR="$ROOT/backend/static/swagger-ui"
REDOCDIR="$ROOT/backend/static/redoc"
mkdir -p "$SWAGGER_DIR" "$REDOCDIR"
VER_SWAGGER="5.17.14"
VER_REDOC="2.1.3"
echo "Downloading Swagger UI $VER_SWAGGER ..."
curl -fsSL "https://unpkg.com/swagger-ui-dist@${VER_SWAGGER}/swagger-ui-bundle.js" \
  -o "$SWAGGER_DIR/swagger-ui-bundle.js"
curl -fsSL "https://unpkg.com/swagger-ui-dist@${VER_SWAGGER}/swagger-ui.css" \
  -o "$SWAGGER_DIR/swagger-ui.css"
curl -fsSL "https://unpkg.com/swagger-ui-dist@${VER_SWAGGER}/favicon-32x32.png" \
  -o "$SWAGGER_DIR/favicon-32x32.png" || true
echo "Downloading ReDoc $VER_REDOC ..."
curl -fsSL "https://unpkg.com/redoc@${VER_REDOC}/bundles/redoc.standalone.js" \
  -o "$REDOCDIR/redoc.standalone.js"
echo "Done. Restart backend and open http://localhost:8000/docs"
