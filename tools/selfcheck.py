# -*- coding: utf-8 -*-
"""打印急救箱 · 一键自检

检查项：
1. Python 源码能否编译（app.py / build.py / kit_files.py / tools/make_icon.py）
2. 版本号是否一致（app.py / build.py / version_info.txt / README / CHANGELOG）
3. 内联 JS 能否通过 node --check（没有 Node 则跳过并提示）
4. 内联 CSS 花括号是否配对、是否残留旧主题黑/红主色
5. 全部内嵌 PowerShell 脚本能否通过 PowerShell 解析器（非 Windows 或没有 PowerShell 则跳过）

用法：python tools/selfcheck.py
"""
import base64
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CATCH_TAIL = (
    "} catch { $e=$_.Exception; $m=$e.Message; $hr=''; "
    "try { if($e.HResult){ $hr=('0x{0:X8}' -f $e.HResult) } } catch {}; "
    "if($e.InnerException){ $m = $m + ' | ' + $e.InnerException.Message }; "
    "Out-Json @{ ok=$false; error=$m; hresult=$hr } }"
)

results = []


def record(ok, label, detail=""):
    results.append((bool(ok), label, detail))
    print("%s  %s%s" % ("PASS" if ok else "FAIL", label, (" — " + detail) if detail else ""))


def read(path):
    with io.open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        return fh.read()


def check_python():
    import py_compile
    bad = []
    for rel in ("app.py", "build.py", "kit_files.py", "embedded_ui.py", "tools/make_icon.py"):
        try:
            py_compile.compile(os.path.join(ROOT, rel), doraise=True)
        except Exception as exc:
            bad.append("%s: %s" % (rel, exc))
    record(not bad, "Python 编译", "ok" if not bad else "; ".join(bad))


def check_versions():
    app = read("app.py")
    build = read("build.py")
    vi = read("version_info.txt")
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', app, re.M)
    app_ver = m.group(1) if m else ""
    m = re.search(r'^VERSION\s*=\s*"([^"]+)"', build, re.M)
    build_ver = m.group(1) if m else ""
    m = re.search(r"StringStruct\(u'ProductVersion',\s*u'([^']+)'\)", vi)
    vi_ver = m.group(1) if m else ""
    m = re.search(r"OriginalFilename',\s*u'打印急救箱-v([^']+)\.exe'", vi)
    vi_file = m.group(1) if m else ""
    ok = bool(app_ver) and app_ver == build_ver == vi_ver == vi_file
    detail = "app=%s build=%s version_info=%s/%s" % (app_ver, build_ver, vi_ver, vi_file)
    record(ok, "版本号一致", detail)
    for doc in ("README.md", "CHANGELOG.md"):
        try:
            txt = read(doc)
        except Exception:
            txt = ""
        has = app_ver in txt
        record(has, "%s 包含当前版本号" % doc, app_ver if has else "未找到 " + app_ver)
    html = read("templates/index.html")
    record("{{VERSION}}" in html, "模板使用 {{VERSION}} 占位", "品牌副标题/版本由服务端注入")


def check_js():
    html = read("templates/index.html")
    blocks = re.findall(r"<script>(.*?)</script>", html, re.S)
    if not blocks:
        record(False, "内联 JS", "页面里找不到 <script>")
        return
    node = shutil.which("node")
    if not node:
        record(True, "内联 JS 语法（跳过）", "未安装 Node，跳过 node --check")
        return
    path = os.path.join(tempfile.gettempdir(), "pk_selfcheck.js")
    with io.open(path, "w", encoding="utf-8") as fh:
        fh.write(blocks[-1])
    p = subprocess.run([node, "--check", path], capture_output=True, text=True)
    detail = "ok" if p.returncode == 0 else ((p.stdout + p.stderr).strip()[-600:])
    record(p.returncode == 0, "内联 JS 语法", detail)


def check_css():
    html = read("templates/index.html")
    css = html.split("<style>", 1)[1].split("</style>", 1)[0]
    record(css.count("{") == css.count("}"), "CSS 花括号配对", "%d 对" % css.count("{"))
    # 旧主题特征（纸色底/朱红主色/墨黑侧栏）不应再出现
    legacy = []
    for token in ("#C6391F", "#A52C15", "#15171C", "#F1EDE2", "rgba(198,57,31", "rgba(22,24,29,"):
        if token in css:
            legacy.append(token)
    record(not legacy, "CSS 无旧主题残留色", "ok" if not legacy else ", ".join(legacy))
    # theme 备份文件与内联样式保持一致（若存在备份文件）
    try:
        theme = read("tools/theme_google.css").strip()
        record(theme == css.strip(), "theme_google.css 与内联样式一致", "ok" if theme == css.strip() else "不同步，请用 tools/theme_google.css 重新注入")
    except Exception:
        pass


