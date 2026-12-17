# FioriGo · 飞驰

**轻量 Windows 桌面导航器：集中管理多套 SAP 公有云系统，一键在 Chrome 中打开。**

FioriGo 只做两件事——**聚合系统入口**、**启动本机浏览器**。它不保存、不代填、不传输任何
账号密码，登录始终在你自己的 Chrome 里完成；Chrome Profile 按 `客户 × 环境 × 身份` 隔离，
多套系统、多个账号并行使用互不串号。

> 适用人群：需要频繁在多套 SAP 公有云环境间切换的业务、运维、开发人员。

> **开源许可证：[MIT](LICENSE)** —— 可自由使用、修改、分发，需保留版权与许可声明。

## 核心特性

- **一键直达**：客户 / 环境两级导航，点击环境卡片即用本机 Chrome 打开对应地址，保留地址栏便于复制。
- **登录态隔离**：Profile 按 `客户 × 环境 × 身份` 隔离，多用户、多系统并行不互相顶号。
- **密码不落地**：不保存 SAP 账号密码、不做 SSO、不自动填表，凭据交给 Chrome 由用户自行管理。
- **健康自检**：点「刷新」手动检查连通性；异常环境显示红灯，打开前二次确认，不阻断用户判断。
- **拖拽排序**：常用环境置顶，顺序按客户保存；无检查结果的卡片点击时会先即时检查一次。
- **零运行时依赖**：目标机无需 Python / WebView2 / CEF，仅依赖本机已安装的 Google Chrome。
- **两套打包路线**：`build_fsp.py`（fspack，支持 Win7 SP1，产出 NSIS 安装包）/ `build_pyinstaller.py`（PyInstaller，onedir 或 onefile，Win8+）。
- **克制的设计**：无系统标题栏的方角窗口、自绘顶部条、连续 1px 边框、原生轻量投影；无后台驻留、无自动更新、无数据上传。
- **小游戏彩蛋**：连点页脚「作者」5 次打开 4×4「关灯」游戏；窗口与工具窗口同构（同款标题栏、2px 签名线、灰底玩法条与页脚），标题／玩法／成绩分层呈现，不出现「摸鱼中」等暴露字样，保留低调的偷感。标题栏不放关闭按钮，唯一关闭入口在右下角页脚，关闭游戏只回到工具窗而不会误退出程序。挑战最少步数，成绩只记本次运行，不写文件。没有主题切换，也没有隐藏快捷键。

## 快速开始

**终端用户**：双击发行包中的 `FioriGo_v0114.exe` → 在环境列表点击目标环境即可。
免安装版需保证 `systems.json` / `clients.json` 等配置与 exe 同目录；安装包版直接双击安装。

**开发者**：

```bash
uv sync                       # 安装运行环境（Python 3.12.10）
uv run python desktop/main.py # 从源码启动

python build_fsp.py           # fspack → dist/ + NSIS 安装包（支持 Win7）
python build_pyinstaller.py   # PyInstaller onedir
python build_pyinstaller.py onefile   # PyInstaller 单文件 exe
```

> 首次从源码运行前，把 `systems.example.json` / `clients.example.json` 分别复制为 `systems.json` / `clients.json` 并填写实际地址；这两个真实配置文件不入库。

## 文档导航

- **功能说明书**（行为、配置、限制的完整说明）：见下文
- **版本历史**：[CHANGELOG.md](CHANGELOG.md)
- **配置模板**：`systems.example.json`、`clients.example.json`
- **构建依赖**：`requirements-build.txt`（fspack）、`requirements-build-pyinstaller.txt`（PyInstaller）

## 目录结构

| 目录 | 用途 |
|------|------|
| `shared/` | 桌面与移动端共用逻辑：配置模型、健康检查、日志、路径约定 |
| `desktop/` | Windows 桌面端：tkinter 界面、Chrome 启动、程序入口 |
| `mobile/` | 移动端（Kivy，Android 优先）：界面、系统浏览器调用、buildozer 配置；iOS 仅预留 |
| `tools/` | 开发期工具：`png2ico.py`（PNG → Windows 多尺寸 ico） |
| `assets/` | 图标资源；`fiorigo.png` 是本地图标源图，不入库 |

