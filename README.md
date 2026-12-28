# Device Bridge
[English](README-EN.md)

Windows x64 本机插件，让 AI 操作网页和桌面软件，同时不占用你的鼠标、键盘和前台窗口。

## 两种网页操作方式

| 方式 | 你看到什么 | 登录 |
|---|---|---|
| 前台（`visible`） | 你自己的浏览器里多一个窗口，能实时看到过程 | 沿用现有登录 |
| 后台（`background`） | 没有窗口 | 单独的配置，每个网站登录一次 |

由你决定用哪一种。没说清楚时 AI 会先问，不会自己选。桌面软件直接在原窗口里操作。

## 结构

| 层 | 位置 | 换技术时 |
|---|---|---|
| 统一接口 | `src/Control.cs` 和 `control_*` 工具 | 不变 |
| 安全检查 | `control/safety.py`、`control/host.py` | 不变 |
| 驱动 | [`drivers`](drivers/README.md) | 增加或替换文件夹 |
| 视觉模型 | `control/models.json` | 改配置 |

现有三个驱动：直接向浏览器窗口发消息、无窗口浏览器、[Cua Driver](https://github.com/trycua/cua)。系统会让每个驱动评估目标，自动选最合适的。驱动要在本机通过不抢键鼠的准入测试才能启用，做不到的操作会明确拒绝。

## 使用

见[安装方法和接口索引](portable/INSTALL.md)、[网页操作](skills/edge-background/SKILL.md)和[软件操作](skills/windows-background/SKILL.md)。

一次控制一个目标。你点进目标窗口就等于接管，AI 会停下。整项委托会把目标画面发给选定的模型服务，不含浏览器标签、地址栏和收藏夹。模型说完成不算数，保存结果要重新打开核对。

## 已知限制

- 前台方式要求窗口露出一部分，不能最小化，不支持 Ctrl 组合键。
- 部分桌面软件不接受后台快捷键、拖动或自绘画面上的操作。

## 开发与验证

用 .NET 9、PowerShell 和 Python。`./publish.ps1` 生成 `bin` 和 `dist/runtime`。

```powershell
dotnet build tests/harness/BgHarness.csproj -c Release -o tests/harness/bin/run
python tests/groups.py bin/WindowsVision.exe
python tests/clients.py bin/WindowsVision.exe
& "$env:LOCALAPPDATA\WindowsVisionMcp\control\Scripts\python.exe" -B tests/drivers.py
python tests/task.py background qwen4-35b-a3b   # 使用模型额度
python package.py
```

根目录 `plugin.json` 和 `mcp.json` 为便携规范，`.codex-plugin`、`.claude-plugin` 和 `.mcp.json` 为适配入口。配置测试核验生成的本机命令和协议，不代表已在所有客户端界面实测。
