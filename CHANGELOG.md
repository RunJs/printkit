# 迭代更新记录（CHANGELOG）

> 项目：打印急救箱 · PrintKit
> 记录规则：每个版本写清「改了什么 / 为什么改 / 验证到哪一步 / 还没验证什么 / 升级注意」，方便后来人接手。
> 日期均为本地日期（UTC+8）。

---

## v1.3.0-beta.20 — 2026-12-31

**主题：最后两处外观小修——首页二/三级标题拉开差距、彩蛋里「已改名」说清楚；本版把 beta.17–beta.20 一并推上 GitHub。**

### 本轮改动

1. **简易首页标题层级**（按批注）：一级状态主卡 23px 不动；二级（两张入口卡标题）17→19px、副标题 13.5px 不变；三级统一 15px——「打印卡住 / 队列有任务？」15.5→15、「还是不行？打开错误速查」16→15，两者副标题统一 13px；层级差 23 / 19 / 15 拉开。
2. **彩蛋「① 名字只有 IP 的打印机 → 改成「型号 (IP)」」提示改清楚**（按批注：此前“没有名字只有 IP 的打印机，这项不用动”让人看糊涂）：
   - 有候选 → 列出对照 + 「改成『型号 (IP)』」按钮；
   - 名字已带「(IP)」后缀（已改过名）→ 绿色提示「✓ 您已改名：「…」已带型号，无需再改。」（`.candy-ok`）；
   - 其它情况 → 「本机打印机名字都带型号，无需修改。」
3. 版本号三处升至 `1.3.0-beta.20`；本版合并推送 beta.17–beta.20（含专业模式折叠彩蛋、设备元数据包对齐、彩蛋归位），GitHub Pre-release `v1.3.0-beta.20`。

### 验证

- 无头 Edge：首页二级标题 19px、三级两处 15px；彩蛋①本机显示绿色「✓ 您已改名：…」；`selfcheck` 12/12；冻结测试版 exe 与正式版打包通过。

---

## v1.3.0-beta.19 — 2026-12-31

**主题：改名 / 换图标降级为「小彩蛋」——撤出简易首页与体检报告，收进专业模式总览页底部一个默认折叠的「打印机整理」小盒子。**

### 本轮改动

1. 简易模式首页删除 `#wzTidy` 改名卡片（HTML、`.wz-tidy` 样式、`wzTidyRender/wzTidyRun`、`#wzTidyBtn` 绑定、`wzRenderHome` 调用、检测失败分支的隐藏逻辑）；首页回到「状态主卡 → 两个入口 → 清队列 → 错误速查」。
2. 专业模式「总览体检」的打印机表恢复 5 列（名称 / 驱动 / 端口 / 状态 / 共享），撤掉 beta.17 加的「厂商图标」列与说明；体检报告保持纯体检。
3. 专业模式总览页底部新增默认折叠的 `<details id="candyBox">`「打印机整理（小彩蛋：改型号名 · 换厂商图标）」：展开时才调用 `detect` 渲染——① 名字只有 IP 的打印机 → 「改成『型号 (IP)』」；② 每台真实打印机 → 「换上厂商图标」。附说明：小彩蛋只影响外观不影响打印、可在修改记录还原；厂商图标为实验功能，部分系统/驱动下可能不显示，不生效无需理会。
4. 后端不变（`api_tidy_printer_names`、`api_apply_printer_icon`、`detect.tidy` 均保留）。**用户实测反馈**：控制面板奔图图标仍为系统默认图标（元数据包已安装、DMRC 已缓存、`DeviceInfo.ico` 已生成，但图标未变）→ 标注为实验性，不强制。
5. 版本号三处升至 `1.3.0-beta.19`；文档同步（README / 产品需求 / 开发手册 D39）。

### 验证

- 无头 Edge：简易首页无 `#wzTidy`、无改名卡片；专业模式总览打印机表无「厂商图标」列，底部出现折叠 `#candyBox`；展开后调用 detect 渲染「①名称整理 / ②厂商图标」两节（本机：无纯 IP 名打印机 →「这项不用动」；两台真实打印机各一个「换上厂商图标」）；点厂商图标按钮返回「已经装过/需要管理员权限」提示正常。
- `selfcheck` 12/12；beta.19 本地打包（未推 GitHub）。

---

## v1.3.0-beta.18 — 2026-12-31

**主题：设备元数据包按系统自带真实包对齐（`PackageStructure` 指向 `DeviceInformation` / `WindowsInformation` 目录），并记录真机实测结果。**

### 本轮改动

1. 解包对照系统自带的真实元数据包（`DeviceMetadataStore\en-US\63921eef-…devicemetadata-ms`，Brother 打印机包，以及另一份 Microsoft 包）后修正 `_build_device_metadata_package`：
   - `PackageStructure` 的 DeviceInfo / WindowsInfo 条目值改为目录名 `DeviceInformation` / `WindowsInformation`（beta.17 写的是文件路径，虽能被系统接受，但与系统包写法不一致）；
   - 去掉 `xmlns:v2` 与 `<v2:MultipleLocale>`（系统真实包没有该元素，schema 里也是可选）；
   - XML 声明改为 `<?xml version="1.0" encoding="utf-8" standalone="yes"?>`。
2. 其余同 beta.17（专业模式 → 总览体检 → 打印机表「厂商图标」列 → 换上厂商图标；系统通用驱动/找不到厂商图标明说不动；台账 `device_metadata` 可还原）。
3. 版本号三处升至 `1.3.0-beta.18`；文档同步（README / 产品需求 / 开发手册 D38）。

### 实测记录（beta.17 打包版，用户本机管理员权限实测）

- 20:51:47 安装成功：`C:\ProgramData\Microsoft\Windows\DeviceMetadataStore\zh-CN\f585d45a-….devicemetadata-ms`（6419 字节），台账 id=17 `device_metadata`。
- 20:52:07 Windows DMRC 自动解析并生成缓存：`C:\ProgramData\Microsoft\Windows\DeviceMetadataCache\dmrccache\zh-cn\f585d45a-…\DeviceInformation\DeviceInfo.ico`（4286 字节，与厂商图标一致）+ `DeviceInfo.xml`、`PackageInfo.xml`、`WindowsInfo.xml` → 说明**本地未签名元数据包在本机 Win10 22H2 被系统接受**（无需 test signing）。
- beta.18 只调整包结构与版本号，功能与 beta.17 相同；因 beta.17 exe 正在运行被占用，beta.18 另起文件名打包。

### 验证

- beta.18 生成的包用 `expand.exe` 解包核对：`PackageStructure` 值为 `DeviceInformation` / `WindowsInformation`，全部 XML 可解析。
- 冻结测试版 exe：页面 200；`apply_printer_icon` 对已装打印机的提示为「这台打印机已经装过厂商图标了」；`selfcheck` 12/12。

---

## v1.3.0-beta.17 — 2026-12-31

**主题：让控制面板「设备和打印机」显示厂商图标——从厂商驱动/软件里取图标，做成 Windows 设备元数据包（`.devicemetadata-ms`）装进本机设备元数据存储。**

### 本轮改动

1. **新增「换上厂商图标」**（`api_apply_printer_icon`，专业模式 → 总览体检 → 「能出纸的打印机」表格新增「厂商图标」列，每台真实打印机一个按钮；虚拟打印机不显示）：
   - 读 `HKLM\SYSTEM\CurrentControlSet\Enum\SWD\PRINTENUM\<GUID>` 找到队列对应 PnP 设备的 **硬件 ID**（`PRINTENUM\PantumP3300DN_series62F2`、`usbprint\pantump3300dn_series62f2` 等；跳过通用的 `PRINTENUM\LocalPrintQueue`）；
   - **找厂商图标**（纯标准库）：按驱动名里的型号/品牌关键字，在厂商程序目录（Program Files 下品牌/型号目录）、DriverStore `FileRepository` 对应目录、`spool\drivers\x64\3` 里找 `.ico` 或 PE 文件（exe/dll）的 `RT_GROUP_ICON` 资源；解析 PE 资源取图标组，选尺寸最大的一个（本机奔图 P3300DN 取自 `pt3300sd.exe` 的 32×32 厂商图标）；系统自带驱动（Microsoft IPP Class Driver 等）或找不到图标的 → 明确提示、不改动；
   - **生成设备元数据包**：`PackageInfo.xml`（`DOID:` 前缀的 HardwareIDList、Locale=当前用户区域如 zh-CN、LastModifiedDate、PackageStructure 指向 `DeviceInformation` / `WindowsInformation` 目录）+ `DeviceInfo.xml`（`PrintFax.Printer`、ModelName、Manufacturer、`DeviceIconFile=DeviceInfo.ico`）+ `DeviceInfo.ico` + `WindowsInfo.xml`（按系统自带的真实打印机元数据包 `63921eef-…devicemetadata-ms`（Brother）逐项核对过写法，去掉了非必要的 v2 元素），用纯 Python 写成不压缩 CAB（`_write_cab`，由 `expand.exe` 解包核对结构与内容）；
   - **安装**：复制到 `C:\ProgramData\Microsoft\Windows\DeviceMetadataStore\<locale>\<GUID>.devicemetadata-ms`（需要管理员；权限不足时明确提示重新以管理员身份打开）；关闭再打开「设备和打印机」/F5 后生效；
   - **可还原**：记入台账 `device_metadata`（printer / path / guid / locale），在「修改记录」点还原即删除该包（图标恢复系统默认）；已装过（台账记录且文件还在）再次点击提示「已经装过」，不重复安装。
2. 版本号三处升至 `1.3.0-beta.17`；文档同步（README / 产品需求 / 开发手册 D37）。

### 验证

- 本机（非管理员会话）验证到：`_printqueue_devices()` 识别出 `奔图 P3300DN (192.168.120.241)` 的 3 个专属硬件 ID；`_vendor_icon_for_printer()` 命中厂商图标（`pt3300sd.exe`，32×32）；`_build_device_metadata_package()` 生成的 `.devicemetadata-ms` 用 `expand.exe` 解包为 `PackageInfo.xml` / `DeviceInformation\DeviceInfo.xml` / `DeviceInformation\DeviceInfo.ico` / `WindowsInformation\WindowsInfo.xml`，XML 结构核对无误。
- **未验证**：本会话无管理员权限，写不进 `DeviceMetadataStore`，所以「控制面板图标真的变成厂商图标」这一步要由管理员 exe 实测确认；若 Windows 10 22H2 对本地未签名元数据包不显示图标，再改用 `DEVPKEY_DrvPkg_Icon` 设备属性方案。

---

## v1.3.0-beta.16 — 2026-12-31

**主题：帮所有用户把「名字只有 IP」的打印机一键改成「型号 (IP)」——多台同型号也分得清；新增打印机默认就用这个名字。**

### 本轮改动

1. **一键改名「型号 (IP)」**（`api_tidy_printer_names` + `RENAME_PRINTER_PS`）：
   - 自动找出名字里只有 IPv4 的打印机：`网络打印机 192.168.1.20`、`IP_192.168.1.20`、`192.168.1.20`、`网络打印机 192.168.1.20 (2)` 等；
   - 从驱动名提炼品牌 + 型号（`Pantum P3300DN Series PCL6` → `奔图 P3300DN`；`HP LaserJet 1020` → `惠普 LaserJet 1020`；`Brother HL-2250DN series` → `兄弟 HL-2250DN`），新名 `奔图 P3300DN (192.168.120.241)`；
   - 驱动太通用（Microsoft IPP Class Driver / Print to PDF 等）认不出型号的跳过；用户自己起的名字（如「财务部」）不动；新名已被占用的跳过，不覆盖；
   - 改名后同步默认打印机注册表 `HKCU\...\Windows\Device` 里的旧名（`LegacyDefaultPrinterMode=1` 时 `Rename-Printer` 不会自动改）；每条记入台账 `printer_rename`，可在「修改记录」里改回原名。
2. **首页条件卡片**：`api_detect` 返回 `tidy` 候选（`_tidy_candidates`）；只有存在「名字只有 IP」的打印机时，首页才显示琥珀边卡片 `#wzTidy`：「有 N 台打印机名字只有 IP，认不出是哪台」+ 改名前后对照 + 按钮「改成『型号 (IP)』→」；没有就隐藏。
3. **新增 IP 打印机默认用「型号 (IP)」**：`api_add_ip_printer` 收到空名或自动名（`IP_<ip>` / `网络打印机 <ip>`）时，改用驱动提炼的 `型号 (IP)`；用户自填名字保持不动（简易模式「连其他电脑的打印机」与专业模式「IP 直连」都受益）。
4. 版本号三处升至 `1.3.0-beta.16`；文档同步（README / 产品需求 / 开发手册 D36）。
5. **现场**：本机打印机名最终为 `奔图 P3300DN (192.168.120.241)`（型号 + 括号 IP，括号 IP 用于区分同型号；驱动 `Pantum P3300DN Series PCL6`、端口 `192.168.120.241:9100` 不变，默认打印机已同步）。

### 验证

- 单测 `_tidy_candidates`：`网络打印机 IP` / `IP_IP` / 裸 IP / 带 `(2)` 后缀 / 用户自命名 / 虚拟打印机 / 通用驱动 / 新名冲突 等 10 组通过；
- 真实 PowerShell：本机将 `网络打印机 192.168.120.241` 按新脚本改名为 `奔图 P3300DN (192.168.120.241)`，`Device` 同步、`api_detect` 复核 `isDefault=true`；
- 无头 Edge：有候选时首页显示改名卡片与前后对照、按钮文案正确；无候选（改名完成后）卡片隐藏；
- `selfcheck` 12/12。

---

## v1.3.0-beta.15 — 2026-12-31

**主题：首页视觉层级重排——把「自动检查结果」并进唯一的一级状态卡、去掉重复；状态卡直接显示打印机名与型号。**

### 本轮改动

1. **删掉独立的「自动检查结果」状态条**（原 `#wzHomeState.wz-statebar`，页面标题下的小字绿/红条），并入第一张主卡 `#wzHomePrimary`：卡内顶部状态行 + 左侧状态圆标（正常绿 ✓ / 警告或错误红/琥珀 !）。不再出现「小字绿条说一遍正常、大卡又说一遍正常」的重复。
2. **主卡成为唯一一级状态卡**：正常时大字显示打印机名（现场为 `奔图 P3300DN`）、下一行显示 `型号：Pantum P3300DN Series PCL6`（取自带 `driver` 字段）、提示「点这里打一张测试页，或重新检查」；异常时状态行显示 `自动检查结果：<title>`、大字显示 `homeTitle`；点卡仍进本机修复页（逻辑不变）。
3. **两个入口卡降权**：去掉 1/2/3 序号圆（序号让三张卡看起来同级、像步骤）；标题 18→17px、副标题 14→13.5px、内边距收紧；主卡保留状态圆标 + 左侧状态色边与 23px 标题。
4. **速修卡改横排紧凑**：「打印卡住 / 队列有任务？」文字在左、`清空队列 + 重启打印服务 →` 按钮在右（窄屏自动换行），高度减小，不再与入口卡争视觉重量。
5. 错误速查入口副标题精简为「按现象或错误码查，点进去自动展开对应条目」。
6. 版本号三处升至 `1.3.0-beta.15`；文档同步（README / 产品需求 / 开发手册 D35）。

### 验证

- 无头 Edge：主卡内含状态行 + 打印机名 + 型号 + 提示，页面无独立 `.wz-statebar`；点击主卡进 `wz-local`；模拟异常（服务停）显示红色 `!` 圆标 + 状态行 + 大标题 + 提示；非管理员警告仍显示。
- `selfcheck` 12/12。

