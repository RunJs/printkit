# -*- coding: utf-8 -*-
"""
打印急救箱 PrintKit —— 应急包（PRINT-KIT）内嵌文件。
所有 .bat / .reg / .txt 导出时一律转成 GBK + CRLF（中文 Windows 的 cmd 默认按 GBK 解析）。
内容取自现场沉淀的 4 个批处理 + 1 个注册表文件，并补齐 LPD 启用脚本与操作卡。
"""

FIREWALL_NOTE = "防火墙放行 445 / 515 / 631 / 9100 由 02_Win客户端 脚本与本工具箱负责"

KIT_FILES = {}

KIT_FILES["00_先看我.txt"] = """PRINT-KIT 打印急救包 · 先看我
==================================================

【三步决策树】
  1) 主机是 Win，客户端也是 Win
     -> 02_Win客户端\\加共享打印机.bat
  2) 主机是 Win，客户端是 Linux（UOS / 麒麟 / Deepin / Ubuntu）
     -> 主机先双击 01_主机端修复\\开启LPD和共享.reg 并重启打印服务
     -> 再跑 01_主机端修复\\启用LPD服务.bat
     -> Linux 按 03_Linux客户端\\打印管理器操作卡.txt 走 lpd://主机IP/共享名
  3) SMB 怎么都连不上 / HP 跨系统打不出
     -> 全部改走 9100 或 IPP，绕开共享
     -> 客户端用 02_Win客户端\\加9100端口打印机.bat
  4) 主机是 Linux（统信 UOS / 麒麟等），客户端是 Windows，且对方只有 631 开着
     -> 用本程序：Windows 客户端 -> 方式 C（Linux 共享 / IPP），自动列队列、一键连
     -> 没有本程序时看 02_Win客户端\\连Linux共享打印机说明.txt（免装厂商驱动）

【三条铁律】
  - 所有 .bat 都要右键「以管理员身份运行」
  - 共享名不要带空格，中文共享名建议先在 Windows 改成英文/数字
  - 主机 IP 在路由器做 IP-MAC 绑定，否则重启后客户端全掉线

【注册表警告】
  开启LPD和共享.reg 会降低 SMB 安全等级：关闭 SMB 签名强制、允许不安全的来宾访问、
  放宽 Point and Print 驱动安装限制。只在内网、客户自己的办公环境使用；
  涉密或公网环境不要导入。

【目录结构】
PRINT-KIT/
├── 00_先看我.txt                   本文件
├── 01_主机端修复/
│   ├── 一键清队列+重启服务.bat
│   ├── 固定端口9100.bat
│   ├── 启用LPD服务.bat
│   └── 开启LPD和共享.reg
├── 02_Win客户端/
│   ├── 加共享打印机.bat
│   ├── 加9100端口打印机.bat
│   └── 连Linux共享打印机说明.txt
├── 03_Linux客户端/
│   └── 打印管理器操作卡.txt
├── 04_离线驱动/                    放各品牌官网下载的驱动包
└── 05_工具/                        放绿色版小工具（可选）
"""

KIT_FILES["01_主机端修复/一键清队列+重启服务.bat"] = """@echo off
chcp 936 >nul
title 打印急救 - 清空队列并重启打印服务
color 0A

net session >nul 2>&1
if errorlevel 1 (
    echo [错误] 需要管理员权限！
    echo 请右键本文件 -^> "以管理员身份运行"
    echo.
    pause
    exit /b 1
)

echo ==========================================
echo   清空打印队列 + 重启 Print Spooler
echo ==========================================
echo.

echo [1/4] 正在停止打印服务...
net stop spooler >nul 2>&1
if errorlevel 1 (
    echo      服务未运行或停止失败，继续执行。
) else (
    echo      已停止。
)

echo [2/4] 正在清理残留打印任务...
del /Q /F /S "%windir%\\System32\\spool\\PRINTERS\\*.*" >nul 2>&1
echo      已清理。

echo [3/4] 正在启动打印服务...
net start spooler >nul 2>&1
if errorlevel 1 (
    echo      [失败] 请手动打开 services.msc 检查 Print Spooler
) else (
    echo      已启动。
)

echo [4/4] 完成。
echo.
echo ------------------------------------------
echo 如果仍然打不出来，请检查：
echo   1. 打印机是否开机、网线/WiFi 是否正常
echo   2. 客户端端口是否变成了 \\\\主机\\共享名（应改为 IP 端口）
echo   3. 主机 IP 是否变化（建议做 IP-MAC 绑定）
echo ------------------------------------------
echo.
pause
"""

