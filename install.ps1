# BrewBot -- Windows One-Click Installer
# PowerShell 5.1+  |  Windows 10/11
# Usage: .\install.ps1

param(
    [switch]$SkipPython,
    [switch]$SkipGit,
    [switch]$SkipTest
)

$ErrorActionPreference = "Stop"

function Write-Step { param($msg) Write-Host "" ; Write-Host "[STEP] $msg" -ForegroundColor Cyan }
function Write-OK   { param($msg) Write-Host "  [OK] $msg"  -ForegroundColor Green }
function Write-Warn { param($msg) Write-Host "  [!!] $msg"  -ForegroundColor Yellow }
function Write-Fail { param($msg) Write-Host " [ERR] $msg"  -ForegroundColor Red; exit 1 }

$PYTHON_VERSION = "3.11.9"
$VENV_DIR       = ".venv"
$REQUIREMENTS   = "requirements.txt"
$YOLO_MODEL     = "yolov8n.pt"

Write-Host "================================================" -ForegroundColor Magenta
Write-Host "  BrewBot -- UR5e Barista Simulation"             -ForegroundColor Magenta
Write-Host "  One-Click Installer  (Windows)"                 -ForegroundColor Magenta
Write-Host "================================================" -ForegroundColor Magenta

# -------------------------------------------------------
# 0. 确认在项目根目录
# -------------------------------------------------------
if (-not (Test-Path "pyproject.toml")) {
    Write-Fail "请在 brewbot 项目根目录下运行此脚本 (包含 pyproject.toml 的目录)"
}

# -------------------------------------------------------
# 1. Git
# -------------------------------------------------------
Write-Step "检查 Git"

$gitFound = $false
try {
    $gitOut = & git --version 2>&1
    if ($gitOut -match "git version") { $gitFound = $true; Write-OK "已安装: $gitOut" }
} catch { }

if ((-not $gitFound) -and (-not $SkipGit)) {
    Write-Warn "Git 未找到，通过 winget 安装..."
    winget install --id Git.Git -e --source winget --silent --accept-package-agreements --accept-source-agreements
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" +
                [System.Environment]::GetEnvironmentVariable("Path","User")
    Write-OK "Git 安装完成"
}

# -------------------------------------------------------
# 2. Python 3.11
# -------------------------------------------------------
Write-Step "检查 Python 3.11"

# 返回 python.exe 的完整路径，失败返回空字符串
function Find-Python311Exe {
    # 常见命令名列表
    $cmds = @("python3.11", "python3", "python")
    foreach ($cmd in $cmds) {
        $exePath = (Get-Command $cmd -ErrorAction SilentlyContinue).Source
        if ($exePath) {
            $verOut = & $exePath --version 2>&1
            if ($verOut -match "Python 3\.11") { return $exePath }
        }
    }
    # py launcher（Python Launcher for Windows）
    $pyLauncher = (Get-Command py -ErrorAction SilentlyContinue).Source
    if ($pyLauncher) {
        $verOut = & $pyLauncher "-3.11" --version 2>&1
        if ($verOut -match "Python 3\.11") {
            # 从 launcher 获取真实路径
            $realPath = & $pyLauncher "-3.11" -c "import sys; print(sys.executable)" 2>&1
            if (Test-Path $realPath) { return $realPath }
        }
    }
    return ""
}

$PYTHON_EXE = Find-Python311Exe

if (($PYTHON_EXE -eq "") -and (-not $SkipPython)) {
    Write-Warn "Python 3.11 未找到，通过 winget 安装 $PYTHON_VERSION ..."
    winget install --id Python.Python.3.11 -e --source winget --silent --accept-package-agreements --accept-source-agreements
    $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" +
                [System.Environment]::GetEnvironmentVariable("Path","User")
    $PYTHON_EXE = Find-Python311Exe
    if ($PYTHON_EXE -eq "") {
        Write-Fail "Python 安装后仍未找到。请关闭并重新打开 PowerShell 后再运行此脚本。"
    }
    Write-OK "Python $PYTHON_VERSION 安装完成"
} elseif ($PYTHON_EXE -ne "") {
    $verOut = & $PYTHON_EXE --version 2>&1
    Write-OK "已安装: $verOut  ($PYTHON_EXE)"
} else {
    Write-Fail "Python 3.11 未安装。请访问 https://www.python.org/downloads/ 手动安装后重试。"
}

# -------------------------------------------------------
# 3. 创建虚拟环境
# -------------------------------------------------------
Write-Step "创建虚拟环境 ($VENV_DIR)"

if (Test-Path $VENV_DIR) {
    Write-Warn "虚拟环境已存在，跳过创建"
} else {
    & $PYTHON_EXE -m venv $VENV_DIR
    Write-OK "虚拟环境创建完成"
}

$PIP_EXE    = "$VENV_DIR\Scripts\pip.exe"
$PYTHON_VENV = "$VENV_DIR\Scripts\python.exe"

