#!/bin/bash
# 金融资产问答系统 - 启动脚本

set -e

echo "======================================"
echo "  Financial QA System 启动脚本"
echo "======================================"

# 设置 HuggingFace 镜像（解决国内网络问题）
export HF_ENDPOINT=${HF_ENDPOINT:-"https://hf-mirror.com"}

# 检查 Python 版本
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python 版本: $python_version"

# 进入后端目录
cd "$(dirname "$0")/backend"

# 创建数据目录
mkdir -p data/chroma_db data/documents logs

# 检查并安装依赖
if [ ! -d "venv" ]; then
    echo ""
    echo "[1/4] 创建虚拟环境..."
    python3 -m venv venv
fi

echo "[2/4] 激活虚拟环境..."
source venv/bin/activate

echo "[3/4] 安装依赖..."
pip install --upgrade pip -q
pip install -r requirements.txt -q

# 复制环境变量文件
if [ ! -f .env ]; then
    echo ""
    echo "[4/4] 创建 .env 文件..."
    cp .env.example .env
    echo ""
    echo "⚠️  请编辑 .env 文件，填入你的 OPENAI_API_KEY"
    echo "   然后重新运行此脚本"
    exit 1
fi

echo ""
echo "======================================"
echo "  所有依赖已安装！"
echo "======================================"
echo ""
echo "启动后端服务..."
echo "  API: http://localhost:8000"
echo "  文档: http://localhost:8000/docs"
echo ""
echo "按 Ctrl+C 停止服务"
echo "======================================"
echo ""

# 启动服务
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
