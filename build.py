# -*- coding: utf-8 -*-
"""
一键打包：python build.py
依赖：pip install pyinstaller（本机已装 6.22.3）
可选参数：python build.py --test   # 打一个不带管理员清单的测试版（不弹 UAC，供无头验证）
"""
import hashlib
import os

import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)

APP_NAME = "打印急救箱"
VERSION = "1.3.0-beta.4"


def build(test=False):
    name = "PrintKit-test" if test else "%s-v%s" % (APP_NAME, VERSION)
    dist = os.path.join(HERE, "dist_test" if test else "dist")
    work = os.path.join(HERE, "build_test" if test else "build")
    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile",
        "--console" if test else "--windowed",
        "--name", name,
        "--icon", os.path.join(HERE, "assets", "printkit.ico"),
        "--version-file", os.path.join(HERE, "version_info.txt"),
        "--add-data", os.path.join(HERE, "templates") + ";templates",
        "--add-data", os.path.join(HERE, "assets") + ";assets",
        "--distpath", dist,
        "--workpath", work,
        "--specpath", work,
        "--exclude-module", "tkinter",
        "--exclude-module", "unittest",
        "--exclude-module", "pydoc",
        "--exclude-module", "doctest",
        "--collect-submodules", "pystray",
    ]
    if not test:
        args.append("--uac-admin")  # 嵌入 requireAdministrator 清单
    args.append(os.path.join(HERE, "app.py"))
    print(">>", " ".join(args))
    code = subprocess.call(args, cwd=HERE)
    if code != 0:
        sys.exit(code)
    exe = os.path.join(dist, name + ".exe")
    print("OK ->", exe, "%.1f MB" % (os.path.getsize(exe) / 1048576.0))
    digest = hashlib.sha256(open(exe, "rb").read()).hexdigest()
    print("SHA256", digest)


if __name__ == "__main__":
    build(test="--test" in sys.argv)
