# -*- coding: utf-8 -*-
"""
打印急救箱 PrintKit v1.3.0-beta.17
==========================================================
单文件、免安装的 Windows 打印运维工具箱（纯 Python 标准库 + 系统自带 PowerShell）。

场景：Windows 7/11 主机共享打印机，Windows 10 与 Linux（UOS / 麒麟 / Deepin / Ubuntu）客户端连接；
      机型涵盖老式惠普（1020/1027 无网口）、新式惠普、奔图、兄弟。

形态：双击 exe -> 提权 -> 启动 127.0.0.1 本地服务 -> 默认浏览器打开工作台。
      所有操作通过本机 PowerShell / 系统命令完成，不联网、不采集数据。
"""
import argparse
import base64
import ctypes
import datetime
import html as html_lib
import ipaddress
import json
import os
import platform
import re
import secrets
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import zipfile
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from kit_files import KIT_FILES, gbk_crlf

APP_NAME = "打印急救箱"
APP_ID = "PrintKit"
VERSION = "1.3.0-beta.17"
DISPLAY_VERSION = "1.3.0 内测"
IS_WINDOWS = os.name == "nt"

# --------------------------------------------------------------------------
# 目录约定（v1.2 起）
#   程序数据统一放 %LOCALAPPDATA%\PrintKit（驱动仓库、台账、会话），
#   日志/注册表备份放 %TEMP%\PrintKit；**不在 exe 旁生成任何文件夹**，
#   这样退出后删掉 exe 就算清理干净，用户不会看到一堆残留目录。
# --------------------------------------------------------------------------
if getattr(sys, "frozen", False):
    APP_DIR = os.path.dirname(os.path.abspath(sys.executable))
    BUNDLE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
else:
    APP_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = APP_DIR

TPL_DIR = os.path.join(BUNDLE_DIR, "templates")
LOG_ROOT = os.path.join(tempfile.gettempdir(), "PrintKit")
LOG_DIR = os.path.join(LOG_ROOT, "logs")
BACKUP_DIR = os.path.join(LOG_ROOT, "backup")

# 界面模板与图标：优先读磁盘；临时解包目录被清理工具删掉时，退回 embedded_ui 内嵌副本。
UI_CACHE = {"index": None, "favicon": None, "source": ""}


def _ui_template():
    """返回界面 HTML 原文（未替换占位符）。冻结版首次读入后缓存在内存里，之后目录被删也不受影响。"""
    if getattr(sys, "frozen", False) and UI_CACHE["index"] is not None:
        return UI_CACHE["index"]
    path = os.path.join(TPL_DIR, "index.html")
    disk_err = None
    try:
        with open(path, "r", encoding="utf-8") as fh:
            html = fh.read()
        if getattr(sys, "frozen", False):
            UI_CACHE["index"] = html
            UI_CACHE["source"] = "disk"
        return html
    except Exception as exc:
        disk_err = exc
    try:
        from embedded_ui import index_html
        html = index_html()
        if getattr(sys, "frozen", False):
            UI_CACHE["index"] = html
            UI_CACHE["source"] = "embedded"
        return html
    except Exception as emb_exc:
        raise RuntimeError("模板文件读不到（%s），内嵌副本也不可用（%s）" % (disk_err, emb_exc))


def _ui_favicon():
    if getattr(sys, "frozen", False) and UI_CACHE["favicon"] is not None:
        return UI_CACHE["favicon"]
    data = b""
    try:
        with open(os.path.join(BUNDLE_DIR, "assets", "printkit.ico"), "rb") as fh:
            data = fh.read()
    except Exception:
        try:
            from embedded_ui import favicon_bytes
            data = favicon_bytes() or b""
        except Exception:
            data = b""
    if getattr(sys, "frozen", False):
        UI_CACHE["favicon"] = data
    return data


def _pick_work_dir():
    """只选用户级目录：LOCALAPPDATA\\PrintKit，失败才退 TEMP\\PrintKit。"""
    bases = [
        os.path.join(os.environ.get("LOCALAPPDATA") or tempfile.gettempdir(), "PrintKit"),
        os.path.join(tempfile.gettempdir(), "PrintKit"),
    ]
    for base in bases:
        try:
            os.makedirs(os.path.join(base, "drivers"), exist_ok=True)
            probe = os.path.join(base, ".pk_write_test")
            with open(probe, "w", encoding="utf-8") as fh:
                fh.write("ok")
            os.remove(probe)
            return base
        except Exception:
            continue
    return tempfile.gettempdir()


WORK_DIR = _pick_work_dir()
DRIVERS_DIR = os.path.join(WORK_DIR, "drivers")
OUTPUT_DIR = os.path.join(WORK_DIR, "输出")
KIT_DEFAULT_DIR = os.path.join(WORK_DIR, "PRINT-KIT")
LEDGER_PATH = os.path.join(WORK_DIR, "ledger.json")
SESSION_PATH = os.path.join(WORK_DIR, "session.json")
try:
    os.makedirs(DRIVERS_DIR, exist_ok=True)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
except Exception:
    pass


def _ensure_drivers_guide():
    """在驱动包文件夹里留一份说明，打开资源管理器时一眼知道放哪、放什么。"""
    path = os.path.join(DRIVERS_DIR, "放这里_驱动包说明.txt")
    try:
        if os.path.exists(path):
            return
        text = ("打印急救箱 · 驱动包文件夹\r\n"
                "把官网下载的驱动包（.exe / .zip / .inf / .deb）放在本文件夹。\r\n"
                "按品牌建子文件夹更好找：HP / Pantum / Brother / Linux\r\n"
                "放好后回到程序的「驱动仓库」页，点「重新扫描」。\r\n")
        with open(path, "w", encoding="utf-8-sig", newline="") as fh:
            fh.write(text)
    except Exception:
        pass


_ensure_drivers_guide()


# --------------------------------------------------------------------------
# 日志
# --------------------------------------------------------------------------
class Journal:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.lines = []
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8-sig") as fh:
            fh.write("%s %s  会话开始  %s\r\n" % (APP_NAME, VERSION, time.strftime("%Y-%m-%d %H:%M:%S")))

    def add(self, text, kind="info"):
        text = str(text)
        line = "[%s] %s" % (time.strftime("%H:%M:%S"), text)
        with self.lock:
            self.lines.append({"t": line, "kind": kind})
            if len(self.lines) > 3000:
                del self.lines[:1000]
            try:
                with open(self.path, "a", encoding="utf-8") as fh:
                    fh.write(line + "\r\n")
            except Exception:
                pass
        return line


JOURNAL = None  # type: Journal


def _prune_logs(keep=12):
    """只保留最近 keep 份日志文件，避免每次启动都留一份、越积越多。"""
    try:
        names = [n for n in os.listdir(LOG_DIR) if re.match(r"^log_\d{8}_\d{6}\.txt$", n)]
    except Exception:
        return 0
    paths = []
    for n in names:
        p = os.path.join(LOG_DIR, n)
        try:
            paths.append((os.path.getmtime(p), p))
        except Exception:
            pass
    paths.sort(reverse=True)
    removed = 0
    for _, p in paths[keep:]:
        try:
            os.remove(p)
            removed += 1
        except Exception:
            pass
    return removed


def log_info(text):
    if JOURNAL:
        JOURNAL.add(text, "info")


def log_ok(text):
    if JOURNAL:
        JOURNAL.add(text, "ok")


def log_err(text):
    if JOURNAL:
        JOURNAL.add(text, "err")


# --------------------------------------------------------------------------
# 进程执行层
# --------------------------------------------------------------------------
CATCH_TAIL = (
    "} catch { $e=$_.Exception; $m=$e.Message; $hr=''; "
    "try { if($e.HResult){ $hr=('0x{0:X8}' -f $e.HResult) } } catch {}; "
    "if($e.InnerException){ $m = $m + ' | ' + $e.InnerException.Message }; "
    "Out-Json @{ ok=$false; error=$m; hresult=$hr } }"
)

PS_PRELUDE = (
    "$ErrorActionPreference='Stop';"
    "[Console]::OutputEncoding=[Text.Encoding]::UTF8;"
    "$OutputEncoding=[Text.Encoding]::UTF8;"
    "function Out-Json($o){ [Console]::Out.WriteLine(($o | ConvertTo-Json -Depth 7 -Compress)) };"
)


def _decode_bytes(raw):
    if not raw:
        return ""
    for enc in ("utf-8", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def run_ps(script, timeout=60, env=None):
    """执行一段 PowerShell，返回最后一行 JSON（dict）。脚本内用 Out-Json 输出。"""
    if not IS_WINDOWS:
        return {"ok": False, "error": "仅支持 Windows"}
    full = PS_PRELUDE + script
    encoded = base64.b64encode(full.encode("utf-16-le")).decode("ascii")
    child_env = os.environ.copy()
    if env:
        for key, val in env.items():
            child_env[str(key)] = str(val)
    try:
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-EncodedCommand", encoded],
            capture_output=True,
            timeout=timeout,
            env=child_env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "命令执行超时（%d 秒）" % timeout, "timeout": True}
    except Exception as exc:
        return {"ok": False, "error": "无法启动 PowerShell：%s" % exc}
    out = _decode_bytes(proc.stdout)
    err = _decode_bytes(proc.stderr)
    for line in reversed([ln.strip() for ln in out.splitlines() if ln.strip()]):
        if line.startswith("{") and line.endswith("}"):
            try:
                data = json.loads(line)
                if isinstance(data, dict):
                    return data
            except Exception:
                continue
    msg = (err.strip() or out.strip() or ("PowerShell 退出码 %s" % proc.returncode))[:900]
    return {"ok": False, "error": msg}


def run_exec(args, timeout=60, encoding="gbk"):
    """执行系统命令（netsh / sc / reg / pnputil / cmdkey / ping），GBK 解码输出。"""
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            timeout=timeout,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "code": -1, "out": "", "err": "执行超时（%d 秒）" % timeout}
    except Exception as exc:
        return {"ok": False, "code": -1, "out": "", "err": str(exc)}
    out = (proc.stdout or b"").decode(encoding, errors="replace").strip()
    err = (proc.stderr or b"").decode(encoding, errors="replace").strip()
    return {"ok": proc.returncode == 0, "code": proc.returncode, "out": out, "err": err}


# --------------------------------------------------------------------------
# 参数校验（所有用户输入都要过这里，拼进脚本的值再走环境变量）
# --------------------------------------------------------------------------
def _s(val):
    return ("" if val is None else str(val)).strip()


def valid_ip(text):
    try:
        ipaddress.IPv4Address(text)
        return True
    except Exception:
        return False


def valid_host(text):
    """IP 或 NetBIOS/主机名，不接受任何空格、斜杠、引号。"""
    if not text or len(text) > 63:
        return False
    if valid_ip(text):
        return True
    return re.match(r"^[A-Za-z0-9][A-Za-z0-9.\-]{0,62}$", text) is not None


def valid_port(text):
    try:
        n = int(text)
    except Exception:
        return False
    return 1 <= n <= 65535


def valid_share(text):
    if not text or len(text) > 64:
        return False
    if re.search(r"[\s\\/:*?\"<>|]", text):
        return False
    return True


def valid_printer_name(text):
    if not text or len(text) > 80:
        return False
    if re.search(r"[\\/:*?\"<>|]", text):
        return False
    if text.endswith(" ") or text.endswith("."):
        return False
    return True


def valid_queue(text):
    return text is not None and re.match(r"^[A-Za-z0-9._\-]{1,64}$", text) is not None


# --------------------------------------------------------------------------
# PowerShell 脚本（全部静态文本，动态值走 PK_* 环境变量，避免拼接注入）
# --------------------------------------------------------------------------
STATUS_PS = r"""
$isAdmin = $false
try { $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) } catch {}
$os = $null; try { $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop } catch {}
$spStatus = 'Missing'; $spStart = ''
try { $sp = Get-Service -Name Spooler -ErrorAction Stop; $spStatus = "$($sp.Status)"; $spStart = "$($sp.StartType)" } catch {}
$q = 0
try { $d = Join-Path $env:windir 'System32\spool\PRINTERS'; if(Test-Path -LiteralPath $d){ $q = @(Get-ChildItem -LiteralPath $d -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'desktop.ini' }).Count } } catch {}
$ips = @()
try {
  foreach($n in [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces()){
    if($n.OperationalStatus -ne 'Up'){ continue }
    if($n.NetworkInterfaceType -eq 'Loopback'){ continue }
    foreach($u in $n.GetIPProperties().UnicastAddresses){
      $a = $u.Address
      if($a.AddressFamily -eq 'InterNetwork'){ $s = $a.IPAddressToString; if($s -notlike '127.*' -and $s -notlike '169.254.*'){ $ips += @{ name = "$($n.Name)"; ip = $s } } }
    }
  }
} catch {}
$defName = ''
try { $dv = (Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Windows' -Name Device -ErrorAction SilentlyContinue).Device; if($dv){ $defName = ("$dv" -split ',')[0] } } catch {}
$pc = -1; $plist = @()
try { $plist = @(Get-Printer -ErrorAction Stop | ForEach-Object { @{ name = "$($_.Name)"; driver = "$($_.DriverName)"; default = ("$($_.Name)" -eq $defName) } }); $pc = $plist.Count } catch {}
Out-Json @{ ok=$true; admin=$isAdmin; os="$($os.Caption)"; osVersion="$($os.Version)"; build="$($os.BuildNumber)"; arch="$env:PROCESSOR_ARCHITECTURE"; host="$env:COMPUTERNAME"; user="$env:USERNAME"; psver="$($PSVersionTable.PSVersion)"; spooler=@{ status=$spStatus; startType=$spStart }; queue=$q; ips=$ips; printerCount=$pc; printers=$plist; defaultPrinter=$defName }
"""

OVERVIEW_PS = r"""
$out = @{}
$isAdmin = $false
try { $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) } catch {}
$out.admin = $isAdmin
$os = $null; try { $os = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop } catch {}
$out.os = "$($os.Caption)"; $out.osVersion = "$($os.Version)"; $out.build = "$($os.BuildNumber)"; $out.host = "$env:COMPUTERNAME"
$spStatus = 'Missing'; $spStart = ''
try { $sp = Get-Service -Name Spooler -ErrorAction Stop; $spStatus = "$($sp.Status)"; $spStart = "$($sp.StartType)" } catch {}
$out.spooler = @{ status = $spStatus; startType = $spStart }
$q = 0
try { $d = Join-Path $env:windir 'System32\spool\PRINTERS'; if(Test-Path -LiteralPath $d){ $q = @(Get-ChildItem -LiteralPath $d -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'desktop.ini' }).Count } } catch {}
$out.queue = $q
$printers = @()
$defName = ''
try { $dv = (Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Windows' -Name Device -ErrorAction SilentlyContinue).Device; if($dv){ $defName = ("$dv" -split ',')[0] } } catch {}
try {
  $printers = @(Get-Printer -ErrorAction Stop | ForEach-Object {
    $st = "$($_.PrinterStatus)"
    @{ name = "$($_.Name)"; driver = "$($_.DriverName)"; port = "$($_.PortName)"; shared = [bool]$_.Shared; shareName = "$($_.ShareName)"; default = ("$($_.Name)" -eq $defName); offline = ($st -match 'Offline'); status = $st }
  })
} catch {}
$out.printers = $printers
$out.defaultPrinter = $defName
$ports = @()
try { $ports = @(Get-PrinterPort -ErrorAction Stop | ForEach-Object { @{ name = "$($_.Name)"; host = "$($_.PrinterHostAddress)"; port = [int]$_.PortNumber; protocol = "$($_.Protocol)"; desc = "$($_.Description)" } }) } catch {}
$out.ports = $ports
$shares = @()
try { $shares = @(Get-SmbShare -ErrorAction Stop | Where-Object { -not $_.Special -and $_.Name -notlike '*$' } | ForEach-Object { @{ name = "$($_.Name)"; path = "$($_.Path)"; desc = "$($_.Description)" } }) } catch {}
$out.shares = $shares
$compat = @{}
$regList = @(
  @{ id = 'rpc'; path = 'HKLM:\SYSTEM\CurrentControlSet\Control\Print'; name = 'RpcAuthnLevelPrivacyEnabled' },
  @{ id = 'guest'; path = 'HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters'; name = 'AllowInsecureGuestAuth' },
  @{ id = 'smbsrv'; path = 'HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters'; name = 'RequireSecuritySignature' },
  @{ id = 'smbcli'; path = 'HKLM:\SYSTEM\CurrentControlSet\Services\LanmanWorkstation\Parameters'; name = 'RequireSecuritySignature' },
  @{ id = 'pnp'; path = 'HKLM:\SOFTWARE\Policies\Microsoft\Windows NT\Printers\PointAndPrint'; name = 'RestrictDriverInstallationToAdministrators' }
)
foreach($r in $regList){
  $exists = $false; $v = $null
  try { $it = Get-ItemProperty -LiteralPath $r.path -Name $r.name -ErrorAction Stop; $exists = $true; $v = [int]$it.($r.name) } catch { $exists = $false }
  $compat[$r.id] = @{ exists = $exists; value = $v }
}
$out.compat = $compat
$out.lpd = @{ state = 'unknown' }
try { $f = Get-WindowsOptionalFeature -Online -FeatureName Print-Services-For-Unix -ErrorAction Stop; $out.lpd = @{ state = "$($f.State)" } } catch { $out.lpd = @{ state = 'unknown'; error = $_.Exception.Message } }
$fw = @()
try { $fw = @(Get-NetFirewallProfile -ErrorAction Stop | ForEach-Object { @{ name = "$($_.Name)"; enabled = [bool]$_.Enabled } }) } catch {}
$out.firewall = $fw
$rules = @()
try { $rules = @(Get-NetFirewallRule -DisplayName 'PrintKit-*' -ErrorAction SilentlyContinue | ForEach-Object { @{ name = "$($_.DisplayName)"; enabled = "$($_.Enabled)" } }) } catch {}
$out.rules = $rules
$listen = @()
try { $listen = @(Get-NetTCPConnection -State Listen -ErrorAction SilentlyContinue | Where-Object { $_.LocalPort -in 139,445,515,631,9100 } | Select-Object -ExpandProperty LocalPort -Unique | Sort-Object) } catch {}
$out.listen = $listen
$smb = @{}
try { $sc = Get-SmbClientConfiguration -ErrorAction Stop; $smb.clientSig = [bool]$sc.RequireSecuritySignature; $smb.guestLogon = [bool]$sc.EnableInsecureGuestLogons } catch {}
try { $ss = Get-SmbServerConfiguration -ErrorAction Stop; $smb.serverSig = [bool]$ss.RequireSecuritySignature; $smb.serverGuest = [bool]$ss.EnableInsecureGuestAuth } catch {}
$out.smb = $smb
Out-Json @{ ok = $true; data = $out }
"""

DRIVERS_PS = r"""
try {
  $items = @(Get-PrinterDriver -ErrorAction Stop | Sort-Object Name | ForEach-Object { @{ name = "$($_.Name)"; manufacturer = "$($_.Manufacturer)"; env = "$($_.PrinterEnvironment)" } })
  Out-Json @{ ok = $true; items = $items }
""" + CATCH_TAIL

PORTS_PS = r"""
try {
  $items = @(Get-PrinterPort -ErrorAction Stop | ForEach-Object { @{ name = "$($_.Name)"; host = "$($_.PrinterHostAddress)"; port = [int]$_.PortNumber; protocol = "$($_.Protocol)"; desc = "$($_.Description)" } })
  Out-Json @{ ok = $true; items = $items }
""" + CATCH_TAIL

SHARES_PS = r"""
$items = @()
try { $items = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Shared } | ForEach-Object { @{ name = "$($_.Name)"; share = "$($_.ShareName)"; driver = "$($_.DriverName)"; port = "$($_.PortName)" } }) } catch {}
$folders = @()
try { $folders = @(Get-SmbShare -ErrorAction SilentlyContinue | Where-Object { -not $_.Special -and $_.Name -notlike '*$' -and $_.Path } | ForEach-Object { @{ name = "$($_.Name)"; path = "$($_.Path)" } }) } catch {}
Out-Json @{ ok = $true; items = $items; folders = $folders }
"""

CLEAR_SPOOL_PS = r"""
$dir = Join-Path $env:windir 'System32\spool\PRINTERS'
try {
$isAdmin = $false
try { $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) } catch {}
if(-not $isAdmin){ Out-Json @{ ok=$false; code='NEED_ADMIN'; error='需要管理员权限才能清理打印缓存。请退出程序后重新打开，在弹窗里点「是」。'; dir=$dir }; exit 0 }
if(-not (Test-Path -LiteralPath $dir)){ Out-Json @{ ok=$false; code='NO_DIR'; error="找不到打印缓存文件夹：$dir"; dir=$dir }; exit 0 }
try { Add-Type -Namespace PkNative -Name Fs -MemberDefinition '[DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] public static extern bool MoveFileExW(string lpExistingFileName, string lpNewFileName, int dwFlags);' -ErrorAction SilentlyContinue } catch {}
function Schedule-Delete([string]$p){
  $ok = $false
  try { $ok = [PkNative.Fs]::MoveFileExW($p, $null, 4) } catch {}
  if($ok){ return $true }
  try {
    $rk = 'HKLM://SYSTEM//CurrentControlSet//Control//Session Manager'
    $cur = @()
    try { $cur = @((Get-ItemProperty -Path $rk -Name PendingFileRenameOperations -ErrorAction Stop).PendingFileRenameOperations) } catch {}
    $new = @($cur) + @('\??\' + $p, '')
    Set-ItemProperty -Path $rk -Name PendingFileRenameOperations -Value ([string[]]$new) -Type MultiString -ErrorAction Stop
    return $true
  } catch { return $false }
}
$quarantine = Join-Path $env:windir 'System32\spool\PrintKit_leftover'
function Get-SpoolFiles { return @(Get-ChildItem -LiteralPath $dir -Recurse -Force -File -ErrorAction SilentlyContinue) }
function Move-ToQuarantine([string]$src){
  try {
    if(-not (Test-Path -LiteralPath $quarantine)){ New-Item -ItemType Directory -Path $quarantine -Force -ErrorAction Stop | Out-Null }
    $dest = Join-Path $quarantine (([IO.Path]::GetFileName($src)) + '.' + [Guid]::NewGuid().ToString('N').Substring(0,8))
    [IO.File]::Move($src, $dest)
    return $true
  } catch { return $false }
}
$before = @(Get-SpoolFiles).Count
$stopErr = ''
try { Stop-Service -Name Spooler -Force -ErrorAction Stop } catch { $stopErr = $_.Exception.Message }
$stopped = $false
for($i = 0; $i -lt 20; $i++){
  $svcNow = Get-Service -Name Spooler -ErrorAction SilentlyContinue
  if($svcNow -and "$($svcNow.Status)" -eq 'Stopped'){ $stopped = $true; break }
  Start-Sleep -Milliseconds 300
}
if(-not $stopped){
  try { & sc.exe stop Spooler | Out-Null } catch {}
  for($i = 0; $i -lt 15; $i++){
    $svcNow = Get-Service -Name Spooler -ErrorAction SilentlyContinue
    if($svcNow -and "$($svcNow.Status)" -eq 'Stopped'){ $stopped = $true; break }
    Start-Sleep -Milliseconds 300
  }
}
if(-not $stopped){
  $stNow = 'unknown'; try { $stNow = "$((Get-Service -Name Spooler -ErrorAction SilentlyContinue).Status)" } catch {}
  $msg = "没能停止打印服务（当前状态：$stNow），缓存文件没有动。"
  if($stopErr){ $msg = $msg + " 系统提示：$stopErr" }
  Out-Json @{ ok=$false; code='STOP_FAILED'; error=$msg; before=$before; status=$stNow; dir=$dir }
  exit 0
}
# 停掉仍占用缓存文件的打印子进程（32 位打印宿主 / 筛选管线 / 隔离宿主）
foreach($pn in @('splwow64','printfilterpipelinesvc','PrintIsolationHost','PrintDriverHost')){
  try { Get-Process -Name $pn -ErrorAction SilentlyContinue | ForEach-Object { try { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue } catch {} } } catch {}
}
Start-Sleep -Milliseconds 350
$removed = 0
$aclFixed = 0
$moved = 0
$scheduled = @()
$unresolved = @()
foreach($f in @(Get-SpoolFiles)){
  $path = $f.FullName
  $done = $false
  for($attempt = 0; $attempt -lt 4 -and (-not $done); $attempt++){
    if(-not (Test-Path -LiteralPath $path)){ $done = $true; $removed = $removed + 1; break }
    try { [IO.File]::SetAttributes($path, [IO.FileAttributes]::Normal) } catch {}
    try { [IO.File]::Delete($path); $done = $true; $removed = $removed + 1; break } catch {}
    if($attempt -eq 0){
      try { & takeown.exe /F "$path" /A 2>$null | Out-Null } catch {}
      try { & icacls.exe "$path" /grant '*S-1-5-32-544:F' 2>$null | Out-Null } catch {}
    }
    if($attempt -eq 1){
      if(Move-ToQuarantine $path){ $done = $true; $removed = $removed + 1; $moved = $moved + 1; break }
    }
    Start-Sleep -Milliseconds 250
  }
}
# 第二轮：修正整个目录权限后重试
$still = @(Get-SpoolFiles)
if($still.Count -gt 0){
  try { & icacls.exe "$dir" /grant '*S-1-5-32-544:(OI)(CI)F' /T /C 2>$null | Out-Null } catch {}
  foreach($f in $still){
    $path = $f.FullName
    try { [IO.File]::SetAttributes($path, [IO.FileAttributes]::Normal) } catch {}
    try { [IO.File]::Delete($path); $removed = $removed + 1; $aclFixed = $aclFixed + 1 } catch {
      if(Move-ToQuarantine $path){ $removed = $removed + 1; $moved = $moved + 1; $aclFixed = $aclFixed + 1 }
    }
  }
}
# 最后仍留在 PRINTERS 的：排入「下次重启自动删除」，不再报清空失败
foreach($f in @(Get-SpoolFiles)){
  $path = $f.FullName
  $okDelay = Schedule-Delete $path
  if($okDelay){ $scheduled += $f.Name } else { $unresolved += $f.Name }
}
# 清理隔离目录里的残留
$qKeep = @()
if(Test-Path -LiteralPath $quarantine){
  foreach($qf in @(Get-ChildItem -LiteralPath $quarantine -Force -File -ErrorAction SilentlyContinue)){
    $qDone = $false
    try { [IO.File]::Delete($qf.FullName); $qDone = $true } catch {}
    if(-not $qDone){
      $qDone = Schedule-Delete $qf.FullName
    }
    if(-not $qDone){ $qKeep += $qf.Name }
  }
}
$startErr = ''
$svcRun = Get-Service -Name Spooler -ErrorAction SilentlyContinue
if(-not ($svcRun -and "$($svcRun.Status)" -eq 'Running')){
  try { Start-Service -Name Spooler -ErrorAction Stop } catch { $startErr = $_.Exception.Message; try { & sc.exe start Spooler | Out-Null } catch {} }
}
$status = 'Missing'
for($i = 0; $i -lt 25; $i++){
  $svc = Get-Service -Name Spooler -ErrorAction SilentlyContinue
  if($svc){ $status = "$($svc.Status)" }
  if($status -eq 'Running'){ break }
  Start-Sleep -Milliseconds 300
}
$finalNames = @(Get-SpoolFiles | ForEach-Object { $_.Name })
$after = $finalNames.Count
$bad = @($finalNames | Where-Object { $scheduled -notcontains $_ })
if($bad.Count -eq 0 -and $status -eq 'Running'){
  Out-Json @{ ok=$true; before=$before; removed=$removed; aclFixed=$aclFixed; moved=$moved; scheduled=$scheduled; pendingReboot=$scheduled; after=$after; status=$status; dir=$dir; quarantineKeep=$qKeep.Count }
}
elseif($bad.Count -gt 0){
  Out-Json @{ ok=$false; code='LEFT_FILES'; error="还有 $($bad.Count) 个文件没能删除（文件夹已保留）。"; before=$before; removed=$removed; aclFixed=$aclFixed; moved=$moved; scheduled=$scheduled; after=$after; left=$bad; status=$status; dir=$dir }
}
else {
  $msg = "缓存文件已清空，但打印服务没能重新启动（当前状态：$status）。请到 Windows「服务」里手动启动 Print Spooler。"
  if($startErr){ $msg = $msg + " 系统提示：$startErr" }
  Out-Json @{ ok=$false; code='SERVICE_FAILED'; error=$msg; before=$before; removed=$removed; aclFixed=$aclFixed; moved=$moved; scheduled=$scheduled; after=$after; status=$status; dir=$dir }
}
""" + CATCH_TAIL

CREATE_PORT_RAW_PS = r"""
$ip = $env:PK_IP; $num = [int]$env:PK_PORTNUM; $name = $env:PK_PORTNAME
try {
  $all = @(Get-PrinterPort -ErrorAction SilentlyContinue)
  $hit = @($all | Where-Object { $_.PrinterHostAddress -eq $ip -and [int]$_.PortNumber -eq $num -and "$($_.Protocol)" -eq 'RAW' } | Select-Object -First 1)
  if($hit.Count -gt 0){ Out-Json @{ ok = $true; portName = "$($hit[0].Name)"; reused = $true }; exit 0 }
  $same = @($all | Where-Object { $_.Name -eq $name } | Select-Object -First 1)
  if($same.Count -gt 0){ Out-Json @{ ok = $false; code = 'PORT_NAME_CONFLICT'; error = "端口名 $name 已被占用（现指向 $($same[0].PrinterHostAddress):$($same[0].PortNumber)），请先移除旧打印机或换一个 IP" }; exit 0 }
  Add-PrinterPort -Name $name -PrinterHostAddress $ip -PortNumber $num -ErrorAction Stop
  $chk = @(Get-PrinterPort -Name $name -ErrorAction SilentlyContinue | Select-Object -First 1)
  if($chk.Count -gt 0){ Out-Json @{ ok = $true; portName = "$($chk[0].Name)"; reused = $false } }
  else { Out-Json @{ ok = $false; error = '端口创建命令已执行，但未查询到新端口' } }
""" + CATCH_TAIL

CREATE_PORT_LPR_PS = r"""
$name = $env:PK_PORTNAME; $ip = $env:PK_IP; $q = $env:PK_QUEUE
try {
  $same = @(Get-PrinterPort -Name $name -ErrorAction SilentlyContinue | Select-Object -First 1)
  if($same.Count -gt 0){ Out-Json @{ ok = $true; portName = "$($same[0].Name)"; reused = $true }; exit 0 }
  Add-PrinterPort -Name $name -LprHostAddress $ip -LprQueueName $q -ErrorAction Stop
  $chk = @(Get-PrinterPort -Name $name -ErrorAction SilentlyContinue | Select-Object -First 1)
  if($chk.Count -gt 0){ Out-Json @{ ok = $true; portName = "$($chk[0].Name)"; reused = $false } }
  else { Out-Json @{ ok = $false; error = 'LPR 端口创建命令已执行，但未查询到新端口' } }
""" + CATCH_TAIL

ADD_IP_PRINTER_PS = r"""
$pname = $env:PK_PNAME; $drv = $env:PK_DRIVER; $port = $env:PK_PORTNAME
try {
  $all = @(Get-Printer -ErrorAction SilentlyContinue)
  $ex = @($all | Where-Object { $_.Name -eq $pname } | Select-Object -First 1)
  if($ex.Count -gt 0){ Out-Json @{ ok = $false; code = 'EXISTS'; error = "已存在同名打印机：$pname（端口：$($ex[0].PortName)）" }; exit 0 }
  $d = @(Get-PrinterDriver -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $drv } | Select-Object -First 1)
  if($d.Count -eq 0){ Out-Json @{ ok = $false; code = 'NO_DRIVER'; error = "系统中没有已安装的驱动：$drv" }; exit 0 }
  $pt = @(Get-PrinterPort -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $port } | Select-Object -First 1)
  if($pt.Count -eq 0){ Out-Json @{ ok = $false; code = 'NO_PORT'; error = "端口不存在：$port" }; exit 0 }
  Add-Printer -Name $pname -DriverName $drv -PortName $port -ErrorAction Stop
  Start-Sleep -Milliseconds 500
  $np = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $pname } | Select-Object -First 1)
  if($np.Count -gt 0){ Out-Json @{ ok = $true; name = "$($np[0].Name)"; port = "$($np[0].PortName)"; driver = "$($np[0].DriverName)"; status = "$($np[0].PrinterStatus)" } }
  else { Out-Json @{ ok = $false; error = '添加命令已执行，但未查询到打印机，可能被系统回滚' } }
""" + CATCH_TAIL