### 现场同步（不属于仓库产物）

- 本机默认打印机队列 `网络打印机 192.168.120.241` 已用 `Rename-Printer` 改名为 `奔图 P3300DN`（驱动 `Pantum P3300DN Series PCL6`、端口 `192.168.120.241:9100` 不变），并把 `HKCU\Software\Microsoft\Windows NT\CurrentVersion\Windows\Device` 同步为新名字；`api_detect` 复核 `isDefault=true`、状态正常。
- 本机未发现 USB 打印机设备（无 USBPRINT / 无 USB 打印机端口），奔图现为网线连接的 TCP/IP 9100 队列；要走 USB 需把 USB 线插到本机（P3300DN 支持高速 USB 2.0 + 以太网）。
- 最终名字统一为 `奔图 P3300DN`（不带 IP，控制面板、打印对话框、PrintKit 均显示型号名）；同步 WPS PDF 设置里记住的旧名（`Pantum P3300DN Series PCL6 0000` → `奔图 P3300DN`）。控制面板「设备和打印机」不自动刷新时按 F5 或重开窗口。

---

## v1.3.0-beta.14 — 2026-12-31

**主题：按首页标注调整信息层级与入口归属——万能第一步亮出来、错误速查提上来、偏门入口归位。**

### 本轮改动

1. 「清空队列 + 重启打印服务」从首页折叠区（原「打印机卡住 / 队列有任务」details）提为常驻卡片（`#wzQuickFix`，蓝边 + 主按钮），不用先展开折叠。
2. 删除首页「补纸后仍不出纸？恢复共享打印」按钮及对应绑定；该少见故障保留在错误速查第 25 条（wizardFix 按钮直达修复页）与修复页的「尝试补纸后恢复」卡片。
3. 「错误速查」提为首页整行入口（`#wzErrLink`，新 `.wz-errlink` 样式：标题 + 说明 + 箭头），底部 footer 只保留「本程序对系统做过的修改 · 专业模式」。
4. 删除首页 footer 的「Linux 要连 Windows 共享？打开 Linux 连接卡」，并入「连其他电脑的打印机」页（`wzClientHostStep` 卡片底部链接，`data-wz-pro="uos"` 事件委托打开 Linux 连接卡）。
5. 版本号三处升至 `1.3.0-beta.14`；文档同步（README / 产品需求 / 开发手册 D34）。

### 验证

- 无头 Edge：首页存在 `#wzQuickFix` 与主按钮「清空队列 + 重启打印服务」且默认可见（无需展开）；`#wzErrLink` 整行可见；首页无「恢复共享打印」按钮、无 Linux 链接；底部仅有修改记录/专业模式；点击「连其他电脑的打印机」页内 Linux 链接可打开 `uos` 页；「清空队列」按钮仍进入修复页。
- `selfcheck` 12/12。

---

## v1.3.0-beta.13 — 2026-12-31

**主题：自动对症改为按需出现——没病不卖药；只有抓到实据才弹药方。**

### 背景

beta.12 把「不知道看哪条？」推荐卡片与一排症状按钮常驻在首页，用户反馈方向偏离：用户打开急救箱的第一优先级是本机打印机（线缆插着但用不了），其次是共享；没有故障时应保持干净，不能没发病就提前摆药方。要求“一眼发现病症再出药方”。

### 本轮改动

1. 首页移除常驻的推荐卡片与症状按钮排；`#wzTriage` 默认隐藏，`wzTriageRender` 无建议时清空并隐藏，只有命中异常时才显示「发现异常：先看这条」和对应「看第 N 条 →」按钮。
2. 后端 `_triage_build` 删除推测性规则「WPS/Word 运行久 + 默认打印机改过 → 提醒第 26 条」；保留有实据的规则：队列极小/空作业（1–4095 字节）→ 第 26 条；服务未运行 → 服务条目；脱机 → 脱机条目；无真实打印机 → 找不到打印机；队列有正常任务未打完 → 卡队列。
3. 样式清理（移除 `.wz-triage-chips` / `.wz-chip`）；版本号三处升至 `1.3.0-beta.13`；README / 产品需求 / 开发手册同步。

### 验证

- 合成场景：极小作业→第 26 条；WPS 7.5h + 默认改动 9 次（无实据）→ 不推荐；服务停止→服务条目；脱机→脱机；无真实打印机→找不到打印机；普通队列→卡队列；正常→不推荐。
- 无头 Edge：本机正常时首页无推荐卡片、无任何症状按钮（`#wzTriage` 隐藏）；注入极小作业推荐数据后显示「发现异常：先看这条」「看第 26 条 →」，点击后进入错误速查、第 26 条展开并高亮。
- `selfcheck` 12/12。

---

## v1.3.0-beta.12 — 2026-12-31

**主题：新增「自动对症」——首页按本机实际情况推荐错误速查条目，配症状点选直达，免搜索、免翻 26 条。**

### 本轮改动

1. 后端新增 `api_triage`（`TRIAGE_PS` + `_triage_build`）：一次采集打印服务、打印机脱机状态、当前队列作业大小/页数、WPS/Word 进程运行时长、24 小时默认打印机改动次数、错误事件数；按规则映射到错误速查条目（标题关键词匹配，不硬编码序号）。
2. 简易首页新增「不知道看哪条？」卡片：有命中时列出推荐（标题 + 原因 + 「看第 N 条 →」），没有则提示暂无异常；下方固定症状按钮（只响不出纸 / 文档卡在队列 / 脱机 / 找不到打印机 / 有错误代码 0x…→聚焦搜索框）。点击后打开专业模式错误速查，自动展开目标条目、滚动并高亮（`data-err-no` + `openErrNo`）。
3. 版本号三处升至 `1.3.0-beta.12`；README / 产品需求 / 开发手册同步。

### 验证

- `api_triage` 本机实测 2.4 秒，返回 `spooler=Running, realPrinters=2, jobs=0, defChanges=8`（WPS 已关，无推荐）。
- 合成场景 6 种全部通过：586 字节作业→第 26 条；WPS 6.2 小时 + 改默认 7 次→第 26 条；服务停止→服务条目；脱机→脱机条目；无真实打印机→找不到打印机；正常→无推荐。
- `selfcheck` 12/12；无头 Edge 走查首页卡片与点击跳转（第 26 条展开并高亮）。

---

## v1.3.0-beta.11 — 2026-12-31

**主题：新增错误速查第 26 条「测试页能打，但 WPS / Word 等软件打印时只响、不出纸」——真因是 WPS 长时间运行后打印状态异常（作业只有几百字节），关闭全部 WPS 重开即可。**

### 现场定位（奔图 P3300DN，Windows 10，2026-12-31）

1. Windows 测试页正常；WPS 打印时打印机空转不出纸，作业在队列一闪而过；双面/单面、取消双面、当前页/全部均如此。
2. 暂停队列抓作业数据：WPS 对话框发出的 1 页作业仅 **586 / 660 字节**（正常 1 页应几 KB～几十 KB）；同文档走系统打印入口 2 页 204,425 字节（RAW，Pantum P3300 PCL Processor）；记事本 1 页 12,179 字节。打印机状态 预热→打印中→就绪，无错误码。
3. 该 WPS 进程自 11:26 持续运行，期间打印机被删/重加、默认打印机多次切换；**保存并关闭所有 WPS 窗口后重新打开，单面、双面打印均恢复正常**。
4. 本轮曾先以「WPS 勾双面打印」为因发布过一版 beta.11，实测推翻后已 `git revert`（611b3cd），本版为修正后的 beta.11。

### 本轮改动

1. 错误速查新增第 26 条（无错误码·本机）：「测试页能打，但 WPS / Word 等软件打印时只响、不出纸」。步骤：保存文档 → 关闭所有 WPS 窗口重开再打 → 看队列作业大小（只有几百字节即此问题）→ 还不行导出 PDF 用 Edge 打印 → 仍不行重装驱动。
2. 文案与条数同步（26 条）；版本号三处升至 `1.3.0-beta.11`。

### 验证

- 实测证据：暂停队列期间 WPS 对话框作业 586/660 字节、WPS 系统打印入口 204,425 字节、记事本 12,179 字节；恢复队列正常。
- 用户现场确认：关闭全部 WPS 重开后，同一文档双面打印正常、取消双面单面打印也正常。
- `python tools/selfcheck.py` 12/12；无头 Edge：错误速查共 26 条（有码 12 + 无码 14），搜索「空转」命中第 26 条。

---

## v1.3.0-beta.10 — 2026-12-31

**主题：按 beta.9 实测反馈收口——打印机数量按物理设备去重并标出重复队列；错误速查改「有错误码 / 无错误码」两组并加序号、补 0x2ef3；全程序用户文案精简。**

### 起因（beta.9 实测反馈）

1. 界面显示「该 Windows 连接了 4 台可出纸打印机」，实际办公室只有两台（奔图 + UOS 共享 Canon），疑似把以前的残留连接也算进去。
2. 错误速查 24 条平铺太长，想分「有代码 / 无代码」两类；每条没有序号不好数；问 0x000002ef3 是否该收进去。
3. 程序里文字普遍偏长，要求以简明、易懂、精准为准做一轮文案精简。

### 本轮改动

1. **打印机按设备去重计数**
   - 新增 `_printer_device_key(p)`（IPP：`ipp:host:port/队列`；RAW/LPR：`ip:主机`；SMB：`smb:\\host\share`；其它：端口名/打印机名）与 `_device_stats(real_printers)` → `(设备数, 重复数)`。
   - `api_status` / `api_overview` 增加 `uniquePrinterCount`、`duplicatePrinterCount`；首页「能出纸的打印机」改为设备台数，副标题注明「另有 N 个重复/残留队列」「N 台虚拟打印机不计」。
   - 前端新增 `deviceKey()` / `deviceDupSet()`；总览打印机表保留全部队列，重复项标「重复」并附「可在 Windows 设置里删掉旧队列」提示；标题改为「N 台（另有 M 个重复/残留队列）」。
   - 本机实测：8 个队列 → 真实队列 2（`UOS共享-Canon-LBP3000`、`Pantum P3300DN Series PCL6 0000`）、虚拟 6、设备 2、重复 0；合成同 IP 两队列用例验证设备数 1 / 重复 1。
2. **错误速查改版**
   - 删除 `ERR_CATS`、`renderErrCats` 与分类筛选 chips；`ERROR_BOOK` 去掉 `cat` 字段；按 `code` 是否以「无」开头分为「有错误码」「无错误码（按现象查）」两组，组标题带条数。
   - 每条前加序号 `cb-no`（数组下标 +1，固定 #1–#25）；新增 `errEntryHTML(pair, filtering)`。
   - 新增 **0x000002ef3**（#12）：原因（UOS 锁屏休眠断网 / IP 变化 / 队列停止）与 4 步处理，带 `wizardFix` 按钮。
   - 25 条的原因/步骤全部精简；`#errCount` 文案改为「共 25 条：有错误码 12 条，无错误码 13 条…」；空结果提示同步简化。
3. **全程序文案精简**
   - `templates/index.html`：10 个页面的英文 kicker 与冗长说明、字段标签、按钮、提示、折叠摘要；简易向导首页/主机/修复/客户端动态提示、二次确认弹窗、兼容项描述、错误速查 25 条统一改短句（去重复解释、去客套）。
   - `app.py`：远程队列清空/恢复建议、UOS 重启提示、清缓存失败与 `LEFT_FILES`、连通探测结论、IPP 添加/驱动建议、兼容项 desc 等 24 处收紧。
4. 版本三处升至 `1.3.0-beta.10`；README、PRD §25、开发手册 D31 同步。

### 验证

- `selfcheck` 12/12（JS 语法、CSS 配对、theme 备份同步、embedded_ui 一致、24 段内嵌脚本解析）。
- 后端：本机 `api_status` → `realPrinterCount=2, uniquePrinterCount=2, duplicatePrinterCount=0`；合成 4 队列（同 IP 两份 + 另两台）→ 设备 3 / 重复 1；`api_overview` 同样带两个新字段。
- 无头 Edge：错误速查显示两组标题与 #1–#25、搜索「2ef3」命中 1 条、「PRINTERS」命中 2 条且序号正确；总览/首页计数文案按设备显示；修复页/首页按钮保持 beta.9 清理后的布局。
- 未实测：暂无新增运行时系统操作；沿用之前「管理员身份清 PRINTERS」「缺纸现场」等待验收项。

---

## v1.3.0-beta.9 — 2026-12-31

**主题：按 beta.8 实测截图收口——测试页发送前检查 UOS 可达性与队列状态，不再弹「错误 0x2ef3」；简易模式删掉重复的 PRINTERS 按钮、区块与说明。**

### 起因（beta.8 实测反馈）

1. 默认打印机设为 UOS 共享的 Canon 后点「打印测试页」，Windows 弹「打印机：操作无法完成(错误 0x000002ef3)」；UOS 已开机、仅锁屏。
2. 首页折叠区蓝色打开按钮右侧还有白色「一键清空 PRINTERS 文件夹（保留文件夹）」，点进蓝按钮的修复页里又出现同一功能。
3. 修复页下方「资源管理器提示拒绝访问 / 缓存总是清不掉？」整块多余。
4. 首页按钮下方「清的是 C:\Windows\...」说明文字多余（白色按钮的二次确认弹窗已有相同提示）。

### 根因

- `api_test_page` 之前不做任何检查，直接把打印机名交给 `rundll32 printui.dll,PrintUIEntry /k`；目标 IPP 主机不可达（复测时 UOS 原 IP 的 631 端口超时，同网段扫描没有 631 主机，仅奔图打印机在线；锁屏休眠断网或重启后 IP 变化最常见）或 CUPS 队列停止时，Windows 后台就会弹 0x2ef3 系统错误框；而 rundll32 返回 0，旧逻辑还回「测试页已发出」，界面转圈后误报成功。
- beta.8 把 PRINTERS 清理并入 `clear_queue` 后，简易模式里原来的 PRINTERS 按钮/区块/说明都成了重复入口。

### 本轮改动

1. **测试页预检（`api_test_page`）**
   - 从 `_local_printers_snapshot` 找到该打印机端口；匹配 `^https?://host[:port]/printers/<队列>` 时：
     - `tcp_open(host, 631, 1.2)` 失败 → `ok=false`、`data.unreachable=true`，中文消息「对方电脑（IP）现在连不上，测试页没有发送」+ 两条建议（解锁 UOS 确认不休眠断网 / UOS 重启后 IP 变了去「连其他电脑的打印机」重新查找）；**不调用 printui**，不弹 0x2ef3。
     - `_ipp_printer_status` 显示 `state=5 Stopped` / `paused` / `accepting=false` → 不发测试页，提示队列状态并引导先「一键尝试恢复共享打印」或重启 UOS，`data.queueStopped=true`。
     - `_ipp_printer_status` 网络错误 → `unreachable`。
   - 本地打印机列表非空但找不到该名称 → `ok=false`「找不到这台打印机（可能已被删除或改名）」。
   - `templates/index.html` `wzTestPage` 失败时把 `message + error + advice` 一起渲染到结果区（原来只有一行红字）。
2. **简易模式做减法**
   - 首页折叠区删除 `#wzHomeSpoolBtn` 与下方提示段落；保留蓝色 `#wzHomeFixBtn` + `#wzHomeRecoverBtn`；结果容器改名 `#wzHomeFoldRes`（绑定同步）。
   - 修复页删除 `.wz-spool-box` 整块（含 `#wzSpoolGo` / `#wzSpoolRes`）。
   - 删除前端 `wzSpoolRun` 函数与相关绑定；错误速查第 23 条步骤 2 改为通过蓝按钮的一键修复清理 PRINTERS。
