# Device Bridge 2.0.1 · Windows x64

解压整个 ZIP 到长期保留的目录。MCPB 的运行目录是 `server`。本机 stdio 服务带 .NET 运行时，`freefall` 子目录中两个程序必须放在一起。仅本地录屏另需 Python、Pillow 和 imageio-ffmpeg。

## 加载方式

- 支持 Agent Plugins 的客户端可导入整个目录。使用 `type=local` 的客户端将 `mcpServers.device-bridge.command` 设为单元素数组，指向 `./WindowsVision.exe`，按客户端要求保留本地配置格式。已由插件加载时不要重复添加服务。
- 单独使用 MCP 时，运行 `.\WindowsVision.exe --configure cursor` 预览，确认后加 `--apply`。可用 `--file` 指向 JSON 或 JSONC 文件。工具只合并本服务，冲突时停止，修改前备份。参数还支持 `claude-code`、`claude-desktop`、`vscode`、`copilot`、`windsurf`、`gemini`、`cline`、`cline-cli`、`opencode`、`opencode-v1` 或 `generic`。技能可从 `skills` 导入。
- 重新发现服务后，应有 27 个工具。`--group app` 只加载软件工具及四个会话工具，`--group web` 只加载网页工具及四个会话工具。

## 连接和操作

1. 先调用 `freefall_status` 核实文件可用。使用已有的本机登录，或在运行目录执行 `.\freefall\freefall.exe --login`，需要有 Skydive 访问权限的订阅。`--probe` 可诊断登录。连接测试使用 `target=sandbox`，占用订阅额度。
2. 默认读本机代理环境。已指定 `FREEFALL_RTC_HTTP_PROXY` 时使用该值；否则检测 `HTTPS_PROXY` 的本机 HTTP 代理供 WebRTC 使用。不要将个人凭据写入插件。
3. 操作前确认允许共享主屏并使用前台输入。插件关闭麦克风、唤醒词、额外规划器与任务记忆。一次下发目标、授权范围和判断标准，Skydive 自主执行。查看进度不会打断操作，途中可追加或停止。连续按两次 Esc 可紧急中止。切换窗口或锁屏会触发停止；主屏共享并非窗口级隔离。
4. 只读扩展可选。仅在需要精确的后台页面或编辑器核验时运行 `Install-Edge.cmd` 或 `Install-Chrome.cmd`，按提示加载或更新扩展。它需要 HTTP 和 HTTPS 网站权限。每个浏览器只连接一个用户配置，看到 ON 后按目标网址调用 `web_tabs` 核对。旧版的网页写入、修改编辑器和后台输入接口已经移除。

## 卸载

停掉当前会话，只移除相应客户端的插件或服务配置。若有其他客户端共享主机或扩展，保留它们。