ADD_SHARE_PRINTER_PS = r"""
$h = $env:PK_HOST; $s = $env:PK_SHARE
$conn = '\\' + $h + '\' + $s
try {
  $all = @(Get-Printer -ErrorAction SilentlyContinue)
  $ex = @($all | Where-Object { $_.PortName -eq $conn } | Select-Object -First 1)
  if($ex.Count -gt 0){ Out-Json @{ ok = $true; already = $true; name = "$($ex[0].Name)"; connection = $conn; driver = "$($ex[0].DriverName)" }; exit 0 }
  Add-Printer -ConnectionName $conn -ErrorAction Stop
  Start-Sleep -Milliseconds 800
  $np = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.PortName -eq $conn -or $_.Name -eq $s } | Select-Object -First 1)
  if($np.Count -gt 0){ Out-Json @{ ok = $true; already = $false; name = "$($np[0].Name)"; connection = $conn; driver = "$($np[0].DriverName)" } }
  else { Out-Json @{ ok = $false; error = '连接命令返回成功，但系统中查不到新打印机（共享名可能不存在，或驱动未下发）' } }
""" + CATCH_TAIL

IPP_ADD_PRINTER_PS = r"""
$url = $env:PK_URL; $pname = $env:PK_PNAME; $drv = $env:PK_DRIVER
try {
  $all = @(Get-Printer -ErrorAction SilentlyContinue)
  $onPort = @($all | Where-Object { "$($_.PortName)" -eq $url } | Select-Object -First 1)
  if($onPort.Count -gt 0){ Out-Json @{ ok = $true; already = $true; name = "$($onPort[0].Name)"; port = "$($onPort[0].PortName)"; driver = "$($onPort[0].DriverName)"; status = "$($onPort[0].PrinterStatus)" }; exit 0 }
  $d = @(Get-PrinterDriver -ErrorAction SilentlyContinue | Where-Object { "$($_.Name)" -eq $drv } | Select-Object -First 1)
  if($d.Count -eq 0){ Out-Json @{ ok = $false; code = 'NO_DRIVER'; error = "系统中没有已安装的驱动：$drv" }; exit 0 }
  $name2 = $pname
  if(-not $name2){ $name2 = 'UOS共享打印机' }
  if(@($all | Where-Object { "$($_.Name)" -eq $name2 }).Count -gt 0){
    $i = 2
    while(@($all | Where-Object { "$($_.Name)" -eq "$name2 ($i)" }).Count -gt 0){ $i = $i + 1 }
    $name2 = "$name2 ($i)"
  }
  $pt = @(Get-PrinterPort -ErrorAction SilentlyContinue | Where-Object { "$($_.Name)" -eq $url } | Select-Object -First 1)
  if($pt.Count -eq 0){
    for($try = 0; $try -lt 3 -and $pt.Count -eq 0; $try++){
      try { Add-Printer -ConnectionName $url -ErrorAction Stop | Out-Null } catch {}
      Start-Sleep -Milliseconds 600
      $pt = @(Get-PrinterPort -ErrorAction SilentlyContinue | Where-Object { "$($_.Name)" -eq $url } | Select-Object -First 1)
    }
    $auto = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { "$($_.PortName)" -eq $url } | Select-Object -First 1)
    if($auto.Count -gt 0){ try { Remove-Printer -Name "$($auto[0].Name)" -ErrorAction SilentlyContinue } catch {} }
  }
  if($pt.Count -eq 0){ Out-Json @{ ok = $false; code = 'NO_PORT'; error = "没能连上对方的 IPP 打印服务（无法创建 Internet 端口）。请确认对方 Linux 已开机、631 端口可达，并且 CUPS 里这台打印机已共享且正在接受任务。" }; exit 0 }
  Add-Printer -Name $name2 -DriverName $drv -PortName $url -ErrorAction Stop
  Start-Sleep -Milliseconds 700
  $np = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { "$($_.Name)" -eq $name2 } | Select-Object -First 1)
  if($np.Count -gt 0){ Out-Json @{ ok = $true; already = $false; name = "$($np[0].Name)"; port = "$($np[0].PortName)"; driver = "$($np[0].DriverName)"; status = "$($np[0].PrinterStatus)" } }
  else { Out-Json @{ ok = $false; error = '添加命令已执行，但系统里查不到这台打印机，可能被回滚' } }
""" + CATCH_TAIL

SET_REG_PS = r"""
$path = $env:PK_REG_PATH; $name = $env:PK_REG_NAME; $val = [int]$env:PK_REG_VAL
try {
  if(-not (Test-Path -LiteralPath $path)){ New-Item -Path $path -Force -ErrorAction Stop | Out-Null }
  New-ItemProperty -LiteralPath $path -Name $name -Value $val -PropertyType DWord -Force -ErrorAction Stop | Out-Null
  $cur = (Get-ItemProperty -LiteralPath $path -Name $name -ErrorAction Stop).$name
  Out-Json @{ ok = $true; value = [int]$cur }
""" + CATCH_TAIL

LPD_PS = r"""
try {
  $feats = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop | Where-Object { $_.FeatureName -match '^Print-Services-For-' })
  $changed = @()
  foreach($f in $feats){
    if($f.State -ne 'Enabled'){
      try {
        $r = Enable-WindowsOptionalFeature -Online -FeatureName $f.FeatureName -All -NoRestart -ErrorAction Stop
        $changed += @{ name = "$($f.FeatureName)"; ok = $true; restart = [bool]$r.RestartNeeded }
      } catch {
        $changed += @{ name = "$($f.FeatureName)"; ok = $false; error = $_.Exception.Message }
      }
    }
  }
  $states = @(Get-WindowsOptionalFeature -Online -ErrorAction Stop | Where-Object { $_.FeatureName -match '^Print-Services-For-' } | ForEach-Object { @{ name = "$($_.FeatureName)"; state = "$($_.State)" } })
  Out-Json @{ ok = $true; changed = $changed; states = $states }
""" + CATCH_TAIL

SPOOLER_AUTO_PS = r"""
try {
  Set-Service -Name Spooler -StartupType Automatic -ErrorAction Stop
  $svc = Get-Service -Name Spooler -ErrorAction Stop
  if($svc.Status -ne 'Running'){ Start-Service -Name Spooler -ErrorAction Stop; Start-Sleep -Milliseconds 600 }
  $svc2 = Get-Service -Name Spooler -ErrorAction Stop
  Out-Json @{ ok = ("$($svc2.Status)" -eq 'Running'); status = "$($svc2.Status)"; startType = "$($svc2.StartType)" }
""" + CATCH_TAIL


PRINTERS_PS = r"""
try {
  $defName = ''
  try { $dv = (Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Windows' -Name Device -ErrorAction SilentlyContinue).Device; if($dv){ $defName = ("$dv" -split ',')[0] } } catch {}
  $pmap = @{}
  try { Get-PrinterPort -ErrorAction SilentlyContinue | ForEach-Object { $pmap["$($_.Name)"] = $_ } } catch {}
  $items = @(Get-Printer -ErrorAction Stop | ForEach-Object {
    $port = "$($_.PortName)"; $ph = ''; $pn = 0
    if($pmap.ContainsKey($port)){ $ph = "$($pmap[$port].PrinterHostAddress)"; try { $pn = [int]$pmap[$port].PortNumber } catch {} }
    @{ name = "$($_.Name)"; driver = "$($_.DriverName)"; port = $port; host = $ph; portNumber = $pn; shared = [bool]$_.Shared; shareName = "$($_.ShareName)"; default = ("$($_.Name)" -eq $defName); status = "$($_.PrinterStatus)" }
  })
  Out-Json @{ ok = $true; items = $items; defaultName = $defName }
""" + CATCH_TAIL


TRIAGE_PS = r"""
try {
$out = @{}
$sp = 'Missing'
try { $sp = "$((Get-Service -Name Spooler -ErrorAction Stop).Status)" } catch {}
$out.spooler = $sp
$defName = ''
try { $dv = (Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Windows' -Name Device -ErrorAction SilentlyContinue).Device; if($dv){ $defName = ("$dv" -split ',')[0] } } catch {}
$out.defaultPrinter = $defName
$printers = @()
try {
  $printers = @(Get-Printer -ErrorAction Stop | ForEach-Object {
    @{ name = "$($_.Name)"; driver = "$($_.DriverName)"; port = "$($_.PortName)"; status = "$($_.PrinterStatus)"; shared = [bool]$_.Shared; default = ("$($_.Name)" -eq $defName) }
  })
} catch {}
$out.printers = $printers
$jobs = @()
try {
  $jobs = @(Get-CimInstance Win32_PrintJob -ErrorAction SilentlyContinue | ForEach-Object {
    $sz = 0; try { $sz = [int64]$_.Size } catch {}
    $pg = 0; try { $pg = [int]$_.TotalPages } catch {}
    $sub = ''; try { if($_.TimeSubmitted){ $sub = ([datetime]$_.TimeSubmitted).ToString('yyyy-MM-dd HH:mm:ss') } } catch {}
    @{ document = "$($_.Document)"; size = $sz; pages = $pg; submitted = $sub; printer = ("$($_.Name)" -replace ',\s*\d+$', '') }
  })
} catch {}
$out.jobs = $jobs
$apps = @()
try {
  Get-Process -Name wps, et, wpp, WINWORD -ErrorAction SilentlyContinue | ForEach-Object {
    $st = ''; $hrs = 0
    try { $dt = $_.StartTime; $st = $dt.ToString('yyyy-MM-dd HH:mm:ss'); $hrs = [math]::Round(((Get-Date) - $dt).TotalHours, 1) } catch {}
    @{ name = "$($_.ProcessName)"; pid = $_.Id; start = $st; hours = $hrs; title = "$($_.MainWindowTitle)" }
  }
} catch {}
$out.apps = $apps
$out.defChanges = 0; $out.lastDefChange = ''
try {
  $ev = @(Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-PrintService/Admin'; Id = 823; StartTime = (Get-Date).AddHours(-24) } -MaxEvents 40 -ErrorAction SilentlyContinue)
  $out.defChanges = $ev.Count
  if($ev.Count -gt 0){ $out.lastDefChange = $ev[0].TimeCreated.ToString('yyyy-MM-dd HH:mm:ss') }
} catch {}
$out.errEvents = 0
try { $out.errEvents = @(Get-WinEvent -FilterHashtable @{ LogName = 'Microsoft-Windows-PrintService/Admin'; Level = 1, 2; StartTime = (Get-Date).AddHours(-24) } -MaxEvents 10 -ErrorAction SilentlyContinue).Count } catch {}
$out.ok = $true
Out-Json $out
""" + CATCH_TAIL

SHARE_PRINTER_PS = r"""
$pn = $env:PK_PNAME; $sn = $env:PK_SHARE
try {
  $p = @(Get-Printer -ErrorAction Stop | Where-Object { $_.Name -eq $pn } | Select-Object -First 1)
  if($p.Count -eq 0){ Out-Json @{ ok = $false; code = 'NOT_FOUND'; error = "系统里没有名为 $pn 的打印机" }; exit 0 }
  Set-Printer -Name $pn -Shared $true -ShareName $sn -ErrorAction Stop
  Start-Sleep -Milliseconds 300
  $c = @(Get-Printer -Name $pn -ErrorAction Stop)[0]
  Out-Json @{ ok = [bool]$c.Shared; name = "$($c.Name)"; shareName = "$($c.ShareName)" }
""" + CATCH_TAIL



RENAME_PRINTER_PS = r"""
$old = $env:PK_OLDNAME; $new = $env:PK_NEWNAME
try {
  $p = @(Get-Printer -Name $old -ErrorAction SilentlyContinue | Select-Object -First 1)
  if($p.Count -eq 0){ Out-Json @{ ok = $false; code = 'NO_PRINTER'; error = "列表里找不到打印机「$old」" }; exit 0 }
  $dup = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $new })
  if($dup.Count -gt 0){ Out-Json @{ ok = $false; code = 'EXISTS'; error = "已经有一台打印机叫「$new」了" }; exit 0 }
  Rename-Printer -Name $old -NewName $new -ErrorAction Stop
  Start-Sleep -Milliseconds 500
  $np = @(Get-Printer -Name $new -ErrorAction SilentlyContinue | Select-Object -First 1)
  if($np.Count -eq 0){ Out-Json @{ ok = $false; error = '改名命令已执行，但列表里查不到新名字' }; exit 0 }
  # LegacyDefaultPrinterMode=1 时默认打印机记的是名字，Rename-Printer 不会自动改：把 Device 里的旧名换成新名
  $fixedDefault = $false
  try {
    $reg = 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Windows'
    $dev = (Get-ItemProperty -Path $reg -Name Device -ErrorAction SilentlyContinue).Device
    if($dev -and ("$dev" -like ($old + ',*'))){ Set-ItemProperty -Path $reg -Name Device -Value ($new + ("$dev".Substring($old.Length))); $fixedDefault = $true }
  } catch {}
  Out-Json @{ ok = $true; old = $old; name = $new; driver = "$($np[0].DriverName)"; port = "$($np[0].PortName)"; fixedDefault = $fixedDefault }
} catch { Out-Json @{ ok = $false; error = $_.Exception.Message } }
"""

DETECT_PS = r"""
$out = @{}
$spStatus = 'Missing'; $spStart = ''
try { $sp = Get-Service -Name Spooler -ErrorAction Stop; $spStatus = "$($sp.Status)"; $spStart = "$($sp.StartType)" } catch {}
$q = 0
try { $d = Join-Path $env:windir 'System32\spool\PRINTERS'; if(Test-Path -LiteralPath $d){ $q = @(Get-ChildItem -LiteralPath $d -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -ne 'desktop.ini' }).Count } } catch {}
$printers = @()
$defName = ''
try { $dv = (Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Windows' -Name Device -ErrorAction SilentlyContinue).Device; if($dv){ $defName = ("$dv" -split ',')[0] } } catch {}
try { $printers = @(Get-Printer -ErrorAction Stop | ForEach-Object { @{ name = "$($_.Name)"; driver = "$($_.DriverName)"; port = "$($_.PortName)"; shared = [bool]$_.Shared; shareName = "$($_.ShareName)"; status = "$($_.PrinterStatus)"; default = ("$($_.Name)" -eq $defName) } }) } catch {}
$defaults = @(); if($defName){ $defaults = @($defName) }
$offline = @($printers | Where-Object { "$($_.status)" -match 'Offline' } | ForEach-Object { "$($_.name)" })
$pnp = @()
$maybeReal = @($printers | Where-Object { "$($_.Name)" -notmatch 'Microsoft Print to PDF|Microsoft XPS|XPS Document Writer|OneNote|Fax|WPS PDF|Adobe PDF|Virtual Printer|PDF24|Foxit|PrimoPDF' })
try {
  if($maybeReal.Count -gt 0){ throw 'skip' }
  $all = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue)
  foreach($dv in $all){
    $inst = "$($dv.InstanceId)"; $cls = "$($dv.Class)"; $fn = "$($dv.FriendlyName)"; $svc = ''
    try { $svc = "$($dv.Service)" } catch {}
    $keep = ($inst -like 'USBPRINT\*') -or ($cls -eq 'Printer') -or ($svc -eq 'usbprint') -or ((($cls -eq 'USB') -or ($cls -eq 'Unknown')) -and ($fn -match '打印|Print'))
    if($keep){
      $pnp += @{ instanceId = $inst; name = $fn; status = "$($dv.Status)"; problem = "$($dv.Problem)"; klass = $cls; service = $svc }
    }
  }
} catch {}
$out.spooler = @{ status = $spStatus; startType = $spStart }
$out.queue = $q
$out.printers = $printers
$out.defaults = $defaults
$out.offline = $offline
$out.pnp = $pnp
Out-Json $out
"""

ENABLE_PNP_PS = r"""
$id = $env:PK_INSTANCE
try {
  $dv = Get-PnpDevice -InstanceId $id -ErrorAction Stop
  $before = "$($dv.Status)"
  if($before -ne 'OK'){
    Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction Stop
    Start-Sleep -Milliseconds 1200
  }
  $now = Get-PnpDevice -InstanceId $id -ErrorAction SilentlyContinue
  $st = ''; $pr = ''
  if($now){ $st = "$($now.Status)"; $pr = "$($now.Problem)" }
  if($st -eq 'OK'){ Out-Json @{ ok = $true; status = $st; problem = $pr } }
  else { Out-Json @{ ok = $false; error = "启用后设备状态仍是 $st（$pr）"; status = $st; problem = $pr } }
} catch { Out-Json @{ ok = $false; error = $_.Exception.Message } }
"""

ADD_QUEUE_PS = r"""
$devName = $env:PK_DEVNAME
try {
  $drivers = @(Get-PrinterDriver -ErrorAction SilentlyContinue | ForEach-Object { "$($_.Name)" })
  if($drivers.Count -eq 0){ Out-Json @{ ok = $false; code = 'NO_DRIVER'; error = '系统里还没有任何打印驱动' }; exit 0 }
  $pick = ''
  foreach($tok in ($devName -split '\s+')){
    if($tok.Length -lt 3 -or $tok -notmatch '^[A-Za-z0-9]+$'){ continue }
    foreach($d in $drivers){ if($d -like "*$tok*"){ $pick = $d; break } }
    if($pick){ break }
  }
  if(-not $pick){
    $brands = @('HP','Hewlett','Pantum','Brother','Canon','Epson','Lenovo','Xerox','Samsung','Ricoh','Kyocera','Lexmark')
    foreach($b in $brands){
      $hit = @($drivers | Where-Object { $_ -like "*$b*" } | Select-Object -First 1)
      if($hit.Count -gt 0){ $pick = "$($hit[0])"; break }
    }
  }
  if(-not $pick){
    foreach($d in $drivers){ if($d -notmatch 'PDF|XPS|Fax|OneNote|WPS|Adobe|Virtual|Kingsoft|Foxit'){ $pick = $d; break } }
  }
  if(-not $pick){ Out-Json @{ ok = $false; code = 'NO_DRIVER'; error = '系统里没有匹配的打印驱动' }; exit 0 }

  $ports = @(Get-PrinterPort -ErrorAction SilentlyContinue)
  $port = ''
  try {
    $usb = @($ports | Where-Object { "$($_.Name)" -match '^USB\d+$' } | Select-Object -First 1)
    if($usb.Count -gt 0){ $port = "$($usb[0].Name)" }
  } catch {}
  if(-not $port){
    for($i = 1; $i -le 30; $i++){
      $cand = ('USB{0:D3}' -f $i)
      $used = @($ports | Where-Object { "$($_.Name)" -eq $cand })
      if($used.Count -eq 0){ $port = $cand; break }
    }
    if(-not $port){ $port = 'USB001' }
    try { Add-PrinterPort -Name $port -ErrorAction Stop } catch {
      $exists = @(Get-PrinterPort -Name $port -ErrorAction SilentlyContinue)
      if($exists.Count -eq 0){ Out-Json @{ ok = $false; code = 'NO_PORT'; error = "创建端口 $port 失败：$($_.Exception.Message)" }; exit 0 }
    }
  }

  $name = $devName
  if(-not $name -or $name -match 'USB 打印支持|USB Printing Support|USB 打印机'){ $name = 'USB 打印机' }
  if(@(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $name }).Count -gt 0){ $name = ($name + ' (' + $port + ')') }
  Add-Printer -Name $name -DriverName $pick -PortName $port -ErrorAction Stop
  Start-Sleep -Milliseconds 600
  $np = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $name } | Select-Object -First 1)
  if($np.Count -gt 0){ Out-Json @{ ok = $true; name = $name; driver = $pick; port = $port } }
  else { Out-Json @{ ok = $false; error = '添加命令已执行，但列表里查不到这台打印机' } }
} catch { Out-Json @{ ok = $false; error = $_.Exception.Message } }
"""

SET_DEFAULT_PS = r"""
$pn = $env:PK_PNAME
try {
  $p = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $pn } | Select-Object -First 1)
  if($p.Count -eq 0){ Out-Json @{ ok = $false; error = '找不到这台打印机' }; exit 0 }
  $setErr = ''
  try { $net = New-Object -ComObject WScript.Network; $net.SetDefaultPrinter($pn) } catch { $setErr = $_.Exception.Message }
  Start-Sleep -Milliseconds 300
  $chk = ''
  try { $dv = (Get-ItemProperty -Path 'HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Windows' -Name Device -ErrorAction SilentlyContinue).Device; if($dv){ $chk = ("$dv" -split ',')[0] } } catch {}
  if($chk -eq $pn){ Out-Json @{ ok = $true; name = $pn } }
  else { $msg = '设置默认打印机未生效'; if($setErr){ $msg = $msg + '：' + $setErr }; Out-Json @{ ok = $false; error = $msg } }
} catch { Out-Json @{ ok = $false; error = $_.Exception.Message } }
"""

UNSHARE_PS = r"""
$pn = $env:PK_PNAME
try {
  $p = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $pn } | Select-Object -First 1)
  if($p.Count -eq 0){ Out-Json @{ ok = $true; skipped = $true; message = '打印机已不存在，无需处理' }; exit 0 }
  if(-not $p[0].Shared){ Out-Json @{ ok = $true; skipped = $true; message = '这台打印机当前没有共享' }; exit 0 }
  Set-Printer -Name $pn -Shared $false -ErrorAction Stop
  Out-Json @{ ok = $true; message = '已取消共享：' + $pn }
} catch { Out-Json @{ ok = $false; error = $_.Exception.Message } }
"""

REMOVE_PRINTER_PS = r"""
$pn = $env:PK_PNAME
try {
  $p = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $pn } | Select-Object -First 1)
  if($p.Count -eq 0){ Out-Json @{ ok = $true; skipped = $true; message = '打印机已不存在' }; exit 0 }
  Remove-Printer -Name $pn -ErrorAction Stop
  Start-Sleep -Milliseconds 300
  $chk = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $pn })
  if($chk.Count -eq 0){ Out-Json @{ ok = $true; message = '已移除打印机：' + $pn } }
  else { Out-Json @{ ok = $false; error = '移除命令已执行，但打印机仍在列表里' } }
} catch { Out-Json @{ ok = $false; error = $_.Exception.Message } }
"""

REMOVE_PORT_PS = r"""
$pn = $env:PK_PORTNAME
try {
  $p = @(Get-PrinterPort -ErrorAction SilentlyContinue | Where-Object { $_.Name -eq $pn } | Select-Object -First 1)
  if($p.Count -eq 0){ Out-Json @{ ok = $true; skipped = $true; message = '端口已不存在' }; exit 0 }
  $used = @(Get-Printer -ErrorAction SilentlyContinue | Where-Object { $_.PortName -eq $pn })
  if($used.Count -gt 0){ Out-Json @{ ok = $false; error = "还有打印机在使用端口 $pn，不能移除" }; exit 0 }
  Remove-PrinterPort -Name $pn -ErrorAction Stop
  Out-Json @{ ok = $true; message = '已移除端口：' + $pn }
} catch { Out-Json @{ ok = $false; error = $_.Exception.Message } }
"""

DRIVER_UPDATE_PS = r"""
$kw = $env:PK_KW
try {
  $session = New-Object -ComObject Microsoft.Update.Session
  $searcher = $session.CreateUpdateSearcher()
  $res = $searcher.Search("IsInstalled=0 and Type='Driver'")
  $tokens = @()
  foreach($t in ($kw -split '\s+')){ if($t.Length -ge 3 -and $t -match '^[A-Za-z0-9]+$'){ $tokens += $t.ToLower() } }
  $brandWords = @('hp','hewlett','laserjet','deskjet','officejet','pantum','brother','canon','epson','xerox','lexmark','kyocera','ricoh','samsung','lenovo')
  $toInstall = New-Object -ComObject Microsoft.Update.UpdateColl
  $found = @(); $picked = @()
  foreach($u in $res.Updates){
    $title = "$($u.Title)"
    $cats = @()
    try { foreach($c in $u.Categories){ $cats += "$($c.Name)" } } catch {}
    $tl = $title.ToLower()
    $isPrinter = ($cats -contains 'Printers') -or ($tl -match 'print|laserjet|deskjet|officejet|pantum|brother|canon|epson|xerox|lexmark|kyocera')
    if(-not $isPrinter){ continue }
    $found += $title
    $match = $false
    if($tokens.Count -gt 0){
      foreach($t in $tokens){ if($tl.Contains($t)){ $match = $true; break } }
    } else {
      foreach($b in $brandWords){ if($tl.Contains($b)){ $match = $true; break } }
    }
    if($match -and $toInstall.Count -lt 4){
      try { $u.AcceptEula() } catch {}
      $toInstall.Add($u) | Out-Null
      $picked += $title
    }
  }
  if($toInstall.Count -eq 0){ Out-Json @{ ok = $false; code = 'NONE'; error = 'Windows 更新里没有找到匹配的打印机驱动'; found = $found }; exit 0 }
  $dl = $session.CreateUpdateDownloader(); $dl.Updates = $toInstall
  $dlRes = $dl.Download()
  $inst = $session.CreateUpdateInstaller(); $inst.Updates = $toInstall
  $iRes = $inst.Install()
  $rc = [int]$iRes.ResultCode
  Out-Json @{ ok = ($rc -eq 2 -or $rc -eq 3); code = 'DONE'; resultCode = $rc; reboot = [bool]$iRes.RebootRequired; installed = $picked; found = $found }
} catch { Out-Json @{ ok = $false; error = $_.Exception.Message } }
"""


# --------------------------------------------------------------------------
# 注册表兼容项（默认全部不勾选；每项对应文档 reg 里的一条）
# --------------------------------------------------------------------------
COMPAT_ITEMS = [
    {
        "id": 1, "key": "rpc", "title": "关闭打印 RPC 隐私认证",
        "solves": "0x0000011b", "risk": "中",
        "desc": "Win10/11 要求更严格的 RPC 认证，旧主机/驱动连不上；关闭可恢复兼容，但 RPC 不再强制加密。",
        "path": r"HKLM:\SYSTEM\CurrentControlSet\Control\Print",
        "regpath": r"HKLM\SYSTEM\CurrentControlSet\Control\Print",
        "values": [("RpcAuthnLevelPrivacyEnabled", 0)],
        "needs_spooler": True,
    },
    {
        "id": 2, "key": "guest", "title": "允许来宾访问",
        "solves": "拒绝访问 / 连 Win7 老主机", "risk": "中",
        "desc": "Win10 1709 后默认禁止匿名访问 SMB，连 Win7 共享常报拒绝访问；开启后允许来宾读共享。",
        "path": r"HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters",
        "regpath": r"HKLM\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters",
        "values": [("AllowInsecureGuestAuth", 1)],
        "needs_spooler": False,
    },
    {
        "id": 3, "key": "smbsrv", "title": "服务端不强制 SMB 签名",
        "solves": "Win11 24H2 共享连不上", "risk": "低",
        "desc": "Win11 24H2 起服务端默认强制 SMB 签名，老客户端（Win7 / 老版本 Linux）连不上。关闭强制签名。",
        "path": r"HKLM:\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters",
        "regpath": r"HKLM\SYSTEM\CurrentControlSet\Services\LanmanServer\Parameters",
        "values": [("RequireSecuritySignature", 0)],
        "needs_spooler": False,
    },
    {
        "id": 4, "key": "smbcli", "title": "客户端不强制 SMB 签名",
        "solves": "连老主机被拒", "risk": "低",
        "desc": "客户端（本机去连别人）不强制要求 SMB 签名，方便连 Win7 / 老 NAS 上的共享打印机。",
        "path": r"HKLM:\SYSTEM\CurrentControlSet\Services\LanmanWorkstation\Parameters",
        "regpath": r"HKLM\SYSTEM\CurrentControlSet\Services\LanmanWorkstation\Parameters",
        "values": [("RequireSecuritySignature", 0)],
        "needs_spooler": False,
    },
    {
        "id": 5, "key": "pnp", "title": "放宽驱动安装限制",
        "solves": "0x00000bcb / 无法安装驱动", "risk": "中",
        "desc": "允许非管理员安装共享打印机下发的驱动并信任指定服务器驱动包（Point and Print）；放宽会降低安全性。",
        "path": r"HKLM:\SOFTWARE\Policies\Microsoft\Windows NT\Printers\PointAndPrint",
        "regpath": r"HKLM\SOFTWARE\Policies\Microsoft\Windows NT\Printers\PointAndPrint",
        "values": [("RestrictDriverInstallationToAdministrators", 0), ("Restricted", 0), ("TrustedServers", 0)],
        "needs_spooler": False,
    },
]
COMPAT_BY_ID = {c["id"]: c for c in COMPAT_ITEMS}


# --------------------------------------------------------------------------
# 错误码诊断
# --------------------------------------------------------------------------
def _step(text, goto=None, label=None):
    item = {"text": text}
    if goto:
        item["goto"] = goto
        item["label"] = label or "去处理"
    return item