KIT_FILES["01_主机端修复/固定端口9100.bat"] = """@echo off
chcp 936 >nul
title 创建标准 TCP/IP 打印端口 (RAW 9100)
color 0B

net session >nul 2>&1
if errorlevel 1 (
    echo [错误] 需要管理员权限！请右键"以管理员身份运行"
    pause
    exit /b 1
)

set "PRNPORT=%windir%\\System32\\Printing_Admin_Scripts\\zh-CN\\prnport.vbs"
if not exist "%PRNPORT%" set "PRNPORT=%windir%\\System32\\Printing_Admin_Scripts\\en-US\\prnport.vbs"
if not exist "%PRNPORT%" (
    echo [错误] 找不到 prnport.vbs，系统可能精简过组件。
    echo        请手动到"打印机属性 - 端口 - 添加端口"里创建。
    pause
    exit /b 1
)

echo ==========================================
echo   创建 RAW 9100 打印端口
echo ==========================================
echo.
echo 提示：填打印机自身的 IP，或填挂着 USB 打印机的那台主机的 IP
echo.
set "IP="
set /p IP=请输入 IP 地址（例如 192.168.1.200）:

if "%IP%"=="" (
    echo [错误] IP 不能为空。
    pause
    exit /b 1
)

echo.
echo 正在创建端口 IP_%IP% ...

cscript //nologo "%PRNPORT%" -d -r "IP_%IP%" >nul 2>&1
cscript //nologo "%PRNPORT%" -a -r "IP_%IP%" -h %IP% -o raw -n 9100

if errorlevel 1 (
    echo.
    echo [失败] 端口创建失败，常见原因：
    echo   1. 该端口已被某台打印机占用（先删旧打印机）
    echo   2. IP 格式不对
    echo   3. 权限不足
) else (
    echo.
    echo [成功] 端口 "IP_%IP%" 已创建（RAW / 9100）
    echo.
    echo 下一步：控制面板 - 设备和打印机 - 添加打印机
    echo         选择"添加本地打印机"- 使用现有端口 - 选 IP_%IP%
    echo         驱动选厂商已安装的那个，不要选"通用"
)

echo.
echo ------------------------------------------
echo 顺带放行防火墙（445 / 515 / 631 / 9100）...
netsh advfirewall firewall add rule name="PrintKit-TCP9100" dir=in action=allow protocol=TCP localport=9100 >nul 2>&1
netsh advfirewall firewall add rule name="PrintKit-SMB445" dir=in action=allow protocol=TCP localport=445 >nul 2>&1
netsh advfirewall firewall add rule name="PrintKit-LPD515" dir=in action=allow protocol=TCP localport=515 >nul 2>&1
netsh advfirewall firewall add rule name="PrintKit-IPP631" dir=in action=allow protocol=TCP localport=631 >nul 2>&1
echo 防火墙规则已添加（PrintKit-*）。
echo ------------------------------------------
echo.
pause
"""

KIT_FILES["01_主机端修复/启用LPD服务.bat"] = """@echo off
chcp 936 >nul
title 打印急救 - 启用 LPD 打印服务
color 0B

net session >nul 2>&1
if errorlevel 1 (
    echo [错误] 需要管理员权限！请右键"以管理员身份运行"
    pause
    exit /b 1
)

echo ==========================================
echo   启用 LPD 打印服务（Print-Services-For-Unix）
echo ==========================================
echo.
echo 用途：让 Linux（UOS / 麒麟 / Deepin / Ubuntu）通过 lpd://主机IP/共享名 连接本机共享打印机
echo 正在启用，约需 30-60 秒，请稍候...
echo.

dism /online /enable-feature /featurename:Print-Services-For-Unix /all /norestart

echo.
echo ------------------------------------------
echo 完成。若提示需要重启，请重启主机后再试。
echo 提示：启用后回到 01_主机端修复\\一键清队列+重启服务.bat 重启一次打印服务。
echo ------------------------------------------
echo.
pause
"""

