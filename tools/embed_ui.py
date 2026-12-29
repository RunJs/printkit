# -*- coding: utf-8 -*-
"""把界面模板与图标压缩内嵌为 embedded_ui.py，供 exe 在临时解包目录被清理时兜底。

用法：
    python tools/embed_ui.py          # 重新生成 embedded_ui.py
    python tools/embed_ui.py --check  # 只检查 embedded_ui.py 是否与当前模板一致（自检用，不写文件）

为什么需要它：
    PyInstaller 单文件版运行时会把 templates/index.html 解包到 %TEMP%\\_MEIxxxx。
    若该目录被清理工具（或误操作）删掉，程序就会报「界面文件缺失」。
    这里把模板与 favicon 压缩后直接编进 embedded_ui.py，随 exe 一起打包；
    运行时优先读磁盘模板，读不到就用内嵌副本，界面永远打得开。
"""
import base64
import hashlib
import io
import os
import sys
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TPL = os.path.join(ROOT, "templates", "index.html")
ICO = os.path.join(ROOT, "assets", "printkit.ico")
OUT = os.path.join(ROOT, "embedded_ui.py")


def _wrap(b64, width=110):
    return "\n".join('    "%s"' % b64[i:i + width] for i in range(0, len(b64), width))


def render_module():
    with io.open(TPL, "r", encoding="utf-8", newline="") as fh:
        html = fh.read()
    raw = html.encode("utf-8")
    icon = b""
    if os.path.isfile(ICO):
        with open(ICO, "rb") as fh:
            icon = fh.read()
    html_z = base64.b64encode(zlib.compress(raw, 9)).decode("ascii")
    icon_z = base64.b64encode(zlib.compress(icon, 9)).decode("ascii") if icon else ""
    digest = hashlib.sha256(raw).hexdigest()
    lines = [
        "# -*- coding: utf-8 -*-",
        '"""自动生成，请勿手改：由 tools/embed_ui.py 从 templates/index.html 与 assets/printkit.ico 生成。"""',
        "import base64",
        "import zlib",
        "",
        'INDEX_SHA256 = "%s"' % digest,
        "",
        "_INDEX_Z = (",
        _wrap(html_z),
        ")",
        "",
        "_ICON_Z = (",
        _wrap(icon_z) if icon_z else '    ""',
        ")",
        "",
        "",
        "def index_html():",
        '    """内嵌的界面模板（UTF-8 字符串）。"""',
        '    return zlib.decompress(base64.b64decode(_INDEX_Z)).decode("utf-8")',
        "",
        "",
        "def favicon_bytes():",
        '    """内嵌的 favicon（ICO 字节；没有则为空）。"""',
        '    if not _ICON_Z:',
        '        return b""',
        '    return zlib.decompress(base64.b64decode(_ICON_Z))',
        "",
    ]
    return "\n".join(lines)


def current_html_sha():
    with io.open(TPL, "r", encoding="utf-8", newline="") as fh:
        return hashlib.sha256(fh.read().encode("utf-8")).hexdigest()


def main():
    check = "--check" in sys.argv
    content = render_module()
    sha = current_html_sha()
    if check:
        ok = False
        if os.path.isfile(OUT):
            with io.open(OUT, "r", encoding="utf-8") as fh:
                old = fh.read()
            ok = ("INDEX_SHA256 = \"%s\"" % sha) in old
        if ok:
            print("embedded_ui.py 与模板一致（sha256 %s）" % sha[:16])
            return 0
        print("embedded_ui.py 与模板不一致，请运行 python tools/embed_ui.py")
        return 1
    with io.open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(content)
    print("生成 embedded_ui.py：模板 sha256 %s，%d 字节" % (sha[:16], os.path.getsize(OUT)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