def check_ps():
    app = read("app.py")
    items = []
    for m in re.finditer(r'^([A-Z][A-Z0-9_]+) = r"""(.*?)"""( \+ CATCH_TAIL)?', app, re.S | re.M):
        name, src, has_tail = m.group(1), m.group(2), m.group(3)
        if has_tail:
            src = src + CATCH_TAIL
        items.append({"name": name, "src": src})
    if not items:
        record(False, "内嵌 PowerShell", "未找到脚本常量")
        return
    ps = shutil.which("powershell.exe") or shutil.which("powershell") or shutil.which("pwsh")
    if not ps:
        record(True, "内嵌 PowerShell 语法（跳过）", "%d 段，未找到 PowerShell" % len(items))
        return
    payload = os.path.join(tempfile.gettempdir(), "pk_selfcheck_ps.json")
    with io.open(payload, "w", encoding="utf-8") as fh:
        fh.write(__import__("json").dumps(items, ensure_ascii=False))
    script = (
        "$list = (Get-Content -Raw -Encoding UTF8 $env:PK_SC_JSON) | ConvertFrom-Json\n"
        "$bad = 0\n"
        "foreach($it in $list){\n"
        "  $errs = $null\n"
        "  [void][System.Management.Automation.Language.Parser]::ParseInput($it.src, [ref]$null, [ref]$errs)\n"
        "  if($errs -and $errs.Count -gt 0){ $bad++; Write-Output ('BAD ' + $it.name + ': ' + $errs[0].Message) }\n"
        "}\n"
        "Write-Output ('checked=' + $list.Count + ' bad=' + $bad)\n"
    )
    env = dict(os.environ, PK_SC_JSON=payload, GIT_TERMINAL_PROMPT="0")
    enc = base64.b64encode(script.encode("utf-16-le")).decode("ascii")
    try:
        p = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", enc],
                           capture_output=True, env=env, timeout=60)
        out = (p.stdout or b"").decode("utf-8", errors="replace") + (p.stderr or b"").decode("utf-8", errors="replace")
    except Exception as exc:
        out = str(exc)
    m = re.search(r"checked=(\d+)\s+bad=(\d+)", out)
    if not m:
        record(False, "内嵌 PowerShell 语法", out.strip()[-400:] or "无输出")
        return
    checked, bad = int(m.group(1)), int(m.group(2))
    record(bad == 0 and checked == len(items), "内嵌 PowerShell 语法", "%d 段，bad=%d" % (checked, bad))
    if bad:
        for line in out.splitlines():
            if line.startswith("BAD "):
                print("   ", line)


def check_embedded_ui():
    """内嵌界面兜底：embedded_ui.py 必须与 templates/index.html、assets/printkit.ico 一致。"""
    try:
        if ROOT not in sys.path:
            sys.path.insert(0, ROOT)
        import embedded_ui
        html = read("templates/index.html")
        ok = embedded_ui.index_html() == html
        record(ok, "embedded_ui.py 与界面模板一致", "ok" if ok else "不一致，请运行 python tools/embed_ui.py")
        icon = os.path.join(ROOT, "assets", "printkit.ico")
        if os.path.isfile(icon):
            with open(icon, "rb") as fh:
                ico = fh.read()
            ok2 = embedded_ui.favicon_bytes() == ico
            record(ok2, "embedded_ui.py 与图标一致", "ok" if ok2 else "不一致，请运行 python tools/embed_ui.py")
    except Exception as exc:
        record(False, "embedded_ui.py 与界面模板一致", str(exc))


def main():
    os.chdir(ROOT)
    print("== PrintKit selfcheck ==")
    check_python()
    check_versions()
    check_js()
    check_css()
    check_embedded_ui()
    check_ps()
    fails = [r for r in results if not r[0]]
    print("== %d 项检查，%d 项通过，%d 项失败 ==" % (len(results), len(results) - len(fails), len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