3. 版本三处升至 `1.3.0-beta.9`；README、PRD、开发手册同步。

### 验证

- 真实环境（UOS 原 IP 不可达时）`api_test_page("UOS共享-Canon-LBP3000")` 返回 `unreachable` 中文提示（2.66s），未调用 printui、未弹窗；模拟队列 Stopped（monkeypatch）返回 `queueStopped` 提示；模拟找不到打印机返回「找不到这台打印机」。
- 无头 Edge 复核：首页折叠区只剩蓝按钮 + 恢复按钮、无「清的是…」段落；修复页无 PRINTERS 区块；错误速查仍 24 条；`selfcheck` 12/12。

---

## v1.3.0-beta.8 — 2026-12-31

**主题：两次现场实测整改——统信 UOS 共享打印机「缺纸/补纸后仍不出纸」的一键尝试恢复与「请重启 UOS」明确提示；清队列/清缓存真正覆盖 UOS 端并如实报告；Windows 清空队列更彻底、不再轻易报「仅清除部分、有残余」。**

### 起因（2026-12-29 两次实测，原文见 `docs/迭代任务书_v1.3.0-beta.8.md`）

1. 本机通过 IPP 连统信 UOS 的 Canon 共享打印机，打印途中缺纸；补纸后任务不继续。Windows 端试了重开打印机、用本程序清空队列、删了重加打印机，UOS 打印管理器取消任务还报错；最后**重启 UOS 电脑**，积压任务全部打印完才恢复。
2. 另一台 Win10 有 10 个打印队列，点清队列提示两个删除失败 / 有残余（「清空失败（仅清除部分，有残余）」）。

### 根因

- Windows 走 IPP 打印时，任务实际停在 UOS 的 CUPS 队列和驱动（Canon CAPT）里；缺纸后是 UOS 端服务/驱动卡死。旧版「清空队列」只清本机 `PRINTERS`，对 UOS 队列毫无作用，却提示「已清空」——这就是「虚假的清空」。
- CUPS 的恢复/清空任务默认只允许本机管理员（lpadmin / @SYSTEM），Windows 匿名请求会被拒绝；Windows 也无法通过 SMB/RPC/SSH 操作 UOS（445 关闭、无账号）。
- 旧 `CLEAR_SPOOL_PS` 只删 `PRINTERS` 顶层文件（不含子目录），未结束仍占用文件的打印子进程，失败一次就报残余。

### 本轮改动

1. **最小 IPP 客户端（纯标准库）**：`_ipp_attr` / `_ipp_parse` / `_ipp_call` / `_ipp_printer_status` / `_ipp_jobs` / `_ipp_resume`；支持 Get-Printer-Attributes（0x000B）、Get-Jobs（0x000A）、Cancel-Job（0x0008）、Release-Job（0x000D）、Restart-Job（0x000E）、Resume-Printer（0x0011）、Enable-Printer（0x0022）、Purge-Jobs（0x0012）；`auth` 标记 CUPS 拒绝匿名操作。
2. **`api_ipp_recover` + 一键尝试恢复共享打印**
   - `_local_ipp_targets()` 从本机打印机端口识别 `http://IP:631/printers/<队列>`；`_ipp_recover_one()`：队列暂停/停止 → Resume-Printer（不支持再试 Enable-Printer）；pending-held 任务 → Release-Job；processing-stopped 任务 → Restart-Job；延时后复查状态与任务数。
   - 恢复不了 / 仍有任务 / CUPS 拒绝：返回 `data.needLinux=true` 与醒目建议「请重启统信 UOS（实测有效）」，附 UOS 终端可选命令（`sudo systemctl restart cups`；Canon CAPT 再试 `sudo service ccpd restart`）。
   - 简易修复页新增卡片「补纸 / 卡纸后还是不出纸？」+ 按钮；首页折叠区新增「补纸后仍不出纸？一键恢复共享打印」；`LOGGED` 增加 `ipp_recover`。
3. **真·清空所有队列（含 UOS 端）**
   - `_ipp_purge_one()`：Get-Jobs → Purge-Jobs（失败回退逐个 Cancel-Job，`requesting-user-name` 取任务原用户）→ 再查确认；返回 before/cleared/left/auth/text。
   - `_attach_remote_purge()`：`clear_queue` / `clear_spool` 本机成功后自动清本机 IPP 打印机对应的 UOS 队列；`lines` 分行显示本机与对方结果；`data.remote` / `data.remoteOk`；对方没清掉时消息改为「本机已清空；但对方电脑（统信 UOS）上的队列没清干净」并附「重启 UOS / `cancel -a -x`」建议与「为什么远程清不掉」说明。
   - 简易修复页「一键修复」与 PRINTERS 按钮按 `remoteOk` 用绿色/琥珀色区分，不再绿色「修好了」掩盖远程失败。
4. **`CLEAR_SPOOL_PS` 彻底重写**
   - `PRINTERS` 递归删除全部文件（含子目录；隐藏/只读/系统文件先清属性；文件夹保留）；停 Spooler 后结束 `splwow64` / `printfilterpipelinesvc` / `PrintIsolationHost` / `PrintDriverHost`；每文件最多 4 轮（删除 → takeown/icacls → 移到 `spool\PrintKit_leftover` → 再删）；再对目录整体修一次权限重试。
   - 仍被占用：`Schedule-Delete` 先 `MoveFileEx(MOVEFILE_DELAY_UNTIL_REBOOT)`，失败写注册表 `PendingFileRenameOperations`（Session Manager 下次开机删除）；返回 `pendingReboot` / `scheduled`，`_spool_clear_respond` 文案写明「已排入重启后自动清理」，ok 条件改为「没有无法处理的文件且 Spooler Running」，不再报「清空失败（仅清除部分，有残余）」。
5. **文档与错误速查**：新增第 24 条「缺纸 / 补纸后仍不出纸，任务卡在统信 UOS 共享打印机里」（错误速查支持 `wizardFix` 按钮直达简易修复页）；README、PRD §23、开发手册 D29 / 踩坑 24 同步；新增 `docs/迭代任务书_v1.3.0-beta.8.md`。

### 验证情况

- 假 CUPS IPP 服务 9 个场景全过：状态/任务解析（printer-state=5、paused、accepting=false、2 个任务）；恢复成功发出 Resume-Printer；恢复被拒（0x0403）→ `needLinux=true` 且文本含「重启统信 UOS」；Purge 成功；Purge 被拒 → 逐个 Cancel-Job 成功（请求序列 0x0A, 0x12, 0x08, 0x08, 0x0A）；全部被拒 → `ok=false, auth=true, left=2` 且如实报告；无任务；Get-Jobs 被拒（0x0402）；本机 IPP 目标识别（含 URL 解码）。
- `clear_queue` / `clear_spool` / `ipp_recover` 组合流程 5 个场景全过（远程清空成功、远程拒绝→琥珀提示+重启建议、恢复被拒→顶层建议含「请重启统信 UOS」与「为什么不能远程恢复」、无远程目标时原行为不变、pendingReboot 文案）。
- 临时目录模拟递归删除：4 个文件（含隐藏/只读/子目录）全部删除、`sub` 子目录保留。
- `python tools/selfcheck.py` 12/12（含 24 段内嵌脚本语法解析、内嵌界面与模板/图标一致）。
- 真实 UOS（CUPS/2.3 IPP/2.1）在线复测：首次请求报 0x0400「缺少必要的属性」，定位为 IPP 请求体漏了 `0x01` operation-attributes-tag 分组符，补上后 Get-Printer-Attributes / Get-Jobs 成功（读到 Idle、accepting、reasons=none、0 任务）；对 Resume-Printer / Enable-Printer / Purge-Jobs 明文 HTTP 返回 HTTP 426（要求管理员登录），HTTPS 返回 401 Basic 认证——确认默认 UOS 拒绝匿名管理操作，`_ipp_call` 把 426 映射为 `auth` 并给出明确中文说明。真实缺纸卡住场景未复现（复测时队列空闲）。
- 未实测：管理员身份下真实删除 `PRINTERS` 仍需在用户机器上实跑；缺纸卡住时 UOS 队列的真实状态（Stopped/held）与恢复效果待现场验证；真实 Win11 / USB 打印机同前。

---

## v1.3.0-beta.7 — 2026-12-29

**主题：上线 GitHub 前收口——修掉「界面文件缺失」白屏、避免旧版本窗口残留、彻底统一「简易模式」文案。**

### 起因（2026-12-29 现场反馈）

1. 双击 beta.6 exe 后浏览器报：`界面文件缺失：[Errno 2] No such file or directory: '...\_MEI000037bc2\templates\index.html'`（清理临时目录时误删了运行中 exe 的解包目录）。
2. 专业模式里仍看到「← 返回简易向导」的旧版界面——排查为旧版 beta.5 进程仍在运行，浏览器显示的是旧版页面（源码与 beta.6 界面早已统一为「简易向导」）。

### 本轮改动

1. **界面模板内嵌兜底**
   - 新增 `tools/embed_ui.py`：把 `templates/index.html` 与 `assets/printkit.ico` 压缩（zlib + base64）生成 `embedded_ui.py`；`build.py` 在打包前自动执行，保持同步。
   - `app.py` 新增 `_ui_template()` / `_ui_favicon()`：磁盘模板读不到时自动使用内嵌副本；冻结版首次读入后缓存在内存，运行中即使 `_MEI` 目录被删也不影响刷新页面；启动日志记录「界面模板已加载（来源：disk / embedded）」。
   - 彻底失败时的 500 提示改为中文引导（关闭窗口重新双击 exe / 重新下载），不再直接抛英文异常。
   - `tools/selfcheck.py` 新增两项检查（`embedded_ui.py` 与模板、图标一致），并把 `embedded_ui.py` 纳入编译检查；共 12 项。
2. **新旧版本启动接管**
   - 单实例检测发现已有实例时，先查旧实例版本：版本不同则请求旧实例 `/api/exit` 退出，等互斥体释放后由新版接管；仍不行则仅对确认路径含 `PrintKit` / `打印急救箱` 的进程执行结束（含其它旧版残留进程），拿到锁继续启动；旧实例无响应且无法接管时弹窗提示手动从托盘退出。
   - 同版本已有实例保持原行为：唤起旧窗口后退出。
   - 新增 `_session_request` / `_session_version` / `_proc_image_path` / `_kill_if_printkit` / `_other_printkit_pids` / `_take_over_from_old_version`。
3. **文案统一**：全项目再次扫描，界面、README、PRD、开发手册、任务书不再出现旧称；专业模式返回键为「← 返回简易向导」。
4. 版本号三处升至 `1.3.0-beta.7`；文档同步（README 本轮改动、CHANGELOG、产品需求、开发手册）。

### 验证

- `python tools/selfcheck.py` 12 项全过（Python 编译、版本一致、JS、CSS、模板占位、embedded_ui 与模板 / 图标一致、24 段 PowerShell 解析）。
- 冻结测试版 exe：启动后删除其解包目录中的 `templates/index.html`（以及整个 `_MEI` 目录），页面仍返回 200 且版本为 beta.7（走内嵌副本）；日志显示「界面模板已加载（来源：disk）」。
- 单实例接管逻辑用合成 session / 旧版本号验证；本机旧版残留进程已结束。
- 仍未实测：真实 Win11 / USB 打印机验收、管理员身份下真实删除 PRINTERS（上一轮遗留）。

---

## v1.3.0-beta.6 — 2026-12-29

**主题：按用户现场遇到的 7 个问题收口——检测不再超时并认对默认打印机、已有的物理打印机不再重复添加、一键清空 PRINTERS（文件夹保留）、测试页只留一个按钮并确认出纸、简易模式更名、移除微信发送版只留 exe；同时按两份外部任务书做取舍（采纳 / 暂缓见 `docs/迭代任务书_v1.3.0-beta.6.md`）。**

### 起因（2026-12-29 现场反馈）

1. 简易模式结果页出现**两个一模一样的「打印一张测试页」按钮**——`wzLocalRender` 遍历本机全部真实打印机各渲染一个同名按钮。
2. 要求删除「微信发送版」生成模式（不只是删 zip）。
3. 要求删除旧测试版本，全机只保留最新版。
4. 早期叫法统一改为「简易模式」。
5. 资源管理器（第三方 rustyfiles）打开 `C:\Windows\System32\spool\PRINTERS` 报「拒绝访问」，需要**一键清空该文件夹全部文件（文件夹保留）**。
6. 在控制面板把默认打印机改成 `Pantum P3300DN Series PCL6 0000` 后，首页报「自动检查没成功：命令执行超时（50 秒）」；进入简易模式第 1 步又显示成 `UOS共享-Canon LBP3000`、还说“修好了”。
7. 向导输入本机已经在用的打印机 IP 时仍进入「直接连接 → 连接并添加打印机」，会**把同一台物理打印机添加第二份**。

### 根因

- `DETECT_PS` / `OVERVIEW_PS` / `SHARES_PS` / `SET_DEFAULT_PS` 用了 `Get-CimInstance Win32_Printer`，本机实测 **40–66 秒**（加 `-Filter` 仍慢），超过 50 秒超时；同时 `_classify_detect` 只取 `Get-Printer` 列表第一台，不看默认打印机；无修复步骤也显示“修好了”。
- 只有 `IPP_ADD_PRINTER_PS` 比对了 `PortName == URL`；9100 直连、SMB 共享、以及 CUPS 队列 `Connection` 指向本机已在用打印机的情况都没比对。
- 旧清队列脚本删除失败被 `catch {}` 吞掉，仍返回成功。

### 本轮改动

1. **检测 / 默认打印机（去掉 WMI）**
   - 新增只读快照 `PRINTERS_PS`（`Get-Printer` + `Get-PrinterPort` + 注册表 `HKCU\Software\Microsoft\Windows NT\CurrentVersion\Windows\Device`），返回名称、驱动、端口、端口主机地址、默认标记、状态；`STATUS_PS` / `OVERVIEW_PS` / `DETECT_PS` / `SHARES_PS` 同步去掉 `Win32_Printer`；`SET_DEFAULT_PS` 改用 `WScript.Network.SetDefaultPrinter` 后读注册表校验；`SPOOLER_AUTO_PS` 去掉多余的 `Win32_Service` 查询。
   - `_classify_detect` 将默认打印机排在可用打印机首位；`ok` 文案为「这台电脑的打印机正常：<默认打印机>（默认）」「「X」（默认打印机）状态正常」；`api_local_fix` 无修复步骤时不再说“修好了”，返回 `fixed / defaultName / isDefault`，`printers` 带 `default/driver/port`。
   - 实测：`detect` 1.54 秒、`overview` 6.22 秒（此前分别 >50 秒超时与约 66 秒）。