> 移动端登录统一调用系统浏览器，不保留桌面端的 Chrome Profile 登录态隔离；两端共享 `v0.1.14` 版本号。
> Android 打包前需把 `shared/` 复制到 `mobile/shared/`（buildozer 只打包 spec 所在目录）；当前仅预留 iOS，不出包。

---

# 飞驰 FioriGo 功能说明书

| 项目 | 内容 |
|------|------|
| 产品英文名 | FioriGo |
| 产品中文名 | 飞驰 |
| 程序版本 | v0.1.14 |
| 文档版本 | V1.0 |
| 文档日期 | 2026-12-16 |
| 文档状态 | 已确认 |
| 版本说明 | 见 [CHANGELOG.md](CHANGELOG.md) |
| 适用用户 | 需要访问 SAP 公有云多套系统的业务 / 运维 / 开发人员 |
| 软件形态 | Windows 桌面程序（exe + runtime 目录），可选 NSIS 安装包 |
| 窗口外观 | 无系统标题栏的圆角窗口，自绘顶部条（可拖动、最小化、关闭），1px 柔和边框 |

---

## 1. 产品目标

提供一个轻量 Windows 桌面导航器，集中管理并快速打开多套 SAP 公有云系统地址。

用户双击 exe 后，看到当前客户的环境列表；点击某个环境，程序调用本机已安装的
Google Chrome 打开对应地址，用户在 Chrome 页面内自行输入用户名和密码完成登录。

本产品不自动输入账号密码、不保存 SAP 用户名和密码、不实现 SSO，仅承担
"系统入口聚合" 和 "浏览器启动" 职责。

## 2. 已确认需求摘要

### 2.1 技术环境

- 开发语言：Python 3.12.10（与 fspack 打包内嵌运行时版本一致）
- 操作系统：Windows 7 SP1 及以上（Win7 需预装 UCRT / KB2999226）
- 架构：x86_64（64 位）
- 用户权限：普通用户即可运行，无管理员权限
- 电脑配置：面向低配置电脑，尽量轻量
- 软件形态：exe + runtime 目录（免安装，双击运行）；可选 NSIS 安装包
- 外部运行时：不依赖本机 Python / WebView2 / CEF；仅以本机已装 Chrome 为前置条件
- 打包工具：两套可选——fspack（`build_fsp.py`，支持 Win7 + NSIS 安装包，默认）；
  PyInstaller（`build_pyinstaller.py`，Win8+，免 DPI 困扰），详见附录 A

### 2.2 浏览器方案

- 调用本机已安装的 Google Chrome，不内嵌浏览器内核、不打包 Chrome
- 不采用 CEF / WebView2，保留 Chrome 地址栏
- 未检测到 Chrome 时给出明确错误提示

### 2.3 系统与客户范围

- 系统类型：SAP S/4HANA Cloud Public Edition
- 支持**多客户**，每个客户可配置自己的环境清单，例如：
  - 客户 A（customer_a）：CBC / Starter / Customizing / Quality / Development / Production
  - 客户 B（customer_b）：CBC / Starter
- 环境显示名：底层 key 不变，仅更换展示文案（如 `starter` 显示为 `S 系统`）
- 每个客户的系统地址可单独配置；未单独配置的环境回退到全局地址

### 2.4 登录方式

- 当前没有 SSO，登录方式为用户名 / 密码
- 用户点击环境后，仅自动打开对应 URL；账号密码在 Chrome 页面内手动输入
- 登录器不保存、不代填、不传输用户密码

风险提示：SAP 官方更建议对 SAP 应用使用 SSO / MFA；本方案按当前现状设计，不引入 SSO。

### 2.5 登录态与会话

