# Device Bridge
[中文](README.md)

Windows x64 plugin that lets an AI operate web pages and desktop programs without taking your pointer, keyboard or foreground window.

## Install

These steps install from the repository and can be handed to an AI that runs commands. With a release package, follow the [installation guide](portable/INSTALL.md) (Chinese) instead; the program is already compiled there.

**1. Prerequisites**: 64-bit Windows 10 or 11, Edge, Git, the [.NET 9 SDK](https://dotnet.microsoft.com/download/dotnet/9.0) and Python 3.11 or later. Check with `dotnet --list-sdks` and `python --version`.

**2. Build and test**: in a folder you intend to keep, run in PowerShell:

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

`Set-ExecutionPolicy` applies to this window only and allows the build script to run. The last step is the admission test. It takes about a minute and briefly shows a few test windows without using your pointer or keyboard. Do not click into them or cover them. `background-browser` and `window-messages` should print `PASS`; without Cua Driver, `cua-driver` prints `SKIP`, which does not affect web pages. A driver that prints `FAIL` stays disabled; if it fails again, start from the reason given.

**3. Connect your AI app**, one of the two, not both:

- If it supports plugins, import the whole folder. The skills load with it.
- Otherwise run `./bin/WindowsVision.exe --configure <app>` to preview, then add `--apply`. Names are in the [installation guide](portable/INSTALL.md). Import the `skills` folder separately.

**4. Confirm**: after reconnecting there are 26 tools. In `control_drivers`, at least two drivers have `verified` set to `true`.

**Optional**

- Desktop programs: install Cua Driver and run the admission test again.
- A visual model that completes whole tasks alone: configure a model key. Without one, step-by-step work by name or picture still works.

Both are described in the [installation guide](portable/INSTALL.md). To update, run `git pull`, build again and repeat the admission test.

## Two ways to operate a page

| Way | What you see | Sign-in |
|---|---|---|
| Visible (`visible`) | One more window of your own browser, live | Your existing session |
| Background (`background`) | No window | Separate profile, one sign-in per site |

You choose. If it is unclear the AI asks first and never picks for you. Desktop programs are operated in their own window.

## Structure

| Layer | Location | When the technology changes |
|---|---|---|
| Interface | `src/Control.cs` and the `control_*` tools | Unchanged |
| Safety | `control/safety.py`, `control/host.py` | Unchanged |
| Drivers | [`drivers`](drivers/README.md) (Chinese) | Add or replace a folder |
| Visual models | `control/models.json` | Edit the list |

Three drivers are included: messages to a browser window, a windowless browser, and [Cua Driver](https://github.com/trycua/cua). Each rates the target and the best one is used. A driver is enabled only after it passes the non-interference test on this computer, and it refuses what it cannot do.

## Use

See [installation and interfaces](portable/INSTALL.md) (Chinese), [web pages](skills/edge-background/SKILL.md) and [desktop programs](skills/windows-background/SKILL.md).

One target at a time. Clicking into the target window takes it over and stops the AI. A delegated task sends pictures of the target to the chosen model's service, without browser tabs, address or bookmarks. A model's claim of completion is not proof: reopen and check what was saved.

## Known limits

- A visible window must stay partly uncovered and not minimized, and takes no Ctrl shortcuts.
- Some desktop programs refuse background shortcuts, dragging or input on drawn surfaces.

## Build and verify

Use .NET 9, PowerShell and Python. `./publish.ps1` writes `bin` and `dist/runtime`.

```powershell
dotnet build tests/harness/BgHarness.csproj -c Release -o tests/harness/bin/run
python tests/groups.py bin/WindowsVision.exe
python tests/clients.py bin/WindowsVision.exe
& "$env:LOCALAPPDATA\WindowsVisionMcp\control\Scripts\python.exe" -B tests/drivers.py
python tests/task.py background qwen4-35b-a3b   # uses model credit
python package.py
```

`plugin.json` and `mcp.json` in the root follow the portable format; `.codex-plugin`, `.claude-plugin` and `.mcp.json` are adapters. The configuration tests check generated commands and the protocol, not every client's interface.
