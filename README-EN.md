# Device Bridge
[中文](README.md)

Windows x64 plugin that lets an AI operate web pages and desktop programs without taking your pointer, keyboard or foreground window.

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