def diagnose(err_text, hresult=""):
    text = "%s %s" % (err_text or "", hresult or "")
    low = text.lower()
    codes = re.findall(r"0x[0-9a-f]{2,8}", low)

    def has(*targets):
        for t in targets:
            tl = t.lower()
            if tl in codes:
                return True
            if tl.replace("0x", "") in [c.replace("0x", "").lstrip("0") for c in codes if c.replace("0x", "").lstrip("0")]:
                return True
        return False

    if has("0x0000011b", "0x11b"):
        return {
            "code": "0x0000011b", "title": "打印 RPC 隐私认证拦截（主机端不兼容）",
            "steps": [
                _step("这是 Win10/11 更新后最常见的共享拦截，问题在主机端，不在客户端。"),
                _step("到「主机端修复 → 共享兼容性修复」勾选「关闭打印 RPC 隐私认证」并应用（或主机双击 01_主机端修复\\开启LPD和共享.reg）", "host", "打开主机端修复"),
                _step("重启主机的打印服务（清队列 + 重启 Spooler）后再连。"),
                _step("如果主机不方便改，直接改走方式 B：IP 直连 9100，绕开共享。", "client", "去 IP 直连"),
            ],
        }
    if has("0x00000709", "0x709"):
        return {
            "code": "0x00000709", "title": "连接被拒绝或无法设置默认打印机",
            "steps": [
                _step("先确认主机共享名和 IP 没变，在客户端「写入 Windows 凭据」里填主机账号密码再试。", "client", "填凭据"),
                _step("主机端勾选「允许来宾访问」「服务端不强制 SMB 签名」「客户端不强制 SMB 签名」并应用，然后重启主机打印服务。", "host", "打开主机端修复"),
                _step("老 HP（1020/1027）走 SMB 经常能连上但打不出，别纠缠，直接改走 9100。", "client", "去 IP 直连"),
            ],
        }
    if has("0x00000bcb", "0xbcb"):
        return {
            "code": "0x00000bcb", "title": "无法安装打印机驱动程序",
            "steps": [
                _step("主机端没装该型号的完整驱动：主机先装官方驱动再共享，别用系统自带驱动。"),
                _step("主机端在「共享兼容性修复」里勾选「放宽驱动安装限制」并应用，重启打印服务后重试。", "host", "打开主机端修复"),
                _step("或者改走方式 B：客户端本地已有驱动，用 IP 直连 9100 添加，不依赖主机下发驱动。", "client", "去 IP 直连"),
            ],
        }
    if has("0x00000bc4", "0xbc4", "0x0000007a"):
        return {
            "code": "0x00000bc4", "title": "找不到打印机",
            "steps": [
                _step("核对共享名：在主机「本机共享一览」里复制准确的共享名，注意不能带空格。", "host", "查看本机共享"),
                _step("用「连通探测」测主机 445 是否通。", "probe", "去探测"),
                _step("都不行就改走 IP 直连 9100。", "client", "去 IP 直连"),
            ],
        }
    if has("0x00000035", "0x80070035", "0x00000040", "0x80070040"):
        return {
            "code": "0x00000035", "title": "找不到网络路径 / 网络名不再可用",
            "steps": [
                _step("主机是否开机、和客户端在同一网段？先 ping 主机 IP。"),
                _step("用「连通探测」看 445 是否可达；不通就在主机端放行防火墙 445，并确认网络发现/文件共享已开启。", "probe", "去探测"),
                _step("主机 445 通但依然失败：改走 IP 直连 9100，彻底绕开 SMB。", "client", "去 IP 直连"),
            ],
        }
    if has("0x00000005", "0x80070005") or "拒绝访问" in (err_text or "") or "access is denied" in low:
        return {
            "code": "0x00000005", "title": "拒绝访问（凭据或来宾权限问题）",
            "steps": [
                _step("在客户端「写入 Windows 凭据」里填主机的账号密码（主机没有密码时先给账号设密码）。", "client", "填凭据"),
                _step("主机开启「允许来宾访问」，并检查共享权限里 Guest/Everyone 是否有打印权限。", "host", "打开主机端修复"),
                _step("还是拒绝访问：直接改走 IP 直连 9100。", "client", "去 IP 直连"),
            ],
        }
    if has("0x00000002", "0x80070002"):
        return {
            "code": "0x00000002", "title": "找不到指定的文件（共享名不对）",
            "steps": [
                _step("共享名可能拼错、带空格或已被改名；到主机「本机共享一览」复制准确共享名。", "host", "查看本机共享"),
                _step("重新添加时只填共享名本身，例如 HP1020，不要带 \\\\主机\\ 前缀（工具箱会自动处理）。"),
            ],
        }
    if has("0x0000007c", "0x00000040"):
        return {
            "code": "0x0000007c", "title": "网络名已失效或参数错误",
            "steps": [
                _step("主机可能已离线或取消了共享；重新共享后再试。"),
                _step("用「连通探测」确认主机可达后，优先改走 IP 直连 9100。", "client", "去 IP 直连"),
            ],
        }
    if ("server or printer name is invalid" in low or "specified server does not exist" in low
            or "printer name is invalid" in low or "指定的服务器不存在" in (err_text or "") or "打印机名称无效" in (err_text or "")):
        return {
            "code": "0x00000bc4", "title": "找不到共享打印机（共享名或主机名不对）",
            "steps": [
                _step("检查共享名：在主机「本机共享一览」里复制准确的共享名，不要带空格或中文标点。", "host", "查看本机共享"),
                _step("检查主机地址：用「连通探测」确认 445 可达。", "probe", "去探测"),
                _step("确认主机确实共享了这台打印机，并且当前账号有访问权限。"),
                _step("都不行：改走 IP 直连 9100。", "client", "去 IP 直连"),
            ],
        }
    return {
        "code": "", "title": "未能自动识别错误码",
        "steps": [
            _step("先看原始报错文本；多数共享问题都能被「主机端兼容修复 + 重启打印服务」解决。", "host", "打开主机端修复"),
            _step("时间紧就直接改走 IP 直连 9100：不依赖 SMB，跨系统最稳。", "client", "去 IP 直连"),
            _step("用「连通探测」确认主机 445 / 9100 是否可达。", "probe", "去探测"),
        ],
    }


# --------------------------------------------------------------------------
# 业务辅助
# --------------------------------------------------------------------------
def tcp_open(host, port, timeout=1.0):
    t0 = time.time()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True, int((time.time() - t0) * 1000)
    except Exception:
        return False, None


def _ensure_port(ip, port_num, kind, queue):
    """创建（或复用）打印端口，返回 {ok, portName, reused, error}"""
    if kind == "lpr":
        name = "LPR_%s_%s" % (ip, queue)
        res = run_ps(CREATE_PORT_LPR_PS, env={"PK_IP": ip, "PK_PORTNAME": name, "PK_QUEUE": queue})
    else:
        kind = "raw"
        name = "IP_%s" % ip
        res = run_ps(CREATE_PORT_RAW_PS, env={"PK_IP": ip, "PK_PORTNUM": str(port_num), "PK_PORTNAME": name})
    if res.get("ok"):
        res["kind"] = kind
        res["portNum"] = 9100 if kind == "raw" and port_num is None else port_num
    return res


def _uuid_token(n=16):
    return secrets.token_urlsafe(n)


# --------------------------------------------------------------------------
# Linux 共享打印机（CUPS / IPP，631 端口）发现与连接
#   统信 UOS / 麒麟等 Linux 共享打印机通常只开 631（IPP），445 / 515 / 9100 全关；
#   Windows 端不需要装 Canon / HP 驱动：系统自带的 Microsoft IPP Class Driver 即可，
#   由 Linux 端 CUPS 的过滤驱动转成打印机语言。
# --------------------------------------------------------------------------
def _clean_host(raw):
    """容错：允许粘贴 http://192.168.1.20:631/printers/xxx，只取主机部分。"""
    s = _s(raw)
    s = re.sub(r"^[A-Za-z][A-Za-z0-9+.\-]*://", "", s)
    s = s.split("/")[0].strip()
    if s.count(":") == 1:
        s = s.split(":")[0].strip()
    return s


# --------------------------------------------------------------------------
# 本机已有打印机比对（避免把同一台物理打印机重复添加第二次）
#   只读：Get-Printer + Get-PrinterPort；不用 WMI（Win32_Printer 实测会卡 40–60 秒）。
# --------------------------------------------------------------------------
def _local_printers_snapshot(timeout=25):
    """返回 (items, defaultName)。items 含 name/driver/port/host/portNumber/shared/shareName/default/status。"""
    res = run_ps(PRINTERS_PS, timeout=timeout)
    if not res.get("ok"):
        return [], ""
    items = res.get("items")
    if not isinstance(items, list):
        items = []
    return items, _s(res.get("defaultName"))


def _port_ip_of(p):
    """打印机端口指向的 IPv4：标准 TCP/IP 的 PrinterHostAddress、端口名本身、或 http/ipp 端口 URL。"""
    host = _s(p.get("host"))
    if host and valid_ip(host):
        return host
    port = _s(p.get("port"))
    if valid_ip(port):
        return port
    m = re.match(r"^(?:https?|ipp|ipps|lpd|socket)://([^/:\s]+)", port, re.I)
    if m and valid_ip(m.group(1)):
        return m.group(1)
    m = re.match(r"^(?:IP|LPR|TCPIP|RAW)_(\d{1,3}(?:\.\d{1,3}){3})(?:_|$)", port, re.I)
    if m and valid_ip(m.group(1)):
        return m.group(1)
    return ""


def _conn_ip_of(connection):
    """从 CUPS 队列的 Connection（socket://x / ipp://x / lpd://x / usb://...）取出打印机 IP。"""
    m = re.match(r"^(?:socket|ipp|ipps|lpd|http|https)://([^/:\s]+)(?::\d+)?(?:/|$)", _s(connection), re.I)
    if m and valid_ip(m.group(1)):
        return m.group(1)
    return ""


def _real_local_printers(items):
    return [p for p in (items or []) if not _is_virtual_printer(p)]


def _find_existing_by_ip(printers, ip):
    for p in _real_local_printers(printers):
        if _port_ip_of(p) == ip:
            return p
    return None


def _find_existing_by_conn(printers, connection):
    ip = _conn_ip_of(connection)
    if not ip:
        return None
    return _find_existing_by_ip(printers, ip)


def _find_existing_by_port(printers, port_name):
    want = _s(port_name).lower()
    if not want:
        return None
    for p in _real_local_printers(printers):
        if _s(p.get("port")).lower() == want:
            return p
    return None


def _find_existing_by_share(printers, host, share):
    conn = ("\\\\%s\\%s" % (host, share)).lower()
    for p in _real_local_printers(printers):
        if _s(p.get("port")).lower() == conn:
            return p
    return None


def _existing_printer_payload(ex, host="", queue="", url="", port=""):
    """命中本机已有打印机时的统一返回：不改系统，只告诉用户它已经连好了。"""
    nm = _s(ex.get("name")) or "已有打印机"
    port_txt = ex.get("port") or port or ""
    lines = ["本机已有打印机：%s" % nm,
             "端口：%s%s" % (port_txt, ("（指向 %s）" % host) if host else "")]
    if ex.get("driver"):
        lines.append("驱动：%s" % ex.get("driver"))
    if queue:
        lines.append("对方队列：%s%s" % (queue, ("（%s）" % url) if url else ""))
    lines.append("没有做任何改动：没有新建端口，也没有新增打印机。")
    st = _s(ex.get("status")) or "Normal"
    next_text = "原来的设置没有动，直接用它打印就行。可以点「打印一张测试页」确认能出纸。"
    if st not in ("Normal", "Unknown", ""):
        next_text = "当前状态「%s」：先查电源、纸、连接，不要重复添加；修好后打测试页确认。" % st
    return {
        "ok": True,
        "message": "这台打印机本机已经连好了：%s，不用再添加" % nm,
        "lines": lines,
        "advice": [{"level": "info", "title": "接下来", "text": next_text}],
        "data": {"name": nm, "existing": True, "already": True,
                 "printer": {"name": nm, "port": port_txt, "driver": ex.get("driver") or "", "status": ex.get("status") or "Normal", "already": True},
                 "port": port_txt, "url": url, "queue": queue, "host": host, "driver": ex.get("driver") or ""},
    }


def _cups_get(host, path, timeout=6.0):
    """直连 CUPS Web（显式绕过系统/环境变量代理），返回 (状态码, 文本, URL)。"""
    url = "http://%s:631%s" % (host, path)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, headers={"User-Agent": "PrintKit/" + VERSION, "Accept": "text/html"})
    try:
        resp = opener.open(req, timeout=timeout)
        code = getattr(resp, "status", None) or resp.getcode()
        ctype = resp.headers.get("Content-Type", "")
        raw = resp.read(600000)
        try:
            resp.close()
        except Exception:
            pass
    except urllib.error.HTTPError as exc:
        return int(exc.code or 0), "", url
    except Exception:
        return 0, "", url
    text = raw.decode("utf-8", "replace")
    if "charset=gb" in (ctype or "").lower():
        text = raw.decode("gbk", "replace")
    return int(code or 0), text, url


def _html_to_text(s):
    s = re.sub(r"<script\b[^>]*>.*?</script>", " ", s or "", flags=re.I | re.S)
    s = re.sub(r"<style\b[^>]*>.*?</style>", " ", s, flags=re.I | re.S)
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html_lib.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def _cups_parse_list(html_text, host):
    """解析 CUPS 2.x 的 /printers/ 页面（Queue Name / Description / Location / Make and Model / Status）。"""
    items = []
    seen = set()

    def _mk(name, vals):
        return {
            "name": name,
            "description": vals[1] if len(vals) > 1 else "",
            "location": vals[2] if len(vals) > 2 else "",
            "model": vals[3] if len(vals) > 3 else "",
            "state": vals[4] if len(vals) > 4 else "",
            "driver": "", "connection": "", "accepting": None, "shared": None, "serverDefault": False,
            "url": "http://%s:631/printers/%s" % (host, urllib.parse.quote(name, safe="")),
            "path": "/printers/" + urllib.parse.quote(name, safe=""),
        }

    table = re.search(r'<table[^>]*summary="printer list"[^>]*>(.*?)</table>', html_text or "", re.I | re.S)
    scope = table.group(1) if table else (html_text or "")
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", scope, re.I | re.S):
        if re.search(r"<th\b", row, re.I):
            continue
        cells = re.findall(r"<td\b[^>]*>(.*?)</td>", row, re.I | re.S)
        if not cells:
            continue
        a = re.search(r'<a[^>]+href="/printers/([^"#?]+)"[^>]*>(.*?)</a>', cells[0], re.I | re.S)
        name = urllib.parse.unquote(_html_to_text(a.group(1) if a else cells[0])).strip()
        if not name or not valid_queue(name) or name in seen:
            continue
        seen.add(name)
        items.append(_mk(name, [_html_to_text(c) for c in cells]))
    if not items:
        # 兜底：表格结构异常时只从链接里认队列名
        for a in re.finditer(r'<a[^>]+href="/printers/([^"#?]+)"[^>]*>(.*?)</a>', html_text or "", re.I | re.S):
            name = urllib.parse.unquote(_html_to_text(a.group(1))).strip()
            if name and valid_queue(name) and name not in seen:
                seen.add(name)
                items.append(_mk(name, []))
    return items


def _cups_apply_detail(item, detail_html):
    """从单个队列页面补齐：状态（Idle, Accepting Jobs, Shared…）、驱动、连接、描述。"""
    text = _html_to_text(detail_html)
    m = re.search(r"\(((?:Idle|Stopped|Processing|Paused|Printing)(?:,[^()]*)?)\)", text, re.I)
    if m:
        st = m.group(1)
        toks = [t.strip().lower() for t in st.split(",") if t.strip()]
        if toks:
            item["state"] = toks[0].capitalize()
            item["stateText"] = st
            item["accepting"] = ("accepting jobs" in toks)
            item["shared"] = ("shared" in toks)
            item["serverDefault"] = ("server default" in toks)
    m = re.search(r"Description:\s*(.*?)\s+Location:\s*(.*?)\s+Driver:\s*(.*?)\s+Connection:\s*(.*?)\s+(?:Defaults:|Interface:|$)", text)
    if m:
        desc, loc, drv, conn = [x.strip() for x in m.groups()]
        if desc:
            item["description"] = desc
        if loc:
            item["location"] = loc
        if drv:
            item["driver"] = drv
            if not item.get("model"):
                item["model"] = drv
        if conn:
            item["connection"] = conn
    elif not item.get("driver"):
        m = re.search(r"Driver:\s*(.*?)\s*(?:Connection:|Defaults:|$)", text)
        if m and m.group(1).strip():
            item["driver"] = m.group(1).strip()
    return item


def _cups_queues(host, timeout=5.0, enrich=True):
    """读取对方 CUPS 共享的打印机列表；不向外抛异常。"""
    code, body, _url = _cups_get(host, "/printers/", timeout=timeout)
    if code in (401, 403):
        return {"ok": False, "code": "AUTH", "error": "对方 CUPS 需要登录才能查看共享列表（HTTP %d）。请在 Linux 的 CUPS 打印共享设置里允许匿名查看打印队列（共享打印一般不要求认证）。" % code}
    if code != 200 or not body:
        return {"ok": False, "code": "HTTP", "error": "打不开对方 CUPS 的打印机列表（http://%s:631/printers/，HTTP %s）。请确认对方是 Linux 且 CUPS 正在运行。" % (host, code or "无响应")}
    items = _cups_parse_list(body, host)
    if enrich:
        for it in items[:10]:
            c2, b2, _u = _cups_get(host, it["path"], timeout=min(timeout, 3.5))
            if c2 == 200 and b2:
                _cups_apply_detail(it, b2)
    return {"ok": True, "items": items}


# --------------------------------------------------------------------------
# 最小 IPP 客户端（纯标准库）
#   Windows 的「清空队列」只清本机 spool，IPP 打印的任务实际停在对方 CUPS 队列里；
#   这里直接向对方 631 发 IPP：Get-Jobs / Cancel-Job / Purge-Jobs / Resume-Printer。
#   能不能成功取决于对方 CUPS 策略（默认很多操作只允许本机管理员）；
#   被拒绝时如实回报，并提示到 UOS 端清空 / 重启，绝不假装清空。
# --------------------------------------------------------------------------
_IPP_STATUS = {
    0x0000: "成功", 0x0001: "成功（部分属性被忽略）",
    0x0400: "请求有误", 0x0401: "CUPS 拒绝了这个操作（forbidden）",
    0x0402: "CUPS 要求登录（需要管理员账号）", 0x0403: "没有权限（CUPS 只允许管理员操作）",
    0x0404: "当前状态不允许该操作", 0x0405: "超时", 0x0406: "找不到这个任务",
    0x0407: "任务已经被删除", 0x040B: "CUPS 不支持某个属性",
    0x0500: "CUPS 内部错误", 0x0501: "CUPS 不支持这个操作", 0x0502: "CUPS 服务不可用",
    0x0503: "IPP 版本不支持", 0x0504: "设备错误", 0x0505: "临时错误",
    0x0506: "队列现在不接受任务", 0x0507: "CUPS 正忙",
}
_IPP_PRINTER_STATE = {3: "Idle（空闲）", 4: "Processing（处理中）", 5: "Stopped（已停止）"}
_IPP_JOB_STATE = {3: "等待中", 4: "被挂起", 5: "正在处理", 6: "处理停住", 7: "已取消", 8: "已中止", 9: "已完成"}
_IPP_RID = [1000]


def _ipp_attr(tag, name, value, kind="str"):
    nb = name.encode("utf-8") if name else b""
    if kind == "int":
        vb = struct.pack(">i", int(value))
    elif kind == "bool":
        vb = b"\x01" if value else b"\x00"
    else:
        vb = str(value).encode("utf-8")
    return struct.pack(">BH", tag, len(nb)) + nb + struct.pack(">H", len(vb)) + vb


def _ipp_parse(data):
    if len(data) < 8:
        raise ValueError("IPP 响应太短")
    major, minor, status, rid = struct.unpack(">BBHI", data[:8])
    pos = 8
    groups = {}
    jobs = []
    cur = None
    last_name = ""
    while pos < len(data):
        tag = data[pos]
        pos += 1
        if tag == 0x03:
            break
        if tag in (0x01, 0x02, 0x04, 0x05):
            cur = {0x01: "operation", 0x02: "job", 0x04: "printer", 0x05: "unsupported"}[tag]
            groups.setdefault(cur, {})
            if cur == "job":
                jobs.append({})
            last_name = ""
            continue
        if tag < 0x10:
            continue
        if pos + 2 > len(data):
            break
        nl = struct.unpack(">H", data[pos:pos + 2])[0]
        pos += 2
        name = data[pos:pos + nl].decode("utf-8", "replace")
        pos += nl
        if pos + 2 > len(data):
            break
        vl = struct.unpack(">H", data[pos:pos + 2])[0]
        pos += 2
        raw = data[pos:pos + vl]
        pos += vl
        if tag in (0x21, 0x23) and len(raw) == 4:
            val = struct.unpack(">i", raw)[0]
        elif tag == 0x22 and len(raw) == 1:
            val = bool(raw[0])
        else:
            val = raw.decode("utf-8", "replace")
        if name:
            last_name = name
        target = jobs[-1] if (cur == "job" and jobs) else groups.setdefault(cur or "operation", {})
        if name:
            target.setdefault(name, []).append(val)
        elif last_name:
            target.setdefault(last_name, []).append(val)
    return {"version": (major, minor), "status": status, "requestId": rid, "groups": groups, "jobs": jobs}


def _ipp_first(attrs, key, default=None):
    vals = attrs.get(key) if isinstance(attrs, dict) else None
    if isinstance(vals, list) and vals:
        return vals[0]
    return default


def _ipp_int(attrs, key, default=0):
    try:
        return int(_ipp_first(attrs, key, default))
    except Exception:
        return default


def _ipp_call(host, queue, op, extra=None, timeout=7.0, port=631, uri=None, user="PrintKit"):
    """发一个 IPP 请求（POST application/ipp）。返回 ok/http/status/statusText/auth/net/groups/jobs。"""
    _IPP_RID[0] = (_IPP_RID[0] + 1) % 2000000000
    q = urllib.parse.quote(queue or "", safe="")
    target = uri or ("ipp://%s:%d/printers/%s" % (host, int(port), q))
    path = "/printers/" + q if queue else "/"
    body = struct.pack(">BBHI", 2, 0, op, _IPP_RID[0])
    body += b"\x01"  # operation-attributes-tag：属性组必须以这个分隔符开头，缺了 CUPS 会说“缺少必要的属性”
    body += _ipp_attr(0x47, "attributes-charset", "utf-8")       # charset
    body += _ipp_attr(0x48, "attributes-natural-language", "en")  # naturalLanguage
    if queue:
        body += _ipp_attr(0x45, "printer-uri", target)             # uri
    body += _ipp_attr(0x42, "requesting-user-name", user)          # name
    for tag, name, value, kind in (extra or []):
        body += _ipp_attr(tag, name, value, kind)
    body += b"\x03"
    url = "http://%s:%d%s" % (host, int(port), path)
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/ipp", "Accept": "application/ipp",
        "User-Agent": "PrintKit/" + VERSION})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    http = 0
    raw = b""
    try:
        resp = opener.open(req, timeout=timeout)
        http = int(getattr(resp, "status", None) or 0)
        raw = resp.read(1500000)
        try:
            resp.close()
        except Exception:
            pass
    except urllib.error.HTTPError as exc:
        http = int(exc.code or 0)
        if http in (401, 403):
            return {"ok": False, "http": http, "status": 0x0403, "auth": True,
                    "statusText": "CUPS 需要管理员登录，拒绝匿名操作（HTTP %d）" % http}
        if http == 426:
            # CUPS 2.x 对暂停/恢复/清空等管理操作要求加密+登录，明文 HTTP 直接回 426
            return {"ok": False, "http": http, "status": 0x0403, "auth": True,
                    "statusText": "UOS 的 CUPS 要求管理员登录才能恢复/清空队列（HTTP 426）"}
        try:
            raw = exc.read(200000)
        except Exception:
            raw = b""
    except Exception as exc:
        return {"ok": False, "http": 0, "net": True, "error": str(exc) or "连接失败"}
    if raw and len(raw) >= 8 and raw[0] == 2 and raw[1] <= 2:
        try:
            parsed = _ipp_parse(raw)
        except Exception as exc:
            return {"ok": False, "http": http, "error": "CUPS 返回的数据看不懂：%s" % exc}
        code = int(parsed["status"])
        txt = _IPP_STATUS.get(code, "CUPS 返回错误码 0x%04X" % code)
        return {"ok": code in (0x0000, 0x0001), "http": http, "status": code, "statusText": txt,
                "auth": code in (0x0401, 0x0402, 0x0403), "groups": parsed["groups"],
                "jobs": [j for j in parsed["jobs"] if j]}
    if http in (401, 403):
        return {"ok": False, "http": http, "auth": True, "statusText": "CUPS 需要管理员登录，拒绝匿名操作（HTTP %d）" % http}
    if http == 426:
        return {"ok": False, "http": http, "auth": True, "statusText": "UOS 的 CUPS 要求管理员登录才能恢复/清空队列（HTTP 426）"}
    if http == 200 and not raw:
        return {"ok": False, "http": http, "error": "CUPS 返回了空响应"}
    return {"ok": False, "http": http, "statusText": "CUPS 返回 HTTP %s（不是 IPP 响应）" % (http or "无")}


def _ipp_printer_status(host, queue, port=631):
    r = _ipp_call(host, queue, 0x000B, timeout=5.0, port=port)  # Get-Printer-Attributes
    if not r.get("ok"):
        return r
    a = (r.get("groups") or {}).get("printer") or {}
    state = _ipp_int(a, "printer-state", 0)
    reasons = [str(x) for x in (a.get("printer-state-reasons") or [])]
    accepting = _ipp_first(a, "printer-is-accepting-jobs", True)
    r.update({"state": state, "stateText": _IPP_PRINTER_STATE.get(state, "未知(%s)" % state),
              "reasons": reasons, "accepting": bool(accepting)})
    return r


def _ipp_jobs(host, queue, port=631):
    r = _ipp_call(host, queue, 0x000A, timeout=5.0, port=port)  # Get-Jobs（未完成任务）
    if not r.get("ok"):
        return r
    out = []
    for j in r.get("jobs") or []:
        js = _ipp_int(j, "job-state", 0)
        out.append({
            "id": _ipp_int(j, "job-id", 0), "state": js,
            "stateText": _IPP_JOB_STATE.get(js, "状态 %s" % js),
            "name": str(_ipp_first(j, "job-name", "") or ""),
            "user": str(_ipp_first(j, "job-originating-user-name", "") or ""),
            "reasons": [str(x) for x in (j.get("job-state-reasons") or [])],
        })
    r["jobs"] = out
    return r


def _ipp_resume(host, queue, port=631):
    """恢复被暂停的队列：Resume-Printer（0x0011）；不支持再试 Enable-Printer（0x0022）。"""
    r = _ipp_call(host, queue, 0x0011, timeout=6.0, port=port)
    if r.get("ok"):
        return r
    if r.get("status") == 0x0501 or (not r.get("auth") and not r.get("net")):
        r2 = _ipp_call(host, queue, 0x0022, timeout=6.0, port=port)
        if r2.get("ok") or r2.get("auth"):
            return r2
    return r


def _local_ipp_targets():
    """本机打印机里端口指向 http://IP:631/printers/<队列> 的（Windows 通过 IPP 连的 UOS/Linux 共享打印机）。"""
    local, _d = _local_printers_snapshot()
    out = []
    seen = set()
    for p in local or []:
        port = _s(p.get("port"))
        m = re.match(r"^https?://([^/:]+)(?::(\d+))?/printers/([^/?#]+)", port, re.I)
        if not m:
            continue
        host = m.group(1)
        pnum = int(m.group(2) or 631)
        queue = urllib.parse.unquote(m.group(3))
        key = (host, pnum, queue)
        if key in seen:
            continue
        seen.add(key)
        out.append({"printer": _s(p.get("name")), "host": host, "port": pnum, "queue": queue,
                    "url": "http://%s:%d/printers/%s" % (host, pnum, queue)})
    return out


def _ipp_purge_one(t):
    """尝试清空对方 CUPS 队列里的未完成任务，并复查结果。"""
    host, port, queue = t["host"], int(t.get("port") or 631), t["queue"]
    item = {"printer": t.get("printer"), "host": host, "queue": queue, "ok": False, "auth": False,
            "before": 0, "cleared": 0, "left": 0, "text": ""}
    opened, _ms = tcp_open(host, port, 1.0)
    if not opened:
        item["text"] = "连不上 %s:%d（对方可能关机、休眠，或不在同一网络）" % (host, port)
        item["offline"] = True
        return item
    r = _ipp_jobs(host, queue, port=port)
    if not r.get("ok"):
        item["auth"] = bool(r.get("auth"))
        item["text"] = r.get("statusText") or r.get("error") or "读取远程队列失败"
        return item
    jobs = r.get("jobs") or []
    item["before"] = len(jobs)
    if not jobs:
        item.update({"ok": True, "text": "对方队列里没有未完成任务"})
        return item
    last_err = None
    pr = _ipp_call(host, queue, 0x0012, timeout=6.0, port=port)  # Purge-Jobs
    if pr.get("ok"):
        item["cleared"] = len(jobs)
    else:
        last_err = pr
        for j in jobs:
            jid = int(j.get("id") or 0)
            if not jid:
                continue
            user = _s(j.get("user")) or "PrintKit"
            cr = _ipp_call(host, queue, 0x0008, timeout=6.0, port=port,
                           extra=[(0x21, "job-id", jid, "int")], user=user)  # Cancel-Job
            if cr.get("ok"):
                item["cleared"] += 1
            else:
                last_err = cr
    r2 = _ipp_jobs(host, queue, port=port)
    left = len(r2.get("jobs") or []) if r2.get("ok") else max(0, len(jobs) - item["cleared"])
    item["left"] = left
    if left == 0:
        item["ok"] = True
        item["text"] = "已清空对方队列里的 %d 个任务" % item["before"]
    else:
        item["auth"] = bool(last_err and last_err.get("auth")) if isinstance(last_err, dict) else False
        why = (last_err.get("statusText") if isinstance(last_err, dict) else "") or "CUPS 不允许匿名清空"
        item["text"] = "对方队列里还有 %d 个任务，没能清掉（%s）" % (left, why)
    return item


def _ipp_recover_one(t):
    """补纸 / 卡纸后尝试恢复对方队列：恢复暂停的队列、释放挂起任务、重起停住的任务，再复查。"""
    host, port, queue = t["host"], int(t.get("port") or 631), t["queue"]
    it = {"printer": t.get("printer"), "host": host, "queue": queue, "ok": False, "needLinux": False,
          "auth": False, "stateText": "", "jobsBefore": 0, "jobsAfter": 0, "actions": [], "text": ""}
    opened, _ms = tcp_open(host, port, 1.2)
    if not opened:
        it["text"] = "连不上 %s:%d（对方可能关机 / 休眠，请先确认统信 UOS 开着）" % (host, port)
        it["needLinux"] = True
        return it
    st = _ipp_printer_status(host, queue, port=port)
    if not st.get("ok"):
        if st.get("auth"):
            it["auth"] = True
            it["text"] = "对方 CUPS 不允许匿名查看/恢复队列"
        else:
            it["text"] = "读取对方队列状态失败：%s" % (st.get("statusText") or st.get("error") or "无响应")
        it["needLinux"] = True
        return it
    jr = _ipp_jobs(host, queue, port=port)
    jobs = (jr.get("jobs") or []) if jr.get("ok") else []
    it["stateText"] = st.get("stateText") or ""
    it["jobsBefore"] = len(jobs)
    state = int(st.get("state") or 0)
    reasons = " ".join(str(x) for x in (st.get("reasons") or [])).lower()
    if state == 5 or "paused" in reasons or st.get("accepting") is False:
        rr = _ipp_resume(host, queue, port=port)
        if rr.get("ok"):
            it["actions"].append("已发送「恢复队列」指令")
        else:
            msg = rr.get("statusText") or rr.get("error") or "失败"
            it["actions"].append("恢复队列被 CUPS 拒绝：%s" % msg)
            it["auth"] = it["auth"] or bool(rr.get("auth"))
    for j in jobs:
        jid = int(j.get("id") or 0)
        js = int(j.get("state") or 0)
        if not jid:
            continue
        if js == 4:  # pending-held → Release-Job（0x000D）
            rj = _ipp_call(host, queue, 0x000D, timeout=6.0, port=port, extra=[(0x21, "job-id", jid, "int")])
            if rj.get("ok"):
                it["actions"].append("已释放被挂起的任务 #%d" % jid)
            else:
                it["auth"] = it["auth"] or bool(rj.get("auth"))
        elif js == 6:  # processing-stopped → Restart-Job（0x000E）
            rj = _ipp_call(host, queue, 0x000E, timeout=6.0, port=port, extra=[(0x21, "job-id", jid, "int")])
            if rj.get("ok"):
                it["actions"].append("已重新启动停住的任务 #%d" % jid)
            else:
                it["auth"] = it["auth"] or bool(rj.get("auth"))
    time.sleep(0.6)
    st2 = _ipp_printer_status(host, queue, port=port)
    jr2 = _ipp_jobs(host, queue, port=port)
    jobs2 = (jr2.get("jobs") or []) if jr2.get("ok") else jobs
    it["jobsAfter"] = len(jobs2)
    if st2.get("ok"):
        it["stateText"] = st2.get("stateText") or it["stateText"]
    state2 = int(st2.get("state") or state) if st2.get("ok") else state
    if it["jobsAfter"] == 0 and state2 != 5:
        it["ok"] = True
        it["text"] = "对方队列一切正常，没有积压任务；重新打印一页试试。"
    elif state2 != 5 and it["jobsAfter"] > 0:
        it["text"] = ("对方队列还有 %d 个任务（%s）。已尝试恢复；1 分钟内仍不出纸就重启统信 UOS。" % (it["jobsAfter"], it["stateText"] or "未知"))
        it["needLinux"] = True
    else:
        it["needLinux"] = True
        it["text"] = "对方队列仍未恢复（%s，剩余 %d 个任务）。Windows 无法重启对方打印服务，请重启统信 UOS。" % (it["stateText"] or "未知", it["jobsAfter"])
    return it