2. **已有打印机不重复添加**
   - 新增 `_local_printers_snapshot` / `_port_ip_of` / `_conn_ip_of` / `_find_existing_by_ip|conn|port|share` / `_existing_printer_payload`。
   - `api_probe` 返回 `data.existing`（本机有端口指向该 IP），结论只给「这台打印机本机已经连好了」；`api_ipp_discover` 给每个队列标 `existingName/existingPort`；`api_discover` 给主机标 `existing`；`api_remote_shares` 返回 `connected` 映射。
   - `api_add_ip_printer` / `api_ipp_add` 写操作前再拦一道：命中已有打印机直接返回 `ok=true, existing=true, already=true` + 已有打印机名，**不建端口、不加打印机、不写台账**；`ipp_add` 通过 CUPS 队列详情里的 `Connection`（如 `socket://<打印机IP>`）识别“同一台”，不再只看端口名。
   - 向导：`wzClientExistingStep`「✓ 这台打印机已经连好了」页（显示已有打印机名与端口、只给测试页按钮）；`wzClientDecide` / `wzClientDirectStep` 命中即进此页；IPP 列表与 SMB 共享列表把已连队列标「本机已连」并走同一页面；向导“找一找”结果给已连主机加「本机已连 ✓」。
   - 专业模式：方式 C 队列列表里已连队列标「本机已连」并改为「打印测试页」按钮，不再可点“连接它”；方式 B / 方式 C 的确认弹窗与结果提示同步说明不会重复添加。
3. **一键清空 PRINTERS 全部文件（保留文件夹）**
   - `CLEAR_QUEUE_PS`（旧，吞错）替换为 `CLEAR_SPOOL_PS`：校验管理员（`NEED_ADMIN`）→ 停 Spooler 并轮询到 `Stopped`（失败再 `sc stop` 重试）→ 删除 `PRINTERS` 下全部文件（含隐藏/系统/只读，保留子文件夹；残留文件用 `takeown` + `icacls` 补管理员权限后重试一次）→ 启动 Spooler 并轮询到 `Running` → 重新统计文件数。只有“剩余 0 个文件且服务 Running”才 `ok=true`；否则返回 `LEFT_FILES`（列残留文件名）/ `STOP_FAILED` / `SERVICE_FAILED`。
   - 新增 `api_clear_spool`；`api_clear_queue` 复用同一脚本并如实报失败；成功且有删除时写修改记录（类型 `queue`，不可还原）。
   - 入口：简易向导首页折叠区「一键清空 PRINTERS 文件夹（保留文件夹）」、简易向导修复页第二个按钮、专业模式主机端修复 01 卡「清空 PRINTERS 全部文件（保留文件夹）」；错误速查新增「打开 PRINTERS 提示拒绝访问」第 23 条，指到主机端修复。
4. **测试页按钮与出纸确认**
   - 简易模式结果页只渲染**一个**主按钮并写明打印机名：`打印一张测试页（Pantum …）→`；其它打印机收进「换一台打印机打测试页」折叠项（每项带名字）。
   - 测试页发出后在当前结果区追问「纸出来了吗？」：点「纸出来了，能打印」显示「✓ 已验证：…能正常出纸」；点「没出纸 / 打不出来」给三步排查 + 「打开清空队列」「复制诊断卡」。修复了 `#wzDoneMsg` 在隐藏页同名导致可能写错元素的问题（改为只在 `.wz-page.active` 内查找）。
   - 向导主机端「同时兼容老版本 Windows」**默认不勾**（原为默认勾选）；`api_host_prepare` 的 `compat` 只在显式 `true` 时执行。
5. **「简易模式」更名**：界面按钮「← 返回简易向导」、CSS/JS 注释、README、PRD、开发手册、应急包说明全部统一为“简易模式 / 简易向导”，不再出现早期叫法。
6. **移除微信发送版 + 只留最新版**：`build.py` 不再产出 zip，构建成功后自动写只含 exe 的 `dist/SHA256SUMS.txt`；删除 `dist` 里 beta.4 / beta.5 的 exe 与 zip、`dist/PRINT-KIT` 测试导出目录；README / 产品需求 / 开发手册清理全部“微信发送版 / WeChat.zip”说明，「用微信发给别人」改为「怎么发给别人」。
7. **文档**：新增 `docs/迭代任务书_v1.3.0-beta.6.md`；README、PRD §21、开发手册（D24–D27、踩坑 20–22、验收 10–12、路线图暂缓项）、错误速查（23 条）同步；版本号三处升至 `1.3.0-beta.6`。

### 验证情况

- 后端（本机 Windows 10，默认打印机已设为 Pantum）：
  - `api_status` 1.71s、`api_detect` 1.54s、`api_overview` 6.22s；`detect` 返回 `issue.code=ok`、`printerName=Pantum P3300DN Series PCL6 0000`、`defaults=[Pantum…]`。
  - `_classify_detect` 合成用例：默认在线 → 选默认并标“（默认）”；默认离线 → 选另一台可用打印机；无默认 → 取第一台。
  - `api_probe` 对已连打印机 IP：`existing=[Pantum…（端口 <打印机IP>，默认）]`，结论只有“已经连好了”；`api_discover` 扫到该 IP 时标 `existing`。
  - `api_add_ip_printer` 对已连 IP 返回 `existing=true` / “没有做任何改动”，`Get-Printer` 数量（8 台 / 2 台真实）与端口数不变。
  - 真实 UOS 当时不在线，`api_ipp_discover` / `api_ipp_add` 用**合成 CUPS 数据**验证：`P3300DN-unknown`（`socket://<已连打印机IP>`）标 `existingName=Pantum…`，点击连接走“已连好”分支；`Canon-LBP3000`（`ccp://localhost:59687`）按端口 URL 命中已有的 `UOS共享-Canon LBP3000`，同样不重复添加。
  - `api_clear_spool` 在当前非管理员会话返回 `NEED_ADMIN`（0.83s，不再是假成功）；删除逻辑用临时目录模拟（3 个文件含隐藏+只读+desktop.ini，1 个子文件夹）：`before=3, removed=3, left=[], dirs=['keepme']`、子文件夹内文件保留。
  - 自检：`python tools/selfcheck.py` 10 项全过（内联 JS、24 段 PowerShell 解析、CSS 与主题一致、版本一致）。
- 界面（无头 Edge + CDP；开发会话非管理员，走查用临时垫片放开 `local_fix` 的管理员判断——本机健康时该路径只读——并用合成数据模拟 UOS 在线；未改任何系统设置）：
  - 首页自动检查 3 秒内显示「✓ 打印机正常。「Pantum P3300DN Series PCL6 0000」（默认打印机）状态正常」，主按钮为「这台电脑的打印机正常：Pantum P3300DN Series PCL6 0000（默认）」。
  - 点主按钮 → 结果页标题「这台电脑的打印机正常」、**只有一个主测试按钮**「打印一张测试页（Pantum P3300DN Series PCL6 0000）→」，「换一台打印机打测试页」折叠项内是 `UOS共享-Canon LBP3000`；mock 发送测试页 → 出现「纸出来了，能打印 ✓ / 没出纸」，点前者出现「✓ 已验证」。
  - 向导输入已连打印机 IP →「✓ 这台打印机已经连好了」，页面无「连接并添加打印机」按钮，测试页按钮指向 Pantum。
  - 向导输入 UOS IP（合成数据）→ 列表 `Canon-LBP3000` 可连接、`P3300DN-unknown` 标「本机已连」；点它进已连好页，无添加按钮。
  - 首页折叠区 PRINTERS 按钮 → 确认弹窗写明影响 → 非管理员返回红色提示与下一步；专业模式主机端 01 卡出现「清空 PRINTERS 全部文件（保留文件夹）」，方式 C 列表已连队列只给「打印测试页」；错误速查共 23 条。
  - 截图核对：首页折叠区、本机正常结果页、已连好页、向导 Linux 列表、专业主机端、方式 C 列表。

### 仍未实测 / 遗留

- **管理员身份下真实删除 `PRINTERS` 文件**：开发会话是普通用户，只验证了非管理员拒绝路径与临时目录的删除逻辑；需用带 `requireAdministrator` 清单的 beta.6 exe 在用户机器上实跑一次。
- 真实 UOS 在走查时离线，IPP「本机已连」标注走的是合成 CUPS 数据（历史真实样本的解析字段一致）；UOS 恢复后建议再点一次确认。
- 打包版 exe 双击全流程、真实 Win11 / USB 打印机同前。
- 任务书暂缓项：总览与主机端 03 双控制面合并、CSS 覆盖层瘦身、按需提权、统一诊断模型。

### 升级注意

- 这是内测版（Pre-release）；发布物只有 `打印急救箱-v1.3.0-beta.6.exe`（GitHub 附件名 `PrintKit-v1.3.0-beta.6.exe`）与 `SHA256SUMS.txt`，不再有微信发送版 zip。
- 本机若曾把同一个 IP 的打印机添加了两份，程序不会自动删；请自行在 Windows 设置里删掉多余的那台。

---

## v1.3.0-beta.5 — 2026-12-29

**主题：新增「Windows 连 Linux（统信 UOS / 麒麟等）共享打印机」全链路——CUPS / IPP（631）自动发现队列、一键连接、自动驱动（Microsoft IPP Class Driver）、测试页；此前工具只覆盖 Windows→Windows 与 Linux→Windows，用户实测「Linux 共享 + 只有 631 开着」时向导直接误报没找到，专业模式也无处可走。**

### 起因（2026-12-29 现场实测）

- 现场：Windows 10 电脑，对方是统信 UOS（CUPS 2.3.0），445 / 515 / 9100 全关、仅 631（IPP）开放；共享了 `Canon-LBP3000`（Canon LBP2900 CAPT）与 `P3300DN-unknown` 两台。
- 实测可用路径：`Add-Printer -ConnectionName http://IP:631/printers/队列` 触发 Windows 创建 Internet Port（没驱动时会报错但端口已建）→ 用本机已有的 `Microsoft IPP Class Driver` 在端口上 `Add-Printer` → 打印测试页，CUPS 作业 completed、实体机出纸；Windows 端**不需要**装佳能 CAPT 驱动，由 Linux 端 CUPS 过滤驱动转换。
- 旧版为何失败：向导探测发现 445 / 9100 不通就直接进「没找到对方电脑」，完全没看 631；连通探测把 631 指引到「Linux 连接卡」（方向是 Linux 连 Windows，反了）；Windows 客户端页只有方式 A（SMB）与方式 B（9100 / LPR），没有 IPP；局域网扫描也不扫 631。

### 本轮改动

1. **后端新增 IPP 发现与连接 API**
   - `api_probe`：631 开放时顺手直连 `http://IP:631/printers/` 解析 CUPS 队列（标题、机型、状态），结论改为「找到 N 台 Linux 共享打印机（CUPS / IPP）」，并返回 `data.cups` 列表；探测页直接渲染队列「点一下就连上」。
   - `api_ipp_discover`：校验主机 + TCP 631 + 解析 CUPS 列表页与队列详情页，返回每台队列的机型、Linux 驱动、连接串、状态（`Idle` / `Shared` / `Accepting Jobs` / 默认队列）；被 CUPS 认证拦截（401/403）会如实说明。HTTP 请求用 `ProxyHandler({})` 直连，绕开系统 / 环境变量代理。
   - `api_ipp_add`：校验后创建 / 复用 Internet Port `http://主机:631/printers/队列`，选驱动（型号能对上用本机厂商驱动，否则 `Microsoft IPP Class Driver`），`Add-Printer` 并写入修改台账（可单项还原：删打印机 + 清端口）。
   - 新增 PowerShell `IPP_ADD_PRINTER_PS`：端口不存在时最多 3 次 `Add-Printer -ConnectionName` 触发建 Internet Port（Windows 只认这种方式建 HTTP 端口）；若试探连接时系统自动加了打印机，移除后按本程序命名与驱动重建；同名自动加 ` (2)`。
   - `api_discover` 局域网扫描加入 631 端口；`api_overview` 把 HTTP 端口计入网络打印端口。
2. **专业模式**
   - 「Windows 客户端」新增 **方式 C：Linux 共享（IPP / CUPS）**——填 IP →「查找共享打印机」→ 列出队列（机型、状态、未共享 / 未接受任务会标灰禁点）→ 确认 → 连接 →「打印一张测试页」。
   - 折叠区支持手动填队列名 + 手动选驱动；驱动下拉自动带出本机已装驱动（含 `Microsoft IPP Class Driver`）。
   - 连通探测 631 结论与队列列表可直接连接；`data-goto` 到客户端页会自动带上刚才探测的主机。
3. **简易向导**
   - `wzClientDecide`：445 → 共享；否则 631 且 CUPS 识别成功（或没有 9100）→ IPP；否则 9100 → 直连；否则 631 → IPP；全无才「没找到」。
   - 新增 `wzClientIppStep`：自动列出对方 Linux 共享的打印机，**只有一台自动连**；多台点一下即连；连接失败给出分步排查（对方 631 / 队列 Shared、Accepting Jobs / 重试一次）；支持手动队列名。
   - 共享失败页若 631 可用，追加「改走 Linux 共享（IPP）」办法；「找一找网络里的打印机」结果给 Linux 主机打「Linux共享 ✓」标签。
4. **错误速查**：新增 1 条「对方是 Linux（统信 UOS 等）共享的打印机，Windows 连不上（只有 631 开着）」，共 22 条；分类改名「Linux 打印」。搜索 `631` / `uos` / `ipp` 可直接命中。
5. **文档**：README、产品需求（§20）、开发与维护手册（D21–D23 与踩坑）同步；版本号三处升至 `1.3.0-beta.5`。

### 验证情况

- 真机（本机 Windows 10 + 现场真 UOS 主机）：
  - `api_ipp_discover` 实测列出 `Canon-LBP3000`（Canon LBP2900 CAPT，Idle / Shared / Accepting）与 `P3300DN-unknown`（Pantum P3305DN Series PCL，Server Default / Shared / Accepting）。
  - `api_ipp_add` 新队列路径（临时接 `P3300DN-unknown`）：自动选 `Microsoft IPP Class Driver`、建端口、添加成功、台账记录 1 条；随即用 `api_restore` 还原成功（打印机移除、端口清掉、台账清空）。
  - `api_ipp_add` 已存在路径（`Canon-LBP3000`，即先前手工接通的 `UOS共享-Canon LBP3000`）：返回 already 与正确打印机名；不存在的队列返回 NO_PORT 友好提示。
  - 无头 Edge + CDP 实测：探测页 631 结论与 2 台队列按钮、客户端页方式 C 查找 / 确认弹窗 / 已连接结果 / 测试页按钮、向导「主页 → 连其他电脑 → 输入 IP → 自动进入 Linux 共享列表 → 点 Canon → 连上了」全链路通过，控制台无报错；截图核对方式 C 与向导列表观感。
  - 早前手工路径（同一套命令）已发测试页并出纸，CUPS 作业 completed。
- 自检：`python tools/selfcheck.py` 10 项全过（24 段内嵌 PowerShell 语法、内联 JS、版本一致性）。
- 仍未实测：不带 `Microsoft IPP Class Driver` 的旧 Windows（如 Win7 / 早于 Win10 1809）、非中文 CUPS 页面、队列名含非 ASCII、CUPS 要求认证的场景；打包后的 beta.5 exe 全流程待在真实桌面复测（源码开发服务已实测）。

---

## v1.3.0-beta.4 — 2026-12-26

**主题：界面整体切换为 Google / Material 风格（蓝白为主、朱红只留给错误与破坏性操作）；按 9 张截图批注收尾——建议按钮对齐、主机端兼容项按体检状态排序、单卡页去编号、左右等高、驱动仓库去代词、打开文件夹不再无限弹窗、日志自动清理、toast 改单条 Snackbar、向导品牌副标题删除。**

### 反馈来源（2026-12-26 02:09–02:30，9 张截图红线/红框/蓝字批注 + 整体色调意见）

