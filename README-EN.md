# Device Bridge
[中文](README.md)

Local Windows x64 plugin using [Freefall 0.18.1](freefall/README.md) and Skydive. Requires network access and an eligible account. Binaries and licenses are bundled.

## Operation

See [installation](portable/INSTALL.md), [desktop](skills/windows-background/SKILL.md) and [browser](skills/edge-background/SKILL.md). Delegate the goal, scope and decision criteria once. Skydive chooses how to act without waiting for routine approvals. `freefall_start` shares the entire primary monitor and uses foreground input, or a synthetic screen for `sandbox`. Use `freefall_status`, `freefall_send` and `freefall_stop` on that connection. The `app_` and `web_` tools provide window selection, activation and independent checks. The optional extension is read-only.

One session at a time; default 120 seconds, maximum 900. Screen sharing is not window isolation. Verify writes independently of ink labels. Legacy write tools are retired; migrate dependent scripts. Press Escape twice for an emergency stop.

## Build and verify

Use .NET 9, PowerShell, Node.js and Python. Run `./publish.ps1`, `python tests/groups.py`, `python tests/clients.py`, `python tests/flight.py dist/runtime/WindowsVision.exe`, `node --test tests/*.test.cjs` and `python package.py`. Add `--sandbox` to the flight test only for a live subscription check. Packaging validates the ZIP, MCPB and generates checksums.

Root manifests are portable. Compatibility entries live in `.codex-plugin`, `.claude-plugin` and `.mcp.json`. Configuration tests cover generated commands and protocols, not every client UI.
