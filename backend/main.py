"""
金融资产问答系统 - FastAPI 主应用
"""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from .routers.api import router
from .core.config import settings
from .services.rag_service import rag_service

# 日志配置
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

# 与 main.py 同级的 static/，用于离线 Swagger UI / ReDoc（避免 CDN 被墙导致空白页）
STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    # 启动时
    logger.info("=" * 50)
    logger.info("Financial QA System 启动中...")
    logger.info(f"模型: {settings.openai_model}")
    logger.info(f"向量库: {settings.chroma_persist_directory}")

    # 初始化 RAG 服务
    try:
        rag_service.initialize()
        logger.info("RAG 服务初始化完成")
    except Exception as e:
        logger.warning(f"RAG 初始化失败（不影响核心功能）: {e}")

    logger.info("系统启动完成 ✓")
    logger.info("=" * 50)
    yield

    # 关闭时
    logger.info("系统关闭中...")


app = FastAPI(
    title="Financial Asset QA System",
    description="金融资产问答系统 API",
    version="1.0.0",
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url="/openapi.json",
)

# CORS 配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(router, prefix="/api", tags=["QA System"])

# 本地静态资源（Swagger / ReDoc JS、CSS）
if STATIC_DIR.is_dir():
    app.mount(
        "/static",
        StaticFiles(directory=str(STATIC_DIR)),
        name="static",
    )


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    """使用同源的 Swagger UI 静态文件，不依赖 jsdelivr 等 CDN。"""
    favicon = "/static/swagger-ui/favicon-32x32.png"
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - Swagger UI",
        swagger_js_url="/static/swagger-ui/swagger-ui-bundle.js",
        swagger_css_url="/static/swagger-ui/swagger-ui.css",
        swagger_favicon_url=favicon,
    )


@app.get("/redoc", include_in_schema=False)
async def custom_redoc_html():
    return get_redoc_html(
        openapi_url=app.openapi_url,
        title=f"{app.title} - ReDoc",
        redoc_js_url="/static/redoc/redoc.standalone.js",
    )


@app.get("/", response_class=HTMLResponse)
async def root():
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Financial Asset QA System</title>
        <style>
            body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; max-width: 800px; margin: 50px auto; padding: 20px; background: #1a1a2e; color: #eee; }
            h1 { color: #00d4ff; }
            .card { background: #16213e; padding: 20px; border-radius: 10px; margin: 20px 0; }
            .btn { display: inline-block; background: #00d4ff; color: #1a1a2e; padding: 12px 24px; border-radius: 6px; text-decoration: none; font-weight: bold; margin: 10px 5px; }
            .btn:hover { background: #00a8cc; }
            code { background: #0f3460; padding: 2px 8px; border-radius: 4px; }
            pre { background: #0f3460; padding: 15px; border-radius: 8px; overflow-x: auto; }
        </style>
    </head>
    <body>
        <h1>🏦 Financial Asset QA System</h1>
        <div class="card">
            <h2>API 文档</h2>
            <p>访问以下链接使用系统 API：</p>
            <a class="btn" href="/docs">📚 Swagger UI</a>
            <a class="btn" href="/redoc">📖 ReDoc</a>
        </div>
        <div class="card">
            <h2>快速测试</h2>
            <p>使用 curl 测试 API：</p>
            <pre>curl -X POST http://localhost:8000/api/query \\
  -H "Content-Type: application/json" \\
  -d '{"question": "苹果公司当前股价是多少？"}'</pre>
        </div>
        <div class="card">
            <h2>健康检查</h2>
            <pre>curl http://localhost:8000/api/health</pre>
        </div>
    </body>
    </html>
    """