if (-not (Test-Path $PIP_EXE)) {
    Write-Fail "虚拟环境损坏，请删除 $VENV_DIR 目录后重新运行"
}

# -------------------------------------------------------
# 4. 升级 pip
# -------------------------------------------------------
Write-Step "升级 pip"
& $PYTHON_VENV -m pip install --upgrade pip --quiet
Write-OK "pip 升级完成"

# -------------------------------------------------------
# 5. 安装 Python 依赖
# -------------------------------------------------------
Write-Step "安装 Python 依赖包 (约 2-5 分钟，取决于网速)"

if (-not (Test-Path $REQUIREMENTS)) {
    Write-Fail "找不到 $REQUIREMENTS，请确认文件存在"
}

& $PIP_EXE install -r $REQUIREMENTS
Write-OK "所有依赖安装完成"

# -------------------------------------------------------
# 6. 验证关键包
# -------------------------------------------------------
Write-Step "验证关键包导入"

$checkCode = "import pybullet, ikpy, cv2, ultralytics, fastapi, structlog; print('pybullet:', pybullet.__version__); print('cv2:', cv2.__version__); print('fastapi:', fastapi.__version__); print('ALL OK')"
& $PYTHON_VENV -c $checkCode
Write-OK "关键包验证通过"

# -------------------------------------------------------
# 7. 预下载 YOLOv8n 权重
# -------------------------------------------------------
Write-Step "预下载 YOLOv8n 模型权重"

if (Test-Path $YOLO_MODEL) {
    Write-OK "$YOLO_MODEL 已存在，跳过下载"
} else {
    Write-Host "  正在下载 yolov8n.pt (~6 MB)..." -ForegroundColor Gray
    & $PYTHON_VENV -c "from ultralytics import YOLO; YOLO('yolov8n.pt')"
    Write-OK "YOLOv8n 权重下载完成"
}

# -------------------------------------------------------
# 8. 创建输出目录
# -------------------------------------------------------
Write-Step "创建输出目录"

foreach ($dir in @("outputs\vision", "outputs\logs")) {
    if (-not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    Write-OK $dir
}

# -------------------------------------------------------
# 9. 生成快捷启动脚本
# -------------------------------------------------------
Write-Step "生成启动脚本"

Set-Content "run_api.bat" "@echo off`r`necho Starting BrewBot API on http://localhost:8000`r`ncall .venv\Scripts\activate.bat`r`npython -m uvicorn src.api.main:app --host 0.0.0.0 --port 8000 --reload`r`npause"
Write-OK "run_api.bat"

Set-Content "run_dashboard.bat" "@echo off`r`necho Starting Dashboard on http://localhost:8501`r`ncall .venv\Scripts\activate.bat`r`nstreamlit run src/dashboard/app.py --server.port 8501`r`npause"
Write-OK "run_dashboard.bat"

Set-Content "run_test_env.bat" "@echo off`r`necho Running environment test...`r`ncall .venv\Scripts\activate.bat`r`npython scripts/test_env.py`r`npause"
Write-OK "run_test_env.bat"

Set-Content "run_test_vision.bat" "@echo off`r`necho Running vision test...`r`ncall .venv\Scripts\activate.bat`r`npython scripts/test_vision.py`r`npause"
Write-OK "run_test_vision.bat"

# -------------------------------------------------------
# 10. 冒烟测试
# -------------------------------------------------------
if (-not $SkipTest) {
    Write-Step "冒烟测试：导入所有 BrewBot 模块"
    $smokeCode = "import sys; sys.path.insert(0,'src'); from simulation.config import SimConfig; from vision.cup_detector import CupDetector; from planning.ik_solver import IKSolver; from control.recipe import RecipeLoader; print('All modules OK')"
    & $PYTHON_VENV -c $smokeCode
    Write-OK "冒烟测试通过"
}

# -------------------------------------------------------
# 完成
# -------------------------------------------------------
Write-Host ""
Write-Host "================================================" -ForegroundColor Green
Write-Host "  安装完成！BrewBot 已就绪" -ForegroundColor Green
Write-Host "================================================" -ForegroundColor Green
Write-Host ""
Write-Host "  快捷命令：" -ForegroundColor White
Write-Host "    run_test_env.bat     -> 仿真环境测试 (有 GUI)" -ForegroundColor White
Write-Host "    run_test_vision.bat  -> 视觉管道测试" -ForegroundColor White
Write-Host "    run_api.bat          -> API 服务 http://localhost:8000" -ForegroundColor White
Write-Host "    run_dashboard.bat    -> 仪表盘  http://localhost:8501" -ForegroundColor White
Write-Host ""
Write-Host "  API 文档：http://localhost:8000/docs" -ForegroundColor Gray
Write-Host "  Metrics：  http://localhost:8000/metrics" -ForegroundColor Gray
Write-Host ""
