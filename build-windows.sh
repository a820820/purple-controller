#!/bin/bash
# 使用 Docker 打包 Windows EXE

PROJECT_DIR="/root/.openclaw/workspace/projects/purple-controller"
OUTPUT_DIR="$PROJECT_DIR/dist"

echo "=========================================="
echo "使用 Docker 打包 Windows EXE"
echo "=========================================="

# 检查 Docker
if ! command -v docker &> /dev/null; then
    echo "正在安装 Docker..."
    apt-get update -qq
    apt-get install -y -qq docker.io
    systemctl start docker
fi

# 创建临时 Dockerfile
cat > /tmp/Dockerfile.pyinstaller << 'EOF'
FROM python:3.11-windowsservercore-ltsc2022

# 安装 PyInstaller
RUN pip install pyinstaller

# 设置工作目录
WORKDIR /build

# 默认命令
CMD ["pyinstaller", "--help"]
EOF

# 使用 cdrx/pyinstaller-windows 镜像（已经配置好的）
echo "拉取 Windows 打包镜像..."
docker pull cdrx/pyinstaller-windows:python3 2>/dev/null || echo "镜像拉取失败，尝试替代方案"

# 如果上面的镜像不行，使用 Python 官方镜像交叉编译
echo ""
echo "尝试使用 Python 官方镜像..."
docker pull python:3.11-slim

# 创建打包脚本
cat > /tmp/build_windows.sh << 'INNEREOF'
#!/bin/bash
cd /project
pip install -r requirements.txt
pip install pyinstaller
pyinstaller --onefile --name "PURPLE-Controller" --console controller.py
INNEREOF

# 运行打包
docker run --rm \
    -v "$PROJECT_DIR:/project" \
    -v "$OUTPUT_DIR:/project/dist" \
    python:3.11-slim \
    bash /project/build_windows.sh 2>/dev/null || echo "Docker 方式失败"

echo ""
echo "=========================================="
echo "打包完成（或失败）"
echo "输出目录: $OUTPUT_DIR"
echo "=========================================="