def _attach_remote_purge(res):
    """在本机清空队列成功之后，顺带把本机 IPP 打印机对应的对方 CUPS 队列也清一遍，并如实报告。"""
    if not isinstance(res, dict) or not res.get("ok"):
        return res
    try:
        targets = _local_ipp_targets()
    except Exception:
        targets = []
    if not targets:
        return res
    remote = [_ipp_purge_one(t) for t in targets]
    lines = list(res.get("lines") or [])
    lines.append("对方电脑（Linux / 统信 UOS）上的队列：")
    all_ok = True
    for x in remote:
        if x.get("ok"):
            lines.append("  ✓ %s（%s）：%s" % (x.get("queue"), x.get("host"), x.get("text")))
        else:
            all_ok = False
            lines.append("  ✕ %s（%s）：%s" % (x.get("queue"), x.get("host"), x.get("text")))
    res["lines"] = lines
    res["data"] = dict(res.get("data") or {}, remote=remote, remoteOk=all_ok)
    advice = list(res.get("advice") or [])
    if all_ok:
        res["message"] = (res.get("message") or "") + "；对方电脑上的队列也已清空"
    else:
        res["message"] = (res.get("message") or "") + "；但对方电脑（统信 UOS）上的队列没清干净"
        advice.append({
            "level": "warn", "title": "对方电脑（统信 UOS）队列还没清掉",
            "text": "本机已清空，但任务还留在 UOS 的 CUPS 队列里（UOS 默认只允许本机管理员清队列）。请在 UOS 上处理：重启统信 UOS 最省事，或终端执行 cancel -a -x。",
            "steps": [
                {"text": "重启统信 UOS（最省事），旧任务会继续打印。"},
                {"text": "或终端执行 cancel -a -x 清空（必要时加 sudo）。"},
                {"text": "清完后回 Windows 打一页测试页；别再删装 Windows 打印机。"}
            ]})
        if any(x.get("auth") for x in remote):
            advice.append({"level": "info", "title": "为什么远程清不掉",
                           "text": "UOS 的 CUPS 默认只允许本机管理员清空任务；Windows 没有 UOS 账号密码，被拒绝属正常限制。"})
    res["advice"] = advice
    try:
        log_info("远程队列清理：%s" % "；".join(["%s/%s %s" % (x.get("host"), x.get("queue"), x.get("text")) for x in remote]))
    except Exception:
        pass
    return res


def api_ipp_recover(a):
    """补纸 / 卡纸后一键尝试恢复共享（IPP）打印机；不能恢复时明确提示重启统信 UOS。"""
    targets = _local_ipp_targets()
    if not targets:
        return {"ok": False, "message": "本机没有连到 Linux / 统信 UOS 共享的打印机",
                "error": "没有找到端口为 http://…:631/printers/… 的打印机。",
                "advice": [{"level": "info", "title": "先确认打印机是怎么连的",
                            "text": "直连本机或走 9100 / SMB：用上面的「一键修复」。UOS 共享打印机：先到「连其他电脑的打印机」连上，再点此按钮。"}]}
    items = []
    for t in targets:
        it = _ipp_recover_one(t)
        items.append(it)
        try:
            log_info("共享打印恢复 %s/%s：%s" % (it["host"], it["queue"], it["text"]))
        except Exception:
            pass
    need = any(x.get("needLinux") for x in items)
    lines = []
    for x in items:
        lines.append("%s %s / %s：%s" % ("✓" if x.get("ok") else "!", x.get("host"), x.get("queue"), x.get("text")))
        for act in x.get("actions") or []:
            lines.append("   · " + act)
    advice = []
    if not need and all(x.get("ok") for x in items):
        message = "共享打印机检查完成：队列状态已恢复正常"
        advice.append({"level": "info", "title": "如果现在还是不出纸",
                       "text": "仍不出纸就重启统信 UOS（实测有效）；积压任务会在重启后继续打印。"})
    else:
        message = "Windows 端能做的已经做完，但共享打印机还卡着：请重启统信 UOS"
        advice.append({"level": "warn", "title": "请重启统信 UOS（实测有效）",
                       "text": "补纸后卡住是 UOS 端打印服务或驱动（如 Canon CAPT）卡死，Windows 无法重启它；删装打印机、清本机队列都没用。请重启统信 UOS，积压任务会继续打完。",
                       "steps": [
                           {"text": "重启统信 UOS 电脑。"},
                           {"text": "或用 UOS 终端：sudo systemctl restart cups；Canon CAPT 再试 sudo service ccpd restart。"},
                           {"text": "等积压任务打完后，回 Windows 打测试页确认。"}
                       ]})
        if any(x.get("auth") for x in items):
            advice.append({"level": "info", "title": "为什么不能远程恢复",
                           "text": "UOS 的 CUPS 默认只允许本机管理员暂停/恢复/清空队列；Windows 没有 UOS 账号密码，被拒绝属正常安全限制。"})
    return {"ok": True, "message": message, "lines": lines, "advice": advice,
            "data": {"items": items, "needLinux": need}}


def _pick_ipp_driver(model, queue, driver_items):
    """选 Windows 端驱动：型号对得上就用本机厂商驱动；否则用系统自带 IPP 通用驱动。"""
    names = [str(d.get("name") or "") for d in _filter_real_drivers(driver_items)]
    cls = ""
    for n in names:
        if n.strip().lower() == "microsoft ipp class driver":
            cls = n
            break
    text = model or queue or ""
    toks = set(t.lower() for t in re.findall(r"[A-Za-z0-9]+", text) if len(t) >= 3 and re.search(r"\d", t))
    if toks:
        for n in names:
            if n == cls:
                continue
            nl = n.lower()
            if any(t in nl for t in toks):
                return n
    if cls:
        return cls
    brand = _guess_brand(text)
    if brand:
        for n in names:
            if brand.lower() in n.lower():
                return n
    return names[0] if names else ""


def api_ipp_discover(a):
    host = _clean_host(a.get("host"))
    if not valid_host(host):
        return {"ok": False, "message": "主机地址不合法", "error": "请填对方 Linux 电脑的 IP 或计算机名，例如 192.168.1.20。"}
    opened, _ms = tcp_open(host, 631, 1.2)
    if not opened:
        return {"ok": False, "message": "对方的 631 端口不通",
                "error": "连不上 %s 的 IPP 端口（TCP 631）。请确认对方 Linux 电脑开着、没有休眠、和本机在同一网络。" % host,
                "advice": [{"level": "err", "title": "为什么走 631", "text": "Linux（统信 UOS / 麒麟等）共享打印机走的是 CUPS / IPP（631），不是 Windows 的 SMB 445，也不是 RAW 9100；445、9100 不通是正常的。"}]}
    res = _cups_queues(host, timeout=5.0, enrich=True)
    if not res.get("ok"):
        return {"ok": False, "message": "没读到对方共享的打印机", "error": res.get("error") or "CUPS 没有返回打印机列表"}
    items = res.get("items") or []
    local, _defname = _local_printers_snapshot()
    for it in items:
        ex = _find_existing_by_conn(local, it.get("connection") or "")
        it["existingName"] = _s(ex.get("name")) if ex else ""
        it["existingPort"] = _s(ex.get("port")) if ex else ""
    log_info("IPP 发现 %s：%d 台共享打印机（%s）" % (host, len(items), "、".join([x["name"] for x in items[:6]]) or "无"))
    if not items:
        return {"ok": True, "message": "631 能连上，但对方 CUPS 里没有共享的打印机队列",
                "data": {"host": host, "items": []},
                "advice": [{"level": "warn", "title": "怎么回事", "text": "对方可能还没在 Linux 打印管理器里共享，或队列名不是英文数字。请在 Linux 上确认队列存在且为 Shared / Accepting Jobs。"}]}
    already = [x["name"] for x in items if x.get("existingName")]
    msg = "在 %s 上找到 %d 台共享打印机" % (host, len(items))
    if already:
        msg += "（其中 %s 本机已经连好，不会重复添加）" % "、".join(already[:4])
    return {"ok": True, "message": msg, "data": {"host": host, "items": items}}


def api_ipp_add(a):
    host = _clean_host(a.get("host"))
    queue = _s(a.get("queue"))
    pname = _s(a.get("name"))
    driver = _s(a.get("driver"))
    model = _s(a.get("model"))
    if not valid_host(host):
        return {"ok": False, "message": "主机地址不合法", "error": "请填对方 Linux 电脑的 IP 或计算机名，例如 192.168.1.20。"}
    if not valid_queue(queue):
        return {"ok": False, "message": "共享队列名不合法", "error": "队列名即 Linux 打印管理器里显示的打印机名称，只允许字母、数字、点、下划线、短横线（例如 Canon-LBP3000）。"}
    if not pname:
        pname = ("UOS共享-" + queue)[:78]
    if not valid_printer_name(pname):
        return {"ok": False, "message": "打印机名称不合法", "error": "打印机名称不能包含 \\ / : * ? \" < > |，也不能以空格或点结尾。"}
    url = "http://%s:631/printers/%s" % (host, urllib.parse.quote(queue, safe=""))
    opened, _ms = tcp_open(host, 631, 1.2)
    if not opened:
        return {"ok": False, "message": "对方的 631 端口不通",
                "error": "连不上 %s：631。对方 Linux 可能关机、休眠了，或 CUPS 没有运行。" % host,
                "advice": [{"level": "err", "title": "为什么走 631", "text": "Linux 共享打印机走 CUPS / IPP（631 端口），不用去修 SMB 445 或 9100。"}]}
    # 先看本机是不是已经连过这台打印机（同一个 IPP 端口，或对方队列的 Connection 指向本机已在用的同一台打印机）
    local, _defname = _local_printers_snapshot()
    ex = _find_existing_by_port(local, url)
    if not ex:
        cres = _cups_queues(host, timeout=5.0, enrich=True)
        for it in (cres.get("items") or []):
            if it.get("name") == queue:
                ex = _find_existing_by_conn(local, it.get("connection") or "")
                break
    if ex:
        log_info("IPP 队列 %s（%s）对应本机已有打印机：%s，不重复添加" % (queue, host, ex.get("name")))
        return _existing_printer_payload(ex, host=host, queue=queue, url=url)
    if not driver:
        dres = run_ps(DRIVERS_PS, timeout=30)
        driver = _pick_ipp_driver(model, queue, dres.get("items") or [])
        if not driver:
            return {"ok": False, "message": "找不到可用的打印驱动",
                    "error": "系统里既没有 Microsoft IPP Class Driver，也没有可用的厂商驱动。",
                    "advice": [{"level": "warn", "title": "去驱动仓库装驱动", "text": "把驱动包放进驱动包文件夹并安装，或让 Windows 更新找驱动后再试。", "goto": "drivers", "label": "去驱动仓库"}]}
    res = run_ps(IPP_ADD_PRINTER_PS, timeout=120, env={"PK_URL": url, "PK_PNAME": pname, "PK_DRIVER": driver})
    if res.get("ok"):
        nm = res.get("name") or pname
        drv = res.get("driver") or driver
        already = bool(res.get("already"))
        lines = ["打印机：%s" % nm, "端口：%s（IPP / CUPS）" % url, "对方队列：%s" % queue, "驱动：%s" % drv, "状态：%s" % (res.get("status") or "Normal")]
        log_ok("连接 Linux 共享打印机%s：%s -> %s（%s）" % ("（已存在）" if already else "成功", nm, url, drv))
        if not already:
            ledger_add("printer", "添加 Linux 共享打印机：%s" % nm,
                       "IPP 端口 %s（%s）" % (url, drv), {"name": nm, "port": url, "queue": queue})
        msg = ("这台 Linux 共享打印机已经连接过：%s" % nm) if already else ("打印机已添加：%s" % nm)
        return {"ok": True, "message": msg, "lines": lines,
                "advice": [{"level": "info", "title": "下一步", "text": "点「打印一张测试页」验证；若提示输入账号密码，请在 Linux 打印管理器里关闭认证再试。"}],
                "data": {"name": nm, "printer": res, "port": url, "url": url, "queue": queue, "driver": drv, "already": already}}
    err = res.get("error") or "未知错误"
    code = res.get("code") or ""
    log_err("连接 Linux 共享打印机失败：%s %s -> %s" % (queue, host, err))
    advice = []
    if code == "NO_PORT":
        advice.append({"level": "err", "title": "对方没有接受这次连接", "text": "本机没能建立 IPP 端口。按顺序试：",
                       "steps": [_step("确认对方 Linux 开着、和本机在同一网络，并能访问 http://%s:631/printers/。" % host),
                                 _step("在对方 Linux 的打印管理器或 CUPS 网页里，确认这台打印机已共享（Shared）且正在接受任务（Accepting Jobs），没有被暂停或拒绝任务。"),
                                 _step("Windows 第一次连接时系统会先试探一次，有时重试一次就成功：再点一次「连接它」。")]})
    elif code == "NO_DRIVER":
        advice.append({"level": "warn", "title": "驱动未安装", "text": "把驱动包放进「驱动仓库」并安装 .inf，或让 Windows 更新找驱动后再选。", "goto": "drivers", "label": "去驱动仓库"})
    else:
        diag = diagnose(err, res.get("hresult") or "")
        advice.append({"level": "err", "title": "系统返回：%s" % diag["title"], "text": "原始报错：%s" % err, "steps": diag["steps"]})
    return {"ok": False, "message": "连接 Linux 共享打印机失败", "error": err, "advice": advice, "data": {"code": code, "url": url}}


# --------------------------------------------------------------------------
# API 处理函数
# --------------------------------------------------------------------------
def api_status(a):
    res = run_ps(STATUS_PS, timeout=30)
    if not res.get("ok"):
        return {"ok": False, "message": "读取本机状态失败", "error": res.get("error"), "data": {}}
    raw_printers = res.get("printers") if isinstance(res.get("printers"), list) else None
    pc_raw = int(res.get("printerCount") if res.get("printerCount") is not None else -1)
    if raw_printers is not None:
        real_list = _real_printers(raw_printers)
        real_n = len(real_list)
        virt_n = max(0, len(raw_printers) - real_n)
    else:
        real_list, real_n, virt_n = [], pc_raw, 0
    unique_n, dup_n = _device_stats(real_list)
    data = {
        "app": APP_NAME, "version": VERSION, "displayVersion": DISPLAY_VERSION, "admin": bool(res.get("admin")),
        "os": res.get("os", ""), "osVersion": res.get("osVersion", ""), "build": res.get("build", ""),
        "arch": res.get("arch", ""), "host": res.get("host", ""), "user": res.get("user", ""),
        "psver": res.get("psver", ""), "spooler": res.get("spooler") or {}, "queue": int(res.get("queue") or 0),
        "printerCount": real_n, "realPrinterCount": real_n, "virtualPrinterCount": virt_n,
        "uniquePrinterCount": unique_n, "duplicatePrinterCount": dup_n,
        "defaultPrinter": _s(res.get("defaultPrinter")),
        "ips": res.get("ips") or [],
        "dirs": {"work": WORK_DIR, "drivers": DRIVERS_DIR, "kit": KIT_DEFAULT_DIR, "logs": LOG_DIR, "output": OUTPUT_DIR},
        "logPath": JOURNAL.path if JOURNAL else "",
    }
    return {"ok": True, "message": "状态已刷新", "data": data}


def api_overview(a):
    res = run_ps(OVERVIEW_PS, timeout=75)
    if not res.get("ok"):
        return {"ok": False, "message": "全面体检失败", "error": res.get("error")}
    d = res.get("data") or {}
    printers = d.get("printers") or []
    ports = d.get("ports") or []
    shares = d.get("shares") or []
    compat = d.get("compat") or {}
    lpd = d.get("lpd") or {}
    listen = [str(x) for x in (d.get("listen") or [])]
    rules = d.get("rules") or []
    sp = d.get("spooler") or {}
    adv = []

    def add(level, title, text, page=None, label=None, compat=None):
        item = {"level": level, "title": title, "text": text}
        if page:
            item["goto"] = page
            item["label"] = label or "去处理"
        if compat:
            item["action"] = "compat"
            item["compatIds"] = list(compat)
            item["label"] = label or "一键处理"
        adv.append(item)

    real_printers = _real_printers(printers)
    shared_printers = [p for p in real_printers if p.get("shared")]
    net_ports = [p for p in ports if p.get("host")]
    ipp_ports = [p for p in ports if str(p.get("name") or "").lower().startswith("http") and ":631/" in str(p.get("name") or "")]
    if shared_printers:
        role = "host"
        role_text = "主机端：已共享 %d 台打印机" % len(shared_printers)
    elif net_ports or ipp_ports:
        role = "client"
        role_text = "客户端：已配置 %d 个网络打印端口" % (len(net_ports) + len(ipp_ports))
    else:
        role = "host"
        role_text = "单机 / 待配置：还没有共享打印机，也没有 IP 端口"

    if not d.get("admin"):
        add("warn", "当前不是管理员身份", "停止服务、建端口、改注册表都会失败。请关闭本页，右键 exe 选择「以管理员身份运行」。")
    if sp.get("status") != "Running":
        add("err", "打印服务（Spooler）未运行", "任何打印任务都会卡住，先到主机端修复里重启打印服务。", "host", "去修复")
    if int(d.get("queue") or 0) > 0:
        add("warn", "队列里有 %d 个卡住的任务" % int(d["queue"]), "文档发不出去、新任务排队不动，先清空队列并重启打印服务。", "host", "去清队列")
    offline = [p["name"] for p in real_printers if p.get("offline")]
    if offline:
        add("warn", "有 %d 台打印机处于脱机" % len(offline), "、".join(offline[:3]) + (" 等" if len(offline) > 3 else "") + "：检查电源/网线，或右键「查看现在正在打印什么」取消「脱机使用打印机」。")
    c = compat.get("rpc") or {}
    if c.get("exists") and c.get("value") == 1:
        add("warn", "打印 RPC 隐私认证处于开启状态", "Win10/11 客户端连本机共享会报 0x0000011b。", compat=[1], label="一键关闭")
    c = compat.get("guest") or {}
    if not c.get("exists") or c.get("value") in (0, None):
        add("info", "未允许来宾访问", "连 Win7 老主机共享的打印机时，可能被「拒绝访问」。", compat=[2], label="一键允许")
    c = compat.get("pnp") or {}
    if not c.get("exists") or c.get("value") != 0:
        add("info", "未放宽驱动安装限制", "连共享时若报 0x00000bcb 或提示「无法安装驱动」。", compat=[5], label="一键放宽")
    if lpd.get("state") == "Disabled":
        add("info", "LPD 打印服务未启用", "Linux（UOS / 麒麟 / Deepin / Ubuntu）用 lpd://主机IP/共享名 连本机共享会失败；主机端启用后即可。", "host", "去启用")
    if shared_printers and "445" not in listen:
        add("warn", "本机 445 端口没有监听", "共享打印机对客户端不可达；检查 Server 服务与防火墙。", "host", "去放行端口")
    if shared_printers and not rules:
        add("info", "防火墙还没放行打印端口", "跨机访问共享需要放行 445 / 515 / 631 / 9100，主机端一键放行即可。", "host", "去放行端口")

    ok_count = len([x for x in adv if x["level"] not in ("warn", "err")])
    data = dict(d)
    data["listen"] = listen
    data["role"] = role
    data["roleText"] = role_text
    data["realPrinterCount"] = len(real_printers)
    data["defaultPrinter"] = _s(d.get("defaultPrinter"))
    data["virtualPrinterCount"] = max(0, len(printers) - len(real_printers))
    unique_n, dup_n = _device_stats(real_printers)
    data["uniquePrinterCount"] = unique_n
    data["duplicatePrinterCount"] = dup_n
    summary = "%d 台真实打印机 · %d 个端口 · %d 个共享 · 队列 %d" % (
        len(real_printers), len(ports), len(shares), int(d.get("queue") or 0))
    adv.sort(key=lambda x: {"err": 0, "warn": 1, "info": 2}.get(x["level"], 3))
    log_info("全面体检：%s；建议 %d 条" % (summary, len(adv)))
    return {"ok": True, "message": "体检完成：" + summary, "data": data, "advice": adv}


def api_probe(a):
    host = _s(a.get("host"))
    if not valid_host(host):
        return {"ok": False, "message": "主机地址不合法", "error": "请输入 IP（如 192.168.1.20）或计算机名，不要带 \\\\ 或空格。"}
    # ping
    ping_ok = False
    ping_ms = None
    pr = run_exec(["ping", "-n", "1", "-w", "1200", host], timeout=8)
    if pr["ok"]:
        ping_ok = True
    else:
        m = re.search(r"time[=<]\s*(\d+)ms", pr["out"] or "", re.I)
        if m:
            ping_ok = True
    m = re.search(r"time[=<]\s*(\d+)ms", pr["out"] or "", re.I) or re.search(r"时间[=<]\s*(\d+)\s*ms", pr["out"] or "")
    if m:
        ping_ms = int(m.group(1))
    resolved = []
    try:
        for info in socket.getaddrinfo(host, None, socket.AF_INET):
            ip = info[4][0]
            if ip not in resolved:
                resolved.append(ip)
    except Exception:
        pass
    defs = [(139, "NetBIOS"), (445, "SMB 共享"), (515, "LPD"), (631, "IPP"), (9100, "RAW 直打")]
    results = []
    for port, label in defs:
        opened, ms = tcp_open(host, port, 1.0)
        results.append({"port": port, "label": label, "open": opened, "ms": ms})
    opened_ports = {r["port"] for r in results if r["open"]}
    cups = []
    cups_ok = False
    if 631 in opened_ports:
        # 631 开着：顺手看一眼是不是 Linux 的 CUPS 共享（只列队列，不逐台取详情）
        cr = _cups_queues(host, timeout=2.5, enrich=False)
        if cr.get("ok"):
            cups_ok = True
            cups = cr.get("items") or []
    local, _defname = _local_printers_snapshot()
    existing = []
    for p in _real_local_printers(local):
        if _port_ip_of(p) == host:
            existing.append({"name": _s(p.get("name")), "driver": _s(p.get("driver")), "port": _s(p.get("port")),
                             "host": _port_ip_of(p), "default": bool(p.get("default")), "status": _s(p.get("status"))})
    verdict = []
    if existing and opened_ports:
        # 这台“主机”其实就是本机已经在用的那台打印机：只给一句“已经连好了”，不再劝人装驱动 / 修 SMB
        verdict.append({"level": "ok", "title": "这台打印机本机已经连好了：%s" % existing[0]["name"],
                        "text": "本机已经在用这个地址（端口 %s），不用再连接一次；原来的设置不会动，直接打印就行。" % existing[0]["port"],
                        "goto": "client", "label": "去 Windows 客户端"})
    else:
        if 9100 in opened_ports:
            verdict.append({"level": "ok", "title": "9100 可用：优先走 IP 直连（RAW 9100）", "text": "不依赖 SMB 共享，跨系统最稳，老 HP 也适用。", "goto": "client", "label": "去 IP 直连"})
        if 631 in opened_ports:
            if cups_ok:
                verdict.append({"level": "ok", "title": "631 可用：找到 %d 台 Linux 共享打印机（CUPS / IPP）" % len(cups),
                                "text": "这是 Linux（UOS / 麒麟等）共享的打印机：可直接走 IPP，不用装厂商驱动，也不用修 SMB。在下方点「连接它」，或到「客户端 → 方式 C」。",
                                "goto": "client", "label": "去方式 C（IPP）"})
            else:
                verdict.append({"level": "ok", "title": "631 可用：支持 IPP 打印",
                                "text": "对方可能是 Linux 共享打印机。到「客户端 → 方式 C」填这个 IP，程序会列出队列并连接；Linux 客户端用 ipp://主机IP:631/printers/共享名。",
                                "goto": "client", "label": "去方式 C（IPP）"})
        if 515 in opened_ports:
            verdict.append({"level": "ok", "title": "515 可用：支持 LPD 打印", "text": "Linux（UOS / 麒麟 / Deepin / Ubuntu）走 lpd://主机IP/共享名；Windows 也可建 LPR 端口。", "goto": "uos", "label": "查看 Linux 连接卡"})
        if 445 in opened_ports:
            verdict.append({"level": "ok", "title": "445 可用：SMB 共享可达", "text": "Windows 客户端可以用「方式 A」加共享打印机；若报 0x0000011b / 709 再按诊断处理。", "goto": "client", "label": "去加共享打印机"})
        if not opened_ports:
            verdict.append({"level": "err", "title": "所有打印端口都不可达", "text": "先确认主机开机、和本机在同一网段、主机防火墙放行 445/515/631/9100；也检查主机是否禁用了网络发现。", "goto": "host", "label": "去放行端口"})
        if 445 not in opened_ports and (9100 in opened_ports or 515 in opened_ports or 631 in opened_ports):
            verdict.append({"level": "info", "title": "445 不通，但其它通道可用", "text": "SMB 共享（\\\\主机\\共享名）不可用，请直接走 IP 直连 / LPD / IPP，不要浪费时间修 SMB。"})
    lines = ["Ping：%s%s" % ("通" if ping_ok else "不通", ("（%d ms）" % ping_ms) if ping_ms else "")]
    for r in results:
        lines.append("%s %d（%s）%s" % ("开放" if r["open"] else "关闭", r["port"], r["label"], ("  %d ms" % r["ms"]) if r["ms"] is not None else ""))
    log_info("连通探测 %s：%s" % (host, "；".join(lines)) + (("；本机已连：" + existing[0]["name"]) if existing else ""))
    return {"ok": True, "message": "探测完成：%s" % host, "lines": lines, "advice": verdict,
            "data": {"host": host, "resolved": resolved, "ping": ping_ok, "pingMs": ping_ms, "ports": results,
                     "cups": cups, "cupsOk": cups_ok, "existing": existing}}


def api_drivers(a):
    res = run_ps(DRIVERS_PS, timeout=45)
    if not res.get("ok"):
        return {"ok": False, "message": "读取驱动列表失败", "error": res.get("error")}
    raw = res.get("items") or []
    items = _filter_real_drivers(raw)
    return {"ok": True, "message": "已读取 %d 个可用驱动" % len(items),
            "data": {"items": items, "hidden": max(0, len(raw) - len(items))}}


def api_ports(a):
    res = run_ps(PORTS_PS, timeout=30)
    if not res.get("ok"):
        return {"ok": False, "message": "读取端口列表失败", "error": res.get("error")}
    items = res.get("items") or []
    return {"ok": True, "message": "共 %d 个端口" % len(items), "data": {"items": items}}


def api_shares(a):
    res = run_ps(SHARES_PS, timeout=30)
    if not res.get("ok"):
        return {"ok": False, "message": "读取共享失败", "error": res.get("error")}
    return {"ok": True, "message": "共享状态已刷新", "data": {"items": res.get("items") or [], "folders": res.get("folders") or []}}


def _stale_check():
    return None


def _spool_clear_run():
    """停止 Spooler → 清空 PRINTERS 里的全部文件（保留文件夹）→ 重启 Spooler。判断与写操作都在 CLEAR_SPOOL_PS 里。"""
    res = run_ps(CLEAR_SPOOL_PS, timeout=90)
    if not isinstance(res, dict):
        res = {"ok": False, "error": "清理打印缓存没有返回结果"}
    return res


def _spool_clear_advice(res):
    advice = []
    code = res.get("code") or ""
    err = str(res.get("error") or "")
    if code == "NEED_ADMIN" or "管理员" in err:
        advice.append({"level": "err", "title": "需要管理员权限", "text": "请点右上角「退出程序」，重新双击 exe，在 Windows 弹窗里点「是」，再回来点一次。"})
    elif code == "LEFT_FILES":
        names = res.get("left") or []
        advice.append({"level": "err", "title": "还有文件删不掉",
                       "text": "残留：%s。多为仍被占用或权限异常。重启后再试；仍不行在管理员命令提示符执行：net stop spooler、del /f /q \"C:\\Windows\\System32\\spool\\PRINTERS\\*\"、net start spooler。" % "、".join(names[:6])})
    elif code == "STOP_FAILED":
        advice.append({"level": "err", "title": "打印服务停不下来", "text": "可能有程序占着打印服务。重启电脑后再点一次；或在 Windows「服务」里手动停止 Print Spooler 后重试。"})
    elif code == "SERVICE_FAILED":
        advice.append({"level": "err", "title": "打印服务没启动", "text": "缓存已经清空，但打印服务没起来。到 Windows「服务」里手动启动 Print Spooler，再点一次重试。"})
    else:
        advice.append({"level": "err", "title": "清理失败", "text": err or "未知错误"})
    return advice


def _spool_clear_respond(res):
    if res.get("ok"):
        removed = int(res.get("removed") or 0)
        pending = [str(x) for x in (res.get("pendingReboot") or [])]
        lines = ["停止打印服务（Print Spooler）",
                 ("清空缓存文件夹：删除 %d 个文件（文件夹保留）" % removed) if removed else "清空缓存文件夹：里面没有可删的文件（文件夹保留）",
                 "重新启动打印服务：%s" % (res.get("status") or "Running")]
        if res.get("aclFixed"):
            lines.insert(2, "其中 %d 个文件权限异常，已用管理员权限修正后删除" % int(res.get("aclFixed") or 0))
        if res.get("moved"):
            lines.insert(2, "其中 %d 个文件被系统占用，已移到隔离目录并清除" % int(res.get("moved") or 0))
        if pending:
            lines.insert(2, "有 %d 个残留文件被系统占用，已排入「下次重启自动删除」：%s" % (len(pending), "、".join(pending[:6])))
        lines.append("文件夹：%s（已保留）" % (res.get("dir") or ""))
        if removed:
            ledger_add("queue", "清空打印缓存文件夹（PRINTERS）", "删除 %d 个残留文件，保留文件夹，重启打印服务" % removed,
                       {"removed": removed, "dir": res.get("dir") or ""})
            log_ok("清空打印缓存文件夹：删除 %d 个文件，服务 %s" % (removed, res.get("status")))
            msg = "已清空打印缓存文件夹：删除 %d 个文件（文件夹保留），打印服务已重新启动" % removed
        else:
            log_info("清空打印缓存文件夹：没有可删文件，服务 %s" % res.get("status"))
            msg = "打印缓存文件夹里没有可删的文件（文件夹保留），打印服务运行正常"
        if pending:
            msg += "；另有 %d 个被占用的残留已排入重启后自动清理" % len(pending)
        return {"ok": True, "message": msg, "lines": lines, "data": res}
    err = res.get("error") or "未知错误"
    log_err("清空打印缓存文件夹失败：%s" % err)
    return {"ok": False, "message": "清空打印缓存文件夹失败", "error": err, "advice": _spool_clear_advice(res), "data": res}


def api_clear_queue(a):
    """真·清空队列：先清本机（停服务 → 删 PRINTERS 全部文件 → 重启），再尝试清对方 UOS/CUPS 队列并如实报告。"""
    r = _spool_clear_respond(_spool_clear_run())
    if r.get("ok"):
        msg = r.get("message") or ""
        if msg.startswith("已清空打印缓存文件夹"):
            r["message"] = msg.replace("已清空打印缓存文件夹", "本机打印队列已清空", 1)
        elif "本来就是空的" in msg or "没有可删的文件" in msg:
            r["message"] = "本机队列里没有卡住的任务（PRINTERS 已检查），打印服务运行正常"
            if "排入重启后自动清理" in msg:
                r["message"] += "；另有被占用残留已排入重启后自动清理"
        r = _attach_remote_purge(r)
    elif r.get("message") == "清空打印缓存文件夹失败":
        r["message"] = "清空队列失败"
    return r


def api_clear_spool(a):
    """一键清空 C:\\Windows\\System32\\spool\\PRINTERS 全部文件（文件夹保留）；若有 IPP 共享队列一并尝试清对方队列。"""
    return _attach_remote_purge(_spool_clear_respond(_spool_clear_run()))


