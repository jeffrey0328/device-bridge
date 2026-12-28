# Device Bridge 3.0.0 · Windows x64

本页适用于安装包；从仓库安装先看 README 的“安装”。

解压整个 ZIP 到长期保留的目录。MCPB 的运行目录是 `server`。本机 stdio 服务带 .NET 运行时，控制功能另需 Python 3.11 以上。

## 加载方式

- 支持 Agent Plugins 的客户端可导入整个目录。使用 `type=local` 的客户端将 `mcpServers.device-bridge.command` 设为单元素数组，指向 `./WindowsVision.exe`，按客户端要求保留本地配置格式。已由插件加载时不要重复添加服务。
- 单独使用 MCP 时，运行 `.\WindowsVision.exe --configure cursor` 预览，确认后加 `--apply`。可用 `--file` 指向 JSON 或 JSONC 文件。工具只合并本服务，冲突时停止，修改前备份。参数还支持 `claude-code`、`claude-desktop`、`vscode`、`copilot`、`windsurf`、`gemini`、`cline`、`cline-cli`、`opencode`、`opencode-v1` 或 `generic`。技能可从 `skills` 导入。
- 重新发现服务后，应有 26 个工具。`--group app` 加载软件工具及八个控制工具，`--group web` 加载网页工具及八个控制工具。

## 控制环境

1. 建立环境：`python -m venv %LOCALAPPDATA%\WindowsVisionMcp\control`，再用该环境安装 `pillow==12.2.0` 和 `playwright==1.66.0`。网页使用已安装的 Edge，无需下载浏览器。也可用环境变量 `DEVICE_BRIDGE_PYTHON` 指定其他 Python。
2. 操作普通桌面软件时，可选安装 [Cua Driver](https://github.com/trycua/cua) 0.87.0：把 `cua-driver.exe` 放到 `%LOCALAPPDATA%\WindowsVisionMcp\tools\cua-driver`，核对签名为 Cua AI, Inc.。
3. 驱动要先在本机通过准入测试才会启用。用 .NET 9 生成 `tests/harness`，再运行 `python tests/drivers.py`。测试会短暂显示几个测试窗口，不使用你的鼠标键盘。更新驱动后重测。
4. 整项委托需要视觉模型。模型列表在 `control/models.json`，可在 `%LOCALAPPDATA%\WindowsVisionMcp\models.json` 增加或覆盖。密钥放在同名环境变量，或同目录 `key_file` 指定的本机文件中，不作为工具参数传入。

## 使用

1. `control_drivers` 查看可用的驱动和模型。
2. `control_open` 打开一个目标。已打开的窗口传 `hwnd,pid`；网页传 `url` 和 `mode`：`visible` 在你的浏览器里开一个看得见的窗口，`background` 不显示窗口。`mode` 没有默认值，用户没说清楚就先问。`title` 要求标题保持包含某段文字，`region` 为 `x,y,宽,高`，多块用 `;` 隔开，限制点击范围。
3. 后台网页使用单独的浏览器配置。首次需要登录时传 `login=true`，由用户在弹出的窗口里自己登录，然后关闭会话重新打开。
4. 逐步操作用 `control_observe` 和 `control_act`。结果 `sent` 只表示已发出，`refused` 表示没有发出，`unknown` 表示必须先查看。
5. 整项委托用 `control_task`，写明目标、范围和验收条件，并指定 `model`。目标画面会发往该模型的服务，需先获得用户同意。把返回的 `wait` 命令在后台运行一次，结束时只给一条结果。`completed` 是模型的判断，仍要独立核对。`record=true` 把每一步的画面留在本机 `results` 目录。
6. `control_stop` 立即停止；`control_status` 查看状态。用户点进目标窗口、窗口最小化或被完全挡住时会自动停止。
7. `control_close` 释放目标。`window=true` 同时关闭本次打开的窗口；窗口没关掉说明有未回答的提示，通常是没保存。

直接操作浏览器窗口时不支持 Ctrl 组合键，用 Home、End、三击选行或拖选代替。后台网页支持常用组合键。

## 接口索引

| 用途 | 可用接口 |
|---|---|
| 控制 | `control_drivers`、`control_open`、`control_observe`、`control_act`、`control_task`、`control_status`、`control_stop`、`control_close` |
| 网页窗口 | `web_windows`、`web_attach`、`web_detach` |
| 网页核验 | `web_frame`、`web_observe`、`web_find_element`、`web_read_text`、`web_wait_for_change` |
| 网页预览 | `web_preview_start`、`web_preview_read`、`web_preview_stop` |
| 软件窗口 | `app_windows`、`app_frame`、`app_probe`、`app_inspect` |
| 软件预览 | `app_preview_start`、`app_preview_read`、`app_preview_stop` |

## 从 2.x 升级

Freefall、前台视觉通道、切前台工具和浏览器扩展已移除。请在 `edge://extensions/` 移除“Windows Vision · 网页核验与个人日志”。

## 卸载

关闭当前会话，移除相应客户端的插件或服务配置。本机数据在 `%LOCALAPPDATA%\WindowsVisionMcp`，其中含后台浏览器的登录状态。