- 需要保存登录态，且不同维度之间互不共享
- Chrome Profile 按 **客户 × 环境 × 身份** 三级隔离，目录位于程序目录下 `profiles/`
- 首次使用：点击环境 → 在 Chrome 中登录一次 → 下次打开同一组合自动保持登录
- 同一环境换人：选择对应身份；不同身份使用独立 Profile，可同时保持多个登录态

### 2.6 网络与健康检查

- 健康检查作为**诊断**信息显示；红灯（非正常）时打开前二次确认，用户可取消或选择「仍然打开」
- 采用**手动检查**：启动与切换环境均不自动发请求；仅点击页脚「↻ 刷新」时检查当前环境，重复点击会重新请求
- 未检查的环境状态点显示为灰色

### 2.7 日志要求

- 记录操作日志，默认保存在 `%USERPROFILE%\FioriGo_logon_logs\`
- 按日分文件：`FioriGo_logon_YYYYMMDD.log`，单文件超 10MB 滚动，保留最近 90 天
- 每条日志含固定字段：时间、级别、user、version、action、env、result、elapsed
- 当前版本记录：程序启动、布局保存失败等事件
- 禁止记录：SAP 用户名 / 密码、Cookie、Token、Authorization Header、带敏感参数的完整 URL

### 2.8 配置与更新

- 无自动更新；升级时重新打包并下发新 exe
- 系统地址通过 `systems.json` 配置，支持按客户定制；用户可在 exe 同目录直接编辑
- 客户清单通过 `clients.json` 配置

### 2.9 安全与分发

- 无代码签名证书时，由 fspack 自动嵌入 PE 版本信息、manifest 与图标，降低杀软误报
- 若仍被安全软件拦截，可提交杀软白名单，或购置 Authenticode 证书后在配置中启用签名
- 代码签名有助于标识发布者，但不能保证 SmartScreen 首次提示完全消失

---

## 3. 产品形态说明

本产品的准确描述：**Windows 桌面 SAP 系统导航器，调用本机 Chrome 打开指定 SAP 系统地址。**

- 不是"内嵌 Chrome 浏览器"
- 不把 Chrome 打包进 exe
- 不替代 Chrome，也不接管用户账号密码
- 只负责：选择客户与环境 → 启动 Chrome → 打开 URL

## 4. 用户使用流程

### 4.1 启动流程

1. 用户双击 `FioriGo_v0114.exe`
2. 程序启动，不弹出命令行窗口
3. 检查本机 Chrome 是否安装；未安装则显示错误提示
4. 显示主界面，各环境状态点为灰色（未检查）
5. 若存在配置文件读取等问题，以横幅提示，但不阻断基本操作

### 4.2 主界面流程

界面自上而下分为四区：

1. **客户展示区**：居中展示当前客户 LOGO，两侧为对称渐隐装饰翼线；右侧 `⌄` 可切换客户
   - LOGO 自带字标时不再叠加客户名称文字，避免信息重复
2. **环境胶囊条**：最多置顶 3 个环境，胶囊可拖拽排序；其余收进右侧「更多」
   - 状态点：已检查按结果着色（正常 / 异常），未检查为灰色
   - 当前环境用满宽下划线标识
3. **详情区**：展示当前环境的图标、名称与状态副标题；点击图标或卡片即打开系统
   - 多身份时显示「登录身份」下拉，单身份时不显示
4. **页脚**：左「↻ 刷新」/ 中版本与作者 / 右「日志」
   - 「刷新」手动检查当前环境状态；点一次查一次，不自动检查

「更多」菜单中每行可点击切换环境，或用 `⠿` 手柄拖拽置顶排序。

### 4.3 打开系统流程

1. 用户点击环境图标或详情卡
2. 程序按当前客户与环境解析 URL（客户专属地址优先，回退全局地址）
3. 若该环境最近一次健康检查为红灯（非正常），弹确认框：[取消] / [仍然打开]
   - 选「取消」：不打开浏览器；选「仍然打开」：照常打开
   - 未检查或绿灯（正常）不弹窗，直接打开
4. 启动本机 Chrome，使用 `客户×环境×身份` 对应的独立 Profile 目录，打开目标 URL
5. 用户在 Chrome 中手动登录

健康检查为诊断信息；红灯只做一次确认，不硬性禁止打开。

## 5. 功能设计

### 5.1 客户与环境模型

- 客户由 `clients.json` 定义，含 id、名称、LOGO、是否自带字标、环境清单
- 环境 key 与展示名分离，展示名由程序内置映射提供
- 每个客户可单独配置环境地址；缺省回退到 `systems.json` 的 `systems` 段

### 5.2 调用 Chrome 打开系统

- 通过注册表 App Paths、常见安装路径、PATH 检测 Chrome
- 使用独立 `--user-data-dir` 实现登录态隔离
- 保留 Chrome 地址栏，用户可自行切换标签页、复制地址、登录、下载、打印
- Chrome 已在运行时，新请求通常作为新标签页交给现有实例

### 5.3 地址栏

- 采用标准 Chrome 窗口，地址栏可见，用户可查看 / 复制 / 调整 URL

### 5.4 登录态保存与环境隔离

- Profile 目录：`profiles/{客户}_{环境}_{身份}/`
- 不同客户、环境、身份之间登录态完全隔离
- 登录器不读取 Cookie / Token / 密码
- 清理 Chrome Cookie 会导致重新登录；登录态保存在用户本机，程序与系统中均无密码

### 5.5 健康检查

- 手动检查：启动与切换环境均不自动请求；仅点页脚「↻ 刷新」检查当前环境，点一次查一次
- 判定规则：

| 情况 | 状态 |
|------|------|
| HTTP 200 / 302 / 401 / 403 | 正常 |
| HTTP 5xx | 服务异常 |
| DNS 解析失败 / 连接超时 / 连接失败 | 不可达 |
| 网络不可达 | 网络异常 |
| SSL 证书错误 | 证书异常 |
| 未配置地址 | 未配置 |

- 说明：302 / 401 / 403 不代表系统不可用；检查不执行登录、不判断账号权限
- 检查仅作诊断；红灯时打开前二次确认，用户仍可强行打开

### 5.6 操作日志

- 路径：`%USERPROFILE%\FioriGo_logon_logs\`
- 文件名：`FioriGo_logon_YYYYMMDD.log`，超 10MB 滚动，保留 90 天
- 字段示例：

| 字段 | 示例 |
|------|------|
| 时间 | 2026-12-15 22:19:05 |
| 级别 | INFO / WARN |
| 用户 | 本机 Windows 用户名 |
| 版本 | v0.1.14 |
| 操作 | 启动程序 / 布局保存 |
| 结果 | 成功 / 失败 |
| 耗时 | 0 |
| 消息 | 启动 v0.1.14 \| 客户 2 \| 环境 6 \| 启动项 6 |

- 禁止记录：SAP 用户名 / 密码、Cookie、Token、Authorization Header、带敏感参数的完整 URL

### 5.7 单文件说明

当前形态为 **exe + runtime 目录 + 可选 NSIS 安装包**，不是单文件 exe。

- `fsp b` 产出 exe 与 runtime 目录；`fsp p` 产出 NSIS 安装包
- 不内嵌 Chrome、不使用 PyQt / CEF / WebView2 / Selenium / Playwright
- 运行时会生成必要用户数据：Chrome Profile 目录、操作日志目录；这些属于运行数据，不是安装依赖

### 5.8 代码签名与误报

- 当前无代码签名证书，不做签名
- fspack 自动嵌入 PE 资源段（版本信息 / manifest / 图标）降低误报
- 若被 360 等拦截：提交杀软白名单，或购置 Authenticode 证书后配置签名

---

## 6. 用户体验设计

推荐体验：**导航器 + 标准 Chrome 窗口**

- 导航器是轻量控制面板，只做入口聚合
- Chrome 负责标签页、地址栏、下载、打印、密码管理、Cookie、证书异常等
- 客户 LOGO 居中展示，扁平化信息层级，单卡详情，避免多窗口与重复信息
- 低配电脑上不自建浏览器窗口，显著降低资源占用

## 7. 技术方案概要

### 7.1 技术栈

| 层级 | 技术 |
|------|------|
| 开发语言 | Python 3.12.10（打包内嵌运行时版本） |
| GUI | tkinter（标准库） |
| 健康检查 | urllib（标准库），点「刷新」手动检查 |
| 浏览器调用 | 本机 Google Chrome |
| 会话隔离 | Chrome `--user-data-dir`，按 客户×环境×身份 隔离 |
| 图像处理 | Pillow（随包打入） |
| 打包 | fspack（默认，exe / NSIS 安装包）；另可选 PyInstaller（onedir） |
| 日志 | 本地文件日志（标准库） |
| 签名 | 当前未配置；支持后续接入代码签名证书 |

### 7.2 架构

```
用户
 │
 ▼
