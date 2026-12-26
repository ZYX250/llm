# -*- coding: utf-8 -*-
"""
start.py — 科研助手 Agent 系统一键启动
同时拉起后端(uvicorn:8000)与前端(vite:5173)，按 Ctrl+C 停止。
首次运行时若缺少 backend/.venv 或 frontend/node_modules，会自动初始化环境。
用法：
  python start.py               启动（首次自动初始化）
  python start.py --setup-only  只初始化环境，不启动服务
"""
import os
import shutil
import socket
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
BACKEND = os.path.join(ROOT, "backend")
FRONTEND = os.path.join(ROOT, "frontend")
PY = os.path.join(BACKEND, ".venv", "Scripts", "python.exe")
BACKEND_REQ = os.path.join(BACKEND, "requirements.txt")
NODE_MODULES = os.path.join(FRONTEND, "node_modules")
ENV_FILE = os.path.join(BACKEND, ".env")
ENV_EXAMPLE = os.path.join(BACKEND, ".env.example")


def wait_port(port, timeout=40):
    end = time.time() + timeout
    while time.time() < end:
        try:
            s = socket.create_connection(("127.0.0.1", port), 1)
            s.close()
            return True
        except OSError:
            time.sleep(0.5)
    return False


def port_in_use(port):
    try:
        s = socket.create_connection(("127.0.0.1", port), 0.5)
        s.close()
        return True
    except OSError:
        return False


def _run(cmd, cwd, label):
    print("[setup] " + label + " ...")
    try:
        result = subprocess.run(cmd, cwd=cwd)
        if result.returncode != 0:
            print("[ERR] " + label + " 失败（退出码 " + str(result.returncode) + "）")
            return False
        return True
    except FileNotFoundError as e:
        print("[ERR] 找不到命令：" + str(e))
        return False
    except Exception as e:
        print("[ERR] " + label + " 失败：" + str(e))
        return False


def ensure_env_file():
    if os.path.exists(ENV_FILE):
        return True
    if not os.path.exists(ENV_EXAMPLE):
        print("[WARN] 未找到 backend/.env.example，跳过 .env 初始化。")
        return True
    try:
        shutil.copyfile(ENV_EXAMPLE, ENV_FILE)
    except OSError as e:
        print("[ERR] 无法创建 backend/.env：" + str(e))
        return False
    print("[WARN] 已从 backend/.env.example 创建 backend/.env，请填写 DASHSCOPE_API_KEY。")
    print("       不填写也能启动，但问答/翻译/语义核验/Agent 等 AI 功能会降级。")
    return True


def ensure_backend():
    if not os.path.exists(PY):
        print("[setup] 未检测到 backend/.venv，开始创建 Python 虚拟环境 ...")
        if not _run([sys.executable, "-m", "venv", os.path.join(BACKEND, ".venv")],
                    ROOT, "创建 backend/.venv"):
            return False
    if not os.path.exists(PY):
        print("[ERR] 虚拟环境创建后仍未找到 backend/.venv/Scripts/python.exe。")
        return False

    check_code = "import fastapi, uvicorn, pymupdf, rapidocr_onnxruntime, networkx, pandas, matplotlib"
    check = subprocess.run([PY, "-c", check_code], cwd=BACKEND,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if check.returncode == 0:
        print("[setup] Python 依赖已就绪。")
        return True

    print("[setup] 检测到 Python 依赖不完整，开始安装 backend/requirements.txt ...")
    if not _run([PY, "-m", "pip", "install", "-r", BACKEND_REQ], BACKEND,
                "安装 Python 依赖"):
        return False
    check = subprocess.run([PY, "-c", check_code], cwd=BACKEND,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if check.returncode != 0:
        print("[ERR] Python 依赖安装后仍无法导入核心模块，请检查 requirements.txt 与网络。")
        return False
    print("[setup] Python 依赖安装完成。")
    return True


def ensure_frontend():
    if os.path.isdir(NODE_MODULES):
        print("[setup] 前端依赖已就绪。")
        return True
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        print("[ERR] 未找到 npm。请先安装 Node.js 22+，再重新运行 start.py。")
        return False
    if not _run([npm, "install", "--no-audit", "--no-fund"], FRONTEND,
                "安装前端依赖（npm install）"):
        return False
    if not os.path.isdir(NODE_MODULES):
        print("[ERR] npm install 结束，但 frontend/node_modules 仍不存在。")
        return False
    print("[setup] 前端依赖安装完成。")
    return True


def setup_environment():
    print("[setup] 检查并初始化运行环境（首次需要联网，可能需要几分钟）...")
    if not ensure_env_file():
        return False
    if not ensure_backend():
        return False
    if not ensure_frontend():
        return False
    print("[setup] 环境初始化完成。")
    return True


def main():
    if "--setup-only" in sys.argv:
        sys.exit(0 if setup_environment() else 1)

    busy = [p for p in (8000, 5173) if port_in_use(p)]
    if busy:
        print("检测到端口已被占用：" + "、".join(str(p) for p in busy))
        print("已有服务在运行，请直接访问 http://localhost:5173；如需重启，请先关闭旧服务。")
        return
    if not setup_environment():
        print("[ERR] 环境初始化失败，未启动服务。请根据上面的提示处理后重试。")
        return
    procs = []
    try:
        print("[1/2] 启动后端 (uvicorn:8000) ...")
        procs.append(subprocess.Popen(
            [PY, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"],
            cwd=BACKEND))
        print("[2/2] 启动前端 (vite:5173) ...")
        if os.name == "nt":
            procs.append(subprocess.Popen(["npm.cmd", "run", "dev"], cwd=FRONTEND))
        else:
            procs.append(subprocess.Popen(["npm", "run", "dev"], cwd=FRONTEND))

        ok_b = wait_port(8000)
        ok_f = wait_port(5173)
        if ok_b and ok_f:
            print("\n[OK] 科研助手 Agent 系统已启动：")
            print("   访问 http://localhost:5173")
            print("   后端接口：http://localhost:8000  (docs: /docs)")
        else:
            print("\n[WARN] 未完全就绪：后端" + ("OK" if ok_b else "失败")
                  + " / 前端" + ("OK" if ok_f else "失败"))
        print("按 Ctrl+C 停止服务 ...")

        test_sec = float(os.environ.get("START_TEST_SECONDS", "0"))
        end = time.time() + test_sec if test_sec > 0 else None
        while True:
            time.sleep(1)
            if end and time.time() >= end:
                break
    except KeyboardInterrupt:
        print("\n正在停止 ...")
    finally:
        for p in procs:
            try:
                p.terminate()
            except Exception:
                pass
        time.sleep(1)
        for p in procs:
            try:
                p.kill()
            except Exception:
                pass
        print("服务已停止")


if __name__ == "__main__":
    main()