1. **`02_09_18`**：两条建议的按钮未对齐；并疑惑主机端页面「这两项又出现了一次对吧？」
2. **`02_10_21`**：主机端副标题最后一行只剩「墙。」——「另起一行导致词义断开。」
3. **`02_12_37`**：主机端「03 共享兼容性修复」里又见「允许不安全的来宾访问」「放宽 Point and Print 驱动安装限制」——「在总览体检已出现，如何取舍、布局为佳？」
4. **`02_14_28`**：Linux 页只有一张卡却编号「01」——「本页没有 02，有必要写 01 吗？」；左卡比右卡矮——「高度不一致」。
5. **`02_18_31`**：驱动仓库副标题「不打包驱动，也不做成一键安装」自相矛盾（划掉）；圈出「这个文件夹」「它会自动认出它」——「哪个文件夹？」「建议少用代词，用户需仔细理解。」
6. **`02_21_46`**：连点「打开文件夹」会不断新开资源管理器窗口、右下角 toast 无限叠加——「不断点击则文件夹、提示框不断弹出，永无上限」。
7. **`02_27_02`**：「去哪下载驱动」表底下「按品牌建子文件夹…下次一眼能找到」被划掉，与同句「程序不能内置，只能现场下载后放进来」自相矛盾；要求说清「需用户手动下载存放于（文件路径）」「易查找」。
8. **`02_28_30`**：日志页「打开日志目录」同样可以无限打开；另外 47 分钟内积了 7 份日志。
9. **`02_30_14`**：向导顶栏品牌下「跟着点就行 · 离线运行 · 不联网」——「干扰文字，删除」。
10. **整体色调**：「整体色调偏红、偏黑，总给人本程序潜藏高危风险、即将频繁报错之感」——要求统一为 Google 风格（不使用任何 Google logo 或图标）。

### 本轮改动

#### A. 截图逐项落地

1. **建议行按钮严格对齐，同时贴近文字**
   - `.advice-list>.advice` 改为两列网格：`540px max-content`，按钮列统一 `min-width:124px`、左对齐于同一条竖线（1440 宽下两按钮 `left=896`、宽 `124`，完全对齐）；不再把按钮甩到卡片最右。窄屏（≤1060px）自动退回 `minmax(0,1fr) auto`，≤700px 上下堆叠。
2. **主机端副标题不再孤字断行**
   - 改写为「这台电脑挂着打印机、要共享给其他电脑用时，在这里清队列、建端口、修共享兼容、开 LPD、放防火墙。」；`.page-head p` 加 `text-wrap:pretty`，1440 宽实测单行（高 26px）。
3. **总览建议与主机端 03 的取舍：总览做快捷入口，主机端 03 做状态总控台**
   - 主机端 03 改为**读取体检结果里的兼容状态**（`S.overview.data.compat`）：已生效项置底、整行置灰、勾选框禁用，打绿色「当前已生效」；未生效项置顶。
   - 总览体检建议到的项（未允许来宾访问 / 未放宽驱动安装限制）打蓝色「体检建议」标签，与总览「一键允许 / 一键放宽」一一对应；名称统一：主机端改叫「允许来宾访问」「放宽驱动安装限制」，说明里保留技术原名（AllowInsecureGuestAuth / Point and Print）。
   - 兼容列表下方新增说明：「总览体检里的『一键允许 / 一键放宽』就是这里的『允许来宾访问』『放宽驱动安装限制』，在哪边点一次就行；已经生效的项排在后面并置灰。」
   - 勾选计数只统计未禁用的待处理项；体检刷新后保留用户已勾选但未应用的项；应用成功后清空勾选并静默刷新体检状态。
   - 错误速查与后端 `diagnose()` 里引用旧名称、旧「兼容项第 2/5 项」的文案同步改为按钮名称，去掉内部编号。
4. **Linux 页：单卡去编号 + 左右等高**
   - 表单卡去掉 `01` 编号与左侧竖线（`.card-h.no-idx`）。
   - `.uos-grid` 两列 `align-items:stretch`，左右卡显式 `align-self:stretch`、`margin-bottom:0`，空卡不再设 `min-height`；实测左右卡 `height` 同为 1374px。
5. **驱动仓库：去代词、说清文件夹、去掉版权自辩**
   - 副标题改为：「把官网下载的驱动包装进『驱动包文件夹』，点『重新扫描』，这里会列出每个驱动包适配哪些打印机型号。没有驱动包时，可以让 Windows 更新去找。」（两句之间强制换行，避免断在「没有驱动包 / 时」）
   - 路径条前加小标签「驱动包文件夹」，后接完整路径与「打开文件夹 / 重新扫描」。
   - 01 卡说明去「它」：「每条驱动下面写着正在使用该驱动的打印机」；空态文案改「驱动包文件夹还是空的…」。
   - 「去哪下载驱动」底部说明改为一句：「下载后的驱动包放进上面的『驱动包文件夹』即可；按品牌建 HP / Pantum / Brother / Linux 子文件夹更好找。」删除「下次一眼能找到」「厂商驱动受版权保护，程序不能内置，只能现场下载后放进来」。
6. **打开目录防重复：不再无限开窗口**
   - 后端 `api_open_dir`：4 秒内重复请求直接返回 `reused:true`（防连点）；超过 4 秒先用 Win32 `EnumWindows`（`CabinetWClass / ExploreWClass`，纯 ctypes，不依赖 COM，避免被安全策略拦截）找标题匹配的已打开文件夹窗口，找到就 `ShowWindow(SW_RESTORE)` + `SetForegroundWindow` 并返回「文件夹已经打开，已切到前台」；找不到才 `os.startfile`。
   - 前端新增 `openDir(btn, payload)`：按钮在请求期间进入忙碌态（禁用 + 转圈），所有「打开文件夹 / 打开日志目录 / 打开所在位置 / 打开导出目录」统一走该入口。
7. **toast 改单条 Snackbar**
   - `toast()` 不再往容器里追加：新提示替换旧提示（居中底部、深灰圆角、3.2 秒自动消失），同一文案 1.2 秒内去重；连续点击也只剩一条。
8. **日志自动清理 + 浅色控制台**
   - 启动时 `_prune_logs(12)` 只保留最近 12 份 `log_YYYYMMDD_HHMMSS.txt`，清理过则在日志首行记「已清理 N 份旧日志（只保留最近 12 份）」。
   - 日志控制台从黑底（`#14161B`）改为浅灰底 `#F8F9FA` + 细边框，成功绿 / 错误红仍可辨。
9. **向导品牌副标题删除**
   - 删掉「跟着点就行 · 离线运行 · 不联网」，品牌名下方只留一行小字「内测版 v1.3.0-beta.4」；离线说明仍保留在专业模式侧栏底部。
10. **驱动包文件夹里自动放一份说明**
    - 启动时若不存在，创建 `%LOCALAPPDATA%\PrintKit\drivers\放这里_驱动包说明.txt`（UTF-8 BOM，Win7/11 记事本都能识别）：说明放什么、可建 HP / Pantum / Brother / Linux 子文件夹、放完回程序点重新扫描。

#### B. Google / Material 风格整体换肤（不含任何 Google logo 或外部图标）

- **设计变量（`tools/theme_google.css` 整段替换内联样式，258 个旧类全覆盖）**
  - 底色 `#F8F9FA`，卡片纯白，边框 `#DADCE0 / #E8EAED`，两级 Material 阴影（`rgba(60,64,67,.30/.15)`）；去掉纸张点阵纹理。
  - 主色 Google Blue `#1A73E8`（悬停 `#1765CC`、文字 `#1967D2`、容器 `#E8F0FE`）；红 `#D93025` 只用于错误与破坏性操作（清空队列、退出确认、危险确认弹窗）；绿 `#188038` 成功/健康；琥珀 `#E37400` 警告。
  - 文字 `#202124 / #3C4043 / #5F6368 / #80868B`，字重 500–600，不再用 800 重黑；kicker 改无衬线蓝色大写并加字距。
- **组件语言**
  - 按钮、胶囊、筛选按钮、分段控件全部胶囊圆角：主按钮蓝底白字；次按钮白底蓝字描边（不再是黑底/黑框）；危险按钮仅保留红底白字。
  - 侧栏从整块黑底改为白底 + 右侧细线，选中项改为浅蓝胶囊 + 蓝字（去掉红色渐变和左侧红条）；底部按钮改白底描边胶囊。
  - 顶栏白底半透明毛玻璃；状态胶囊白底细边 + 绿/红/琥珀圆点。
  - 卡片编号由红色等宽大字改为 34px 浅蓝圆形徽标；通知/提示条目改左侧色条 + 白底细边圆角卡。
  - 代码/命令/目录树/日志控制台全部由深黑底改为浅灰 `#F1F3F4` / `#F8F9FA` 圆角块；Linux 连接卡印章、URI 等级徽标由黑底改蓝色系。
  - 输入框、搜索框圆角 8px/999px，聚焦改为蓝色描边 + 蓝色光晕；错误速查分类激活态由黑底改浅蓝容器。
  - 弹窗去掉红色顶边，16px 圆角 Material 投影；toast 改居中 Material Snackbar。
  - 向导：白色大卡片 16px 圆角 + 柔和阴影，悬停上浮；序号由黑圈改浅蓝圆（第 1 个主按钮为实心蓝）；主行动按钮由朱红改蓝色胶囊；进度/成功/失败框改绿/红浅色容器。
- **品牌图标**：`tools/make_icon.py` 重生成 `printkit.ico` / `printkit_alert.ico`——透明底圆角方块，正常态 Google Blue #1A73E8 + 白色内圈 + 雅黑粗体「印」，提示态琥珀 #E37400 + 感叹号；页面 `.seal` 与 favicon/tray/exe 图标保持一致。不使用任何 Google logo 或素材。

### 验证情况

- 语法：`py_compile`（app/build/kit_files/make_icon）；内联 JS `node --check`；24 段内嵌脚本经解析器校验（0 错）；CSS 花括号 534/534；新旧 CSS 类清单比对齐全。
- 后端单测：`api_open_dir` 首次返回 `已打开文件夹 / reused:false`，4 秒内二次调用返回 `文件夹已经打开，请到任务栏查看 / reused:true`；`_find_folder_window` 不抛异常；`_prune_logs` 可运行；驱动说明文件成功创建。
- 无头 Edge + CDP 实测（1440 宽）：向导首页（检测后状态条）、总览、主机端、客户端、Linux（空态与生成卡）、错误速查（搜 `0x00000bcb` 命中 1 条并自动展开）、驱动仓库、应急包、运行日志、修改记录逐页截图与遍历，无 console error。
- 实测数据：总览两条建议按钮 `left=896 / width=124` 完全对齐；主机端副标题单行（高 26px）；Linux 左右卡等高（1374px）；主机端 03 在体检后 2 项「体检建议」置顶、3 项「当前已生效」置底且勾选框禁用；勾选 1 项按钮变「应用所选（1 项）」并可点击；连点两次复制日志 toast 容器中仅 1 条；驱动包说明文件成功写入。
- 冻结测试版（`--test` 无清单）：`/api/status` 返回 `version=1.3.0-beta.4、real=1 / virt=6`，模板版本「内测版 v1.3.0-beta.4」，驱动包说明文件随包生成。
- 正式 exe：`dist/打印急救箱-v1.3.0-beta.4.exe` 14.82 MB，含 requireAdministrator 清单，版本资源 `FileVersion=1.3.0.0 / ProductVersion=1.3.0-beta.4 / OriginalFilename=打印急救箱-v1.3.0-beta.4.exe`；微信发送 zip 14.65 MB（仅含 exe）；SHA256：exe `cd807172…956a13`，zip `864c84be…5b7cdf`（完整值见 `dist/SHA256SUMS.txt`）。
- GitHub 发布：`RunJs/printkit`（main 分支已推送）；Release `v1.3.0-beta.4`（Pre-release）附件使用 ASCII 名 `PrintKit-v1.3.0-beta.4.exe`、`PrintKit-v1.3.0-beta.4-WeChat.zip`、`SHA256SUMS.txt`（GitHub 附件名会剥离中文，故与本地中文文件名不同但字节一致）。

### 仍未实测 / 说明

- **资源管理器窗口去重**：开发环境为无头会话，`os.startfile` 打开的资源管理器窗口不会停留在桌面，`_find_folder_window` 只验证了「不抛异常、找不到返回 0」；真实桌面上按窗口标题匹配同名文件夹（Win11 资源管理器多标签页时，仅当目标文件夹是当前激活标签才匹配；否则会新开一个窗口，但 4 秒内连点和 toast 去重仍生效）。需在真实交互桌面点几次「打开文件夹」校准。
- **Google 风格**为基于 Material / Google Workspace 视觉语言的自主设计，未使用任何 Google 字体文件、logo 或图标；字体回退为 Segoe UI + 微软雅黑，西文字距与 Google Sans 略有差异属预期。
- 其余未验证项同 beta.3：真实提权下的 `.inf` / 一键共享 / 一键兼容写入、Windows 更新找驱动、远程 SMB、Linux 实机、错误速查逐条真机复现。

---

## v1.3.0-beta.3 — 2026-12-26

**主题：把决定打印成败的因素放前面、系统信息后置；全局字号放大一档；左右卡片等高；文案减技术门槛；驱动仓库从「文件列表」升级为「认机型、看用途、一键解压」；错误码速查独立成页并扩充为 21 条可搜索离线宝典。**

### 反馈来源（2026-12-26 01:34，10 张截图批注 + 3 条文字感受）

1. **图 1**：「本机状态」里的打印三项与体检报告「系统与运行」重复（批注「无需强调两次」）；要求「把系统挪到后面来，把决定打印成败的因素放前面」。
2. **图 2**：「能出纸的打印机」与右侧「1 台」隔太远，语义断开。
3. **图 3**：两条兼容建议的标题——「不允许不安全的来宾访问」两个「不」难理解（要求改为「未允许来宾访问」）；「Point and Print 驱动安装限制未放宽」改为「未放宽……驱动安装限制」；一键按钮离文字太远，本页是上下滚轮浏览，左右间隔太宽容易找不到。
4. **图 4**：连通探测页「一次性测 445 / 515 / 631 / 9100 和 ping，直接告诉你能走哪条路」有技术门槛，没看懂；标签「主机 IP / 计算机名」前加「填入」；说明与输入框上下两处意思重复。
5. **图 5 / 6 / 7 / 8**：主机端 01/02 卡片、04/05 卡片、客户端方式 A/B 卡片、Linux 左表单与右空卡，左右高度都不一致；Linux 空卡文字太小、底色和边框太接近难辨边界。
6. **图 9**：顶栏胶囊顺序——把系统版本挪到最后。
7. **图 10 + 感受 1**：很多地方字过小（以「连共享时若报 0x00000bcb / 无法安装驱动。」为例），近视眼难辨认。
8. **感受 2**：「驱动仓库相当重要，往往找到正确驱动就能正常打印，有何建议再优化？」
9. **题外话**：「错误代码速查很棒，被折磨太多次了……怕忘又收藏，遇到同类故障又忘了收藏再开启一个搜索轮回，希望从你这永远解决。」

### 本轮改动