def api_create_port(a):
    ip = _s(a.get("ip"))
    port_num = _s(a.get("port")) or "9100"
    kind = _s(a.get("kind")) or "raw"
    queue = _s(a.get("queue"))
    if not valid_ip(ip):
        return {"ok": False, "message": "IP 地址不合法", "error": "请输入 IPv4 地址，例如 192.168.1.200。"}
    if kind == "raw" and not valid_port(port_num):
        return {"ok": False, "message": "端口号不合法", "error": "端口号需在 1-65535 之间，通常填 9100。"}
    if kind == "lpr" and not valid_queue(queue):
        return {"ok": False, "message": "LPR 队列名不合法", "error": "队列名即主机的共享名，只允许字母、数字、点、下划线、短横线，且不能有空格。"}
    if kind == "lpr":
        res = _ensure_port(ip, 515, "lpr", queue)
    else:
        res = _ensure_port(ip, int(port_num), "raw", None)
    if not res.get("ok"):
        err = res.get("error") or "未知错误"
        log_err("创建端口失败：%s" % err)
        advice = []
        if res.get("code") == "PORT_NAME_CONFLICT":
            advice.append({"level": "warn", "title": "端口名冲突", "text": "删掉占用 IP_%s 的旧打印机，或先在「已安装打印机」里移除它，再重试。" % ip})
        elif "管理员" in err or "拒绝访问" in err or "0x80070005" in str(res.get("hresult", "")).lower():
            advice.append({"level": "err", "title": "权限不足", "text": "请以管理员身份运行本工具。"})
        return {"ok": False, "message": "创建端口失败", "error": err, "advice": advice, "data": res}
    pname = res.get("portName") or ""
    if res.get("reused"):
        msg = "已有可用的%s端口 %s，直接复用" % ("LPR" if kind == "lpr" else " RAW ", pname)
        lines = ["检测到指向这台主机/端口的既有端口，无需重复创建。"]
    else:
        msg = "%s端口 %s 创建成功" % ("LPR " if kind == "lpr" else " RAW ", pname)
        lines = ["目标：%s%s" % (ip, "" if kind == "lpr" else ":" + str(port_num)),
                 "协议：%s" % ("LPR（队列 %s）" % queue if kind == "lpr" else "RAW / TCP"),
                 "下一步：到「Windows 客户端 → 方式 B」选这个 IP 直接添加打印机，或手动添加本地打印机时选该端口。"]
    log_ok("创建端口：%s（复用=%s）" % (pname, bool(res.get("reused"))))
    if not res.get("reused"):
        ledger_add("port", "创建打印端口：%s" % pname, "指向 %s" % ip, {"port": pname})
    return {"ok": True, "message": msg, "lines": lines, "data": {"portName": pname, "reused": bool(res.get("reused")), "kind": kind}}


def api_add_ip_printer(a):
    ip = _s(a.get("ip"))
    port_num = _s(a.get("port")) or "9100"
    kind = _s(a.get("kind")) or "raw"
    queue = _s(a.get("queue"))
    pname = _s(a.get("name"))
    driver = _s(a.get("driver"))
    if not valid_ip(ip):
        return {"ok": False, "message": "IP 地址不合法", "error": "请输入 IPv4 地址，例如 192.168.1.200。"}
    if kind == "raw" and not valid_port(port_num):
        return {"ok": False, "message": "端口号不合法", "error": "端口号需在 1-65535 之间，通常填 9100。"}
    if kind == "lpr" and not valid_queue(queue):
        return {"ok": False, "message": "LPR 队列名不合法", "error": "队列名即主机的共享名（无空格、无中文标点）。"}
    if not pname:
        pname = "IP_%s" % ip
    if not valid_printer_name(pname):
        return {"ok": False, "message": "打印机名称不合法", "error": "名称不能包含 \\ / : * ? \" < > | 或结尾空格。"}
    if not driver:
        return {"ok": False, "message": "请选择驱动", "error": "先从下拉列表选一个本机已安装的驱动；列表里没有就去「驱动仓库」装。"}

    # 名字没填或只是自动生成的名字（IP_x / 网络打印机 x）→ 用驱动里的型号起名「型号 (IP)」，多台同型号也分得清
    if (not pname) or pname == ("IP_%s" % ip) or pname == ("网络打印机 %s" % ip) or pname == ("网络打印机%s" % ip):
        auto_name = _friendly_printer_name(driver, ip)
        if auto_name:
            pname = auto_name
            if not valid_printer_name(pname):
                pname = "IP_%s" % ip
    elif not valid_printer_name(pname):
        return {"ok": False, "message": "打印机名称不合法", "error": "名称不能包含 \\ / : * ? \" < > | 或结尾空格。"}

    # 这道闸：本机已有打印机指向同一个 IP（就是同一台物理打印机）→ 不建端口、不加打印机，避免把正常的队列弄乱
    local, _defname = _local_printers_snapshot()
    ex = _find_existing_by_ip(local, ip)
    if ex:
        log_info("IP 直连 %s 对应本机已有打印机：%s，不重复添加" % (ip, ex.get("name")))
        return _existing_printer_payload(ex, host=ip)

    step1 = _ensure_port(ip, int(port_num), "lpr", queue) if kind == "lpr" else _ensure_port(ip, int(port_num), "raw", None)
    if not step1.get("ok"):
        err = step1.get("error") or "创建端口失败"
        log_err("添加 IP 打印机失败（建端口）：%s" % err)
        return {"ok": False, "message": "创建端口失败，未添加打印机", "error": err, "data": step1}
    port_name = step1.get("portName")

    res = run_ps(ADD_IP_PRINTER_PS, env={"PK_PNAME": pname, "PK_DRIVER": driver, "PK_PORTNAME": port_name})
    if res.get("ok"):
        lines = ["打印机：%s" % res.get("name"),
                 "端口：%s（指向 %s）" % (res.get("port"), ip),
                 "驱动：%s" % res.get("driver"),
                 "状态：%s" % res.get("status")]
        log_ok("添加 IP 打印机成功：%s -> %s（%s）" % (res.get("name"), port_name, driver))
        ledger_add("printer", "添加打印机：%s" % (res.get("name") or ""),
                   "端口 %s（%s）" % (port_name, driver), {"name": res.get("name") or "", "port": port_name})
        return {"ok": True, "message": "打印机已添加：%s" % res.get("name"), "lines": lines,
                "advice": [{"level": "info", "title": "下一步", "text": "右键该打印机 →「打印机属性」→「打印测试页」，能出纸即完成。若乱码，换成 PCL6 驱动重试。"}],
                "data": {"printer": res, "port": port_name}}
    err = res.get("error") or "未知错误"
    code = res.get("code") or ""
    log_err("添加 IP 打印机失败：%s" % err)
    advice = []
    if code == "EXISTS":
        advice.append({"level": "warn", "title": "同名打印机已存在", "text": "换一个打印机名称，或先在 Windows 设置里删掉旧的那台。"})
    elif code == "NO_DRIVER":
        advice.append({"level": "warn", "title": "驱动未安装", "text": "把驱动包放进「驱动仓库」，先在「驱动仓库」页安装 .inf，再回来选驱动。", "goto": "drivers", "label": "去驱动仓库"})
    elif code == "NO_PORT":
        advice.append({"level": "warn", "title": "端口不存在", "text": "回到「主机端修复」先创建 9100 端口再添加。", "goto": "host", "label": "去建端口"})
    diag = diagnose(err, res.get("hresult") or "")
    advice.insert(0, {"level": "err", "title": "系统返回：%s" % diag["title"], "text": "原始报错：%s" % err, "steps": diag["steps"]})
    return {"ok": False, "message": "添加打印机失败", "error": err, "advice": advice, "data": {"diagnosis": diag}}


def api_add_share_printer(a):
    host = _s(a.get("host"))
    share = _s(a.get("share"))
    # 容错：允许直接粘 \\host\share 或 \\host\share\
    raw = host + "\\" + share if share else host
    raw = raw.strip().strip("\\")
    if "\\" in raw:
        parts = [p for p in raw.split("\\") if p]
        if len(parts) >= 2:
            host, share = parts[0], parts[1]
        elif len(parts) == 1:
            host = parts[0]
    if not valid_host(host):
        return {"ok": False, "message": "主机地址不合法", "error": "请输入主机 IP 或计算机名，例如 192.168.1.10。"}
    if not share or not valid_share(share):
        return {"ok": False, "message": "共享名不合法", "error": "共享名不能为空、不能带空格或 \\ / : * ? \" < > |。主机的共享名可在「主机端修复 → 本机共享一览」里查看。"}
    opened, ms = tcp_open(host, 445, 1.2)
    if not opened:
        diag = {"code": "445", "title": "主机的 445 端口不可达", "steps": [
            _step("确认主机开机、和本机在同一网络；先 ping %s。" % host),
            _step("在主机端放行防火墙 445 / 515 / 631 / 9100，并确认主机已开启文件与打印机共享。", "host", "打开主机端修复"),
            _step("主机 445 被策略封了？改走 IP 直连 9100，不依赖共享。", "client", "去 IP 直连"),
        ]}
        log_err("连接共享打印机失败：%s:445 不可达" % host)
        return {"ok": False, "message": "无法连接主机：445 端口不通", "error": "TCP 445 连接失败（%s）" % host,
                "advice": [{"level": "err", "title": diag["title"], "text": "SMB 共享走的就是 445，端口不通时后面都不用试。", "steps": diag["steps"]}],
                "data": {"diagnosis": diag}}
    res = run_ps(ADD_SHARE_PRINTER_PS, timeout=60, env={"PK_HOST": host, "PK_SHARE": share})
    if res.get("ok"):
        conn = res.get("connection") or "\\\\%s\\%s" % (host, share)
        if res.get("already"):
            lines = ["已存在指向 %s 的连接：%s" % (conn, res.get("name"))]
            msg = "打印机已连接过，无需重复添加"
        else:
            lines = ["连接：%s" % conn, "打印机：%s" % res.get("name"), "驱动：%s" % res.get("driver")]
            msg = "共享打印机已添加：%s" % res.get("name")
        log_ok("添加共享打印机成功：%s（%s）" % (res.get("name"), conn))
        if not res.get("already"):
            ledger_add("printer", "添加共享打印机：%s" % (res.get("name") or ""), "连接 %s" % conn,
                       {"name": res.get("name") or "", "port": conn})
        return {"ok": True, "message": msg, "lines": lines,
                "advice": [{"level": "info", "title": "下一步", "text": "右键该打印机 →「打印机属性」→「打印测试页」。连上但打不出：别修了，改走 9100 直连。", "goto": "client", "label": "去 IP 直连"}],
                "data": res}
    err = res.get("error") or "未知错误"
    diag = diagnose(err, res.get("hresult") or "")
    log_err("添加共享打印机失败：%s" % err)
    adv = [{"level": "err", "title": diag["title"], "text": "原始报错：%s" % err, "steps": diag["steps"]}]
    return {"ok": False, "message": "添加共享打印机失败", "error": err, "advice": adv, "data": {"diagnosis": diag}}


def api_set_credential(a):
    host = _s(a.get("host"))
    user = _s(a.get("user"))
    pwd = _s(a.get("pass"))
    mode = _s(a.get("mode")) or "add"
    if not valid_host(host):
        return {"ok": False, "message": "主机地址不合法", "error": "先用「测试 445」确认主机地址，例如 192.168.1.10。"}
    if mode == "delete":
        res = run_exec(["cmdkey", "/delete:" + host], timeout=20)
        if res["ok"]:
            log_ok("已清除 %s 的 Windows 凭据" % host)
            return {"ok": True, "message": "已清除 %s 的已保存凭据" % host}
        return {"ok": False, "message": "清除凭据失败", "error": res["out"] or res["err"] or "系统里可能没有保存过该主机的凭据"}
    if not user or not pwd:
        return {"ok": False, "message": "账号和密码都要填", "error": "主机账号和密码用于 SMB 认证；主机没有密码时先在主机给该账号设一个密码。"}
    res = run_exec(["cmdkey", "/add:" + host, "/user:" + user, "/pass:" + pwd], timeout=20)
    # 不记录密码
    if res["ok"]:
        log_ok("已写入 Windows 凭据：主机 %s，账号 %s（密码不落日志）" % (host, user))
        return {"ok": True, "message": "凭据已写入 Windows 凭据管理器", "lines": ["目标：%s" % host, "账号：%s" % user, "现在可以回到「方式 A」点击添加共享打印机。"]}
    log_err("写入凭据失败：%s" % (res["out"] or res["err"]))
    return {"ok": False, "message": "写入凭据失败", "error": (res["out"] or res["err"] or "cmdkey 返回错误")[:400]}


def api_host_compat(a):
    ids = a.get("items") or []
    chosen = []
    for i in ids:
        try:
            i = int(i)
        except Exception:
            continue
        if i in COMPAT_BY_ID and COMPAT_BY_ID[i] not in chosen:
            chosen.append(COMPAT_BY_ID[i])
    if not chosen:
        return {"ok": False, "message": "没有勾选任何修复项", "error": "这些改动会降低 SMB 安全等级，必须由你逐项主动勾选后才会执行。"}

    stamp = time.strftime("%Y%m%d_%H%M%S")
    bdir = os.path.join(BACKUP_DIR, stamp)
    os.makedirs(bdir, exist_ok=True)
    exported = {}
    blocked = set()
    lines = []
    for it in chosen:
        rp = it["regpath"]
        if rp in exported:
            continue
        q = run_exec(["reg", "query", rp], timeout=20)
        if not q["ok"]:
            exported[rp] = ""
            lines.append("注册表项尚不存在，无需备份：%s" % rp)
            continue
        fn = os.path.join(bdir, it["key"] + ".reg")
        r = run_exec(["reg", "export", rp, fn, "/y"], timeout=30)
        if r["ok"] and os.path.exists(fn):
            exported[rp] = fn
            lines.append("已备份：%s -> %s" % (rp, fn))
        else:
            exported[rp] = ""
            blocked.add(rp)
            lines.append("备份失败，本项不修改：%s（%s）" % (rp, (r["out"] or r["err"] or "reg export 报错")[:120]))

    results = []
    need_spooler = False
    for it in chosen:
        item_ok = False
        item_err = ""
        if it["regpath"] in blocked:
            item_err = "注册表备份失败，为确保可回退，本项未做修改"
        else:
            item_ok = True
            for (nm, val) in it["values"]:
                res = run_ps(SET_REG_PS, env={"PK_REG_PATH": it["path"], "PK_REG_NAME": nm, "PK_REG_VAL": str(val)})
                if not res.get("ok"):
                    item_ok = False
                    item_err = res.get("error") or "写入失败"
                    break
        if item_ok:
            lines.append("已写入：%s（%s = %s）" % (it["title"], " / ".join("%s=%s" % (n, v) for n, v in it["values"]), "已验证"))
            log_ok("兼容修复[%d] %s 已写入" % (it["id"], it["title"]))
        else:
            lines.append("失败：%s -> %s" % (it["title"], item_err))
            log_err("兼容修复[%d] %s 失败：%s" % (it["id"], it["title"], item_err))
        if it["needs_spooler"]:
            need_spooler = True
        results.append({"id": it["id"], "title": it["title"], "ok": item_ok, "error": item_err})

    ok_n = len([r for r in results if r["ok"]])
    adv = []
    if need_spooler and ok_n:
        adv.append({"level": "info", "title": "让第 1 项生效", "text": "关闭 RPC 隐私认证后需要重启打印服务，回到「主机端修复」点一次「清空队列并重启服务」即可。", "goto": "host", "label": "去重启服务"})
    adv.append({"level": "info", "title": "如何回退", "text": "备份目录：%s。需要还原时双击对应 .reg 文件，再重启一次打印服务。" % bdir})
    if ok_n:
        ledger_add("compat", "共享兼容性设置（%d 项）" % ok_n, "备份目录：%s" % bdir,
                   {"backupDir": bdir, "ids": [r["id"] for r in results if r["ok"]]})
    if ok_n == len(results):
        return {"ok": True, "message": "兼容性修复已应用（%d/%d 项）" % (ok_n, len(results)), "lines": lines, "advice": adv,
                "data": {"items": results, "backupDir": bdir, "needSpooler": need_spooler}}
    return {"ok": False, "message": "部分修复项写入失败（成功 %d/%d）" % (ok_n, len(results)), "lines": lines, "advice": adv,
            "data": {"items": results, "backupDir": bdir, "needSpooler": need_spooler}}


def api_enable_lpd(a):
    res = run_ps(LPD_PS, timeout=300)
    if not res.get("ok"):
        err = res.get("error") or "未知错误"
        log_err("启用 LPD 失败：%s" % err)
        adv = []
        if "elevation" in err.lower() or "管理员" in err or "拒绝访问" in err:
            adv.append({"level": "err", "title": "权限不足", "text": "启用 Windows 功能必须管理员权限，请右键 exe「以管理员身份运行」。"})
        return {"ok": False, "message": "启用 LPD 服务失败", "error": err, "advice": adv}
    states = res.get("states") or []
    changed = res.get("changed") or []
    state_lines = []
    for s in states:
        nm = s.get("name", "")
        label = "LPD 服务（lpd://）" if nm == "Print-Services-For-Unix" else nm
        state_lines.append("%s：%s" % (label, "已启用" if s.get("state") == "Enabled" else s.get("state")))
    lines = []
    restart_needed = False
    failed = []
    for c in changed:
        if c.get("ok"):
            if c.get("restart"):
                restart_needed = True
            lines.append("本次新启用：%s" % c.get("name"))
        else:
            failed.append(c)
            lines.append("启用失败：%s -> %s" % (c.get("name"), c.get("error")))
    lines += state_lines
    lpd_on = any(s.get("name") == "Print-Services-For-Unix" and s.get("state") == "Enabled" for s in states)
    if not changed and lpd_on:
        log_info("LPD 服务已处于启用状态")
        return {"ok": True, "message": "LPD 服务已经是启用状态", "lines": lines, "data": res}
    if failed and not lpd_on:
        log_err("启用 LPD 失败：%s" % (failed[0].get("error") or ""))
        return {"ok": False, "message": "LPD 服务启用失败", "error": failed[0].get("error") or "系统未返回原因", "lines": lines, "data": res}
    if lpd_on:
        log_ok("LPD 服务已启用%s" % ("（需要重启）" if restart_needed else ""))
        if changed:
            ledger_add("lpd", "启用 LPD 打印服务", "Windows 可选功能 Print-Services-For-*", {"features": [c.get("name") for c in changed if c.get("ok")]})
        adv = [{"level": "info", "title": "下一步", "text": "回到「主机端修复」重启一次打印服务；Linux 侧按 lpd://主机IP/共享名 添加。", "goto": "uos", "label": "查看 Linux 连接卡"}]
        if restart_needed:
            adv.insert(0, {"level": "warn", "title": "系统提示需要重启", "text": "建议重启主机后再让 Linux 客户端连接，否则 515 可能还没监听。"})
        return {"ok": True, "message": "LPD 服务已启用", "lines": lines, "advice": adv, "data": res}
    return {"ok": False, "message": "未找到可用的 LPD 功能", "error": "系统里没有找到 Print-Services-For-Unix 功能，可能被精简过。", "lines": lines}


FIREWALL_RULES = [("PrintKit-SMB445", "445"), ("PrintKit-LPD515", "515"), ("PrintKit-IPP631", "631"), ("PrintKit-TCP9100", "9100")]


def api_firewall(a):
    lines = []
    ok_n = 0
    for name, port in FIREWALL_RULES:
        run_exec(["netsh", "advfirewall", "firewall", "delete", "rule", "name=" + name], timeout=20)
        res = run_exec(["netsh", "advfirewall", "firewall", "add", "rule", "name=" + name, "dir=in", "action=allow",
                        "protocol=TCP", "localport=" + port], timeout=20)
        if res["ok"]:
            ok_n += 1
            lines.append("已放行 TCP %s（规则 %s）" % (port, name))
        else:
            lines.append("放行 TCP %s 失败：%s" % (port, (res["out"] or res["err"] or "netsh 报错")[:200]))
    if ok_n == len(FIREWALL_RULES):
        log_ok("防火墙已放行 445 / 515 / 631 / 9100")
        ledger_add("firewall", "放行防火墙打印端口", "规则：" + " / ".join(n for n, _ in FIREWALL_RULES),
                   {"rules": [n for n, _ in FIREWALL_RULES]})
        return {"ok": True, "message": "防火墙已放行 4 个打印端口", "lines": lines,
                "advice": [{"level": "info", "title": "说明", "text": "只新增入站 TCP 放行规则（PrintKit-*），不改动现有防火墙策略。若防火墙处于关闭状态，这些规则同样无害。"}]}
    log_err("防火墙放行部分失败（%d/%d）" % (ok_n, len(FIREWALL_RULES)))
    return {"ok": False, "message": "防火墙放行未全部成功（%d/%d）" % (ok_n, len(FIREWALL_RULES)), "lines": lines,
            "error": "请确认以管理员身份运行；若公司策略接管了防火墙，需要改用组策略放行。"}


def api_spooler_auto(a):
    res = run_ps(SPOOLER_AUTO_PS, timeout=30)
    if res.get("ok"):
        log_ok("Spooler 已设为自动启动并运行")
        return {"ok": True, "message": "打印服务已设为自动启动", "lines": ["启动类型：%s" % res.get("startType"), "当前状态：%s" % res.get("status")]}
    return {"ok": False, "message": "设置打印服务失败", "error": res.get("error") or "未知错误"}


def api_printers(a):
    res = run_ps(PRINTERS_PS, timeout=30)
    if not res.get("ok"):
        return {"ok": False, "message": "读取本机打印机失败", "error": res.get("error")}
    return {"ok": True, "data": {"items": res.get("items") or [], "defaultName": _s(res.get("defaultName"))}}


TRIAGE_APP_LABELS = {"wps": "WPS 文字", "et": "WPS 表格", "wpp": "WPS 演示", "winword": "Word"}


def _triage_build(res):
    """根据本机实时状态，把用户最可能遇到的问题对应到错误速查条目（只给建议，不替用户操作）。"""
    jobs = res.get("jobs") or []
    printers = res.get("printers") or []
    real = _real_printers(printers)
    spooler = _s(res.get("spooler"))
    def_changes = int(res.get("defChanges") or 0)
    # 正在运行的 WPS / Word：取“有窗口且运行最久”的那个作为主进程
    apps = []
    for x in (res.get("apps") or []):
        nm = _s(x.get("name")).lower()
        if nm in TRIAGE_APP_LABELS:
            apps.append({
                "name": nm, "pid": x.get("pid"), "title": _s(x.get("title")),
                "hours": float(x.get("hours") or 0),
            })
    with_win = [x for x in apps if x["title"]]
    main_app = max(with_win or apps, key=lambda x: x["hours"]) if apps else None
    app_hours = main_app["hours"] if main_app else 0.0
    app_label = TRIAGE_APP_LABELS.get(main_app["name"], "WPS / Word") if main_app else ""
    tiny = [j for j in jobs
            if 0 < int(j.get("size") or 0) < 4096 and int(j.get("pages") or 0) >= 1]

    def add(items, level, key, title, why):
        items.append({"level": level, "key": key, "title": title, "why": why})

    sug = []
    if spooler and spooler != "Running":
        add(sug, "err", "后台处理程序服务没有运行", "打印服务没有运行（%s）" % spooler,
            "所有打印都会失败。先清空队列并重启打印服务。")
    if tiny:
        t = tiny[0]
        add(sug, "warn", "WPS / Word 等软件打印",
            "队列里有个几乎空的作业（%d 字节）" % int(t.get("size") or 0),
            "正常一页至少几 KB。文档「%s」的作业几乎是空的，是软件打印状态异常，不是打印机坏；关掉全部 WPS / Word 重开再打。"
            % (_s(t.get("document"))[:28] or "未命名"))
    if real and any("offline" in _s(p.get("status")).lower() for p in real):
        add(sug, "warn", "打印机显示「脱机」", "有一台打印机处于脱机",
            "打印机没开机、休眠、线松，或勾了「脱机使用打印机」。")
    if not real:
        add(sug, "warn", "添加时找不到打印机", "没找到真实打印机",
            "可能没插好、被禁用或驱动没装。点下面第 1 项自动找回。")
    elif jobs and not tiny:
        add(sug, "info", "文档卡在队列里", "队列里有 %d 个任务还没打完" % len(jobs),
            "先看打印机是否缺纸、卡纸、没开机；都正常就清空队列并重启打印服务。")
    # 只有“正在运行、没打印、但 WPS/Word 已开了很久”不算病，不主动弹；只在队列抓到极小空作业时才指向第 26 条
    # 同一个速查条目只保留最先命中的一条
    seen, out = set(), []
    for s in sug:
        if s["key"] in seen:
            continue
        seen.add(s["key"])
        out.append(s)
    facts = {
        "spooler": spooler, "realPrinters": len(real), "jobs": len(jobs),
        "tinyJobs": len(tiny), "defChanges": def_changes,
        "lastDefChange": _s(res.get("lastDefChange")),
        "wpsHours": app_hours, "wpsApp": app_label,
        "errEvents": int(res.get("errEvents") or 0),
    }
    return out, facts


def api_triage(a):
    """自动对症：读当前打印机/队列/最近改默认打印机/WPS 运行时长，给出建议先看的错误速查条目。"""
    res = run_ps(TRIAGE_PS, timeout=30)
    if not res.get("ok"):
        return {"ok": False, "message": "读取本机状态失败", "error": res.get("error")}
    sug, facts = _triage_build(res)
    if sug:
        log_info("自动对症：%s" % "；".join("%s（%s）" % (s["title"], s["key"]) for s in sug[:3]))
    return {"ok": True, "data": {"suggestions": sug, "facts": facts}}


def api_share_printer(a):
    printer = _s(a.get("printer"))
    share = _s(a.get("share"))
    if not printer or not valid_printer_name(printer):
        return {"ok": False, "message": "打印机名称不合法", "error": "请选择本机已安装的打印机。"}
    if not share or not valid_share(share):
        return {"ok": False, "message": "共享名不合法", "error": "共享名不能为空、不能带空格或 \\ / : * ? \" < > |。"}
    if re.search(r"[^\x20-\x7e]", share):
        return {"ok": False, "message": "共享名请只用英文和数字", "error": "共享名里有中文时老系统、Linux 容易连不上，改成例如 HP1020 再试。"}
    res = run_ps(SHARE_PRINTER_PS, timeout=40, env={"PK_PNAME": printer, "PK_SHARE": share})
    if res.get("ok"):
        log_ok("共享打印机：%s -> 共享名 %s" % (printer, share))
        ledger_add("share", "共享打印机：%s" % printer, "共享名 %s" % share, {"printer": printer, "share": share})
        return {"ok": True, "message": "已共享：%s（共享名 %s）" % (res.get("name"), res.get("shareName")), "data": res}
    err = res.get("error") or "未知错误"
    log_err("共享打印机失败：%s" % err)
    return {"ok": False, "message": "共享打印机失败", "error": err}


def is_admin():
    if not IS_WINDOWS:
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _local_ipv4s():
    ips = []
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ip = info[4][0]
            if valid_ip(ip) and not ip.startswith(("127.", "169.254.")) and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    for target in (("10.255.255.255", 1), ("192.168.255.255", 1)):
        try:
            sk = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sk.connect(target)
            ip = sk.getsockname()[0]
            sk.close()
            if valid_ip(ip) and not ip.startswith(("127.", "169.254.")) and ip not in ips:
                ips.append(ip)
        except Exception:
            pass
    return ips


def api_discover(a):
    """扫描本机所在 /24 网段，找出开着 445 / 9100 / 515 / 631 的电脑（帮普通用户找主机，含 Linux CUPS 服务器）。"""
    if not IS_WINDOWS:
        return {"ok": False, "message": "仅支持 Windows", "error": "仅支持 Windows"}
    local = _local_ipv4s()
    nets = []
    for ip in local:
        base = ".".join(ip.split(".")[:3])
        if base not in nets:
            nets.append(base)
    nets = nets[:2]
    if not nets:
        return {"ok": False, "message": "没有找到本机局域网地址", "error": "请确认这台电脑已经连上 Wi-Fi 或插好网线。"}
    targets = []
    for base in nets:
        for i in range(1, 255):
            ip = "%s.%d" % (base, i)
            if ip not in local:
                targets.append(ip)

    def probe(task):
        ip, port = task
        ok, _ = tcp_open(ip, port, 0.32)
        return (ip, port) if ok else None

    tasks = [(ip, port) for ip in targets for port in (445, 9100, 515, 631)]
    found = {}
    try:
        with ThreadPoolExecutor(max_workers=192) as pool:
            for hit in pool.map(probe, tasks):
                if hit:
                    found.setdefault(hit[0], []).append(hit[1])
    except Exception as exc:
        return {"ok": False, "message": "扫描局域网失败", "error": str(exc)}
    items = []
    local, _defname = _local_printers_snapshot()
    exmap = {}
    for p in _real_local_printers(local):
        pip = _port_ip_of(p)
        if pip and pip not in exmap:
            exmap[pip] = _s(p.get("name"))
    for ip in sorted(found, key=lambda x: tuple(int(n) for n in x.split("."))):
        items.append({"ip": ip, "ports": sorted(found[ip]), "existing": exmap.get(ip, "")})
    hit_existing = [x["ip"] for x in items if x.get("existing")]
    log_info("局域网扫描（%s）：发现 %d 台候选主机%s" % (", ".join(nets) + ".0/24", len(items),
              ("；本机已连 " + "、".join(hit_existing[:4])) if hit_existing else ""))
    return {"ok": True, "message": "扫描完成，发现 %d 台候选主机" % len(items),
            "data": {"items": items, "local": local, "scanned": len(targets)}}


def api_remote_shares(a):
    """用 net view 读取远程主机上的共享名（共享文件夹和共享打印机都能列出来）。"""
    host = _s(a.get("host"))
    if not valid_host(host):
        return {"ok": False, "message": "主机地址不合法", "error": "请输入对方电脑的 IP 或计算机名。"}
    res = run_exec(["net", "view", "\\\\" + host], timeout=18)
    raw = res["out"] if res["ok"] else ""
    shares = []
    for line in raw.splitlines():
        t = line.strip()
        if not t or t.startswith("-") or t.startswith("\\\\"):
            continue
        low = t.lower()
        if ("共享名" in t or "share name" in low or "成功" in t or "completed" in low
                or "命令" in t or t.startswith("在 ") or "共享资源" in t):
            continue
        tok = t.split()[0]
        if not tok or tok.endswith("$"):
            continue
        if not re.match(r'^[^\s\\/:*?"<>|]+$', tok):
            continue
        if tok.lower() in ("disk", "print", "ipc", "打印机", "磁盘"):
            continue
        if tok not in shares:
            shares.append(tok)
    connected = {}
    if shares:
        local, _defname = _local_printers_snapshot()
        for s in shares:
            ex = _find_existing_by_share(local, host, s)
            if ex:
                connected[s] = _s(ex.get("name")) or "已有打印机"
    if shares:
        log_info("读取远程共享 %s：%s" % (host, "、".join(shares)))
        return {"ok": True, "message": "读到 %d 个共享名" % len(shares), "data": {"items": shares, "connected": connected}}
    err = (res["out"] or res["err"] or "对方电脑没有返回共享列表").strip()[:260]
    return {"ok": False, "message": "没读到对方的共享列表", "error": err, "data": {"items": [], "connected": {}}}


