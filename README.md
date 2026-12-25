# Device Bridge
[English](README-EN.md)

Windows x64 本机插件。用 Freefall 0.18.1 接入 Skydive，持续看主屏并操作应用或网页。需要有访问权限的账号和网络。运行包中含第三方程序和许可，详见 [Freefall](freefall/README.md)。

## 使用

按[安装方法](portable/INSTALL.md)加载插件。应用任务看[软件操作](skills/windows-background/SKILL.md)，网页任务看[网页操作](skills/edge-background/SKILL.md)。助手从业务要求中提取目标、授权范围和判断标准，一次交给 Skydive。由它自己选择操作方法，正常步骤不用停下来等回复。

| 目标 | 工具 |
|---|---|
| 连接并执行 | `freefall_start`，真实任务共享整个主屏并使用前台输入，`sandbox` 只使用虚拟画面 |
| 同一连接中干预 | `freefall_status` 看进度，`freefall_send` 追加指令，`freefall_stop` 断开 |
| 独立核验 | `app_` 和 `web_` 工具定位窗口、按授权切前台、查看画面和状态；可选扩展只读 |

一次仅允许一个桥接会话，默认 120 秒，最长 900 秒。主屏授权不等于单窗口隔离。回复是画面标注，保存或发送成功要回读。旧版直接写入工具已移除，依赖它们的脚本需迁移。需要立即停止时连按两次 Esc。

## 开发与验证

用 .NET 9、PowerShell、Node.js 和 Python。在插件根目录运行 `./publish.ps1` 生成 `bin` 和 `dist/runtime`。执行 `python tests/groups.py`、`python tests/clients.py`、`python tests/flight.py dist/runtime/WindowsVision.exe` 和 `node --test tests/*.test.cjs`。会话测试加 `--sandbox` 时使用真实订阅。`python package.py` 生成并验证 ZIP、MCPB 和校验清单。

根目录 `plugin.json` 和 `mcp.json` 为便携规范，`.codex-plugin`、`.claude-plugin` 和 `.mcp.json` 为适配入口。配置测试核验生成的本机命令和协议，不代表已在所有客户端界面实测。