KIT_FILES["01_主机端修复/开启LPD和共享.reg"] = """Windows Registry Editor Version 5.00

; ==================================================
; PrintKit - 打印共享兼容性修复
; 适用：Win10/11 连不上 Win7/11 共享打印机
; 典型症状：0x0000011b / 0x00000709 / 拒绝访问
; 风险：降低 SMB 安全等级，仅限内网使用
; ==================================================

; 【1】修复 0x0000011b：关闭打印 RPC 隐私认证
[HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\Print]
"RpcAuthnLevelPrivacyEnabled"=dword:00000000

; 【2】服务端不强制 SMB 签名（Win11 24H2 默认强制）
[HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services\\LanmanServer\\Parameters]
"RequireSecuritySignature"=dword:00000000

; 【3】客户端不强制 SMB 签名
[HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services\\LanmanWorkstation\\Parameters]
"RequireSecuritySignature"=dword:00000000

; 【4】允许不安全的来宾身份验证（连 Win7 老机器必需）
[HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Services\\LanmanServer\\Parameters]
"AllowInsecureGuestAuth"=dword:00000001

; 【5】放宽 Point and Print：允许非管理员安装打印驱动
[HKEY_LOCAL_MACHINE\\SOFTWARE\\Policies\\Microsoft\\Windows NT\\Printers\\PointAndPrint]
"RestrictDriverInstallationToAdministrators"=dword:00000000

; 【6】允许向指定服务器自动下发驱动（配合第5条）
[HKEY_LOCAL_MACHINE\\SOFTWARE\\Policies\\Microsoft\\Windows NT\\Printers\\PointAndPrint]
"Restricted"=dword:00000000
"TrustedServers"=dword:00000000
"""

KIT_FILES["02_Win客户端/加共享打印机.bat"] = """@echo off
chcp 936 >nul
title 添加共享打印机 (SMB)
color 0E

echo ==========================================
echo   通过共享名连接打印机
echo ==========================================
echo.
echo 注意：共享名不能带空格，主机必须已共享该打印机
echo.

set "HOST="
set "NAME="
set /p HOST=请输入主机 IP 或计算机名:
set /p NAME=请输入共享名（不含空格）:

if "%HOST%"=="" goto :empty
if "%NAME%"=="" goto :empty

echo.
echo 正在连接 \\\\%HOST%\\%NAME% ...
echo （如果弹出账号密码框，输入主机的用户名和密码）
echo.

rundll32 printui.dll,PrintUIEntry /in /n "\\\\%HOST%\\%NAME%"

if errorlevel 1 (
    echo.
    echo [失败] 连接不成功，按下面顺序排查：
    echo.
    echo   1. 报 0x00000709 / 0x0000011b
    echo      -^> 主机上双击运行 01_主机端修复\\开启LPD和共享.reg
    echo      -^> 主机重启 Print Spooler
    echo   2. 报"拒绝访问"
    echo      -^> 打开"凭据管理器"- Windows 凭据 - 添加
    echo         地址填 %HOST%，用户名密码填主机账号
    echo   3. 报"找不到网络路径"
    echo      -^> ping %HOST% 通不通？主机防火墙 445 放行了吗？
    echo   4. 连上了但打不出来
    echo      -^> 别折腾了，改用 02_Win客户端\\加9100端口打印机.bat
) else (
    echo.
    echo [成功] 打印机已添加。
)

echo.
pause
exit /b 0

:empty
echo.
echo [错误] 主机地址和共享名都不能为空。
pause
exit /b 1
"""