def api_test_page(a):
    name = _s(a.get("name"))
    if not name or not valid_printer_name(name):
        return {"ok": False, "message": "打印机名称不合法", "error": "请选择本机已安装的打印机。"}

    # 通过 IPP 共享（统信 UOS / Linux）的打印机：发测试页前先确认对方 631 可达、队列不是停止/暂停。
    # 否则 Windows 会直接弹出看不懂的「操作无法完成(错误 0x2ef3)」，旧逻辑还会误报“测试页已发出”。
    try:
        local, _d = _local_printers_snapshot(timeout=15)
    except Exception:
        local = []
    pr = next((p for p in (local or []) if _s(p.get("name")) == name), None)
    if local and pr is None:
        return {"ok": False, "message": "找不到这台打印机",
                "error": "本机打印机列表里没有「%s」（可能已被删除或改名），请刷新页面后重试。" % name}
    port = _s((pr or {}).get("port"))
    m = re.match(r"^https?://([^/:]+)(?::(\d+))?/printers/([^/?#]+)", port, re.I) if pr else None
    if m:
        host = m.group(1)
        pnum = int(m.group(2) or 631)
        queue = urllib.parse.unquote(m.group(3))
        opened, _ms = tcp_open(host, pnum, 1.2)
        if not opened:
            log_err("测试页未发：%s 的对方主机 %s:%d 连不上" % (name, host, pnum))
            return {"ok": False,
                    "message": "对方电脑（%s）现在连不上，测试页没有发送" % host,
                    "error": "连不上 %s:%d。UOS 锁屏后可能休眠/断网，或重启后 IP 变了。" % (host, pnum),
                    "advice": [
                        {"level": "warn", "title": "先在 UOS 上看两件事",
                         "text": "① 解锁 UOS 屏幕，确认它没有休眠断网（能打开网页即可）；② 如果 UOS 刚重启过、IP 变了：到「连其他电脑的打印机」重新查找并连接它。"},
                        {"level": "info", "title": "为什么没有弹 Windows 的报错框",
                         "text": "程序发测试页前先检查了对方的 631 端口；连不上就不发，避免 Windows 弹出看不懂的「错误 0x2ef3」。"},
                    ],
                    "data": {"unreachable": True, "host": host, "port": pnum}}
        st = _ipp_printer_status(host, queue, port=pnum)
        if st.get("net"):
            return {"ok": False,
                    "message": "对方电脑（%s）没有响应，测试页没有发送" % host,
                    "error": "连接 %s:%d 中途断了。" % (host, pnum),
                    "advice": [{"level": "warn", "title": "先解锁 UOS 并确认网络", "text": "UOS 锁屏后可能休眠断网；确认后重新点一次测试页。"}],
                    "data": {"unreachable": True, "host": host, "port": pnum}}
        if st.get("ok"):
            state = int(st.get("state") or 0)
            reasons = " ".join(str(x) for x in (st.get("reasons") or [])).lower()
            if state == 5 or "paused" in reasons or st.get("accepting") is False:
                why = st.get("stateText") or "已停止"
                if st.get("reasons"):
                    why += "（%s）" % "、".join(str(x) for x in (st.get("reasons") or []))
                log_err("测试页未发：%s 的队列 %s 状态为 %s" % (name, queue, why))
                return {"ok": False,
                        "message": "对方 UOS 的打印队列现在是停止/暂停状态，测试页发不出去",
                        "error": "队列 %s 状态：%s。此时 Windows 发测试页会失败并弹「错误 0x2ef3」。" % (queue, why),
                        "advice": [{"level": "warn", "title": "先恢复 UOS 队列，再打测试页",
                                    "text": "点本页的「一键尝试恢复共享打印」试试；恢复不了就重启统信 UOS（实测有效，重启后积压任务会继续打印）。"}],
                        "data": {"queueStopped": True, "host": host, "queue": queue, "state": state}}

    res = run_exec(["rundll32.exe", "printui.dll,PrintUIEntry", "/k", "/n", name], timeout=30)
    if res["ok"]:
        log_ok("已发送测试页：%s" % name)
        return {"ok": True, "message": "测试页已发出：%s" % name}
    return {"ok": False, "message": "测试页发送失败", "error": (res["out"] or res["err"] or "系统拒绝")[:280]}


def _restart_spooler_step():
    r1 = api_spooler_auto({})
    r2 = api_clear_queue({})
    if r1.get("ok") and r2.get("ok"):
        return {"ok": True, "message": "打印服务已重启，队列已清空", "lines": r2.get("lines") or []}
    return {"ok": False, "message": r2.get("message") or r1.get("message") or "重启失败",
            "error": r2.get("error") or r1.get("error") or "打印服务未能启动"}


def api_host_prepare(a):
    """主机端一键配置：共享 + 兼容 + LPD + 防火墙 + 重启服务，逐步返回结果。"""
    if not is_admin():
        return {"ok": False, "message": "需要管理员权限", "data": {"admin": False, "steps": []},
                "error": "当前不是管理员权限。请关闭程序，重新双击运行，在弹窗里点「是」。"}
    printer = _s(a.get("printer"))
    share = _s(a.get("share"))
    want_compat = a.get("compat") is True  # 安全降级类设置只有用户明确勾选才执行
    steps = []

    def add_step(key, title, r):
        steps.append({"key": key, "title": title, "ok": bool(r.get("ok")),
                      "message": r.get("message") or "", "error": (r.get("error") or "")[:400],
                      "lines": (r.get("lines") or [])[:4]})
        return r

    if printer and share:
        add_step("share", "共享打印机「%s」" % printer, api_share_printer({"printer": printer, "share": share}))
    if want_compat:
        add_step("compat", "兼容设置（改前自动备份注册表）", api_host_compat({"items": [1, 2, 3, 4, 5]}))
    add_step("lpd", "启用 LPD 服务（Linux / 旧系统要用）", api_enable_lpd({}))
    add_step("firewall", "防火墙放行打印端口", api_firewall({}))
    add_step("restart", "重启打印服务", _restart_spooler_step())

    ok_n = sum(1 for x in steps if x["ok"])
    critical = [x for x in steps if x["key"] in ("share", "compat", "restart")]
    critical_ok = all(x["ok"] for x in critical) if critical else ok_n > 0
    hostname = os.environ.get("COMPUTERNAME") or socket.gethostname()
    if critical_ok and ok_n == len(steps):
        msg = "配置完成，全部 %d 项成功" % len(steps)
    elif critical_ok:
        msg = "主要配置已完成（%d/%d 项成功，其余见下方）" % (ok_n, len(steps))
    else:
        msg = "有关键步骤没成功，请看下方红色项"
    log_info("主机一键配置：" + msg)
    return {"ok": critical_ok, "message": msg, "data": {
        "steps": steps, "admin": True, "ips": _local_ipv4s(), "host": hostname,
        "share": share, "printer": printer,
    }}


# --------------------------------------------------------------------------
# 修改台账（v1.2）：记录本工具对系统做过的改动，可查、可还原
# --------------------------------------------------------------------------
def _ledger_load():
    try:
        with open(LEDGER_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return data
    except Exception:
        pass
    return []


def _ledger_save(items):
    try:
        tmp = LEDGER_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(items, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, LEDGER_PATH)
    except Exception:
        pass


def ledger_add(kind, title, detail="", data=None):
    items = _ledger_load()
    nid = 1 + max([int(x.get("id") or 0) for x in items] or [0])
    items.append({"id": nid, "kind": kind, "title": title, "detail": detail,
                  "time": time.strftime("%Y-%m-%d %H:%M:%S"), "data": data or {}})
    _ledger_save(items)
    return nid


def api_ledger(a):
    items = _ledger_load()
    items.sort(key=lambda x: int(x.get("id") or 0), reverse=True)
    return {"ok": True, "message": "本程序对系统做过的修改：%d 项" % len(items),
            "data": {"items": items, "path": LEDGER_PATH}}


def api_restore(a):
    scope = _s(a.get("scope"))
    ids = a.get("ids") or []
    items = _ledger_load()
    if scope == "safe":
        targets = [x for x in items if x.get("kind") in ("firewall", "compat")]
    elif ids:
        want = set()
        for i in ids:
            try:
                want.add(int(i))
            except Exception:
                pass
        targets = [x for x in items if int(x.get("id") or 0) in want]
    else:
        return {"ok": False, "message": "没有选择要还原的项目", "error": "请指定要还原哪几项修改。"}
    if not targets:
        return {"ok": True, "message": "没有需要还原的项目", "lines": ["记录里没有对应的修改。"]}

    results = []
    done_ids = set()
    for it in targets:
        kind = it.get("kind") or ""
        data = it.get("data") or {}
        ok = False
        lines = []
        msg = ""
        if kind == "firewall":
            names = data.get("rules") or [n for n, _ in FIREWALL_RULES]
            ok = True
            for name in names:
                r = run_exec(["netsh", "advfirewall", "firewall", "delete", "rule", "name=" + name], timeout=20)
                lines.append(("已删除规则 %s" % name) if r["ok"] else ("规则 %s 不存在或删除失败" % name))
            msg = "已移除本工具添加的防火墙规则"
        elif kind == "compat":
            bdir = data.get("backupDir") or ""
            files = []
            if bdir and os.path.isdir(bdir):
                files = [os.path.join(bdir, f) for f in sorted(os.listdir(bdir)) if f.lower().endswith(".reg")]
            if not files:
                msg = "找不到注册表备份，无法还原这项"
                lines.append("备份目录：%s" % (bdir or "（未记录）"))
            else:
                for f in files:
                    r = run_exec(["reg", "import", f], timeout=30)
                    lines.append("还原 %s：%s" % (os.path.basename(f), "成功" if r["ok"] else (r["out"] or r["err"])[:100]))
                rs = _restart_spooler_step()
                lines += rs.get("lines") or []
                ok = bool(rs.get("ok"))
                msg = "已还原为改动前的注册表并重启打印服务" if ok else (rs.get("error") or "还原后重启打印服务失败")
        elif kind == "share":
            pn = data.get("printer") or ""
            r = run_ps(UNSHARE_PS, timeout=40, env={"PK_PNAME": pn})
            ok = bool(r.get("ok"))
            msg = r.get("message") or ("已取消共享：%s" % pn) if ok else (r.get("error") or "取消共享失败")
        elif kind == "printer":
            pn = data.get("name") or ""
            r = run_ps(REMOVE_PRINTER_PS, timeout=40, env={"PK_PNAME": pn})
            ok = bool(r.get("ok"))
            msg = r.get("message") or ("已移除打印机：%s" % pn) if ok else (r.get("error") or "移除打印机失败")
            if ok and data.get("port"):
                r2 = run_ps(REMOVE_PORT_PS, timeout=30, env={"PK_PORTNAME": data.get("port") or ""})
                if r2.get("ok"):
                    lines.append(r2.get("message") or "端口已移除")
        elif kind == "printer_rename":
            old = data.get("old") or ""
            new = data.get("new") or ""
            if not old or not new:
                msg = "记录里缺少改名前后的名字，无法还原"
            else:
                r = run_ps(RENAME_PRINTER_PS, timeout=40, env={"PK_OLDNAME": new, "PK_NEWNAME": old})
                ok = bool(r.get("ok"))
                msg = ("已改回原名：%s" % old) if ok else (r.get("error") or "改回原名失败")
        elif kind == "device_metadata":
            pth = data.get("path") or ""
            try:
                if pth and os.path.isfile(pth):
                    os.remove(pth)
                    ok = True
                    msg = "已移除设备元数据包，打印机图标将恢复系统默认（重开「设备和打印机」后生效）"
                else:
                    ok = True
                    msg = "设备元数据包已不存在（可能已被删除）"
            except Exception as exc:
                msg = "移除设备元数据包失败：%s" % exc
        elif kind == "port":
            r = run_ps(REMOVE_PORT_PS, timeout=30, env={"PK_PORTNAME": data.get("port") or ""})
            ok = bool(r.get("ok"))
            msg = r.get("message") or "端口已移除" if ok else (r.get("error") or "移除端口失败")
        elif kind in ("lpd", "driver"):
            ok = True
            msg = "这项属于 Windows 自身（驱动/系统功能），不自动卸载；如确需撤销请到 Windows 设置里处理"
            lines.append("程序只负责告知：%s" % (it.get("title") or ""))
        else:
            msg = "未知的修改类型，请手动处理"
        results.append({"id": it.get("id"), "kind": kind, "title": it.get("title") or "",
                        "ok": ok, "message": msg, "lines": lines})
        if ok and kind not in ("lpd", "driver"):
            done_ids.add(it.get("id"))
    remaining = [x for x in items if x.get("id") not in done_ids]
    if done_ids:
        _ledger_save(remaining)
    all_ok = all(r["ok"] for r in results)
    log_info("还原修改：%d 项，成功 %d" % (len(results), len([r for r in results if r["ok"]])))
    out_lines = []
    for r in results:
        out_lines.append(("✓ " if r["ok"] else "✕ ") + (r["title"] or "") + " -> " + (r["message"] or ""))
        out_lines.extend(r.get("lines") or [])
    return {"ok": all_ok, "message": "还原完成：%d/%d 项成功" % (len([r for r in results if r["ok"]]), len(results)),
            "lines": out_lines, "data": {"results": results}}


# --------------------------------------------------------------------------
# S1 本机打印机检测与一键修复（v1.2 第一情况）
# --------------------------------------------------------------------------
VIRTUAL_PRINTER_RE = re.compile(
    r"(microsoft print to pdf|microsoft xps|xps document writer|onenote|fax|send to|导出为wps|wps pdf|"
    r"adobe pdf|kingsoft virtual|virtual printer|pdf24|foxit|cute ?pdf|nova ?pdf|bullzip|nitro ?pdf|primopdf|"
    r"pdfcreator|print to pdf|document image writer|software printer driver|^pdf$)", re.I)
GENERIC_DRIVER_RE = re.compile(
    r"(microsoft enhanced point and print|microsoft enhanced point|microsoft software printer driver)", re.I)
BRAND_MAP = [("hewlett", "HP"), ("laserjet", "HP"), ("deskjet", "HP"), ("officejet", "HP"), ("hp", "HP"),
             ("pantum", "Pantum"), ("奔图", "Pantum"), ("brother", "Brother"), ("兄弟", "Brother"),
             ("canon", "Canon"), ("佳能", "Canon"), ("epson", "Epson"), ("爱普生", "Epson"),
             ("lenovo", "Lenovo"), ("联想", "Lenovo"), ("xerox", "Xerox"), ("samsung", "Samsung"),
             ("ricoh", "Ricoh"), ("kyocera", "Kyocera"), ("lexmark", "Lexmark")]
BAD_PRINTER_STATUS = ("Offline", "Error", "Paused", "PaperJam", "PaperOut", "PaperProblem", "NoToner",
                      "DoorOpen", "UserIntervention", "OutputBinFull", "ServerOffline", "ServerError",
                      "ServerUnknown", "NotAvailable", "PrinterIsManualFeedRequired")


def _is_virtual_printer(p):
    nm = str(p.get("name") or "")
    dr = str(p.get("driver") or "")
    pt = str(p.get("port") or "")
    if VIRTUAL_PRINTER_RE.search(nm) or VIRTUAL_PRINTER_RE.search(dr):
        return True
    if pt and (pt.upper().startswith("PORTPROMPT:") or pt.upper().startswith("SHRFAX:")
               or pt.upper().endswith(".PDF") or pt.upper().startswith("DOCUMENTS\\")):
        return True
    return False


def _real_printers(printers):
    return [p for p in (printers or []) if not _is_virtual_printer(p)]


def _printer_device_key(p):
    """归并同一台物理设备的多个队列（用于「几台设备」去重计数，避免把残留队列算成多台打印机）。"""
    port = _s((p or {}).get("port"))
    host = _s((p or {}).get("host"))
    m = re.match(r"^https?://([^/:]+)(?::(\d+))?/printers/([^/?#]+)", port, re.I)
    if m:
        return "ipp:%s:%s/%s" % (m.group(1).lower(), m.group(2) or "631", urllib.parse.unquote(m.group(3)).lower())
    if host:
        return "ip:%s" % host.lower()
    mm = re.match(r"^(?:IP|LPR)_((?:\d{1,3}\.){3}\d{1,3})", port, re.I)
    if mm:
        return "ip:%s" % mm.group(1)
    if re.match(r"^(?:\d{1,3}\.){3}\d{1,3}(?::\d+)?$", port.strip()):
        return "ip:%s" % port.strip().split(":")[0]
    if port.startswith("\\\\"):
        return "smb:%s" % port.lower()
    if port:
        return "port:%s" % port.lower()
    return "name:%s" % _s((p or {}).get("name")).lower()


def _device_stats(real_printers):
    """返回 (去重后的设备数, 重复/残留队列数)。"""
    seen = set()
    for p in real_printers or []:
        seen.add(_printer_device_key(p))
    n = len(real_printers or [])
    return len(seen), max(0, n - len(seen))


def _filter_real_drivers(items):
    """驱动下拉只留能实际出纸的驱动；剔除 PDF/XPS/传真/虚拟驱动和通用占位驱动。"""
    real = [d for d in (items or []) if not VIRTUAL_PRINTER_RE.search(str(d.get("name") or ""))]
    specific = [d for d in real if not GENERIC_DRIVER_RE.search(str(d.get("name") or ""))]
    return specific or real


def _guess_brand(text):
    low = str(text or "").lower()
    for key, brand in BRAND_MAP:
        if key in low:
            return brand
    return ""


def _is_printer_device(dv):
    inst = str(dv.get("instanceId") or "").upper()
    cls = str(dv.get("klass") or "")
    svc = str(dv.get("service") or "").lower()
    return inst.startswith("USBPRINT\\") or cls == "Printer" or svc == "usbprint"


def _pnp_kind(dv):
    st = str(dv.get("status") or "")
    pr = str(dv.get("problem") or "").upper()
    if st == "OK" and (not pr or pr == "CM_PROB_NONE"):
        return ""
    if "DISABLED" in pr:
        return "disabled"
    if any(k in pr for k in ("FAILED_INSTALL", "NOT_CONFIGURED", "REINSTALL", "NO_DRIVER", "NEED_DRIVER")):
        return "no_driver"
    if "RESTART" in pr:
        return "restart"
    if st == "Error" or (pr and pr != "CM_PROB_NONE"):
        return "device_error"
    return ""


# ---- 打印机改名：把「只有 IP」的队列名改成「型号 (IP)」（v1.3.0-beta.16） ----
PRINTER_IP_NAME_RE = re.compile(
    r'^\s*(?:网络打印机|网络|IP|打印机|TCPIP|TCP/IP)?[\s_\-]*[\(（]?\s*(\d{1,3}(?:\.\d{1,3}){3})\s*[\)）]?\s*(?:[\(（]\d+[\)）])?\s*$', re.I)

DRIVER_BRAND_CN = [
    ("Pantum", "奔图"), ("Canon", "佳能"), ("Brother", "兄弟"), ("Epson", "爱普生"),
    ("Lenovo", "联想"), ("Xerox", "施乐"), ("Kyocera", "京瓷"), ("Ricoh", "理光"),
    ("Samsung", "三星"), ("Hewlett-Packard", "惠普"), ("HP", "惠普"),
]


def _ip_only_name(name):
    """名字里除 IPv4 外没有别的有效信息（如「网络打印机 192.168.1.20」「IP_192.168.1.20」「192.168.1.20」）→ 返回 IP。"""
    m = PRINTER_IP_NAME_RE.match(_s(name))
    if not m:
        return ""
    ip = m.group(1)
    return ip if valid_ip(ip) else ""


def _model_from_driver(driver):
    """从驱动名提炼型号：Pantum P3300DN Series PCL6 → 奔图 P3300DN。太通用的驱动（Microsoft IPP/PDF 等）返回空。"""
    d = _s(driver)
    if not d:
        return ""
    if re.search(r'Microsoft|Generic|Universal|Class Driver|Print To PDF|XPS|Fax|OneNote|Virtual|PDF', d, re.I):
        return ""
    s = re.sub(r'\s+', ' ', d).strip()
    for _ in range(5):
        s2 = re.sub(r'[\s\-_]*(PCL\s*\d+[a-z]?|PCL|PS3?|PostScript|Series|Driver|UPD)\s*$', '', s, flags=re.I).strip()
        if s2 == s or not s2:
            break
        s = s2
    if len(s) < 2:
        return ""
    low = s.lower()
    for en, cn in DRIVER_BRAND_CN:
        if low == en.lower() or low.startswith(en.lower() + " "):
            s = cn + s[len(en):]
            break
    return s


def _friendly_printer_name(driver, ip):
    model = _model_from_driver(driver)
    if not model or not ip:
        return ""
    model = re.sub(r'[\\/:*?"<>|]', ' ', model)
    model = re.sub(r'\s+', ' ', model).strip()
    if not model:
        return ""
    return "%s (%s)" % (model, ip)


def _tidy_candidates(printers):
    """名字只有 IP 的真实打印机 → 给出「型号 (IP)」的新名字（驱动能提炼型号、且不重名才列入）。"""
    items = [p for p in (printers or []) if not _is_virtual_printer(p)]
    names = set(_s(p.get("name")) for p in items)
    out = []
    for p in items:
        nm = _s(p.get("name"))
        ip = _ip_only_name(nm)
        if not ip:
            continue
        new_name = _friendly_printer_name(p.get("driver"), ip)
        if not new_name or new_name == nm or new_name in names:
            continue
        out.append({"name": nm, "newName": new_name, "ip": ip,
                    "driver": _s(p.get("driver")), "default": bool(p.get("default"))})
    return out


def api_tidy_printer_names(a):
    """把名字只有 IP 的打印机改成「型号 (IP)」，便于多台同型号打印机区分；记台账可还原。"""
    if not IS_WINDOWS:
        return {"ok": False, "message": "仅支持 Windows", "error": "仅支持 Windows"}
    items, _def = _local_printers_snapshot()
    cands = _tidy_candidates(items)
    if not cands:
        return {"ok": True, "message": "没有需要改名的打印机", "lines": ["没有名字只有 IP、且能从驱动认出型号的打印机。"],
                "data": {"renamed": [], "skipped": []}}
    renamed, skipped, lines = [], [], []
    for c in cands:
        r = run_ps(RENAME_PRINTER_PS, timeout=40, env={"PK_OLDNAME": c["name"], "PK_NEWNAME": c["newName"]})
        if r.get("ok"):
            renamed.append({"from": c["name"], "to": c["newName"]})
            ledger_add("printer_rename", "重命名打印机：%s → %s" % (c["name"], c["newName"]),
                       "改成「型号 (IP)」，便于区分多台打印机", {"old": c["name"], "new": c["newName"]})
            lines.append("已改名：%s → %s%s" % (c["name"], c["newName"], "（默认打印机同步）" if r.get("fixedDefault") else ""))
        else:
            skipped.append({"name": c["name"], "reason": r.get("error") or "改名失败"})
            lines.append("没改成：%s（%s）" % (c["name"], r.get("error") or "改名失败"))
    ok = not skipped
    msg = ("已改名 %d 台打印机" % len(renamed)) if ok else ("改名完成：成功 %d 台，失败 %d 台" % (len(renamed), len(skipped)))
    if renamed:
        log_ok("重命名 IP 打印机：%s" % "；".join("%s → %s" % (x["from"], x["to"]) for x in renamed))
    return {"ok": ok, "message": msg, "lines": lines,
            "data": {"renamed": renamed, "skipped": skipped}}


# ---- 打印机「设备元数据」图标（v1.3.0-beta.17）：
#      Windows 控制面板「设备和打印机」的图标：厂商设备元数据包（DeviceIconFile）→ 驱动 INF → 系统通用图标。
#      这里从厂商已装的驱动/软件文件里取图标，打成 .devicemetadata-ms 放进系统设备元数据存储，让控制面板显示厂商图标。
DEVICE_METADATA_NS = "http://schemas.microsoft.com/windows/DeviceMetadata"


def _locale_name():
    try:
        buf = ctypes.create_unicode_buffer(85)
        if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 85):
            return buf.value or "en-US"
    except Exception:
        pass
    return "en-US"


def _printqueue_devices():
    """SWD\\PRINTENUM 下的打印队列设备（友好名 / 硬件 ID / 容器 ID）。"""
    if not IS_WINDOWS:
        return []
    out = []
    try:
        import winreg
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\SWD\PRINTENUM")
    except Exception:
        return []
    i = 0
    while True:
        try:
            sub = winreg.EnumKey(root, i)
        except OSError:
            break
        i += 1
        try:
            k = winreg.OpenKey(root, sub)

            def _qv(nm):
                try:
                    return winreg.QueryValueEx(k, nm)[0]
                except OSError:
                    return None
            hw = _qv("HardwareID") or []
            if isinstance(hw, str):
                hw = [hw]
            out.append({"key": sub, "friendly": _s(_qv("FriendlyName")),
                        "hwids": [str(x).strip() for x in hw if str(x).strip()],
                        "container": str(_qv("ContainerID") or "")})
        except Exception:
            continue
    return out


def _pe_icon_groups(path):
    """从 PE 文件（exe/dll）读出全部图标组：[{ico, sizes, area, max}]。纯标准库。"""
    try:
        with open(path, "rb") as fh:
            d = fh.read(80 * 1024 * 1024)
    except Exception:
        return []
    try:
        if d[:2] != b"MZ":
            return []
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        if d[pe:pe + 4] != b"PE\0\0":
            return []
        nsec = struct.unpack_from("<H", d, pe + 6)[0]
        optsz = struct.unpack_from("<H", d, pe + 20)[0]
        opt = pe + 24
        magic = struct.unpack_from("<H", d, opt)[0]
        dd = opt + (96 if magic == 0x10B else 112)
        res_rva = struct.unpack_from("<I", d, dd + 16)[0]
        if not res_rva or dd + 20 > len(d):
            return []
        secs = []
        so = opt + optsz
        for i in range(nsec):
            s = so + i * 40
            vs, va, rsz, raw = struct.unpack_from("<IIII", d, s + 8)
            secs.append((va, vs, raw, rsz))

        def r2o(rva):
            for va, vs, raw, rsz in secs:
                if va <= rva < va + max(vs, rsz):
                    o = raw + (rva - va)
                    return o if 0 <= o < len(d) else None
            return None
        base = r2o(res_rva)
        if base is None:
            return []

        def walk(off, path):
            items = []
            if off + 16 > len(d):
                return items
            n = struct.unpack_from("<H", d, off + 12)[0] + struct.unpack_from("<H", d, off + 14)[0]
            for i in range(n):
                e = off + 16 + i * 8
                if e + 8 > len(d):
                    break
                name, data = struct.unpack_from("<II", d, e)
                nm = name if not (name & 0x80000000) else ("@", name & 0x7FFFFFFF)
                if data & 0x80000000:
                    items += walk(base + (data & 0x7FFFFFFF), path + (nm,))
                else:
                    de = base + data
                    if de + 8 <= len(d):
                        rva, sz = struct.unpack_from("<II", d, de)
                        items.append((path + (nm,), rva, sz))
            return items
        res = {}
        for pth, rva, sz in walk(base, ()):
            res[pth] = (rva, sz)
        out = []
        for pth, (rva, sz) in res.items():
            if len(pth) < 3 or pth[-3] != 14:   # RT_GROUP_ICON
                continue
            off = r2o(rva)
            if off is None or off + sz > len(d) or sz < 6:
                continue
            b = d[off:off + sz]
            cnt = struct.unpack_from("<H", b, 4)[0]
            imgs = []
            for i in range(min(cnt, 16)):
                e = 6 + i * 14
                if e + 14 > len(b):
                    break
                w, h, cc, _rsv = b[e], b[e + 1], b[e + 2], b[e + 3]
                planes, bpp, _bytes_in_res, nid = struct.unpack_from("<HHIH", b, e + 4)
                cand = [p2 for p2 in res if len(p2) >= 3 and p2[-3] == 3 and p2[-2] == nid]
                if not cand:
                    continue
                irva, isz = res[cand[0]]
                ioff = r2o(irva)
                if ioff is None or ioff + isz > len(d) or isz <= 0:
                    continue
                imgs.append((w, h, cc, planes, bpp, isz, d[ioff:ioff + isz]))
            if not imgs:
                continue
            ico = bytearray(struct.pack("<HHH", 0, 1, len(imgs)))
            data_off = 6 + 16 * len(imgs)
            blob = bytearray()
            sizes = []
            for (w, h, cc, planes, bpp, isz, img) in imgs:
                ico += struct.pack("<BBBBHHII", w, h, cc, 0, planes or 1, bpp or 32, isz, data_off + len(blob))
                blob += img
                sizes.append([w or 256, h or 256])
            ico += blob
            out.append({"ico": bytes(ico), "sizes": sizes,
                        "area": sum(a * b for a, b in sizes), "max": max(max(a, b) for a, b in sizes)})
        return out
    except Exception:
        return []


def _vendor_icon_keys(p):
    """从驱动名拆出找图标用的关键字：强关键字（型号/数字，如 3300、p3300dn）与品牌英文名（pantum）。"""
    drv = _s(p.get("driver"))
    model = _model_from_driver(drv) or ""
    strong = set()
    for t in re.split(r"[^0-9A-Za-z]+", drv):
        if len(t) >= 4:
            strong.add(t.lower())
    for t in re.split(r"[^0-9]+", drv):
        if len(t) >= 3:
            strong.add(t.lower())
    brand_en = ""
    for en, cn in DRIVER_BRAND_CN:
        if model.startswith(cn):
            brand_en = en.lower()
            strong.discard(en.lower())
            break
    return strong, brand_en


def _vendor_icon_for_printer(p):
    """在厂商程序目录 / 已装驱动文件里找厂商图标（.ico 或 PE 资源）。返回 {ico, source, sizes} 或 None。"""
    drv = _s(p.get("driver"))
    if not drv or re.search(r"Microsoft|Generic|Class Driver|Print To PDF|XPS|Fax|OneNote|Virtual|PDF", drv, re.I):
        return None
    strong, brand = _vendor_icon_keys(p)
    if not strong and not brand:
        return None
    dirs = []
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
        if not base or not os.path.isdir(base):
            continue
        try:
            for nm in os.listdir(base):
                ln = nm.lower()
                if (brand and brand in ln) or any(k in ln for k in strong):
                    dirs.append(os.path.join(base, nm))
        except OSError:
            pass
    wd = os.environ.get("windir") or r"C:\Windows"
    repo = os.path.join(wd, r"System32\DriverStore\FileRepository")
    if os.path.isdir(repo):
        try:
            for nm in os.listdir(repo):
                ln = nm.lower()
                if any(k in ln for k in strong):
                    dirs.append(os.path.join(repo, nm))
        except OSError:
            pass
    for cand in (os.path.join(wd, r"System32\spool\drivers\x64\3"),
                 os.path.join(wd, r"System32\spool\drivers\W32X86\3")):
        if os.path.isdir(cand):
            dirs.append(cand)
    files = []
    for d in dirs:
        try:
            for dp, _dn, fn in os.walk(d):
                for f in fn:
                    files.append(os.path.join(dp, f))
                    if len(files) > 1200:
                        break
                if len(files) > 1200:
                    break
        except Exception:
            pass
    strong_files, weak_files = [], []
    for fp in files:
        low = os.path.basename(fp).lower()
        if any(k in low for k in strong):
            strong_files.append(fp)
        elif brand and brand in low:
            weak_files.append(fp)

    def _scan(flist):
        best = None
        for fp in flist:
            low = os.path.basename(fp).lower()
            ext = os.path.splitext(low)[1]
            if ext == ".ico":
                try:
                    b = open(fp, "rb").read()
                    if len(b) > 22 and b[:4] == b"\x00\x00\x01\x00":
                        cnt = struct.unpack_from("<H", b, 4)[0]
                        sizes = []
                        for i in range(min(cnt, 16)):
                            e = 6 + i * 16
                            if e + 16 <= len(b):
                                sizes.append([b[e] or 256, b[e + 1] or 256])
                        if sizes:
                            score = (max(max(a, c) for a, c in sizes), sum(a * c for a, c in sizes), len(sizes))
                            if best is None or score > best[0]:
                                best = (score, {"ico": b, "source": fp, "sizes": sizes})
                except Exception:
                    pass
                continue
            if ext not in (".exe", ".dll", ".cpl", ".ocx"):
                continue
            for g in _pe_icon_groups(fp):
                score = (g["max"], g["area"], len(g["sizes"]))
                if best is None or score > best[0]:
                    best = (score, {"ico": g["ico"], "source": fp, "sizes": g["sizes"]})
        return best[1] if best else None

    return _scan(strong_files) or _scan(weak_files)