1. **总览：只留打印决定因素，系统后置、不重复**
   - 顶部「本机状态」改为「现在能不能打印？先看这三项」：`打印服务` / `打印队列` / `能出纸的打印机` 三个等宽大字块（值 25px），不再在面板里放系统列。
   - 体检报告顺序改为：结论 → 建议（带一键按钮）→ **能出纸的打印机** → 指向 IP 的打印端口 → 本机共享 → 「共享与系统细节」小标题 → 共享兼容性 / 监听端口 / 防火墙与功能 / **系统信息（最后）**。
   - 原「系统与运行」卡片删除重复的打印服务 / 队列 / 可出纸打印机 / 端口四行，更名「系统信息」，只保留：操作系统、系统版本号、本机角色、当前权限、本机地址 + 主机名。
   - 顶栏胶囊重排：`打印服务运行中` → `队列 空` → `管理员权限` → `Win 10 专业版 · 19045`（系统放最后）；「Print Spooler 运行中」改为中文「打印服务运行中」，英文只在悬停提示保留。
   - 卡片标题计数贴回标题（`能出纸的打印机 1 台`），不再两端对齐。
2. **建议行文案与按钮位置**
   - 后端 `api_overview`：「不允许不安全的来宾访问」→「未允许来宾访问」；「Point and Print 驱动安装限制未放宽」→「未放宽驱动安装限制」，说明改为「连共享时若报 0x00000bcb 或提示『无法安装驱动』。」
   - `.advice` 不再 `space-between` 把按钮推到最右：文字块按内容宽度收缩，按钮紧跟文字（间距 16px），并垂直居中；页面内容最大宽度 1180 → 1040。
3. **连通探测减技术门槛**
   - 删除页面副标题整句；kicker 改为「PROBE · 看能不能连上」。
   - 标签改为「填入对方电脑的 IP 或计算机名」，占位符只留示例 `例如 192.168.1.10`；空态改为「填好上面的地址，点『开始探测』，结果会显示在这里。」
4. **全局字号放大一档（近视/中老年可读）**
   - 基准 14px → 15px；正文说明 12.3–12.8px → 14–14.5px；表格 12.8 → 14px；标签/胶囊 10.5–11px → 12.5px；报告指标值 15.5 → 25px；向导选项标题 19 → 21px、副标题 13 → 15px、大按钮 17 → 18px、输入框 15 → 16px。
   - 输入框占位符颜色 `#ABA698` → `#7D786C`（对浅底对比度明显提高）、输入框边框加深；`.hint` 从灰色小字改为正文色 13.5px。
5. **左右卡片等高 + 边界更清楚**
   - `.grid-2 / .method-grid / .uos-grid / .kit-grid / .vault-grid` 统一 `align-items:stretch`；主机端、客户端两卡、驱动仓库两卡在卡片内用 flex 纵向撑满；Linux 左表单与右卡、空卡同高。
   - Linux 空卡去掉 `min-height:420`、底色改为实心 `--card`、边框改为 1.5px 虚线 `rgba(22,24,29,.42)`；`.empty-state` 同样改为实心卡片底 + 深色虚线；`--line` 从 .15 提到 .19。
6. **驱动仓库升级（回应「有何建议再优化」）**
   - **本机已装驱动卡**：列出过滤后的真实驱动（品牌 · 在方式 B / 向导可直接选），并标出「正在给：某打印机 使用 / 暂时没有打印机用它」——先确认「本机有没有对的驱动」。
   - **找不到驱动？让 Windows 更新自动找**：驱动仓库页直接给按钮 → 确认 → `driver_update`（把本机认到的打印机型号交给 Windows 更新）→ 成功后自动刷新已装驱动列表。
   - **仓库里的驱动包**：表格改为「文件 / 适配机型」「放在哪」「大小 · 时间」「操作」。
     - 后端 `_inf_models()` 解析 `.inf`（兼容 UTF-16 / UTF-8 / GBK，支持 `[Strings]` 引用）提取适配机型（最多展示 3 个 + 总款数）；前端用本机真实打印机名里的型号特征词（如 `P3300DN`）匹配，命中则显示「可能是本机打印机的驱动（型号含 P3300DN）」。
     - `.zip` 由后端 `zipfile` 检查是否含 `.inf`，并新增 `vault_unzip` 一键解压 API（防路径穿越、重名自动加序号，解压到同目录 `解压_<包名>`）。
     - `.inf` 安装后对比 `Get-PrinterDriver` 前后差异，提示「驱动已装好：XXX」并刷新两张列表；`.exe/.msi` 给「打开所在位置」；`.deb` 复制完整路径。
     - 页面内新增折叠「去哪下载驱动？下载时怎么选？」：HP / 奔图 / 兄弟 / 佳能等的官网入口与选择关键词。
   - 向导直连页在「本机没有可用驱动」时给出「打开驱动仓库装驱动 →」按钮（原来只给一句文字）。
7. **错误速查独立成页、扩充为 21 条离线宝典**
   - 从「Windows 客户端」页底部移出，成为专业模式工具箱第 06 页「错误速查」（导航重排：06 错误速查 / 07 驱动仓库 / 08 应急包 / 09 日志 / 10 修改记录）；客户端页只留一句指路；向导首页底部加「错误速查」入口。
   - 顶部搜索框（支持代码片段如 `bcb`、`709`、`0011b`，也支持现象词如「拒绝访问、打不出、脱机、乱码、共享名」）+ 分类筛选（全部 21 / 共享连不上 9 / 驱动·安装 3 / 打不出·卡住 3 / 服务·权限·网络 4 / 本机找不到打印机 1 / Linux 客户端 1）；筛选或搜索时命中条目自动展开，每条给出「原因 + 按步操作 + 跳转按钮」。
   - 覆盖：`0x0000011b`、`0x00000709`、`0x00000bcb`、`0x00000035 / 0x80070035`、`0x00000005`、`0x00000bc4`、`0x80070005`、`0x800706ba`、`0x00000040 / 0x80070040`、`0x8007007e`、`0x000005b4`，及无代码现象：打印服务未运行、文档卡队列、能连上打不出/乱码/白纸、脱机、本机找不到打印机、无法共享、Linux 连不上、24H2 后老共享失效、「无法连接到打印机」、打印处理器不存在。
8. **顺手修正**
   - Linux 页「主机端必须先做好的三件事」去掉残留的「兼容项 1/2」内部编号，改为「主机端修复 → 兼容性修复，或导出应急包」。
   - 总览「能出纸的打印机」指标卡副标题不再复述「台能出纸的打印机」，改为「另有 N 台虚拟打印机，不能出纸」/「都可以正常出纸」。
9. **版本与文档**：`app.py / build.py / version_info.txt` 升至 `1.3.0-beta.3`；README / 产品需求 §18 同步。

### 驱动仓库后续可做的优化（本轮未做，按优先级）

1. **EXE 自解压包静默解包**：HP / 兄弟的完整驱动常是 `.exe` 自解压，可尝试 `7z`/`expand` 或厂商参数（如 `/s /e`）解出 `.inf` 后自动识别机型（需逐品牌验证参数，风险较高）。
2. **型号 → 驱动 对应表内置**：把「HP LaserJet 1020 → HP Universal Printing PCL 6」「奔图 P3300DN → Pantum P3300DN Series PCL6」做成几百条离线映射，用户按机型点选即可。数据量大且需持续维护，可等现场反馈积累后再做。
3. **官网驱动下载一键直达**：驱动仓库里给「去 HP 官网搜这个型号」的按钮（用系统默认浏览器打开带型号的搜索/支持页）；因为程序承诺不联网，需用户明确点击才打开，仅做跳转不做抓取。
4. **INF 安装前预检**：显示该 INF 的架构（x64/x86）、签名状态、是否已在系统驱动库里，避免重复安装。

### 验证情况

- 语法：`python -m py_compile app.py build.py kit_files.py` 通过；23 段内嵌 PowerShell 全部通过 Windows PowerShell 语法解析（带 `CATCH_TAIL` 拼接后 bad=0）；内联 JS `node --check` 通过。
- 单测（Python 直接调 `_inf_models / _scan_drivers / api_vault_unzip`）：GBK 的 HP 风格 INF 解析出 `['HP LaserJet 1020', 'HP LaserJet 1022']`；UTF-16、`%字符串%` 引用风格的奔图 INF 解析出 `['Pantum P3300DN Series', 'Pantum P2500 Series']`；ZIP 正确统计 `infCount=1`；解压到 `解压_<包名>` 且 `../../evil.txt` 穿越条目被扁平化限制在目标目录内；`../x.zip` 被拒绝。
- 真实只读服务 + 无头 Edge 走查（1440 宽）：向导首页、主机共享页、本机找回页；专业总览（三项指标横排、建议按钮跟文字、能出纸打印机 1 台 + 坏点、系统信息在最后、顶栏顺序正确）；连通探测（无副标题）；主机端（01/02 等高）；Windows 客户端（两卡等高、无旧速查块、有指路句）；Linux 连接卡（空卡与生成卡均与左表单等高、边界清楚）；错误速查（21 条、分类计数、输入 `bcb` 命中 1 条并自动展开、点「Linux 客户端」命中 1 条）；驱动仓库（本机已装驱动卡 + 在用打印机、用 3 个样例包验证适配机型解析与「匹配本机型号」徽标、解压按钮、下载指引折叠）；应急包页（tree 不溢出）。逐页 CDP 走查无 console error / exception。
- 非管理员环境：本机找回页正确显示「需要管理员权限」提示（字号放大后无溢出）。

### 未验证 / 遗留

- 真实提权下 `install_inf` 安装后「新增驱动」对比、`vault_unzip` 后安装 `.inf` 的完整链路（本机非管理员，未实际写入驱动库）。
- 驱动仓库「让 Windows 更新自动找驱动」按钮沿用既有 `driver_update` 通道，COM 通道此前已知会在部分安全策略下失败，本轮未再实测。
- 错误速查 21 条来自常见 Windows 打印共享报错经验整理，未逐条在真机复现；`0x000005b4`（超时）、`0x8007007e`（缺模块）为经验判断，现场遇到后再校正文案。
- 「旧 Linux 连接卡里对勾选项的称呼」「界面上其他未截图页面的极小字号」：已随全局字号统一放大，但没有逐页截图核对 `logs / ledger` 两页的排版。

### 升级注意

- 旧版 `ledger.json / drivers/` 目录位置不变，直接覆盖 exe 即可。
- 数据目录仍在 `%LOCALAPPDATA%\PrintKit`（驱动仓库、台账）与 `%TEMP%\PrintKit`（日志、备份），exe 旁不生成文件。

---

## v1.3.0-beta.2 — 2026-12-26

**主题：继续做减法、一键式、简易、尽量自动化。删掉重复时间/重复说明/路线图/离题入口；兼容建议与本机共享改成点一次就办；直连驱动下拉只留真实出纸驱动；主机共享名直接显示默认值。**

### 反馈来源（2026-12-26 00:27，9 张实际截图批注）

需求方总要求：**「读完再一项项慢慢改。总而言之，做减法，做一键式、简易，一切尽量自动化。」** 并指出「用户终极目标是要解决打印所遇到的一切报错」；「用户面临三条大道、五条小路，把 8 个方向读懂已一天了吧？别高估小白的理解能力。」

逐图意见：
1. 体检报告顶部「最近体检 23:15:35」与右侧「体检时间 23:15:35」重复；「未允许不安全的来宾访问 / Point and Print 驱动安装限制未放宽」下面写着「兼容项 2 / 兼容项 5」，用户问「在哪允许？兼容项 2 在哪？」。
2. 「本机共享」空态让用户先去 Windows「打印机属性 → 共享」勾选；批注「又要用户手动？能不能点一次鼠标」。
3. 本机找回成功页：「下面点『打印测试页』」离下面按钮太远；独立测试卡的「打印一张测试页，看出不出纸 / 点一下就会打印；出纸了就是真的修好了」属于多余强调。
4. 本机找回页副标题「程序会检查这台电脑……全程不用打字」像在讲卖点，不中靶心。
5. 总览顶部「导出 U 盘应急包」偏离用户唯一目标（顺畅打印）。
6. 直连页驱动下拉列出 Adobe PDF、金山虚拟、Print to PDF、传真、XPS 等；批注「这些列出来干啥？也跟着驱动有关吗？」。
7. 主机页共享名点「改」后切走再回来仍是展开态；批注「似乎不如直接锁死这个界面？听你的考虑」。
8. 「已安装打印机 1 台可出纸 · 另 6 台虚拟」与下方「虚拟打印机（6 台…）」重复。
9. 总览「现场路线图」三条路线、每条按钮点进去又面临 A/B 分叉。

### 本轮改动

1. **体检报告去重与文案中靶**
   - 删除总览结论框右侧 `.verdict-meta`（重复时间），页面只保留「体检报告」标题右侧「最近体检 HH:MM:SS」；探测页的「探测时间」保留不变。
   - 结论改为「环境正常 / 发现阻塞性问题，先处理标红项 / 基本可用，有 N 处隐患建议处理」；副句改为「没有发现会导致打印失败的问题。」（不再提现场路线图）。
2. **体检建议一键办理**
   - 后端 `api_overview` 的 `add()` 支持 `compat=[ids]`，输出 `action:"compat"`、`compatIds` 与按钮文案；三条兼容建议改为：
     - 「打印 RPC 隐私认证处于开启状态」→「一键关闭」`[1]`
     - 「不允许不安全的来宾访问」→「一键允许」`[2]`
     - 「Point and Print 驱动安装限制未放宽」→「一键放宽」`[5]`
   - 文案删除「（兼容项 2）」「勾选兼容项 5」等内部编号；前端 `adviceHTML` 直接渲染按钮。
   - 新增 `quickCompat()`：确认一次 → `host_compat`（改前照旧 `reg export` 备份，失败不写）→ 刷新状态与体检报告；记录进修改记录。
3. **本机共享一键办理**
   - 总览「本机共享」：已共享的列 UNC；**未共享的真实打印机每台直接给「一键共享 →」**；没有任何真实打印机时给「一键找回打印机 →」跳向导本机找回。
   - 新增 `quickSharePrinter()`：确认框写明自动生成的共享名与将做的 5 件事 → `host_prepare`（共享 + 兼容[备份] + LPD + 防火墙 + 重启服务）→ 自动刷新报告。
   - 专业模式主机页「本机共享一览」空态改为「一键共享本机打印机 →」，点击切回向导并进入主机页，不再出现「到 Windows 打印机属性 → 共享勾选」的手动指引。
4. **本机找回页合并操作、删卖点**
   - 删除页面副标题；删除单独的 `#wzLocalTestCard` 与其中的说明句；删除重复的「检查结果：…」状态行（检查过程中仍显示 spinner，完成后隐藏）。
   - 修好时（outcome=ok）：绿色成功框内直接放「打印一张测试页 →」按钮（多台真实打印机则逐个按钮），成功文案改为「现在在文档里按 Ctrl + P，选这台打印机就能打印。」；隐藏底部重试按钮。
   - 失败时底部才出现小号 ghost「再检查一次 →」，并把失败文案里「点上面的『再检查一次』」统一改掉（不再指错位置）。
   - 无管理员权限时隐藏重试按钮，直接说明重开提权。
5. **总览去离题内容与去分叉**
   - 删除总览顶部「导出 U 盘应急包」按钮（应急包导出仍在专业模式第 07 页）。
   - 删除整块「现场路线图」（HTML、`.routes/.route*` CSS、响应式引用、`data-focus` 传参逻辑一并清理）。
   - 总览顶部原两列大 hero 改为紧凑「本机状态」面板：标题行右侧只留「重新体检 →」；下方左列「打印」（打印服务/打印队列/已装打印机）、右列「系统」（系统/当前权限/本机地址），`stat` 改为一行一项的紧凑网格并调宽值列，`Win 10 专业版`、`192.168.1.10` 不再截断。
   - 进入专业模式总览（`go('home')` 且尚未体检）自动触发一次体检；删除 init 里被取代的旧定时器。
