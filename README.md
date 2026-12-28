# Device Bridge
[English](README-EN.md)

Windows x64 本机插件，让 AI 操作网页和桌面软件，同时不占用你的鼠标、键盘和前台窗口。

## 安装

以下步骤从仓库安装，可以直接交给能运行命令的 AI 执行。已有安装包时改看[安装方法](portable/INSTALL.md)，不用编译主程序。

**1. 准备环境**：64 位 Windows 10 或 11、Edge、Git、[.NET 9 SDK](https://dotnet.microsoft.com/download/dotnet/9.0) 和 Python 3.11 以上。用 `dotnet --list-sdks` 和 `python --version` 确认。

**2. 编译并测试**：放在准备长期保留的文件夹里，在 PowerShell 中依次运行：

```powershell
git clone https://github.com/jeffrey0328/device-bridge.git
cd device-bridge
Set-ExecutionPolicy -Scope Process Bypass -Force
./build.ps1
python -m venv "$env:LOCALAPPDATA\WindowsVisionMcp\control"
$py = "$env:LOCALAPPDATA\WindowsVisionMcp\control\Scripts\python.exe"
& $py -m pip install pillow==12.2.0 playwright==1.66.0
dotnet build tests/harness/BgHarness.csproj -c Release -o tests/harness/bin/run
& $py -B tests/drivers.py
```

`Set-ExecutionPolicy` 只对当前窗口生效，用来允许运行编译脚本。最后一步是准入测试，约一分钟，会短暂显示几个测试窗口，不使用你的鼠标键盘。期间不要点进或挡住测试窗口。`background-browser` 和 `window-messages` 应显示 `PASS`；没装 Cua Driver 时 `cua-driver` 显示 `SKIP`，不影响操作网页。显示 `FAIL` 的驱动不会启用，重跑仍失败时先看给出的原因。

**3. 接入 AI 软件**，二选一，不要重复添加：

- 软件支持插件时，导入整个文件夹，技能会一起加载。
- 否则运行 `./bin/WindowsVision.exe --configure <软件>` 预览，确认后加 `--apply`。可用名称见[安装方法](portable/INSTALL.md)。技能在 `skills` 文件夹，另行导入。

**4. 确认**：重新连接后应有 26 个工具。调用 `control_drivers`，至少两个驱动的 `verified` 为 `true`。

**可选**

- 操作桌面软件：安装 Cua Driver，再重跑准入测试。
- 让视觉模型独立完成整项任务：配置模型密钥。不配置也能按名字或截图逐步操作。

两项的做法都在[安装方法](portable/INSTALL.md)的“控制环境”。更新时 `git pull` 后重新编译，再跑一遍准入测试。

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