KIT_FILES["02_Win客户端/加9100端口打印机.bat"] = """@echo off
chcp 936 >nul
title 添加 IP 打印机 (RAW 9100)
color 0B

net session >nul 2>&1
if errorlevel 1 (
    echo [错误] 需要管理员权限！请右键"以管理员身份运行"
    pause
    exit /b 1
)

set "PRNPORT=%windir%\\System32\\Printing_Admin_Scripts\\zh-CN\\prnport.vbs"
if not exist "%PRNPORT%" set "PRNPORT=%windir%\\System32\\Printing_Admin_Scripts\\en-US\\prnport.vbs"

echo ==========================================
echo   添加 IP 打印机（RAW 9100，不走共享）
echo ==========================================
echo.
echo 适用于：打印机自带网口/WiFi，或主机已建好 9100 端口
echo.
set "IP="
set /p IP=请输入打印机 IP:

if "%IP%"=="" (
    echo [错误] IP 不能为空。
    pause
    exit /b 1
)

echo.
echo [1/2] 测试连通性...
ping -n 2 %IP% >nul 2>&1
if errorlevel 1 (
    echo      [警告] ping 不通，检查网线/WiFi/子网。仍将继续创建端口。
) else (
    echo      网络可达。
)

echo [2/2] 创建端口 IP_%IP% ...
if exist "%PRNPORT%" (
    cscript //nologo "%PRNPORT%" -d -r "IP_%IP%" >nul 2>&1
    cscript //nologo "%PRNPORT%" -a -r "IP_%IP%" -h %IP% -o raw -n 9100
    if errorlevel 1 (
        echo      [失败] 端口创建失败，可能已被占用。
    ) else (
        echo      端口已创建。
    )
) else (
    echo      [跳过] 找不到 prnport.vbs，请手动添加端口。
)

echo.
echo ------------------------------------------
echo 接下来手动完成最后一步（约 30 秒）：
echo.
echo   控制面板 - 设备和打印机 - 添加打印机
echo   - 我需要的打印机不在列表中
echo   - 通过手动设置添加本地打印机
echo   - 使用现有端口：选 IP_%IP%
echo   - 驱动：选厂商已装好的型号，不要选"通用"
echo.
echo 老 HP（1020/1027 等）跨系统打不出时，
echo 驱动请选 "HP Universal Printing PCL 5" 或 PCL 6。
echo ------------------------------------------
echo.
pause
"""

KIT_FILES["02_Win客户端/连Linux共享打印机说明.txt"] = """【Windows 连接 Linux（统信 UOS / 麒麟 / Deepin / Ubuntu）共享的打印机】

先看现象：对方 Linux 只开 631（IPP / CUPS），445、515、9100 都不通——这是正常的，
不要再去修 SMB 共享或 9100 直连。Windows 端也不需要装佳能 / 惠普 / 奔图驱动。

一、有本程序（打印急救箱 exe）时，最省事：
  1. 打开本程序 -> 专业模式 -> Windows 客户端 -> 方式 C：Linux 共享（IPP / CUPS）
  2. 填对方 Linux 的 IP -> 查找共享打印机 -> 列表里点要连接的那台 -> 确认
  3. 连好后点「打印一张测试页」；平时打印选「UOS共享-队列名」
  （简易向导：点「连其他电脑的打印机」填 IP，也会自动列出 Linux 共享的打印机。）

二、没有本程序时，手动备用（需要管理员 PowerShell）：
  1. 先在浏览器打开 http://Linux的IP:631/printers/
     确认能看到共享队列名（例如 Canon-LBP3000），且队列状态是 Shared / Accepting Jobs。
  2. 以管理员身份打开 PowerShell，按实际 IP 和队列名执行：

       $url = "http://Linux的IP:631/printers/队列名"
       try { Add-Printer -ConnectionName $url -ErrorAction Stop } catch { }
       Get-PrinterPort | Where-Object { $_.Name -eq $url }

     说明：第 2 行报错没关系，它是在让 Windows 建立 Internet 端口；
           第 3 行能看到 http://... 的 Internet Port 才算成功。
     如果第 3 行没有，再执行一次第 2 行（Windows 首次会试探性连接一次）。

       Add-Printer -Name "UOS共享-队列名" -DriverName "Microsoft IPP Class Driver" -PortName $url

  3. 控制面板 -> 设备和打印机 -> 找到「UOS共享-队列名」-> 右键「打印机属性」
     -> 「打印测试页」。能出纸即完成。
  4. 不想用了：删除这台打印机即可，它占用的 Internet 端口会一起消失。

三、原理（为什么这样能行）：
  Linux 的共享打印机由 CUPS 提供 IPP 服务（631 端口），Windows 用系统自带的
  Microsoft IPP Class Driver 把文档发给 CUPS，再由 Linux 端已经装好的
  Canon CAPT / 奔图等过滤驱动转换成打印机语言——所以 Windows 端不用装厂商驱动。

四、连不上时排查：
  - 浏览器打不开 http://Linux的IP:631/printers/ -> 对方没开机 / 不在同一网络 / CUPS 没运行
  - 能打开但队列标着「未共享 / 暂停 / 拒绝任务」-> 让对方在 Linux 打印管理器里恢复共享
  - 弹出要账号密码 -> 对方 CUPS 开了认证，让对方在打印共享设置里关掉认证
  - 本机没有 Microsoft IPP Class Driver（很老的 Windows）-> 先装厂商 Windows 驱动，
    在最后一步把 -DriverName 换成该驱动名称
"""