6. **打印机标题去重**
   - 报告卡片标题由「已安装打印机 1 台可出纸 · 另 6 台虚拟」改为「能出纸的打印机 1 台」；折叠行改为「虚拟打印机（6 台，不能出纸）」。
7. **驱动下拉只留真实出纸驱动（前后端双层）**
   - 后端新增 `GENERIC_DRIVER_RE`、`_filter_real_drivers()`：过滤 `VIRTUAL_PRINTER_RE` 命中项（Print to PDF / XPS / 传真 / OneNote / WPS / 金山虚拟 / Adobe PDF / PDF24 / Foxit 等，新增 `software printer driver`），并在存在具体驱动时剔除 `Microsoft enhanced Point and Print compatibility driver` 这类通用占位驱动；`api_drivers` 返回过滤后的 `items` 与 `hidden` 计数。
   - 前端新增 `wzRealDrivers()`、`GENERIC_DRIVER_RE`，简化 `wzPickDriver()`；`wzClientDirectStep()` 重写：删除「打印机名字会自动起好」「连接方式：9100 直接打印口」等说明；**仅 1 个真实驱动时不渲染下拉**，只显示「驱动：Pantum…（自动选好）」；多于 1 个才折叠「驱动：…（打出来乱码再点这里换）」。
   - 客户端驱动 datalist 与「本机可用 N 个」计数同步使用过滤后的真实驱动。
8. **主机页共享名固定直显**
   - 删除只读行 +「改」按钮（`.wz-share-view`、`.wz-mini`、`#wzHostShareView`、`#wzHostShareText`、`#wzHostShareEdit` 及对应 JS）；进入页面即显示默认填好的输入框（`PantumP3300DN` 等），可改也可直接用。
   - 主机页副标题缩为「点一下打印机，再点底部按钮，约 1 分钟。」；「第 1 步 ·」前缀去掉；兼容勾选说明缩短。
9. **修复页同类重复顺手清理**：测试卡标题改为「打印一张测试页」，删除其下重复说明一句。
10. **版本与文档**：`app.py / build.py / version_info.txt` 版本升至 `1.3.0-beta.2`；README 增「本轮减法」、更新总览/向导描述；`产品需求.md` 增 §17（含 B01–B09 验收用例，替代原 A14）。

### 验证情况

- 语法：`python -m py_compile app.py build.py kit_files.py` 通过；23 段脚本全部通过 Windows PowerShell 语法解析器；前端内联脚本 `node --check` 通过。
- 驱动过滤单测：9 个样例（Adobe PDF / 金山虚拟 / Microsoft Software Printer Driver / XPS / Fax / Print to PDF / Enhanced Point and Print / Pantum / HP LaserJet）过滤后只剩 `['Pantum P3300DN Series PCL6', 'HP LaserJet 1020']`；全虚拟输入返回空数组；仅占位驱动时保留该驱动兜底。
- 真实只读接口（非管理员，源服务 8765）：`/api/status` 返回 `version=1.3.0-beta.2`、`real=1 / virtual=6`；`/api/drivers` 返回 `visible=1, hidden=8`（只剩 `Pantum P3300DN Series PCL6`）；`/api/overview` 建议带 `action=compat / compatIds=[2]/[5]` 与「一键允许 / 一键放宽」。
- 真实无头 Edge 走查（1440×1000）：
  - 首页默认向导、无副标题；本机找回真实调用在非管理员环境走「需要管理员权限」分支，重试按钮隐藏、无测试卡；
  - 本机找回成功分支（桩 `local_fix`）：成功框内直接有「打印一张测试页 →」，无「检查结果」行、无独立测试卡、无「再检查一次」；
  - 本机找回失败分支（桩 `no_driver`）：底部出现「再检查一次 →」，顶部状态行隐藏，驱动按钮存在；
  - 主机页（真实 `printers`）：只有 1 台真实打印机并默认选中，共享名输入框直接可见且值为 `PantumP3300DN`，不存在「改」按钮；
  - 专业总览：切到专业模式后不点按钮自动出体检报告；页面无路线图、顶部无导出按钮；状态面板不截断；建议卡带一键按钮；「能出纸的打印机 1 台」+ 折叠「虚拟打印机（6 台，不能出纸）」；「本机共享」列出真实打印机「一键共享 →」；
  - 一键兼容 / 一键共享（桩写接口）：确认弹窗后分别调用 `host_compat {items:[2]}` 与 `host_prepare {printer, share:'PantumP3300DN', compat:true}`，并各触发一次 overview 刷新，建议列表清空、toast 正常；
  - 直连页（桩 discover/probe + 9 个驱动）：下拉只剩 Pantum 与 HP LaserJet 1020 两项，默认选中 HP，无「连接方式」多余句；
  - 主机页空态（真实 `shares` 为空）显示「一键共享本机打印机 →」，点击切回向导并进入主机页。
- 冻结测试版（`dist_test/PrintKit-test.exe --no-tray --no-open --allow-multi --port 8766`）：`/api/status` `ver=1.3.0-beta.2 / real=1 / virt=6`，`/api/drivers` `visible=1, hidden=8`，页面注入 `内测版 v1.3.0-beta.2` 与 `ov-panel`，`现场路线图` / `导出 U 盘应急包` / `wzHostShareText` / `wzLocalTestCard` 均不存在，favicon 44,638 字节。
- 正式 exe：`dist/打印急救箱-v1.3.0-beta.2.exe` 14.82 MB，`requireAdministrator` 清单，ProductVersion `1.3.0-beta.2`、FileVersion `1.3.0.0`、OriginalFilename `打印急救箱-v1.3.0-beta.2.exe`，SHA-256 `d71e08a76f89e347c7f2b6f02f8c05e6d03981a803598cdf01caf177b10b45f1`。

### 未验证 / 已知限制

- 「一键共享」「一键应用兼容」的真实写入（`host_prepare` / `host_compat`）只在非管理员环境验证到确认弹窗；为不改动开发机关联的注册表、LPD、防火墙和共享，写入链路用桩响应验证。真实 Windows 管理员下应再做一次完整点击验收。
- 本机找回的成功/失败页面分支用桩 `local_fix` 验证；真实目标 Win11 台式机与 USB 打印机仍未现场实测，缺驱动根因未确认；Windows 更新找驱动 COM 通道仍未实跑。
- 远程 SMB 共享与 Linux 实机连接仍未实测。
- 驱动过滤基于驱动名称正则；如果某厂商的真实出纸驱动名里恰好含 `pdf` / `virtual` / `fax` 等词，会被误过滤（真实机器列表证实 Pantum 驱动不受影响）；此时可回退到「驱动仓库」手动路径或告知补充白名单。

### 升级注意（从 v1.3.0-beta.1 升级）

- 文件名/zip 名改为 `打印急救箱-v1.3.0-beta.2.exe` / `-微信发送.zip`。
- 总览不再有现场路线图和顶部应急包入口；进入专业总览会自动体检。
- 主机页共享名不再有「改」按钮，直接显示预填输入框。
- 接口 `/api/drivers` 只返回过滤后的真实驱动（新增 `data.hidden` 表示被过滤数量）；若有外部脚本依赖旧的全量列表需注意。
- 数据目录、单实例、托盘生命周期、退出行为与 v1.3.0-beta.1 相同，无需迁移。

---

## v1.3.0-beta.1 — 2026-12-25

**主题：按第二轮真实截图反馈，把「铺垫/卖点」全部删掉，改成急用的人一眼就知道点哪；文案去歧义、打印机分类去噪、导航去术语、图标去黑边；并回答内测版号问题。**

### 反馈来源
需求方 2026-12-25 发来 9 张实际运行截图，逐条意见：
1. 首页「照着你的情况，点一下。」+ 说明段、总览页口号 + 卖点段，都是铺垫，没有「我很急、直奔目标」的感觉，建议删除或改写。
2. 首页「共享给别的电脑 / 连别的电脑上的打印机」：`别的` → `其他`，并删掉多余的 `上`。
3. 程序图标、托盘图标外面一圈黑色底/黑边很丑，要解决。
4. 总览「已装打印机 7 台（含虚拟打印机）」把不能出纸的虚拟打印机也当打印机计数，要求虚拟打印机不列出来。
5. 总览统计两列请归类：打印相关在前，系统相关在后。
6. 导航与页面文案：主机端 = 把打印机共享出去的电脑；客户端 = 需连接打印机的电脑；`UOS / 麒麟` 改为 `Linux`，覆盖 Debian、Deepin、Ubuntu 等。
7. 体检报告的已安装打印机分两类：可用真实打印机第一位，虚拟打印机折叠为第二类。
8. 主机页共享名「程序已经起好了，不用改；想改点这里」这句多余，且点它是折叠、不是改；应精简并把「改」做成显式按钮（图 9 红框批注）。
9. 目前都是内测，问 `v1.2.0` 版号是否合适。
10. 总体要求：不要重复造轮子，多借鉴 GitHub 开源项目。

### 本轮改动
1. **首页去掉所有铺垫**：只留问题标题「这台电脑的打印机怎么了？」→ 自动检查状态条 → 三个大按钮。删除「照着你的情况，点一下。」和「不用打字、不用懂电脑……」整段。
2. **总览去掉口号式 hero**：删除 `FIELD KIT…`、「先体检，再动手。三步之内，让打印机出纸。」和整段卖点文案；顶部卡片只剩「一键全面体检 / 导出 U 盘应急包」两个按钮 + 分组状态。
3. **文案去歧义**：`别的电脑` → `其他电脑`；`连别的电脑上的打印机` → `连其他电脑的打印机`；「被其它电脑连接」→「共享给其他电脑用」。
4. **导航与角色文案**：侧栏分组改为「主机端 · 把打印机共享出去的电脑」「客户端 · 需连接打印机的电脑」；页面 kicker 同步为 `HOST REPAIR · 把打印机共享出去的 Windows`、`WINDOWS CLIENT · 需连接打印机的 Windows`。
5. **UOS / 麒麟 → Linux**：侧栏入口、总览路线 B、主机端防火墙卡片、客户端页、Linux 连接卡标题/正文/可保存文本/默认文件名（`Linux连接卡_<IP>.txt`）、错误提示、应急包目录 `03_Linux客户端/` 全部改为 Linux，并在说明中列出 UOS / 麒麟 / Deepin / Ubuntu / Debian 等；具体国产系统仍作为括号内示例，不再作为总称。
6. **虚拟打印机不再当打印机**：
   - 后端 `app.py`：`VIRTUAL_PRINTER_RE` 扩充（WPS/Kingsoft、PDF24、Foxit、CutePDF、novaPDF、Bullzip、Nitro、PrimoPDF、PDFCreator、Document Image Writer 等），并新增端口判断（`PORTPROMPT:` / `SHRFAX:` / 指向 `.pdf` 的端口）；`STATUS_PS` 返回打印机名/驱动，`/api/status` 给出 `realPrinterCount` 与 `virtualPrinterCount`；`/api/overview` 的 `role`、脱机告警、`summary` 只按真实打印机计算。
   - 前端 `templates/index.html`：与后端同一套规则的 `isVirtualPrinter()`；`wzRealPrinters()` 严格只返回真实打印机（不再在全是虚拟打印机时回退列出虚拟打印机）；总览「已装打印机」统计改为真实数量，副标题「台能出纸的打印机」，为 0 时给出「只有虚拟打印机，不能出纸」提示。
7. **总览统计两列归类**：左列「打印」= 打印服务 / 打印队列 / 已装打印机（真实数量）；右列「系统」= 系统版本 / 当前权限 / 本机地址。`#statGrid` 渲染结构改为 `.stat-col` + `.stat-col-h`，窄屏仍保持两列分组。
8. **体检报告打印机分两类**：真实打印机按「可用优先 → 默认 → 名称」排序放在第一类；虚拟打印机收进第二类 `<details class="fold virt-fold">`「虚拟打印机（N 台，只用于转 PDF / 传真，不能出纸）」，默认折叠；报告中的「已装打印机 / 端口」改为「可出纸打印机 / 端口」。
9. **主机页共享名交互重做**：删除「程序已经起好了，不用改；想改点这里」与折叠 `<details>`；改为只读行「共享名 PantumP3300DN [改]」，点「改」原地展开输入框并聚焦/全选，输入时只读行同步；主机页顶部介绍缩短成一句「选好打印机，点底部大红按钮，约 1 分钟（自动开共享、兼容、LPD、防火墙并重启打印服务）」。
10. **顺带修掉的两个老问题**：
    - 向导中多处仍写「第 1 个 / 第 2 个大按钮」并引用旧按钮名「我这台电脑连着打印机，要共享给别人用」「我要连别人共享的打印机」，与 v1.2 重排后的 1 本地 / 2 主机 / 3 客户端不符；本轮全部改为「第 3 个大按钮：连其他电脑的打印机」「第 2 个大按钮：把这台电脑的打印机共享给其他电脑」。
    - CSS 补 `[hidden]{display:none!important}`：此前 `.wz-steps`、`.wz-field` 等带 `display` 的元素在 `hidden` 属性下不真正隐藏（共享名输入框默认展开、修复步骤空列表露出），本轮一并修正。
11. **图标重做**（`tools/make_icon.py` + 重新生成 `assets/printkit.ico`、`assets/printkit_alert.ico`）：
    - 去掉原来的墨色圆角底（也就是截图里的黑边），改为透明底 + 朱红印章「印」；不再有黑色外框。
    - 32px 以上：朱红圆角印章 + 纸色内圈细线 + 楷体「印」；24px 及以下自动换紧凑版（去细线、雅黑粗体大字），保证 16px 托盘仍可辨。
    - 提示态改为琥珀色印章 + 粗感叹号（颜色 + 形状双通道），不再用深色底上的角标。
    - ICO 内含 256/128/64/48/32/24/20/16 八个独立渲染尺寸（Pillow `append_images`），不再统一从 256 硬缩。
12. **内测版号**：版本号定为 `v1.3.0-beta.1`（UI 侧栏显示「内测版 v1.3.0-beta.1」，exe 资源 ProductVersion = `1.3.0-beta.1`，FileVersion = `1.3.0.0`）。README 增加版号说明：真机验收通过前一直用 `-beta.N` / GitHub Pre-release；通过后再去掉后缀发 `v1.3.0`。保留 1.x 递增而不退回 0.x，是为了让已经拿到 `v1.2.0` 的同事能判断新旧。