def _write_cab(files, path):
    """把 [(包内路径, bytes)] 写成不压缩的多文件 CAB（.devicemetadata-ms 本质就是 CAB）。"""
    stream = bytearray()
    entries = []
    for name, data in files:
        entries.append((name, len(stream), len(data)))
        stream += data
    blocks = [bytes(stream[i:i + 32768]) for i in range(0, len(stream), 32768)] or [b""]
    nb = [n.encode("ascii", "replace") for n, _o, _s in entries]
    coff_files = 36 + 8
    coff_data = coff_files + sum(16 + len(x) + 1 for x in nb)
    total = coff_data + sum(8 + len(b) for b in blocks)
    out = bytearray()
    out += b"MSCF" + struct.pack("<IIIII", 0, total, 0, coff_files, 0)
    out += struct.pack("<BBHHHHH", 3, 1, 1, len(entries), 0, 0x1234, 0)   # 版本 1.3 / 1 文件夹 / N 文件
    out += struct.pack("<IHH", coff_data, len(blocks), 0)                 # CFFOLDER：无压缩
    lt = time.localtime()
    dosdate = ((max(lt.tm_year - 1980, 0)) << 9) | (lt.tm_mon << 5) | lt.tm_mday
    dostime = (lt.tm_hour << 11) | (lt.tm_min << 5) | (lt.tm_sec // 2)
    for (name, off, size), bname in zip(entries, nb):
        out += struct.pack("<IIHHHH", size, off, 0, dosdate, dostime, 0x20) + bname + b"\0"
    for b in blocks:
        out += struct.pack("<IHH", 0, len(b), len(b)) + b
    with open(path, "wb") as fh:
        fh.write(out)


def _build_device_metadata_package(p, dev, icon):
    """按 Windows 设备元数据包结构（PackageInfo / DeviceInfo / WindowsInfo）生成 .devicemetadata-ms。"""
    guid = str(uuid.uuid4())
    locale = _locale_name()
    model = _model_from_driver(_s(p.get("driver"))) or _s(p.get("name")) or "Printer"
    brand = (_s(p.get("driver")).split() or ["PrintKit"])[0]
    hlist = []
    seen = set()
    for h in (dev.get("hwids") or []):
        h = _s(h)
        if not h or h.lower() == "printenum\\localprintqueue" or len(h) > 207:
            continue
        if h.lower() in seen:
            continue
        seen.add(h.lower())
        hlist.append("DOID:" + h)
    if not hlist:
        raise ValueError("这台打印机没有可用的硬件 ID")
    esc = lambda s: html_lib.escape(str(s), quote=False)
    now = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    pkg_info = ('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<PackageInfo xmlns="http://schemas.microsoft.com/windows/DeviceMetadata/PackageInfo/2007/11/" '
                'xmlns:v2="http://schemas.microsoft.com/windows/2010/08/DeviceMetadata/PackageInfov2">\n'
                '  <MetadataKey>\n    <HardwareIDList>\n' +
                "".join('      <HardwareID>%s</HardwareID>\n' % esc(h) for h in hlist) +
                '    </HardwareIDList>\n'
                '    <Locale default="true">%s</Locale>\n'
                '    <LastModifiedDate>%s</LastModifiedDate>\n'
                '    <v2:MultipleLocale>false</v2:MultipleLocale>\n'
                '  </MetadataKey>\n'
                '  <PackageStructure>\n'
                '    <Metadata MetadataID="http://schemas.microsoft.com/windows/DeviceMetadata/PackageInfo/2007/11/">PackageInfo.xml</Metadata>\n'
                '    <Metadata MetadataID="http://schemas.microsoft.com/windows/DeviceMetadata/DeviceInfo/2007/11/">DeviceInformation\\DeviceInfo.xml</Metadata>\n'
                '    <Metadata MetadataID="http://schemas.microsoft.com/windows/DeviceMetadata/WindowsInfo/2007/11/">WindowsInformation\\WindowsInfo.xml</Metadata>\n'
                '  </PackageStructure>\n'
                '</PackageInfo>\n' % (esc(locale), now))
    dev_info = ('<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n'
                '<DeviceInfo xmlns="http://schemas.microsoft.com/windows/DeviceMetadata/DeviceInfo/2007/11/">\n'
                '  <DeviceCategoryList>\n    <DeviceCategory>PrintFax.Printer</DeviceCategory>\n  </DeviceCategoryList>\n'
                '  <ModelName>%s</ModelName>\n'
                '  <Manufacturer>%s</Manufacturer>\n'
                '  <DeviceIconFile>DeviceInfo.ico</DeviceIconFile>\n'
                '</DeviceInfo>\n' % (esc(model), esc(brand)))
    win_info = ('<?xml version="1.0" encoding="utf-8" standalone="yes"?>\n'
                '<WindowsInfo xmlns="http://schemas.microsoft.com/windows/DeviceMetadata/WindowsInfo/2007/11/">\n'
                '  <ShowDeviceInDisconnectedState>true</ShowDeviceInDisconnectedState>\n'
                '  <LaunchDeviceStageOnDeviceConnect>false</LaunchDeviceStageOnDeviceConnect>\n'
                '  <LaunchDeviceStageFromExplorer>false</LaunchDeviceStageFromExplorer>\n'
                '</WindowsInfo>\n')
    tmpdir = os.path.join(tempfile.gettempdir(), "PrintKit_meta_%s" % guid[:8])
    os.makedirs(tmpdir, exist_ok=True)
    pkg_path = os.path.join(tmpdir, guid + ".devicemetadata-ms")
    files = [("PackageInfo.xml", pkg_info.encode("utf-8")),
             ("DeviceInformation\\DeviceInfo.xml", dev_info.encode("utf-8")),
             ("DeviceInformation\\DeviceInfo.ico", icon["ico"]),
             ("WindowsInformation\\WindowsInfo.xml", win_info.encode("utf-8"))]
    _write_cab(files, pkg_path)
    return {"path": pkg_path, "guid": guid, "locale": locale, "size": os.path.getsize(pkg_path)}


def api_apply_printer_icon(a):
    """给一台打印机装上「厂商图标」（设备元数据包），控制面板「设备和打印机」的图标随之改变。"""
    if not IS_WINDOWS:
        return {"ok": False, "message": "仅支持 Windows", "error": "仅支持 Windows"}
    name = _s(a.get("printer"))
    if not name:
        return {"ok": False, "message": "没指定打印机", "error": "请刷新后重试。"}
    for it in _ledger_load():
        dd = it.get("data") or {}
        if it.get("kind") == "device_metadata" and dd.get("printer") == name and dd.get("path") and os.path.isfile(dd.get("path")):
            return {"ok": True, "message": "这台打印机已经装过厂商图标了",
                    "lines": ["已安装：%s" % dd.get("path"), "如果控制面板还没变，关掉「设备和打印机」再打开一次（或按 F5）。"],
                    "data": {"already": True}}
    items, _def = _local_printers_snapshot()
    p = None
    for x in items:
        if _s(x.get("name")) == name:
            p = x
            break
    if not p:
        return {"ok": False, "message": "找不到这台打印机", "error": "列表里没有这台打印机，请重新体检后再试。"}
    dev = None
    for d in _printqueue_devices():
        if d.get("friendly") == name:
            dev = d
            break
    if not dev:
        return {"ok": False, "message": "没找到这台打印机的系统设备记录",
                "error": "系统里没有对应的 SWD\\PRINTENUM 设备，没法给它加设备元数据图标。"}
    hit = _vendor_icon_for_printer(p)
    if not hit:
        return {"ok": False, "message": "没找到厂商图标",
                "error": "在厂商的驱动/软件文件里没找到图标（系统自带驱动，或厂商程序没装在这台电脑上）。"}
    try:
        pkg = _build_device_metadata_package(p, dev, hit)
    except Exception as exc:
        return {"ok": False, "message": "生成设备元数据包失败", "error": str(exc)}
    pd = os.environ.get("ProgramData") or r"C:\ProgramData"
    store = os.path.join(pd, "Microsoft", "Windows", "DeviceMetadataStore", pkg["locale"])
    target = os.path.join(store, pkg["guid"] + ".devicemetadata-ms")
    try:
        os.makedirs(store, exist_ok=True)
        shutil.copyfile(pkg["path"], target)
    except PermissionError:
        return {"ok": False, "message": "需要管理员权限",
                "error": "写入设备元数据存储被拒绝。请退出程序，重新双击打开并在弹窗点「是」，再试一次。"}
    except Exception as exc:
        return {"ok": False, "message": "安装设备元数据包失败", "error": str(exc)}
    ledger_add("device_metadata", "安装设备元数据图标：%s" % name,
               "厂商图标来自 %s；包 %s" % (os.path.basename(hit.get("source") or ""), pkg["guid"]),
               {"printer": name, "path": target, "guid": pkg["guid"], "locale": pkg["locale"]})
    log_ok("安装设备元数据图标：%s（%s）" % (name, target))
    sizes = hit.get("sizes") or []
    sz_txt = " / ".join("%d×%d" % (w, h) for w, h in
                        sorted({(w, h) for w, h in sizes}, key=lambda t: (-t[0], -t[1]))[:4])
    lines = [
        "打印机：%s" % name,
        "厂商图标：%s（%s）" % (os.path.basename(hit.get("source") or ""), sz_txt),
        "设备元数据包：%s" % target,
        "接下来：关闭再打开「设备和打印机」（或按 F5）；还没变就重启一次资源管理器或电脑。",
    ]
    return {"ok": True, "message": "已装上厂商图标（设备元数据）", "lines": lines,
            "data": {"path": target, "guid": pkg["guid"], "iconSource": hit.get("source"), "sizes": sizes}}


def _detect_raw():
    res = run_ps(DETECT_PS, timeout=50)
    if not isinstance(res, dict) or "spooler" not in res:
        return None, (res or {}).get("error") or "检测打印机状态失败"
    return res, ""


def _classify_detect(res):
    """把检测结果归成一句人话结论。返回 (issue, meta)。"""
    sp = res.get("spooler") or {}
    sp_status = str(sp.get("status") or "Unknown")
    queue = int(res.get("queue") or 0)
    real = _real_printers(res.get("printers") or [])
    pnp = res.get("pnp") or []
    offline = set(str(x) for x in (res.get("offline") or []))
    defaults = [str(x) for x in (res.get("defaults") or [])]
    def_name = defaults[0] if defaults else ""
    usable = [p for p in real if str(p.get("name") or "") not in offline
              and str(p.get("status") or "Normal") not in BAD_PRINTER_STATUS]
    usable.sort(key=lambda p: 0 if str(p.get("name") or "") == def_name else 1)
    printer_devs = [d for d in pnp if _is_printer_device(d)]
    problems = [(d, _pnp_kind(d)) for d in pnp if _pnp_kind(d)]
    problems.sort(key=lambda x: (0 if _is_printer_device(x[0]) else 1))
    meta = {"real": real, "pnp": pnp, "usable": usable, "queue": queue, "spooler": sp_status, "default": def_name}

    if sp_status != "Running":
        return {
            "code": "service", "severity": "err", "fixable": True,
            "title": "打印服务没有在运行", "detail": "Windows 的打印服务停了或被禁用，所有打印机都会从列表里消失。",
            "homeTitle": "打印服务停了 —— 点这里一键修好", "homeHint": "程序会自动启动打印服务并重启一次",
            "printerName": "", "device": {},
        }, meta
    if queue > 0:
        return {
            "code": "queue", "severity": "warn", "fixable": True,
            "title": "打印队列卡住了", "detail": "队列里堵着 %d 个任务，后面的打印都出不来。" % queue,
            "homeTitle": "打印卡住了（队列里 %d 个任务）—— 点这里一键修好" % queue,
            "homeHint": "程序会清空卡住的任务并重启打印服务",
            "printerName": (usable[0].get("name") if usable else ""), "device": {},
        }, meta
    if usable:
        p0 = usable[0]
        nm = p0.get("name") or "打印机"
        is_def = (nm == def_name)
        return {
            "code": "ok", "severity": "ok", "fixable": False,
            "title": "打印机正常", "detail": "「%s」%s状态正常，可以直接打印。" % (nm, "（默认打印机）" if is_def else ""),
            "homeTitle": "这台电脑的打印机正常：%s%s" % (nm, "（默认）" if is_def else ""),
            "homeHint": "", "printerName": nm, "isDefault": is_def, "device": {},
        }, meta

    if problems:
        dv, kind = problems[0]
        nm = dv.get("name") or "打印机"
        dev = {"instanceId": dv.get("instanceId") or "", "name": nm, "kind": kind,
               "problem": dv.get("problem") or "", "status": dv.get("status") or "",
               "brand": _guess_brand(nm)}
        if kind == "disabled":
            return {
                "code": "disabled", "severity": "err", "fixable": True,
                "title": "打印机被 Windows 禁用了", "detail": "「%s」这个设备被系统禁用，所以打印时看不到它。" % nm,
                "homeTitle": "打印机被 Windows 禁用了 —— 点这里一键打开",
                "homeHint": "程序会自动把这个设备重新启用",
                "printerName": "", "device": dev,
            }, meta
        if kind == "no_driver":
            return {
                "code": "no_driver", "severity": "err", "fixable": True,
                "title": "打印机还没装驱动", "detail": "电脑认出了设备「%s」，但缺少让 Windows 认识它的驱动。" % nm,
                "homeTitle": "发现「%s」，但还没装驱动 —— 点这里一键装好" % nm,
                "homeHint": "程序会先试系统更新；不行还能一键生成诊断卡发给同事",
                "printerName": "", "device": dev,
            }, meta
        if kind == "restart":
            return {
                "code": "restart", "severity": "warn", "fixable": False,
                "title": "打印机需要重启电脑后生效", "detail": "驱动已经装好，系统说重启后就能用。",
                "homeTitle": "「%s」装好了，但需要重启电脑才生效 —— 点这里看怎么办" % nm,
                "homeHint": "重启电脑后再打开本程序检查一次",
                "printerName": "", "device": dev,
            }, meta
        return {
            "code": "device_error", "severity": "err", "fixable": False,
            "title": "打印机设备状态异常", "detail": "「%s」当前有问题（%s）。" % (nm, dv.get("problem") or dv.get("status") or "未知"),
            "homeTitle": "「%s」状态异常 —— 点这里处理" % nm,
            "homeHint": "程序会说明原因并给出下一步",
            "printerName": "", "device": dev,
        }, meta

    if real:
        p0 = real[0]
        st = "Offline" if (p0.get("name") in offline) else str(p0.get("status") or "未知")
        return {
            "code": "printer_status", "severity": "warn", "fixable": False,
            "title": "打印机当前不可用", "detail": "「%s」状态是 %s。" % (p0.get("name") or "打印机", st),
            "homeTitle": "「%s」显示「%s」—— 点这里处理" % (p0.get("name") or "打印机", st),
            "homeHint": "先看看是不是脱机、缺纸、卡纸或没开机",
            "printerName": p0.get("name") or "", "statusText": st, "device": {},
        }, meta

    if printer_devs:
        dv = printer_devs[0]
        for cand in printer_devs:
            if str(cand.get("klass") or "") == "Printer" or str(cand.get("instanceId") or "").upper().startswith("USBPRINT\\"):
                dv = cand
                break
        nm = dv.get("name") or "打印机"
        dev = {"instanceId": dv.get("instanceId") or "", "name": nm, "kind": "no_queue",
               "problem": dv.get("problem") or "", "status": dv.get("status") or "",
               "brand": _guess_brand(nm)}
        return {
            "code": "no_queue", "severity": "warn", "fixable": True,
            "title": "打印机设备在，但列表里没有它", "detail": "电脑认得「%s」，但打印机列表里没有这台，所以打印时选不到。" % nm,
            "homeTitle": "发现「%s」，但打印机列表里没有它 —— 点这里加回来" % nm,
            "homeHint": "程序会帮你把它加回打印机列表并设为默认",
            "printerName": "", "device": dev,
        }, meta

    return {
        "code": "no_device", "severity": "err", "fixable": False,
        "title": "电脑没有发现打印机", "detail": "系统里没有打印机设备，也没有可用的打印机列表。请确认打印机已开机、USB 线插牢。",
        "homeTitle": "我插着打印机，但电脑里找不到它", "homeHint": "点这里一步步检查电源、USB 线和接口",
        "printerName": "", "device": {},
    }, meta


def api_detect(a):
    res, err = _detect_raw()
    if res is None:
        return {"ok": False, "message": "检测失败", "error": err}
    issue, meta = _classify_detect(res)
    shared = [{"printer": p.get("name"), "share": p.get("shareName")}
              for p in meta["real"] if p.get("shared")]
    data = {
        "admin": is_admin(), "issue": issue, "printers": meta["real"],
        "allPrinters": res.get("printers") or [], "shared": shared,
        "ips": _local_ipv4s(), "host": socket.gethostname(),
        "spooler": res.get("spooler") or {}, "queue": int(res.get("queue") or 0),
        "defaults": res.get("defaults") or [], "pnp": meta["pnp"],
        "tidy": _tidy_candidates(meta["real"]),
    }
    try:
        set_tray_alert(issue.get("code") not in ("ok",))
    except Exception:
        pass
    if issue.get("code") == "ok" and shared:
        data["issue"]["homeHint"] = "已共享为 %s，点右边可以复制地址发给同事" % (shared[0].get("share") or "")
    return {"ok": True, "message": issue.get("title") or "", "data": data}


def api_local_fix(a):
    if not IS_WINDOWS:
        return {"ok": False, "message": "仅支持 Windows", "error": "仅支持 Windows"}
    if not is_admin():
        return {"ok": False, "message": "需要管理员权限", "data": {"admin": False, "steps": []},
                "error": "当前不是管理员权限。请点「退出程序」，重新双击打开，在 Windows 弹窗里点「是」。"}
    steps = []

    def add(key, title, r):
        steps.append({"key": key, "title": title, "ok": bool(r.get("ok")),
                      "message": r.get("message") or "", "error": (r.get("error") or "")[:400],
                      "lines": (r.get("lines") or [])[:4]})
        return r

    res, err = _detect_raw()
    if res is None:
        return {"ok": False, "message": "检测失败", "error": err, "data": {"steps": steps, "admin": True}}
    issue, meta = _classify_detect(res)

    # 1) 服务 / 队列
    if issue["code"] == "service" or int(res.get("queue") or 0) > 0:
        add("service", "启动打印服务并清空卡住的任务", _restart_spooler_step())
        res, _ = _detect_raw()
        if res is None:
            return {"ok": False, "message": "重启后检测失败", "error": "重启打印服务后无法读取状态", "data": {"steps": steps, "admin": True}}
        issue, meta = _classify_detect(res)

    # 2) 被禁用的设备
    if issue["code"] == "disabled":
        devs = [d for d in meta["pnp"] if _pnp_kind(d) == "disabled"][:3]
        for dv in devs:
            r = run_ps(ENABLE_PNP_PS, timeout=45, env={"PK_INSTANCE": dv.get("instanceId") or ""})
            if r.get("ok"):
                r["message"] = "已重新启用「%s」" % (dv.get("name") or "打印机")
            add("enable", "打开被禁用的「%s」" % (dv.get("name") or "打印机"), r)
        if devs:
            res, _ = _detect_raw()
            if res is not None:
                issue, meta = _classify_detect(res)

    # 3) 设备正常但列表里没有 → 尝试加回队列
    if issue["code"] == "no_queue":
        dev = issue.get("device") or {}
        r = run_ps(ADD_QUEUE_PS, timeout=90, env={"PK_DEVNAME": dev.get("name") or "", "PK_DEVID": dev.get("instanceId") or ""})
        if r.get("ok"):
            r["message"] = "已加回打印机列表：%s（驱动：%s，端口：%s）" % (r.get("name"), r.get("driver"), r.get("port"))
        add("add_queue", "把「%s」加回打印机列表" % (dev.get("name") or "打印机"), r)
        if r.get("ok"):
            r2 = run_ps(SET_DEFAULT_PS, timeout=30, env={"PK_PNAME": r.get("name") or ""})
            if r2.get("ok"):
                add("default", "设为默认打印机", {"ok": True, "message": "以后直接点打印就会用这台"})
            if r.get("port"):
                ledger_add("printer", "添加打印机：%s" % (r.get("name") or ""),
                           "端口 %s（端口原已存在或本次新建）" % r.get("port"),
                           {"name": r.get("name") or "", "port": r.get("port") or ""})
        res, _ = _detect_raw()
        if res is not None:
            issue, meta = _classify_detect(res)

    outcome = issue.get("code") or ""
    name = issue.get("printerName") or ""
    dev = issue.get("device") or {}
    defaults = [str(x) for x in (res.get("defaults") or [])]
    def_name = defaults[0] if defaults else ""
    is_def = bool(name) and name == def_name
    fixed = bool(steps)
    messages = {
        "ok": ("修好了，这台电脑可以用「%s」打印了" % (name or "打印机")) if fixed else ("这台打印机正常：%s%s" % (name or "打印机", "（默认打印机）" if is_def else "")),
        "no_driver": "还差一步：这台打印机还没装驱动",
        "restart": "驱动已经装好，重启一次电脑就能用",
        "device_error": "打印机设备状态异常，需要处理一下",
        "printer_status": "打印机现在打不了：%s" % (issue.get("statusText") or "状态异常"),
        "no_device": "电脑还是没发现打印机设备",
        "no_queue": "打印机设备在，但还没加回列表",
        "service": "打印服务还是没能启动",
        "queue": "打印队列还没清干净",
        "disabled": "打印机设备还是被禁用",
    }
    data = {
        "steps": steps, "outcome": outcome, "issue": issue, "printerName": name, "selected": name,
        "fixed": fixed, "defaultName": def_name, "isDefault": is_def,
        "admin": True, "host": socket.gethostname(),
        "brand": _guess_brand((dev.get("name") or "") + " " + (name or "")),
        "device": dev,
        "printers": [{"name": p.get("name") or "", "status": p.get("status") or "", "default": bool(p.get("default")) or (str(p.get("name") or "") == def_name),
                      "driver": p.get("driver") or "", "port": p.get("port") or ""}
                     for p in (meta.get("usable") or [])],
    }
    try:
        set_tray_alert(outcome != "ok")
    except Exception:
        pass
    return {"ok": outcome == "ok", "message": messages.get(outcome, issue.get("homeTitle") or "检测完成"), "data": data}


def api_driver_update(a):
    if not is_admin():
        return {"ok": False, "message": "需要管理员权限", "error": "请点「退出程序」后重新双击打开，并在弹窗里点「是」。"}
    kw = _s(a.get("keyword"))
    if not kw:
        res, _ = _detect_raw()
        if res is not None:
            issue, _meta = _classify_detect(res)
            dev = issue.get("device") or {}
            kw = " ".join([dev.get("name") or "", issue.get("printerName") or "",
                           _guess_brand(dev.get("name") or "")])
    if not kw.strip():
        kw = "printer"
    r = run_ps(DRIVER_UPDATE_PS, timeout=600, env={"PK_KW": kw})
    if r.get("ok"):
        installed = r.get("installed") or []
        lines = ["已从 Windows 更新装好 %d 个打印机驱动" % len(installed)]
        lines += ["· %s" % t for t in installed[:6]]
        if r.get("reboot"):
            lines.append("系统提示：需要重启电脑后驱动才生效")
        log_ok("Windows 更新安装打印机驱动：%s" % "；".join(installed[:4]))
        return {"ok": True, "message": "驱动已经通过 Windows 更新装好", "lines": lines, "data": r}
    code = r.get("code") or ""
    if code == "NONE":
        return {"ok": False, "message": "Windows 更新里也没有这台打印机的驱动",
                "error": r.get("error") or "没有找到匹配的驱动更新", "data": r}
    return {"ok": False, "message": "自动找驱动失败",
            "error": r.get("error") or "Windows 更新没有返回结果（可能没联网，或被单位禁用更新）", "data": r}


def api_diag_card(a):
    res, err = _detect_raw()
    if res is None:
        return {"ok": False, "message": "检测失败", "error": err}
    issue, meta = _classify_detect(res)
    sp = res.get("spooler") or {}
    lines = [
        "打印急救箱 诊断卡  v%s" % VERSION,
        "时间：%s" % time.strftime("%Y-%m-%d %H:%M:%S"),
        "电脑：%s    系统：%s" % (socket.gethostname(), platform.platform()),
        "管理员权限：%s" % ("是" if is_admin() else "否"),
        "打印服务：%s（启动类型 %s）  队列任务：%d" % (sp.get("status"), sp.get("startType"), int(res.get("queue") or 0)),
        "真实打印机队列：%s" % ("、".join(str(p.get("name") or "") for p in meta["real"]) or "无"),
        "系统全部打印机：%s" % ("、".join(str(p.get("name") or "") for p in (res.get("printers") or [])) or "无"),
        "打印机设备（即插即用）：",
    ]
    if meta["pnp"]:
        for d in meta["pnp"]:
            lines.append(" - %s | %s | 状态 %s | 问题 %s | %s" % (
                d.get("name") or "?", d.get("instanceId") or "", d.get("status") or "?",
                d.get("problem") or "?", d.get("klass") or ""))
    else:
        lines.append(" - （没有发现打印机设备）")
    lines.append("自动判断：%s（%s）" % (issue.get("title") or "", issue.get("code") or ""))
    if issue.get("detail"):
        lines.append("说明：%s" % issue.get("detail"))
    lines.append("—— 把上面这段整体发给懂电脑的人 ——")
    text = "\n".join(lines)
    return {"ok": True, "message": "诊断卡已生成", "data": {"text": text}}


def api_open_settings(a):
    which = _s(a.get("which")) or "printers"
    target = "ms-settings:printers" if which == "printers" else "ms-settings:printers"
    try:
        os.startfile(target)
        return {"ok": True, "message": "已打开 Windows 的打印机设置"}
    except Exception as exc:
        return {"ok": False, "message": "打不开 Windows 设置", "error": str(exc)}


def api_export_kit(a):
    target = _s(a.get("path"))
    if not target:
        target = KIT_DEFAULT_DIR
    else:
        target = os.path.expandvars(os.path.expanduser(target))
        if not os.path.isabs(target):
            target = os.path.join(WORK_DIR, target)
    target = os.path.normpath(target)
    drive = os.path.splitdrive(target)[0]
    if drive and target.strip("\\/") in (drive.strip("\\/") + "", drive + "\\", drive + "/"):
        return {"ok": False, "message": "导出路径不合法", "error": "不能直接导出到磁盘根目录，请指定一个文件夹。"}
    try:
        os.makedirs(target, exist_ok=True)
        written = []
        for rel, body in KIT_FILES.items():
            full = os.path.join(target, *rel.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "wb") as fh:
                fh.write(gbk_crlf(body))
            written.append(rel)
    except Exception as exc:
        log_err("导出应急包失败：%s" % exc)
        return {"ok": False, "message": "导出应急包失败", "error": "%s" % exc}
    log_ok("应急包已导出到 %s（%d 个文件，GBK 编码）" % (target, len(written)))
    return {"ok": True, "message": "应急包已导出（%d 个文件，全部 GBK/ANSI 编码）" % len(written),
            "lines": ["目标目录：%s" % target, "说明：.bat 双击即可；.reg 双击导入；.txt 可直接打印贴墙。"],
            "advice": [{"level": "info", "title": "U 盘用法", "text": "把整个 PRINT-KIT 文件夹连同本 exe 一起拷进 U 盘，现场按 00_先看我.txt 的三步决策树走即可。"}],
            "data": {"dir": target, "files": written}}


def _read_text_guess(path, limit=700000):
    """INF 可能是 UTF-16 / UTF-8 / GBK，按 BOM 与顺序试探解码。"""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(limit)
    except Exception:
        return ""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        try:
            return raw.decode("utf-16", errors="ignore")
        except Exception:
            return ""
    for enc in ("utf-8-sig", "gb18030", "latin-1"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("latin-1", errors="ignore")


def _inf_models(path, limit=8):
    """从 .inf 粗略提取适配机型名（给驱动仓库辨认「这个包是给哪台打印机用的」）。
    只做展示与匹配提示，不参与安装逻辑；解析失败返回空列表。"""
    text = _read_text_guess(path)
    if not text:
        return [], 0
    sections = {}
    cur = None
    for raw in text.splitlines():
        ln = raw.strip()
        if not ln or ln.startswith(";"):
            continue
        if ln.startswith("[") and ln.endswith("]"):
            cur = ln[1:-1].strip().lower()
            sections.setdefault(cur, [])
        elif cur is not None:
            sections[cur].append(ln)
    strings = {}
    for ln in sections.get("strings", []):
        m = re.match(r'^([A-Za-z0-9_.]+)\s*=\s*"?(.*?)"?\s*$', ln)
        if m:
            strings[m.group(1).lower()] = m.group(2)

    def clean(v):
        v = (v or "").strip().strip('"').strip()
        return "" if (not v or v.startswith("%")) else v

    def resolve(left):
        name = clean(left)
        if name:
            return name
        m = re.match(r'^%([^%]+)%$', left.strip())
        if m:
            return clean(strings.get(m.group(1).lower(), ""))
        return ""

    vendor_secs = []
    for ln in sections.get("manufacturer", []):
        if "=" not in ln:
            continue
        rhs = ln.split("=", 1)[1]
        first = rhs.split(",")[0].strip().lower()
        if first and first not in vendor_secs:
            vendor_secs.append(first)
    skip = ("version", "strings", "manufacturer", "sourcedisksnames", "sourcedisksfiles",
            "destinationdirs", "signatures", "classinstall32", "addreg", "addservice", "copyfiles")
    cand = []
    for k in sections:
        if k in skip:
            continue
        for vs in vendor_secs:
            if k == vs or k.startswith(vs + ".") or k.startswith(vs + "-") or k.startswith(vs + "_"):
                cand.append(k)
                break
    if not cand:
        cand = [k for k in sections if k not in skip]
    names, seen, total = [], set(), 0
    for k in cand:
        for ln in sections.get(k, []):
            if "=" not in ln:
                continue
            name = resolve(ln.split("=", 1)[0])
            if not name or len(name) < 3 or len(name) > 80:
                continue
            low = name.lower()
            if low in seen or re.match(r"^(nt|ntx86|ntamd64|ntarm|ntia64|usbprint)", low):
                continue
            if any(tag in low for tag in ("install", "copyfiles", "addreg", "needs", "include", "exclude")):
                continue
            seen.add(low)
            total += 1
            if len(names) < limit:
                names.append(name)
    return names, total


def _scan_drivers():
    items = []
    if not os.path.isdir(DRIVERS_DIR):
        return items
    exts = (".inf", ".deb", ".zip", ".exe", ".msi", ".ppd", ".tar.gz")
    for root, dirs, files in os.walk(DRIVERS_DIR):
        rel_root = os.path.relpath(root, DRIVERS_DIR)
        depth = 0 if rel_root == "." else rel_root.count(os.sep) + 1
        if depth > 4:
            dirs[:] = []
            continue
        dirs.sort()
        for fn in sorted(files):
            low = fn.lower()
            if not low.endswith(exts):
                continue
            full = os.path.join(root, fn)
            try:
                st = os.stat(full)
            except Exception:
                continue
            rel = os.path.relpath(full, DRIVERS_DIR).replace("\\", "/")
            ext = "inf" if low.endswith(".inf") else ("deb" if low.endswith(".deb") else os.path.splitext(low)[1].lstrip("."))
            item = {"rel": rel, "name": fn, "ext": ext, "size": st.st_size,
                    "mtime": time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime)),
                    "group": rel.split("/")[0] if "/" in rel else "根目录"}
            if ext == "inf":
                try:
                    models, total = _inf_models(full)
                except Exception:
                    models, total = [], 0
                item["models"] = models
                item["modelTotal"] = total
            elif ext == "zip":
                try:
                    with zipfile.ZipFile(full) as zf:
                        item["infCount"] = len([n for n in zf.namelist() if n.lower().endswith(".inf")])
                except Exception:
                    item["infCount"] = 0
            items.append(item)
    return items


