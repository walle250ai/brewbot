#!/usr/bin/env bash
# BrewBot — Linux / macOS One-Click Installer
# 用法: chmod +x install.sh && ./install.sh
#
# 测试环境: Ubuntu 22.04 LTS / macOS 13+ (Ventura)

set -euo pipefail

PYTHON_VERSION="3.11"
VENV_DIR=".venv"
REQUIREMENTS="requirements.txt"
YOLO_MODEL="yolov8n.pt"

# ── 颜色 ─────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; MAGENTA='\033[0;35m'; NC='\033[0m'

step() { echo -e "\n${CYAN}[STEP]${NC} $1"; }
ok()   { echo -e "  ${GREEN}[OK]${NC} $1"; }
warn() { echo -e "  ${YELLOW}[!!]${NC} $1"; }
fail() { echo -e "  ${RED}[ERR]${NC} $1"; exit 1; }

echo -e "${MAGENTA}"
cat << 'EOF'
  ╔══════════════════════════════════════════╗
  ║   BrewBot — UR5e Barista Simulation      ║
  ║   One-Click Installer  (Linux / macOS)   ║
  ╚══════════════════════════════════════════╝
EOF
echo -e "${NC}"

# ── 0. 确认项目根目录 ─────────────────────────────────────────
[[ -f "pyproject.toml" ]] || fail "请在 brewbot 项目根目录下运行此脚本"

OS="$(uname -s)"

# ── 1. 检查 / 安装系统依赖 ────────────────────────────────────
step "检查系统依赖 (Git, Python $PYTHON_VERSION)"

install_system_deps_linux() {
    warn "Linux: 通过 apt 安装依赖"
    sudo apt-get update -qq
    sudo apt-get install -y -qq \
        git \
        python3.11 python3.11-venv python3.11-dev python3-pip \
        libgl1-mesa-glx libglib2.0-0 libsm6 libxrender1 libxext6 \
        libgomp1
    ok "系统依赖安装完成"
}

install_system_deps_mac() {
    if ! command -v brew &>/dev/null; then
        warn "Homebrew 未安装，正在安装..."
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
    fi
    warn "macOS: 通过 Homebrew 安装依赖"
    brew install git python@3.11
    ok "系统依赖安装完成"
}

# Git
if ! command -v git &>/dev/null; then
    warn "Git 未找到，尝试安装..."
    [[ "$OS" == "Linux" ]] && sudo apt-get install -y -qq git
    [[ "$OS" == "Darwin" ]] && brew install git
fi
ok "Git: $(git --version)"

# Python 3.11
find_python311() {
    for cmd in python3.11 python3 python; do
        if command -v "$cmd" &>/dev/null; then
            ver=$("$cmd" --version 2>&1 || true)
            if echo "$ver" | grep -q "Python 3\.11"; then
                echo "$cmd"; return 0
            fi
        fi
    done
    return 1
}

PYTHON_CMD=$(find_python311 || true)

if [[ -z "$PYTHON_CMD" ]]; then
    warn "Python 3.11 未找到，尝试安装..."
    if [[ "$OS" == "Linux" ]]; then
        install_system_deps_linux
    elif [[ "$OS" == "Darwin" ]]; then
        install_system_deps_mac
    else
        fail "不支持的系统: $OS。请手动安装 Python 3.11"
    fi
    PYTHON_CMD=$(find_python311 || fail "Python 3.11 安装后仍未找到，请检查 PATH")
fi

ok "Python: $($PYTHON_CMD --version)"

# Linux: 确保 OpenGL 库存在（PyBullet headless 需要）
if [[ "$OS" == "Linux" ]]; then
    if ! dpkg -s libgl1-mesa-glx &>/dev/null 2>&1; then
        warn "安装 OpenGL 库 (PyBullet headless 必需)..."
        sudo apt-get install -y -qq libgl1-mesa-glx libglib2.0-0 libgomp1
    fi
fi

# ── 2. 创建虚拟环境 ───────────────────────────────────────────
step "创建虚拟环境 ($VENV_DIR)"
if [[ -d "$VENV_DIR" ]]; then
    warn "虚拟环境已存在，跳过创建"
else
    "$PYTHON_CMD" -m venv "$VENV_DIR"
    ok "虚拟环境创建完成"
fi

PIP="$VENV_DIR/bin/pip"
PYTHON_VENV="$VENV_DIR/bin/python"