### 借鉴 GitHub 他山之石（本轮查阅，未直接复制源码）
- [man612/Windows-Printer-Sharing-Fix](https://github.com/man612/Windows-Printer-Sharing-Fix)（MIT）：诊断优先（Diagnose before changing）、错误码不等于根因、还原只回滚受管改动、运行数据放 `%LOCALAPPDATA%`、发布附校验和。与本案 v1.2 已做的「只读检测 → 按证据修 → 备份与还原 → 数据不进程序目录」一致；本轮补上 `dist/SHA256SUMS.txt`。后续候选：Windows 受保护打印（WPP）检测、结构化诊断 JSON 导出。
- [CY68GI/PrinterShareFixer](https://github.com/CY68GI/PrinterShareFixer)：明确区分「本机有打印机 / 本机没打印机」两种角色，对应本案首页第 2 / 第 3 个按钮；也印证了「角色先定，再谈共享/连接」的首页顺序。
- [paulmann/Print-Spooler-Queue-Cleanup](https://github.com/paulmann/Print-Spooler-Queue-Cleanup)：单文件 exe、无运行时依赖、只做清队列 + 重启服务这一件事，印证「离线单文件急救工具」定位。
- [anggawahyudikp/PrinterShareToolkit](https://github.com/anggawahyudikp/PrinterShareToolkit)：host/client 双角色 + rollback + PowerShell 自动化，与本案的 host_prepare / 客户端连接 / 修改记录思路一致。
- 运行时库继续使用开源的 `pystray`（托盘）、`Pillow`（图标）、`PyInstaller`（打包），不自行造轮子。
- 说明：现场流程脚本（4 个 bat + reg）来自需求方提供的腾讯文档沉淀；别人的项目没有直接拷代码，是因为它们的菜单、文案与角色划分与本需求（中老年用户、中文向导、打印机已插好却找不到）不同；可直接借用的发布规范（校验和）已落地。

### 验证情况
- 语法：`python -m py_compile app.py build.py kit_files.py` 通过；23 段 PowerShell 全部通过 PowerShell 语法解析器；前端内联脚本通过 `node --check`。
- 分类单测：覆盖本机 7 台打印机（WPS PDF、OneNote、XPS、Print to PDF、Fax、Adobe PDF 为虚拟，Pantum P3300DN 为真实）与额外虚拟驱动样例，`_is_virtual_printer` 全部命中。
- 真实接口（非管理员、只读）：`/api/status` 返回 `printerCount=1 / realPrinterCount=1 / virtualPrinterCount=6`；`/api/overview` 返回 `realPrinterCount=1 / virtualPrinterCount=6`；页面注入 `内测版 v1.3.0-beta.1`，旧占位符全部替换。
- 无头 Edge（1440 宽）截图走查：首页（无铺垫、别的→其他、Linux 页脚）、总览顶部（只剩按钮 + 打印/系统两列分组）、体检报告（真实打印机 1 行在前；虚拟打印机 6 台默认折叠）、主机页（共享名只读行 + 「改」按钮，输入框默认隐藏；点「改」后展开并聚焦，输入同步到只读行）、Linux 连接卡（标题、说明、生成内容）。
- 图标：重新生成后用浅底/深底预览图检查 128/64/48/32/24/16 与提示态 16/24 放大；透明底无黑边，16px 仍可辨「印」/「!」；ICO 尺寸集合确认 8 个。
- 未改动本机注册表/防火墙/共享；联调用临时服务与可删除会话文件收尾。

### 未验证 / 已知限制
- 新图标在真实 Windows 任务栏/托盘上的实际观感（DPI 100%–200%）未人工逐像素查看，只看了生成的预览与 ICO 内容；托盘点击与开机自启仍未人工点过。
- 仍然没有真实 USB 打印机、没有目标 Win11 机器上的「照片查看器只有 Microsoft Print to PDF」实测；缺驱动的 Windows 更新 COM 通道仍受本机策略限制未实跑。
- 远程 SMB、Linux 实机连接仍未实测；Linux 连接卡的 lpd/ipp/socket、`lpadmin` 命令与驱动提示按 CUPS 通用做法编写。
- 没有实机验证「虚拟打印机里是否存在可打印的虚拟设备」（如某些虚拟 PDF 打印后弹出保存框）；当前按「不能出纸就不算打印机」的产品要求一律归为虚拟、只折叠展示，不参与计数与主流程。

### 升级注意（从 v1.2.0 升级）
- 文件名由 `打印急救箱-v1.2.0.exe` 变为 `打印急救箱-v1.3.0-beta.1.exe`，微信发送 zip 同步改名。
- 主机页共享名默认折叠成只读行，需点右侧「改」才能编辑；旧版「点共享名展开」的交互已废弃。
- 导航 05 由「UOS / 麒麟」改为「Linux」；应急包中 `03_UOS客户端/` 改名为 `03_Linux客户端/`，旧版导出的 PRINT-KIT 不会自动迁移，需要时重新导出。
- 数据目录、单实例、托盘生命周期、退出行为与 v1.2.0 一致，无需迁移。

---

## v1.2.0 — 2026-12-24

**主题：把「本机已插好的打印机不见了」变成第一情况；全流程鼠标点击；重复双击不再弹新窗口；程序始终看得见；可删除、可还原。**

### 背景（来自真实使用反馈）
- 对方机器：Windows 11 台式机，打印机线已插好（疑似惠普），照片查看器打印列表只有 `Microsoft Print to PDF`，添加打印机也找不到。微信视频电话打了 18 分钟仍没解决。
- 原 v1.1 的问题：首页顺序错（把共享/客户端放前两页）；一出现输入框中老年就不知道填什么；每双击一次 exe 就新开一个浏览器窗口；没有托盘图标，不知道程序开没开；程序旁自动生成目录、删除与占用说不清。

### 新增与改动
1. **首页重排**：① 本机打印机找回（最大按钮）→ ② 共享给别的电脑 → ③ 连别的电脑上的打印机；卡纸/队列修复折叠在下方；UOS 连接卡、修改记录、专业模式收进页脚。
2. **打开即自动只读检测（`/api/detect`）**：读打印服务、队列、真实打印机（过滤 PDF/XPS/Fax/OneNote/WPS 等虚拟打印机）、默认打印机、脱机状态、PnP 打印机设备与问题码；首页状态条与 ① 号按钮文案按检测结果改写成人话结论。
3. **S1 本机打印机找回（`/api/local_fix`）**：按判定自动执行 启服务/设自动 → 清队列 → 启用被禁用的 PnP 设备 → 设备正常但缺队列时建回队列并设默认；每步打勾或标红。
4. **一键找驱动（`/api/driver_update`）**：缺驱动时调用 Windows 更新 COM 搜索并安装打印机驱动，装完自动复检；失败/无匹配时提示并给「复制诊断卡」（`/api/diag_card`）与「打开 Windows 打印机设置」（`/api/open_settings`）。
5. **零输入主流程**：主机页打印机改为大卡片点选，共享名自动生成（`wzGuessShare`，如 HP1020 / PantumP3300DN）并折叠进「共享名」详情；客户端页默认自动扫描局域网，单候选自动继续，IP 输入折叠到「知道地址？手动填」；直连页删掉打印机名输入框（自动命名为「网络打印机 <IP>」），驱动自动挑选并折叠换驱动选项；失败页的账号密码仍保留在折叠区。
6. **单实例**：命名互斥体 `Local\PrintKit_SingleInstance_v1`；再次启动读取 `%LOCALAPPDATA%\PrintKit\session.json` 调 `/api/show` 唤起已有界面后立即退出（不新开窗口、不重启服务）。
7. **窗口与托盘**：用 `msedge --app=<url>` 打开无地址栏/无标签的独立应用窗口（找不到 Edge 才退回默认浏览器）；`pystray` 托盘常驻，图标两态（普通 / 琥珀「!」角标，由检测结果切换），左键打开界面，右键菜单含「打开」「开机自动运行（当前用户）」「退出」。开机自启默认关闭，写 `HKCU\Software\Microsoft\Windows\CurrentVersion\Run`。
8. **生命周期重写**：取消「关闭页面 3 秒后退出」；关窗口只留在托盘，界面右上角「退出程序」或托盘「退出」才真正退出（关窗口 → 停服务 → 停托盘 → 清会话文件/互斥体，约 1 秒退出）。`--minimized` 供开机自启使用。
9. **数据目录策略**：程序数据统一放 `%LOCALAPPDATA%\PrintKit`（`drivers/`、`ledger.json`、`session.json`），日志/备份在 `%TEMP%\PrintKit`；**不再在 exe 旁创建 `drivers/`、`输出/`、`PRINT-KIT/`**，只有用户主动导出应急包才写目标目录。
10. **修改记录与还原（`/api/ledger`、`/api/restore`）**：记录防火墙规则、兼容注册表备份、共享、添加的打印机/端口、驱动包、LPD；专业模式新增「修改记录」页，可逐项还原或一键还原安全相关（防火墙 + 兼容注册表，不动打印机/共享）。
11. **图标**：`tools/make_icon.py` 生成普通 `assets/printkit.ico` 与提示 `assets/printkit_alert.ico`。

### 已拍板的产品决策（2026-12-24，与需求方确认）
| # | 问题 | 决定 |
| --- | --- | --- |
| 1 | 托盘「开机自启」 | 提供选项，**默认关闭**（仅当前用户） |
| 2 | 是否引入依赖/内嵌窗口 | 允许必要的打包依赖。实际选择 **pystray + 系统 Edge 应用窗口**（不引 WebView2/pythonnet，体积与风险更小）；托盘/窗口随 exe 单文件打包，删除即干净 |
| 3 | 缺驱动时是否允许调用 Windows 更新 | **允许**；向导做成「一键找驱动」按钮，不让用户查型号/去官网选版本；程序自身仍不联网 |
| 4 | 兼容项默认勾选 | 向导主机「同时兼容老版本 Windows」**默认勾选**（带风险说明、自动备份、可取消）；专业模式 5 项仍默认不勾 |
| 5 | 是否提供一键还原 | **提供**：可逐项还原；一键还原安全相关保留打印机/共享 |
| 附加 | 删除策略 | 便于删除、不防删；删程序不影响已配置的打印；打印能力存在 Windows 里，不存程序目录 |
| 附加 | 迭代记录 | 建立本 CHANGELOG 与 README 文档；为后续上传 GitHub 准备 `.gitignore` 等 |

### 验证情况
- PowerShell 脚本：23 段全部通过 PowerShell 语法解析器。
- 后端：`detect`（实测本机：识别到 Pantum 队列 Offline → 首页动态文案正确）、`diag_card`、`ledger`、`restore`（空记录）、`local_fix` / `driver_update` 非管理员拦截；`host_prepare` 编排；S1 分支（缺驱动 / 禁用设备→启用后成功 / 服务停止 / 无设备）用桩函数验证。
- 前端（无头 Edge + CDP，配合桩响应）：首页自动检测与动态文案、主机打印机卡片选择与共享名同步、客户端自动发现→单候选自动进入共享连接、直连页无名字输入且驱动自动选中、缺驱动→一键找驱动→自动复检成功、修改记录页渲染与确认还原、专业模式与向导互切。
- 运行时（PyInstaller 测试版 `--minimized` 实际启动）：托盘线程无报错；`/api/show` 打开唯一标题为「打印急救箱」的 Edge 应用窗口；第二次启动 1.4 秒退出且会话端口/进程不变、窗口数仍为 1；关闭窗口后进程与本地服务仍在（ping 正常）；再次 `show` 可重新打开窗口；`/api/exit` 后约 1 秒进程退出、窗口关闭、`session.json` 移除；`dist_test` 目录仅 exe，数据只在 `%LOCALAPPDATA%\PrintKit`。

### 未验证 / 已知限制
- 未在真实 USB 打印机上跑 S1 自动修复链（开发机无 USB 打印机）；设备被禁用→启用走的是真实 cmdlet 名称但未实机触发。
- `driver_update` 的 Windows 更新 COM 搜索/下载/安装流程在本环境被安全策略限制，未能实跑（仅完成脚本语法解析与按钮/状态流走查，用桩响应验证）。
- `DRIVER_UPDATE_PS` 里搜索过滤按「Printers 类别或标题关键词（品牌/print 等）」匹配设备名中的 token，真实驱动标题匹配效果需现场确认。
- 托盘图标视觉、托盘菜单点击、开机自启注册表写入未人工点过（未改动本机 Run 键）；`--app` 窗口由 Edge 承载，行为受本机 Edge 版本影响。
- 远程 SMB 共享连接、UOS 实机连接仍未实测。
- `ADD_QUEUE_PS`（设备正常但缺队列时自动选驱动与 USB 端口建队列）为尽力而为的启发式，真实端口绑定可能因机型不同需人工确认。

### 升级注意（从 v1.1.0 升级）
- 数据目录由「exe 所在目录」迁到 `%LOCALAPPDATA%\PrintKit`；之前 exe 旁生成的 `drivers/`、`输出/` 可手动删除或自行拷到新目录。
- 程序行为改变：关闭窗口不再退出；退出请用界面右上角「退出程序」或托盘右键。`--no-open` / `--stay` 保留为兼容参数（不再有自动退出逻辑）。
- 体积由约 8.5 MB 增至约 15 MB（新增 Pillow/pystray）。

---

## v1.1.0 — 2026-12-24

**主题：默认改为「简易向导」（回应「不够简单，微信发别人对方不会用」）。**

### 新增
- 默认进入 `#wiz` 向导层：首页 3 个编号大按钮（主机共享 / 客户端连接 / 卡住修复）+ UOS 入口 + 专业模式入口；专业模式保留原 8 页并在侧栏加「← 返回简易向导」。
- 后端新增 `/api/printers`、`/api/share_printer`、`/api/discover`（同网段 445/9100/515 扫描）、`/api/remote_shares`（net view 解析）、`/api/test_page`、`/api/host_prepare`（共享→兼容→LPD→防火墙→重启服务一键编排）。
- 主机向导：选打印机 + 自动猜共享名 + 兼容项默认勾选（带说明）+ 逐项结果 + 可复制的 IP 与话术。
- 客户端向导：探测 → 读共享列表点选 → 失败页三办法（复制让对方开程序的话术 / 填对方账号凭据 / 改走 9100）→ 成功页 + 打印测试页。
- 修复向导：清队列 + 重启服务 + 本机打印机列表逐个打印测试页；专业模式保留原「清队列」卡片（带确认）。
- 界面自动跳过虚拟打印机（PDF/XPS/Fax/OneNote 等）。
- 新增 `dist/打印急救箱-微信发送.zip`（仅含 exe，规避微信拦截 exe）。

### 验证
- 无头 Edge 走查向导全部页面与失败/成功分支；冻结测试版验证页面与新接口。
- 已知问题：首页顺序仍是「主机/客户端」在前；输入框仍较多；每次双击仍新开浏览器页签；无托盘；程序旁仍生成目录（均在 v1.2 处理）。

---

## v1.0.0 — 2026-12-24

**主题：把腾讯文档沉淀的现场流程做成单文件离线工具箱。**

### 内容
- 后端：纯标准库 HTTP 服务（仅 `127.0.0.1` 随机端口 + 随机令牌 + Host 校验），全部 PowerShell 经 `-EncodedCommand` 执行、环境变量传参、JSON 回传；本地服务心跳退出机制（后由 v1.2 改为托盘常驻）。
- 专业工作台 8 页：总览体检 / 连通探测 / 主机端修复（清队列、建端口、5 项兼容注册表含备份、启用 LPD、防火墙、本机共享）/ Windows 客户端（方式 A 共享、方式 B IP 直连、凭据、错误码诊断）/ UOS·麒麟连接卡 / 驱动仓库 / 应急包导出（`PRINT-KIT`，GBK+CRLF）/ 运行日志。
- `kit_files.py`：应急包 10 个文件（4 bat + 启用 LPD + reg + 先看我 + UOS 操作卡）。
- 打包：PyInstaller 单文件、`--uac-admin` 清单；图标「印」。
- 验证：脚本语法解析全部通过；接口与界面走查；导出包 GBK 校验；未在提权会话实跑全部系统修改。

---

## 项目约定（给后来人）

- 界面文案面向 45–70 岁非技术用户：按钮用「点这里 + 结果」的人话，不写 SMB/445/端口/驱动名；术语只在专业模式出现。
- 主流程默认 0 输入；必须填的一律折叠进 `details.wz-manual`，且预填默认值；任何输入框旁边都要有「不用填，自动找」的替代路径。
- 所有写操作先备份/可还原，并写入 `ledger.json`；删除程序不得影响已配置的打印。
- 每次发版更新本文件（新版本加在最上面），并同步 README 的「已知限制/未实测项」。
