# 控制驱动

驱动决定怎样执行操作。接口、技能和安全检查都不写死某个驱动，换技术时只增加或替换这里的文件夹。

## 增加一个驱动

1. 新建文件夹，放一个 `driver.json` 和可执行程序。随插件发布的放在本目录；只在本机试用的放在 `%LOCALAPPDATA%\WindowsVisionMcp\drivers\<id>`，编号相同时本机的优先。
2. 实现下面的协议，语言不限。Python 可用 `control/sdk.py`。
3. 运行 `python tests/drivers.py <id>`。通过后才会在本机启用；驱动文件有任何改动都要重测。

## driver.json

| 字段 | 含义 |
|---|---|
| `id`、`name`、`description` | 编号、名称和适用范围 |
| `command` | 启动命令，`{python}` 表示控制环境的 Python |
| `targets` | `window` 操作已打开的窗口，`page` 操作无窗口网页 |
| `actions`、`keys` | 真正支持的动作和按键，做不到的不要写 |
| `needs_visible` | 目标被完全挡住就失效时填 `true` |

## 协议

标准输入每行一个 JSON 请求，标准输出每行一个 JSON 回复，其他内容写到标准错误。

| `op` | 请求 | 回复 |
|---|---|---|
| `probe` | 目标：`hwnd,pid` 或 `url` | `score` 0 至 100，0 表示不适合；`reason` |
| `open` | 目标，`page` 另有 `login` | `size` 画面宽高 |
| `observe` | 无 | `png`（base64，尺寸等于 `size`）、`title`、`prompt` 是否有弹窗；可选 `url`、`elements`、`note` |
| `act` | `type` 和该动作的参数，坐标以画面像素计 | `status` 和 `reason` |
| `close` | 无 | 任意，随后退出 |

`status` 只有三种：`sent` 已发出；`refused` 没有发出，可以换别的做法；`unknown` 可能已生效，必须先查看。不确定时一律报 `unknown`。

## 必须遵守

- 不移动系统鼠标，不发送系统键盘输入，不切换前台窗口。做不到就回 `refused`，不要改用前台方式。
- 画面只包含目标本身，不带浏览器标签、地址栏、收藏夹或其他窗口。
- 不替用户确认弹窗。