[[ -f "$PIP" ]] || fail "虚拟环境损坏，请删除 $VENV_DIR 后重新运行"

# ── 3. 升级 pip ───────────────────────────────────────────────
step "升级 pip"
"$PYTHON_VENV" -m pip install --upgrade pip --quiet
ok "pip 已升级"

# ── 4. 安装依赖 ───────────────────────────────────────────────
step "安装 Python 依赖包 (约 2-5 分钟)"
[[ -f "$REQUIREMENTS" ]] || fail "找不到 $REQUIREMENTS"

"$PIP" install -r "$REQUIREMENTS"
ok "所有依赖安装完成"

# ── 5. 验证关键包 ─────────────────────────────────────────────
step "验证关键包"
"$PYTHON_VENV" - << 'PYEOF'
import pybullet, ikpy, cv2, ultralytics, fastapi, structlog
print(f"  pybullet: {pybullet.__version__}")
print(f"  ikpy:     {ikpy.__version__}")
print(f"  cv2:      {cv2.__version__}")
print(f"  fastapi:  {fastapi.__version__}")
print("  ALL OK")
PYEOF
ok "关键包验证通过"

# ── 6. 预下载 YOLOv8 权重 ────────────────────────────────────
step "预下载 YOLOv8n 模型权重"
if [[ -f "$YOLO_MODEL" ]]; then
    ok "$YOLO_MODEL 已存在，跳过"
else
    echo "  正在下载 yolov8n.pt (~6 MB)..."
    "$PYTHON_VENV" -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"
    ok "YOLOv8n 下载完成"
fi

# ── 7. 创建目录结构 ───────────────────────────────────────────
step "创建输出目录"
mkdir -p outputs/vision outputs/logs
ok "outputs/vision  outputs/logs"

# ── 8. 生成启动脚本 ───────────────────────────────────────────
step "生成启动脚本"

cat > run_api.sh << 'EOF'
#!/usr/bin/env bash
source .venv/bin/activate
echo "Starting BrewBot API on http://localhost:8000"
python -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload
EOF
chmod +x run_api.sh
ok "run_api.sh"

cat > run_dashboard.sh << 'EOF'
#!/usr/bin/env bash
source .venv/bin/activate
echo "Starting BrewBot Dashboard on http://localhost:8501"
streamlit run src/dashboard/app.py --server.port 8501
EOF
chmod +x run_dashboard.sh
ok "run_dashboard.sh"

cat > run_test_env.sh << 'EOF'
#!/usr/bin/env bash
source .venv/bin/activate
echo "Running environment smoke test..."
python scripts/test_env.py
EOF
chmod +x run_test_env.sh
ok "run_test_env.sh"

cat > run_test_vision.sh << 'EOF'
#!/usr/bin/env bash
source .venv/bin/activate
echo "Running vision pipeline test..."
python scripts/test_vision.py
EOF
chmod +x run_test_vision.sh
ok "run_test_vision.sh"

# ── 9. 冒烟测试 ──────────────────────────────────────────────
step "冒烟测试：导入所有 BrewBot 模块"
"$PYTHON_VENV" - << 'PYEOF'
import sys
sys.path.insert(0, 'src')
from simulation.config import SimConfig
from simulation.environment import BrewBotEnv
from simulation.workspace import Workspace
from vision.sim_camera import SimCamera
from vision.cup_detector import CupDetector
from vision.pipeline import VisionPipeline
from planning.ik_solver import IKSolver
from planning.trajectory import TrajectoryPlanner
from control.recipe import RecipeLoader
print("All BrewBot modules imported successfully")
PYEOF
ok "冒烟测试通过"

# ── 完成 ──────────────────────────────────────────────────────
echo -e "${GREEN}"
cat << 'EOF'
  ╔══════════════════════════════════════════╗
  ║   安装完成！  BrewBot 已就绪             ║
  ╚══════════════════════════════════════════╝

  快捷命令：
    ./run_test_env.sh      → 仿真环境冒烟测试
    ./run_test_vision.sh   → 视觉管道测试
    ./run_api.sh           → 启动 API 服务 (http://localhost:8000)
    ./run_dashboard.sh     → 启动 Streamlit 仪表盘 (http://localhost:8501)

  API 文档：http://localhost:8000/docs
  Prometheus：http://localhost:8000/metrics

EOF
echo -e "${NC}"
