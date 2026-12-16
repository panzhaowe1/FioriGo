# 版本说明（CHANGELOG）

本文件记录每个版本的变更。程序版本以 `src/config.py` 的 `APP_VERSION` 为准，
exe 文件名由 `pyproject.toml` 的 `[project.scripts]` 入口名决定。

## v0.1.12（2026-12-16）

- 新增四套窗口主题（小彩蛋）：`classic` / `slate` / `midnight` / `mist`，默认 `slate`
  （深石墨标题栏 + 左侧产品蓝色块 + 中灰边框），解决纯白窗口在应用中不易分辨的问题。
- 彩蛋入口：`Ctrl+Alt+Shift+T` 或连点页脚「作者」5 次呼出主题菜单；切换后重启生效。
- 主题偏好按 Windows 用户保存在 `%LOCALAPPDATA%\FioriGo\theme.json`，不入库、不随程序分发。
- 版本升级到 v0.1.12，exe 名 `FioriGo_v0112.exe`。

## v0.1.11（2026-12-16）

- 标题栏补回完整标题「飞驰 FioriGo · SAP系统导航器」。
- 修复自绘标题栏：最小化改为真正可用（无边框窗口临时脱离 overrideredirect 再最小化，
  并加入任务栏以便恢复），双击标题栏可最小化，最小化/关闭按钮顺序调整为常规左-右。
- 修正 exe 版本后缀规则：`0.1.10` 对应 `v0110`（此前误写为 `v020`）；本版为 v0.1.11 / `v0111`。
- 版本升级到 v0.1.11，exe 名 `FioriGo_v0111.exe`。

## v0.1.10（2026-12-16）

- 外观圆润化：去掉系统标题栏，改用自绘顶部条（标题 / 最小化 / 关闭，整条可拖动），
  并用 Windows SetWindowRgn 将窗口裁成四角圆角，外加 1px 柔和边框。
- PyInstaller 脚本新增 `onefile` 模式（`python build_pyinstaller.py onefile`），
  可产出单文件 exe；默认仍为 onedir。
- 版本升级到 v0.1.10，exe 名 `FioriGo_v0110.exe`。

## v0.1.9（2026-12-16）

- 打包脚本拆为两套、互不干扰：`build_fsp.py`（fspack，exe + NSIS，支持 Win7）
  与 `build_pyinstaller.py`（PyInstaller onedir，Win8+，免 DPI 缩放困扰）；
  公共配置抽到 `build_common.py`。产物分别写入 `dist/` 与 `dist_pyinstaller/`。
- 新增 `requirements-build-pyinstaller.txt`，两套构建依赖彼此独立。
- 修复高 DPI（125%/150%）下界面字号被放大、布局错乱：锁定 Tk scaling 到
  96 DPI 基准，内容区在任何系统缩放下保持设计尺寸。
- PyInstaller 路线补全：`--noconsole` 无黑窗、产物隔离、ASCII 依赖清单。
- 版本升级到 v0.1.9，exe 名 `FioriGo_v019.exe`。

## v0.1.8（2026-12-15）

- 开源合规：`app.ico`（客户品牌图标）从版本库移除并加入 `.gitignore`；
  本地保留供自用构建，开源构建回退到 fspack/Tk 默认图标。
- 打开体验：当前环境尚无检查结果时，点击环境图标会先即时检查一次（2 秒超时），
  红灯再弹确认，避免断网时直接打开一个打不开的页面。
- 交互修复：红灯二次确认窗口改用应用图标，不再是 Tk 默认羽毛图标。
- 打开前即时检查会保留用户已选的登录身份，不会重置回第一个身份。
- 版本说明：新增本 `CHANGELOG.md`。

## v0.1.7（2026-12-15）

- 版本升级到 v0.1.7，exe 名 `FioriGo_v017.exe`。
- 开源准备：新增 `.gitignore`，排除 Chrome Profile、日志、真实客户配置
  （`systems.json`/`clients.json`/`identities.json`/`layout.json`）、客户 LOGO 与
  缓存/构建产物；新增 `clients.example.json` 模板。
- README 中客户名称改为通用示例，避免泄露真实客户身份。
- 健康检查由「启动/切换自动检查」改为「仅点『刷新』手动检查」。
- 新增红灯环境打开前二次确认（取消 / 仍然打开），保留诊断不阻断原则。
- 健康状态点调亮加大：正常亮绿、非正常统一亮红，非正常状态文字加 ⚠ 提示。

## v0.1.6（2026-12-15）

- 版本统一到 v0.1.6，exe 名 `FioriGo_v016.exe`。
- 修复日志契约：启动改用 `setup_logging()`，日志版本号随版本变量输出。
- 打包工具从 PyInstaller 切换为 fspack，支持 Win7 SP1 并通过 PE 资源段降低误报。
- `requirements-build.txt` 改为纯 ASCII 注释，避免中文 Windows/GBK 下 pip 解析失败。
- 清理死代码与历史构建产物。

## v0.1.5 及更早

- 早期内部版本，未单独记录。历史日志保留在原日志目录，未删除。