FioriGo_v0114.exe
 │
 ├─ 配置模块（clients.json / systems.json / layout.json）
 ├─ Chrome 检测与启动模块
 ├─ 健康检查模块（手动刷新）
 ├─ 日志模块
 ├─ Profile 路径管理（客户×环境×身份）
 │
 ▼
本机 Google Chrome
 │
 ├─ {客户}_{环境}_{身份} Profile ...
```

## 8. 不包含的功能

- 内嵌浏览器
- SSO 登录
- 自动输入用户名密码 / 保存 SAP 密码
- 多用户集中管理 / 后台配置中心
- 自动更新
- Mac / Linux / 移动端支持
- 跨环境共享登录态
- Chrome 安装包的自动下载安装

## 9. 验收标准

### 9.1 安装与启动

- 用户无需安装 Python，无需管理员权限
- 双击 exe 可运行，不弹出命令行窗口
- Windows 7 SP1 及以上可运行（Win7 需 UCRT）
- 提供 x86_64 版本

### 9.2 功能验收

- 展示当前客户的环境，支持多客户切换
- 点击环境后调用本机 Chrome，地址栏可见
- 登录态按 客户×环境×身份 保存且互不共享
- 健康检查仅点「刷新」时执行，状态显示正确；红灯时打开前二次确认但不阻断
- 环境可拖拽排序，排序结果持久化，启动默认打开排序第一的环境
- 日志写入 `FioriGo_logon_logs`，不含密码与敏感 Token
- 无自动更新

### 9.3 安全验收

- 不保存 SAP 用户名与密码
- 日志不记录敏感信息
- 未安装 Chrome 时有明确提示
- 已通过 PE 资源段降低误报；签名证书为后续可选项

## 10. 关键设计决策（已确认）

| 议题 | 结论 |
|------|------|
| 外部依赖 | 不依赖 Python / WebView2 / CEF；以本机已装 Chrome 为前置条件 |
| 配置文件 | 采用 exe + 外部配置文件（clients.json / systems.json），可编辑，不作为单文件 |
| 交付架构 | 仅 x86_64；Win7 SP1 及以上通过 fspack 兼容层支持 |
| 健康检查 | 点「刷新」手动检查、仅作诊断、红灯二次确认后可打开 |
| 日志保留 | 按日分文件，保留 90 天，单文件 10MB 滚动，不自动上传 |
| Chrome 保存密码 | 不干预 Chrome 自带保存密码提示，由用户自行决定 |
| 应用名称与图标 | 飞驰 FioriGo；exe 名 `FioriGo_v0114.exe`；开源版用 fspack/Tk 默认图标 |
| 系统地址 | 通过 systems.json 配置，可按客户分别定制；该含地址文件不入库 |

## 11. 结论

本版本采用：

**Python 3.12.10 + fspack 打包（exe / NSIS 安装包）+ tkinter 轻量 GUI + 调用本机 Chrome
+ 按 客户×环境×身份 隔离 Profile + 手动刷新健康检查 + 本地日志 + 多客户可配置地址。**

该方案兼顾：免安装、低资源占用、快速打开 SAP 系统、保留地址栏、登录态隔离且不保存密码、
便于复制分发，并支持 Windows 7 及以上系统。

---

## 附录 A：打包发布（两套脚本，互不干扰）

项目提供两套独立打包脚本，按需选用其一，产物写在不同目录、互不影响：

| 脚本 | 打包器 | 产物目录 | 系统支持 | 安装包 |
|------|--------|----------|----------|--------|
| `build_fsp.py` | fspack | `dist/` | Win7 SP1 及以上 | 生成 NSIS setup.exe |
| `build_pyinstaller.py` | PyInstaller | `dist_pyinstaller/` | Win8 及以上 | 仅 onedir，无安装包 |

公共版本/路径/资源配置在 `build_common.py`，两套脚本共享，但不互相调用。
两者都只产出 x86_64、均不签名。

### A.1 fspack 路线（默认，支持 Win7）

fspack 原生支持 Win7 SP1 及以上，自动向 exe 嵌入 PE 版本信息、manifest 和图标，
并生成 NSIS 安装包（含 UCRT 检测）。

```
pip install -r requirements-build.txt
python build_fsp.py            # 同时产出 exe 与 NSIS 安装包
python build_fsp.py exe        # 只构建 exe（dist/FioriGo_v0114.exe + runtime）
python build_fsp.py installer  # 只生成安装包（复用已构建的 exe）
```

产物：

```
dist/FioriGo_v0114.exe
dist/release/FioriGo-0.1.14-py3.12.x-windows-x86_64-slim-setup.exe
dist/release/win7-compat-report.txt
```

要点：

- Python 版本固定 3.12.10，走 fspack 的 Win7 重编译 DLL 路径（3.12 系列中最后一个带二进制 embed 与 Win7 重编译 DLL 的版本）
- Win7 目标机需已安装 UCRT（KB2999226）；NSIS 安装包启动时检测并提示，Win10/11 自带
- 未配置代码签名证书，故不签名；若仍被拦截，可提交杀软白名单，或配置
  `[tool.fspack]` 的 `sign-exe-certificate` / `sign-exe-password` 后签名
- 构建时已把 `clients.json` / `systems.json` 等随包复制到 exe 同目录，用户可直接编辑

### A.2 PyInstaller 路线（Win8+，免 DPI 困扰）

PyInstaller 以 `--noconsole` 打包，双击不弹黑色控制台窗口；exe 不声明 DPI
感知，界面由 Windows 整体缩放，不受 125%/150% 显示比例影响。但 PyInstaller
6.x + Python 3.12 不支持 Win7。

```
pip install -r requirements-build-pyinstaller.txt
python build_pyinstaller.py          # 构建 onedir 程序
python build_pyinstaller.py clean    # 清理旧产物与缓存
```

产物（与 fspack 的 `dist/` 完全隔离）：

```
dist_pyinstaller/FioriGo_v0114/FioriGo_v0114.exe
dist_pyinstaller/FioriGo_v0114/_internal/...
```

要点：

- 此路线不生成 NSIS 安装包；分发时打包整个 `dist_pyinstaller/` 目录
- 目标机需 Win8 及以上；同样无需本机 Python
- 两套脚本可同时存在于工作区，产物目录不同，切换打包方式不需清理另一套

## 附录 B：配置文件说明

从源码/仓库运行时，先把两个模板复制为实际配置再按需填写：
`clients.example.json` → `clients.json`，`systems.example.json` → `systems.json`。
这两个实际文件含客户名称与 SAP 地址，已在 `.gitignore` 中排除，不会入库。

- `clients.json`：客户清单（id、名称、LOGO、`logo_has_text`、环境列表），顶层 `default` 为默认客户
- `systems.json`：`systems` 为全局地址兜底；`clients` 段按客户 id 定制各环境地址
- `layout.json`：用户拖拽排序结果（按客户保存置顶顺序），决定默认打开的环境
- `identities.json`：由程序维护的身份槽位事实来源

升级版本时，除 `shared/config.py` 的版本号外，还需同步更新 `pyproject.toml` 的
`[project.scripts]` 入口名（决定 exe 文件名，如 `FioriGo_v0114`）。