def api_driver_dir(a):
    items = _scan_drivers()
    return {"ok": True, "message": "驱动仓库：%d 个文件" % len(items), "data": {"dir": DRIVERS_DIR, "items": items}}


def api_vault_unzip(a):
    rel = _s(a.get("rel")).replace("/", os.sep)
    if not rel or ".." in rel.split(os.sep):
        return {"ok": False, "message": "路径不合法", "error": "只能解压驱动仓库目录内的 .zip 文件。"}
    base = os.path.abspath(DRIVERS_DIR)
    full = os.path.abspath(os.path.join(base, rel))
    if not full.lower().startswith(base.lower() + os.sep) or not full.lower().endswith(".zip") or not os.path.isfile(full):
        return {"ok": False, "message": "找不到该压缩包", "error": "文件不存在，或不是 .zip 文件。"}
    stem = re.sub(r'[\\/:*?"<>|]', "_", os.path.splitext(os.path.basename(full))[0]).strip()[:50] or "zip"
    parent = os.path.dirname(full)
    target = os.path.join(parent, "解压_" + stem)
    n = 1
    while os.path.exists(target):
        n += 1
        target = os.path.join(parent, "解压_%s_%d" % (stem, n))
    os.makedirs(target, exist_ok=True)
    tbase = os.path.abspath(target)
    extracted = 0
    infs = 0
    try:
        with zipfile.ZipFile(full) as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                parts = [p for p in info.filename.replace("\\", "/").split("/") if p not in ("", ".", "..")]
                if not parts:
                    continue
                dest = os.path.abspath(os.path.join(tbase, *parts))
                if not dest.lower().startswith(tbase.lower() + os.sep):
                    continue
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with zf.open(info) as src, open(dest, "wb") as out:
                    shutil.copyfileobj(src, out)
                extracted += 1
                if dest.lower().endswith(".inf"):
                    infs += 1
    except Exception as exc:
        log_err("解压驱动包失败：%s -> %s" % (rel, exc))
        return {"ok": False, "message": "解压失败", "error": str(exc)}
    rel_out = os.path.relpath(target, DRIVERS_DIR).replace("\\", "/")
    log_ok("解压驱动包：%s -> %s（%d 个文件，%d 个 inf）" % (rel, rel_out, extracted, infs))
    msg = "已解压 %d 个文件" % extracted
    if infs:
        msg += "，里面有 %d 个 .inf，可以直接点「安装此驱动」" % infs
    else:
        msg += "；里面没有 .inf，可能是 .exe 安装包，打开解压文件夹双击它安装"
    return {"ok": True, "message": msg, "lines": ["解压位置：" + rel_out],
            "data": {"dir": target, "files": extracted, "infs": infs}}


def _installed_driver_names():
    res = run_ps(DRIVERS_PS, timeout=45)
    if not res.get("ok"):
        return None
    return [str(d.get("name") or "") for d in (res.get("items") or [])]


def api_install_inf(a):
    rel = _s(a.get("rel")).replace("/", os.sep)
    if not rel or ".." in rel.split(os.sep):
        return {"ok": False, "message": "路径不合法", "error": "只能安装驱动仓库目录内的 .inf 文件。"}
    full = os.path.abspath(os.path.join(DRIVERS_DIR, rel))
    base = os.path.abspath(DRIVERS_DIR)
    if not full.lower().startswith(base.lower() + os.sep) or not full.lower().endswith(".inf") or not os.path.isfile(full):
        return {"ok": False, "message": "找不到该驱动文件", "error": "文件不存在，或不是 .inf 文件。"}
    before = _installed_driver_names()
    res = run_exec(["pnputil", "/add-driver", full, "/install"], timeout=180)
    out = (res["out"] + "\n" + res["err"]).strip()
    ok = res["ok"] or ("成功" in out and "失败" not in out) or ("successfully" in out.lower())
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()][:12]
    if ok:
        added = []
        after = _installed_driver_names()
        if before is not None and after is not None:
            bset = set(x.lower() for x in before)
            added = [x for x in after if x.lower() not in bset
                     and not VIRTUAL_PRINTER_RE.search(x) and not GENERIC_DRIVER_RE.search(x)]
        log_ok("驱动包已安装：%s%s" % (rel, ("；新增驱动：" + "、".join(added[:4])) if added else ""))
        ledger_add("driver", "安装驱动包：%s" % os.path.basename(rel), rel + (("（" + "、".join(added[:3]) + "）") if added else ""), {"rel": rel})
        msg = "驱动包已导入系统：%s" % os.path.basename(rel)
        if added:
            msg = "驱动已装好：" + "、".join(added[:3])
            lines = ["本次新增驱动：" + "、".join(added[:6])] + lines
        return {"ok": True, "message": msg, "lines": lines,
                "advice": [{"level": "info", "title": "下一步", "text": "回到「Windows 客户端 → 方式 B」刷新驱动列表，选择新装的驱动；部分驱动需要重新插拔设备或重启后生效。"}],
                "data": {"output": out, "added": added}}
    log_err("驱动安装失败：%s -> %s" % (rel, out[:200]))
    return {"ok": False, "message": "驱动安装失败", "error": out[:600] or "pnputil 返回错误", "lines": lines, "data": {"output": out}}


def api_save_text(a):
    name = _s(a.get("name")) or "输出.txt"
    content = a.get("content")
    if not isinstance(content, str) or not content:
        return {"ok": False, "message": "没有可保存的内容", "error": "内容为空。"}
    name = re.sub(r"[\\/:*?\"<>|]", "_", name).strip() or "输出.txt"
    if not name.lower().endswith(".txt"):
        name += ".txt"
    try:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        full = os.path.join(OUTPUT_DIR, name)
        with open(full, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content.replace("\r\n", "\n"))
    except Exception as exc:
        return {"ok": False, "message": "保存失败", "error": str(exc)}
    log_ok("已保存文本：%s" % full)
    return {"ok": True, "message": "已保存：%s" % name, "lines": [full], "data": {"path": full, "dir": OUTPUT_DIR}}


DIR_KEYS = {"drivers": DRIVERS_DIR, "kit": KIT_DEFAULT_DIR, "logs": LOG_DIR, "output": OUTPUT_DIR, "work": WORK_DIR}

_OPEN_DIR_LOCK = threading.Lock()
_OPENED_DIRS = {}


def _find_folder_window(target):
    """用 Win32 API 找资源管理器里已经打开的同名文件夹窗口（不依赖 COM，避免被安全策略拦截）。"""
    if not IS_WINDOWS:
        return 0
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        name = os.path.basename(os.path.normpath(target)).strip().lower()
        if not name:
            return 0
        found = []

        def _cb(hwnd, _lp):
            try:
                if not user32.IsWindowVisible(hwnd):
                    return True
                cls = ctypes.create_unicode_buffer(64)
                user32.GetClassNameW(hwnd, cls, 64)
                if cls.value not in ("CabinetWClass", "ExploreWClass"):
                    return True
                n = user32.GetWindowTextLengthW(hwnd)
                if n <= 0:
                    return True
                buf = ctypes.create_unicode_buffer(n + 1)
                user32.GetWindowTextW(hwnd, buf, n + 1)
                title = buf.value.strip().lower()
                if title == name or title.startswith(name + " -") or title.startswith(name + " —"):
                    found.append(hwnd)
                    return False
            except Exception:
                pass
            return True

        proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)(_cb)
        user32.EnumWindows(proc, 0)
        return found[0] if found else 0
    except Exception:
        return 0


def _focus_open_dir(target):
    """看资源管理器里是否已经有这个文件夹的窗口；有就尽量切到前台并返回 True。"""
    hwnd = _find_folder_window(target)
    if not hwnd:
        return False
    try:
        user32 = ctypes.windll.user32
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass
    return True


def api_open_dir(a):
    which = _s(a.get("which"))
    path = _s(a.get("path"))
    if path:
        path = os.path.expandvars(os.path.expanduser(path))
        if not os.path.isabs(path):
            return {"ok": False, "message": "只能打开绝对路径", "error": path}
        target = os.path.normpath(path)
    else:
        target = DIR_KEYS.get(which)
    if not target:
        return {"ok": False, "message": "未知目录", "error": which}
    try:
        os.makedirs(target, exist_ok=True)
    except Exception:
        pass
    if not os.path.isdir(target):
        return {"ok": False, "message": "目录不存在", "error": target}
    key = os.path.normcase(os.path.abspath(target))
    last = _OPENED_DIRS.get(key)
    if last:
        # 刚打开过（4 秒内）直接复用，挡住连点；更早的则先看窗口还在不在
        if time.time() - last < 4:
            return {"ok": True, "message": "文件夹已经打开，请到任务栏查看", "data": {"dir": target, "reused": True}}
        if _focus_open_dir(target):
            with _OPEN_DIR_LOCK:
                _OPENED_DIRS[key] = time.time()
            return {"ok": True, "message": "文件夹已经打开，已切到前台", "data": {"dir": target, "reused": True}}
    try:
        os.startfile(target)  # noqa
        with _OPEN_DIR_LOCK:
            _OPENED_DIRS[key] = time.time()
        return {"ok": True, "message": "已打开文件夹", "data": {"dir": target, "reused": False}}
    except Exception as exc:
        return {"ok": False, "message": "打开目录失败", "error": str(exc)}


def api_logs(a):
    lines = list(JOURNAL.lines) if JOURNAL else []
    return {"ok": True, "message": "日志已刷新", "data": {"path": JOURNAL.path if JOURNAL else "", "lines": lines}}


def api_log_client(a):
    """前端把界面层面的操作/错误也记进同一份日志。"""
    text = _s(a.get("text"))[:500]
    if text:
        if a.get("kind") == "err":
            log_err("[界面] " + text)
        else:
            log_info("[界面] " + text)
    return {"ok": True, "message": ""}


def api_exit(a):
    log_info("用户点击退出，会话结束")
    threading.Timer(0.45, request_quit).start()
    return {"ok": True, "message": "已退出，可以关闭此页面"}


def api_show(a):
    threading.Thread(target=show_window, daemon=True).start()
    return {"ok": True, "message": "界面已唤起"}


def api_ping(a):
    CTX["last_seen"] = time.time()
    CTX["bye_at"] = 0.0  # 刷新页面时 pagehide 会先发 bye，新页面心跳到达即取消退出
    CTX["hidden"] = bool(a.get("hidden"))
    return {"ok": True, "data": {"ts": int(time.time())}}


def api_bye(a):
    """页面关闭时用 keepalive 请求通知，3 秒后退出（心跳超时兜底）。"""
    CTX["bye_at"] = time.time()
    CTX["last_seen"] = time.time()
    return {"ok": True}


ACTIONS = {
    "status": api_status,
    "overview": api_overview,
    "probe": api_probe,
    "drivers": api_drivers,
    "ports": api_ports,
    "shares": api_shares,
    "clear_queue": api_clear_queue,
    "clear_spool": api_clear_spool,
    "create_port": api_create_port,
    "add_ip_printer": api_add_ip_printer,
    "tidy_printer_names": api_tidy_printer_names,
    "apply_printer_icon": api_apply_printer_icon,
    "add_share_printer": api_add_share_printer,
    "ipp_discover": api_ipp_discover,
    "ipp_add": api_ipp_add,
    "ipp_recover": api_ipp_recover,
    "set_credential": api_set_credential,
    "host_compat": api_host_compat,
    "enable_lpd": api_enable_lpd,
    "firewall": api_firewall,
    "spooler_auto": api_spooler_auto,
    "printers": api_printers,
    "share_printer": api_share_printer,
    "discover": api_discover,
    "remote_shares": api_remote_shares,
    "test_page": api_test_page,
    "host_prepare": api_host_prepare,
    "detect": api_detect,
    "triage": api_triage,
    "local_fix": api_local_fix,
    "driver_update": api_driver_update,
    "diag_card": api_diag_card,
    "open_settings": api_open_settings,
    "ledger": api_ledger,
    "restore": api_restore,
    "export_kit": api_export_kit,
    "driver_dir": api_driver_dir,
    "vault_unzip": api_vault_unzip,
    "install_inf": api_install_inf,
    "save_text": api_save_text,
    "open_dir": api_open_dir,
    "logs": api_logs,
    "log_client": api_log_client,
    "ping": api_ping,
    "bye": api_bye,
    "exit": api_exit,
    "show": api_show,
}

CTX = {"token": "", "started": 0.0, "last_seen": 0.0, "port": 0, "stay": False, "hidden": False, "bye_at": 0.0}
SERVER_REF = [None]


# --------------------------------------------------------------------------
# HTTP 层
# --------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "PrintKit/" + VERSION
    sys_version = ""

    def log_message(self, fmt, *args):  # 静默访问日志
        return

    # ---------- 工具方法 ----------
    def _host_ok(self):
        host = (self.headers.get("Host") or "").strip().lower()
        port = CTX["port"]
        return host in ("127.0.0.1:%d" % port, "localhost:%d" % port)

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(data)
        except Exception:
            pass

    def _json(self, code, payload):
        self._send(code, json.dumps(payload, ensure_ascii=False), extra={"X-Content-Type-Options": "nosniff"})

    def _render_index(self):
        try:
            html = _ui_template()
        except Exception as exc:
            return None, str(exc)
        html = (html.replace("{{TOKEN}}", CTX["token"]).replace("{{VERSION}}", VERSION)
                    .replace("{{DISPLAY_VERSION}}", DISPLAY_VERSION)
                    .replace("{{APP}}", APP_NAME).replace("{{PORT}}", str(CTX["port"])))
        return html, None

    # ---------- GET ----------
    def do_GET(self):
        if not self._host_ok():
            return self._send(403, "Forbidden host", "text/plain; charset=utf-8")
        parsed = self.path.split("?", 1)
        route = parsed[0]
        query = parsed[1] if len(parsed) > 1 else ""
        if route in ("/", "/index.html"):
            params = dict(p.split("=", 1) for p in query.split("&") if "=" in p)
            if params.get("t", "") != CTX["token"]:
                return self._send(403, "会话令牌无效。请关闭本页，重新双击 exe 打开工作台。", "text/plain; charset=utf-8")
            html, err = self._render_index()
            if html is None:
                msg = ("界面文件读不出来（%s）。\n\n"
                       "请关闭本窗口，重新双击 exe 启动一次；如果还不行，重新下载最新版 exe（不要删除 %%TEMP%%\\_MEI* 临时目录）。" % err)
                return self._send(500, msg, "text/plain; charset=utf-8")
            return self._send(200, html, "text/html; charset=utf-8")
        if route == "/favicon.ico":
            icon = _ui_favicon()
            if icon:
                return self._send(200, icon, "image/x-icon")
            return self._send(204, b"", "image/x-icon")
        return self._send(404, "Not Found", "text/plain; charset=utf-8")

    # ---------- POST ----------
    def do_POST(self):
        if not self._host_ok():
            return self._json(403, {"ok": False, "message": "禁止的 Host"})
        try:
            token = self.headers.get("X-PK-Token") or ""
            if not secrets.compare_digest(token, CTX["token"]):
                return self._json(403, {"ok": False, "message": "会话令牌无效，请重新打开工作台"})
            route = self.path.split("?", 1)[0]
            if not route.startswith("/api/"):
                return self._json(404, {"ok": False, "message": "接口不存在"})
            name = route[5:]
            handler = ACTIONS.get(name)
            if not handler:
                return self._json(404, {"ok": False, "message": "未知操作：%s" % name})
            length = int(self.headers.get("Content-Length") or 0)
            if length > 2 * 1024 * 1024:
                return self._json(413, {"ok": False, "message": "请求体过大"})
            raw = self.rfile.read(length) if length else b"{}"
            try:
                args = json.loads(raw.decode("utf-8") or "{}")
                if not isinstance(args, dict):
                    args = {}
            except Exception:
                return self._json(400, {"ok": False, "message": "请求格式错误"})
            try:
                result = handler(args)
            except Exception as exc:
                tb = traceback.format_exc()
                log_err("接口 %s 异常：%s" % (name, exc))
                try:
                    with open(JOURNAL.path, "a", encoding="utf-8") as fh:
                        fh.write(tb + "\r\n")
                except Exception:
                    pass
                result = {"ok": False, "message": "程序内部错误", "error": "%s" % exc}
            result.setdefault("ok", False)
            return self._json(200, result)
        except Exception as exc:
            return self._json(500, {"ok": False, "message": "服务器错误", "error": str(exc)})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def _fatal(msg):
    """windowed 模式没有控制台，用系统弹窗报错。"""
    try:
        ctypes.windll.user32.MessageBoxW(0, str(msg), APP_NAME + " " + VERSION, 0x10)
    except Exception:
        pass


# --------------------------------------------------------------------------
# 窗口 / 托盘 / 单实例 / 开机自启（v1.2）
# --------------------------------------------------------------------------
WINDOW_TITLE = "打印急救箱"
TRAY = {"icon": None, "normal": None, "alert": None, "alert_state": None, "running": False}
QUIT_EVENT = threading.Event()
SINGLE_MUTEX = [None]
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "PrintKit"


def _write_session(port, token):
    try:
        with open(SESSION_PATH, "w", encoding="utf-8") as fh:
            json.dump({"port": int(port), "token": token, "pid": os.getpid()}, fh)
    except Exception:
        pass


def _read_session():
    try:
        with open(SESSION_PATH, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            return data
    except Exception:
        pass
    return {}


def _remove_session():
    try:
        if os.path.exists(SESSION_PATH):
            os.remove(SESSION_PATH)
    except Exception:
        pass


MUTEX_NAME = "Local\\PrintKit_SingleInstance_v1"


def _single_instance_lock():
    """命名互斥体。True=拿到锁；False=已有实例；None=无法判断（不阻塞启动）。"""
    if not IS_WINDOWS:
        return None
    try:
        k32 = ctypes.windll.kernel32
        handle = k32.CreateMutexW(None, False, MUTEX_NAME)
        if not handle:
            return None
        if k32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            try:
                k32.CloseHandle(handle)
            except Exception:
                pass
            return False
        SINGLE_MUTEX[0] = handle
        return True
    except Exception:
        return None


def _session_request(info, name, timeout=4.0):
    """向已有实例的本地接口发一次 POST（带会话令牌），失败返回 None。"""
    try:
        port = int(info.get("port") or 0)
        token = str(info.get("token") or "")
        if not port or not token:
            return None
        req = urllib.request.Request(
            "http://127.0.0.1:%d/api/%s" % (port, name), data=b"{}",
            headers={"Content-Type": "application/json", "X-PK-Token": token,
                     "Host": "127.0.0.1:%d" % port},
            method="POST")
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        return None


def _session_version(info):
    """旧实例还活着就返回它的版本号字符串，否则 None。"""
    if not info or not info.get("port") or not info.get("token"):
        return None
    r = _session_request(info, "status", timeout=12.0)
    if isinstance(r, dict) and r.get("ok"):
        return str((r.get("data") or {}).get("version") or "?")
    return None


def _proc_image_path(pid):
    if not IS_WINDOWS or not pid:
        return ""
    try:
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x1000, False, int(pid))  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = ctypes.c_uint(1024)
            ok = k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
            return buf.value if ok else ""
        finally:
            k32.CloseHandle(h)
    except Exception:
        return ""


def _kill_if_printkit(pid):
    """只结束确认为打印急救箱 / PrintKit 的进程，避免误杀复用了 PID 的其它程序。"""
    try:
        pid = int(pid)
    except Exception:
        return False
    if pid <= 0 or pid in (os.getpid(), os.getppid()):
        return False
    path = _proc_image_path(pid)
    base = os.path.basename(path).lower() if path else ""
    if not base or ("printkit" not in base and "打印急救箱" not in base):
        return False
    try:
        k32 = ctypes.windll.kernel32
        h = k32.OpenProcess(0x0001, False, pid)  # PROCESS_TERMINATE
        if not h:
            return False
        try:
            return bool(k32.TerminateProcess(h, 1))
        finally:
            k32.CloseHandle(h)
    except Exception:
        return False


def _other_printkit_pids():
    """列出本机其它打印急救箱 / PrintKit 进程（含旧版本残留），用于新旧版本接管时清理。"""
    if not IS_WINDOWS:
        return []
    pids = []
    try:
        ps = shutil.which("powershell.exe") or shutil.which("powershell")
        if not ps:
            return []
        cmd = ("Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path } | "
               "ForEach-Object { $p = $_.Path; if($p -match 'PrintKit' -or $p -match '打印急救箱') { $_.Id } }")
        proc = subprocess.run([ps, "-NoProfile", "-Command", cmd], capture_output=True, timeout=10,
                              creationflags=0x08000000)
        for line in proc.stdout.decode("utf-8", "ignore").splitlines():
            line = line.strip()
            if line.isdigit():
                pids.append(int(line))
    except Exception:
        return []
    return pids


def _take_over_from_old_version(info):
    """已有实例版本不同或没响应：请它退出（不行就结束掉），等互斥体释放后接管。拿到锁返回 True。"""
    try:
        log_info("发现旧实例在运行（版本 %s，当前 %s），正在接管…" % ((info or {}).get("version") or "未知", VERSION))
    except Exception:
        pass
    reachable = bool(info and info.get("port") and info.get("token"))
    if reachable:
        r = _session_request(info, "exit", timeout=2.0)
        if isinstance(r, dict):
            deadline = time.time() + 6.0
            while time.time() < deadline:
                time.sleep(0.35)
                if _single_instance_lock() is True:
                    return True
    # 旧实例没响应 / 多开了好几个旧进程：逐个确认后结束
    pids = []
    try:
        pids.append(int((info or {}).get("pid") or 0))
    except Exception:
        pass
    pids.extend(_other_printkit_pids())
    for pid in pids:
        try:
            _kill_if_printkit(pid)
        except Exception:
            pass
    deadline = time.time() + 5.0
    while time.time() < deadline:
        time.sleep(0.35)
        if _single_instance_lock() is True:
            return True
    return False


def _find_window_titles(prefix=WINDOW_TITLE):
    """枚举可见顶层窗口，标题等于或前缀匹配 WINDOW_TITLE 的 hwnd 列表。"""
    if not IS_WINDOWS:
        return []
    user32 = ctypes.windll.user32
    found = []
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def _cb(hwnd, lparam):
        try:
            if not user32.IsWindowVisible(hwnd):
                return True
            n = user32.GetWindowTextLengthW(hwnd)
            if n <= 0:
                return True
            buf = ctypes.create_unicode_buffer(n + 2)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            title = buf.value.strip()
            if title == prefix or title.startswith(prefix + " -") or title.startswith(prefix + " —"):
                found.append(hwnd)
        except Exception:
            pass
        return True

    try:
        user32.EnumWindows(EnumProc(_cb), 0)
    except Exception:
        pass
    return found


def _focus_window():
    hwnds = _find_window_titles()
    if not hwnds:
        return False
    user32 = ctypes.windll.user32
    hwnd = hwnds[0]
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
        else:
            user32.ShowWindow(hwnd, 5)  # SW_SHOW
        user32.SetForegroundWindow(hwnd)
    except Exception:
        pass
    return True


def _edge_exe():
    path = shutil.which("msedge.exe")
    if path and os.path.exists(path):
        return path
    for cand in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
                 r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"):
        if os.path.exists(cand):
            return cand
    return ""


def _open_window(url):
    """已有界面就提到最前；否则用 Edge 的独立应用窗口打开（无地址栏/无标签），没 Edge 才用默认浏览器。"""
    if _focus_window():
        return True
    edge = _edge_exe() if IS_WINDOWS else ""
    if edge:
        try:
            subprocess.Popen(
                [edge, "--app=" + url, "--no-first-run", "--no-default-browser-check", "--window-size=1180,900"],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                close_fds=True)
            return True
        except Exception as exc:
            try:
                log_info("Edge 应用窗口启动失败，改用默认浏览器：%s" % exc)
            except Exception:
                pass
    try:
        webbrowser.open(url, new=2)
        return True
    except Exception:
        return False


def _close_window():
    if not IS_WINDOWS:
        return
    user32 = ctypes.windll.user32
    for hwnd in _find_window_titles():
        try:
            user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE
        except Exception:
            pass


def show_window():
    url = "http://127.0.0.1:%d/?t=%s" % (CTX["port"], CTX["token"])
    return _open_window(url)


def request_quit():
    if QUIT_EVENT.is_set():
        return
    QUIT_EVENT.set()
    try:
        log_info("收到退出请求，正在退出")
    except Exception:
        pass
    srv = SERVER_REF[0]
    if srv is not None:
        threading.Thread(target=srv.shutdown, daemon=True).start()
    icon = TRAY.get("icon")
    if icon is not None:
        try:
            threading.Thread(target=icon.stop, daemon=True).start()
        except Exception:
            pass


def _tray_image(alert=False):
    try:
        from PIL import Image
    except Exception:
        return None
    name = "printkit_alert.ico" if alert else "printkit.ico"
    path = os.path.join(BUNDLE_DIR, "assets", name)
    try:
        return Image.open(path).convert("RGBA")
    except Exception:
        return None


def set_tray_alert(alert):
    alert = bool(alert)
    if TRAY.get("alert_state") == alert:
        return
    TRAY["alert_state"] = alert
    icon = TRAY.get("icon")
    if icon is None:
        return
    try:
        img = TRAY.get("alert") if alert else TRAY.get("normal")
        if img is not None:
            icon.icon = img
        icon.title = "打印急救箱 · " + ("有需要注意的打印问题" if alert else "正在运行")
    except Exception:
        pass


def _autostart_command():
    if getattr(sys, "frozen", False):
        return '"%s" --minimized' % sys.executable
    return '"%s" "%s" --minimized' % (sys.executable, os.path.abspath(__file__))


def _autostart_enabled():
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            val, _t = winreg.QueryValueEx(key, RUN_NAME)
            return bool(val)
    except Exception:
        return False


def _set_autostart(on):
    if not IS_WINDOWS:
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if on:
                winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, _autostart_command())
            else:
                try:
                    winreg.DeleteValue(key, RUN_NAME)
                except FileNotFoundError:
                    pass
        try:
            log_info("开机自动运行（当前用户）已%s" % ("开启" if on else "关闭"))
        except Exception:
            pass
        return True
    except Exception as exc:
        try:
            log_err("设置开机自动运行失败：%s" % exc)
        except Exception:
            pass
        return False


def _build_tray():
    """创建托盘图标对象（不启动消息循环；由主线程 run()）。失败返回 None。"""
    try:
        import pystray
    except Exception as exc:
        try:
            log_info("系统托盘组件不可用，跳过托盘：%s" % exc)
        except Exception:
            pass
        return None
    img = _tray_image(False)
    if img is None:
        return None

    def _on_open(icon=None, item=None):
        threading.Thread(target=show_window, daemon=True).start()

    def _on_toggle(icon, item):
        _set_autostart(not _autostart_enabled())
        try:
            icon.update_menu()
        except Exception:
            pass

    def _on_quit(icon, item):
        try:
            log_info("用户在托盘选择退出")
        except Exception:
            pass
        request_quit()

    menu = pystray.Menu(
        pystray.MenuItem("打开打印急救箱", _on_open, default=True),
        pystray.MenuItem("开机自动运行（当前用户）", _on_toggle, checked=lambda item: _autostart_enabled()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("退出打印急救箱", _on_quit),
    )
    try:
        return pystray.Icon("PrintKit", img, "打印急救箱 · 正在运行", menu)
    except Exception as exc:
        try:
            log_err("托盘图标创建失败：%s" % exc)
        except Exception:
            pass
        return None


def main(argv=None):
    global JOURNAL
    parser = argparse.ArgumentParser(description="%s %s" % (APP_NAME, VERSION))
    parser.add_argument("--no-browser", action="store_true", help="启动时不打开界面（只起本地服务；调试用）")
    parser.add_argument("--no-tray", action="store_true", help="不创建系统托盘（调试/无桌面环境用）")
    parser.add_argument("--minimized", action="store_true", help="启动后只留在托盘，不打开界面（开机自启使用）")
    parser.add_argument("--no-open", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--stay", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--allow-multi", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--port", type=int, default=0, help="指定本地端口（默认随机）")
    args = parser.parse_args(argv)

    # 单实例：已有实例就唤起它的界面并退出；若那是旧版本或已无响应，请它退出并由本版接管
    if not args.allow_multi:
        locked = _single_instance_lock()
        if locked is False:
            info = _read_session()
            old_ver = _session_version(info)
            if old_ver is None or old_ver != VERSION:
                locked = _take_over_from_old_version(info)
                if locked is False:
                    _fatal("检测到旧版打印急救箱还在运行，但没能自动关闭它。\n"
                           "请到任务栏托盘右键旧版图标选「退出」，然后再双击本程序。")
                    return 0
            else:
                # 同版本已有实例：唤起它的界面并退出，不重复起服务
                r = _session_request(info, "show", timeout=3.0)
                ok = bool(isinstance(r, dict) and r.get("ok"))
                if not ok and info.get("port") and info.get("token"):
                    _open_window("http://127.0.0.1:%d/?t=%s" % (int(info["port"]), info["token"]))
                return 0

    try:
        os.makedirs(LOG_DIR, exist_ok=True)
    except Exception:
        pass
    pruned_logs = _prune_logs(12)
    stamp = time.strftime("%Y%m%d_%H%M%S")
    JOURNAL = Journal(os.path.join(LOG_DIR, "log_%s.txt" % stamp))
    if pruned_logs:
        log_info("已清理 %d 份旧日志（只保留最近 12 份）" % pruned_logs)
    CTX["token"] = _uuid_token(18)
    CTX["started"] = time.time()

    try:
        server = Server(("127.0.0.1", args.port), Handler)
    except Exception as exc:
        _fatal("无法启动本地服务（127.0.0.1）：\n%s" % exc)
        return 1
    SERVER_REF[0] = server
    CTX["port"] = server.server_address[1]
    url = "http://127.0.0.1:%d/?t=%s" % (CTX["port"], CTX["token"])
    _write_session(CTX["port"], CTX["token"])
    log_info("%s %s 启动；数据目录 %s；日志 %s" % (APP_NAME, VERSION, WORK_DIR, JOURNAL.path))
    try:
        _tpl = _ui_template()
        log_info("界面模板已加载（来源：%s，%d 字符）" % (UI_CACHE.get("source") or "disk", len(_tpl)))
    except Exception as exc:
        log_err("界面模板预加载失败：%s" % exc)

    tray_icon = None
    if not args.no_tray:
        tray_icon = _build_tray()
    if tray_icon is not None:
        TRAY["icon"] = tray_icon
        TRAY["normal"] = _tray_image(False)
        TRAY["alert"] = _tray_image(True)
        TRAY["alert_state"] = False

    if not (args.no_browser or args.minimized or args.no_open):
        threading.Timer(0.35, lambda: _open_window(url)).start()

    try:
        if tray_icon is not None:
            srv_thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.3}, daemon=True)
            srv_thread.start()
            TRAY["running"] = True
            tray_icon.run()  # 主线程消息循环；request_quit 调 icon.stop 后返回
            QUIT_EVENT.set()
            try:
                server.shutdown()
            except Exception:
                pass
        else:
            server.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        pass
    finally:
        try:
            log_info("正在退出：关闭界面、托盘与本地服务")
        except Exception:
            pass
        _close_window()
        try:
            if TRAY.get("icon") is not None:
                TRAY["icon"].stop()
        except Exception:
            pass
        try:
            server.server_close()
        except Exception:
            pass
        _remove_session()
        try:
            if SINGLE_MUTEX[0]:
                ctypes.windll.kernel32.ReleaseMutex(SINGLE_MUTEX[0])
                ctypes.windll.kernel32.CloseHandle(SINGLE_MUTEX[0])
                SINGLE_MUTEX[0] = None
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except Exception as exc:  # 启动阶段异常给用户一个弹窗，不要静默消失
        _fatal("启动失败：\n%s\n\n%s" % (exc, traceback.format_exc()[-600:]))
        sys.exit(1)