KIT_FILES["03_Linux客户端/打印管理器操作卡.txt"] = """【Linux 连接 Windows 共享打印机（UOS / 麒麟 / Deepin / Ubuntu）】

前提：Windows 主机已导入 开启LPD和共享.reg，并已启用 LPD 服务

步骤：
1. 开始菜单 -> 打印管理器 -> 添加打印机 -> 查找地址
2. 输入 URI（三选一，从上往下试）：
   lpd://主机IP/共享名
   ipp://主机IP:631/printers/共享名
   socket://主机IP:9100
3. 共享名不能带空格，中文共享名建议先在 Windows 改成英文
4. 驱动：
   - 列表里有对应型号 -> 直接选
   - 没有 -> 装 04_离线驱动 里的 deb 包，再回来选
   - 还不行 -> 选 Generic PostScript / PCL6 通用驱动
5. 打一张测试页。打得出来但乱码 -> 换 PCL6；完全没反应 -> 换 socket://9100

【命令行备用（终端里执行）】
  查看本机可用驱动：
    lpinfo -m | grep -i -E "hp|pantum|brother"
  添加队列：
    lpadmin -p HP1020 -v lpd://主机IP/共享名 -E
    lpadmin -P /path/to/驱动.ppd -p HP1020 -v socket://主机IP:9100 -E
  启用并设为默认：
    cupsenable HP1020 && lpadmin -d HP1020
  打印测试页：
    lp -d HP1020 /usr/share/cups/data/testprint

【常见坑】
- HP 老机型（1020/1027）走 SMB 能连上但打不出 -> 必须走 9100 或 IPP
- 奔图 -> pantum.cn 下国产系统专用 deb
- 兄弟 -> brother.cn/project/DomesticOS 下 deb
- 连不上先确认 Windows 主机已启用 LPD 服务，并且 515 端口放行
"""

KIT_FILES["04_离线驱动/放这里.txt"] = """把各品牌官网下载的离线驱动放在这里，按品牌建子文件夹，例如：

04_离线驱动/
├── HP/          1020 / 1027 / M403 / M426 等（Windows .inf / Linux .deb）
├── Pantum/      P1020 / P2200 / M6500 系列
├── Brother/     MFC-7480D / DCP-1618W 等
└── Generic/     HP Universal PCL5/PCL6、Generic PostScript

注意：厂商驱动有版权，本工具箱不内置任何厂商驱动。
Windows 的 .inf 驱动也可以放进工具箱旁边的 drivers 文件夹，
在「驱动仓库」页里扫描并一键安装。
"""

KIT_FILES["05_工具/放这里.txt"] = """放绿色版小工具（可选），例如打印机清理工具、驱动扫描工具。

提醒：这类工具只能当应急，不要当主方案。
跨系统（尤其是 UOS / 麒麟等 Linux 桌面）它救不了，SMB 认证问题也绕不开；
主力永远是 01/02 里的脚本 + 9100 / IPP 思路。
"""


def gbk_crlf(text):
    """GBK + CRLF 字节串；不可编码字符直接报错，避免导出后乱码。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\n", "\r\n")
    return text.encode("gbk")


if __name__ == "__main__":
    # 自检：每个文件都能按 GBK 编码，且 .reg 首行正确、无 BOM
    for rel, body in KIT_FILES.items():
        data = gbk_crlf(body)
        assert not data.startswith(b"\xef\xbb\xbf"), rel
        if rel.endswith(".reg"):
            assert data.startswith(b"Windows Registry Editor Version 5.00\r\n"), rel
        print("OK", rel, len(data), "bytes")
