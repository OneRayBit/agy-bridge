# AGY Bridge

[English](README.md)

这是一个独立开发的 macOS 本地插件，与 Google 无隶属关系。可以在 Antigravity 已登记的项目内创建结对会话、按原 ID 续聊、回读记录，并请求正在运行的桌面端刷新侧栏。可在 AGY 中通过技能使用，也可直接从终端或外部主线程调用。无常驻服务，无启动钩子，无需把凭据填进插件。

**创建会话**　建会话时直接传第一条业务消息，收到的回复就是任务结果。旧脚本如先调用 `create` 再用 `send` 派发首个任务，请合成一次 `create`。仅传标题会在发起请求前退出。已有会话继续用原 UUID 和 `send`，不用迁移。

## 使用条件

- macOS，Python 3.9 或更新，仅使用标准库。需能使用系统的 sandbox-exec、ps 和 lsof。
- 本机已登录个人账号的原生 AGY CLI 和桌面端，使用默认用户数据位置。桌面端安装在系统或用户的 Applications 文件夹。新建与刷新时需已有一个运行中的桌面服务。
- 已注册的本地单文件夹项目，空闲的纯文本会话。暂不支持 Vertex、多根项目、工具任务回放、历史搬迁或跨实例并发写入。新建时不指定模型，AGY Bridge 会使用 CLI 加载的默认值。
- 可选的侧栏验证需要 Swift 和既有的辅助功能权限。它在后台只读匹配项目标题下的会话链接，不点击、不展开折叠的项目，也不启动或重启应用。
- 本版验证环境为 Antigravity 2.43.1、CLI 1.6.4。插件结构遵循 [AGY 插件指南](https://antigravity.google/docs/build-plugins/)。桌面命名和加载接口、数据目录和部分 CLI 参数可能随版本变化，升级后请先用临时项目复验。

## 桌面端和 CLI 切换

同一会话可以接上历史，两个入口的模型和思考档位可能不同。实测在桌面端用 Helium 中档发言后，CLI 能读出这轮回复，下一轮仍用 Neon 高档。只切换下拉框也不会让 CLI 跟着切。

如果任务指定了模型，请先用 `read` 检查 `effective`。模型或档位不符时先停下。当前 `send` 不会修改模型。执行 CLI 任务后，已打开的桌面窗口可能还显示旧消息，继续从桌面发送前要核对最后一轮。

## 本地安装

解压后进入含 plugin.json 的目录。先核对检测到的程序。可将 AGY_BRIDGE_CLI 设为原生 AGY 可执行文件的绝对路径。自动发现优先使用 PATH 中的 agy 原程序，跳过脚本包装器，再检查用户目录下按修改时间排序的 AGY 安装。

```sh
AGY="$(./scripts/agy-bridge native-cli)"
"$AGY" --version
"$AGY" plugin validate --strict .
"$AGY" plugin install "$PWD"
"$AGY" plugin list --json
```

在 AGY 中选择 agy-bridge 技能，例如请求「核对指定会话是否在正确项目下，不要发消息」。插件安装不会改动 shell 的 PATH。

在终端可直接运行 `./scripts/agy-bridge`，也可选装一份独立 CLI。以下命令只复制程序到指定前缀并建立入口。默认前缀为 `~/.local`。已有文件时会停止，升级前请用旧包卸载旧 CLI。

```sh
./scripts/install-cli --prefix "$HOME/.local"
bridge="$HOME/.local/bin/agy-bridge"
"$bridge" --version
"$bridge" projects
```

## 按项目操作

选用 `projects` 返回的项目 UUID 和绝对目录，两者需与同一登记记录相符。下列命令按需单独运行。已有会话优先复用原 UUID。单个会话同一时间只允许一个入口发消息。

```sh
pair() { "$bridge" --desktop "$project_id" --cwd "$folder" "$@"; }
pair projects
pair list
pair read --session "$sid"
pair refresh --session "$sid" --verify-sidebar
```

`refresh` 只向本机的桌面服务请求加载原会话。省略 `--verify-sidebar` 时，HTTP 200 只说明桌面服务接受加载。只有 `sidebar.matched=true` 才说明在该项目侧栏检测到同一 UUID。已打开窗口中的聊天正文是否即时更新需单独检查。

### 需要模型的操作

只在获准时运行。先记录每条请求的唯一 ID，使用 1 至 80 位英文字母、数字、下划线或连字符。在同一回执目录下，完全相同且已验证的请求会返回原回执。参数冲突或结果未确认时会停止。

```sh
printf '%s' "$first_task" | pair create --title "$title" --request-id "$create_id" --message-stdin --verify-sidebar
pair wait --request-id "$create_id" --timeout 90
```

标题用不含敏感信息的单行短标签。Bridge 先用空标准输入启动 AGY 流式 CLI，只获取项目内的空会话 ID。核对项目与空历史后，通过 ACP 在原 ID 上提交首条业务消息，只发送任务原文。完成后再用本机桌面接口设置标题，独立回读标题与消息，最后请求桌面加载。用返回的 `reply` 作为首轮结果，取 `session` 原值作为 sid。

需要明确指定新会话配置时，在同一个 `create` 命令上同时加 `--model gemini-4-neon --thought-level high`（普通 Neon High 示例）。`requested` 为请求值，`before_send` 是发送前 ACP 选项，`verified.effective` 是按原 UUID 重新加载的选项。这是客户端配置回读，不能证明服务端内部路由。已有会话的 `send` 不调整参数。

CLI 1.6.4 的 Orchestrator (Neon) 是单独的模型 `gemini-pro-orchestrator-neon`。此模型没有独立的 High 选项，若两者一起指定，Bridge 会在空会话上停止，不发送任务、不自动换模型。ACP 的 `mode` 指权限或计划模式。不可用它选择 Orchestrator。收到 `unsupported` 或 `unconfirmed` 时请检查原 ID 和回执，不要自动新建。

只有下一条任务才用 `send`。新建与续聊均可用标准输入避免正文出现在进程参数中，也支持 `--message`。

```sh
printf '%s' "$message" | pair send --session "$sid" --message-stdin --request-id "$send_id"
pair wait --request-id "$send_id" --timeout 90
```

`wait` 只读本地回执，超时退出码为 1。结果未知时先按原请求 ID 和原会话回读，勿换 ID 重发。若状态停在 `refreshing`，已经完成首轮任务和历史核对，只需查原会话并按需单独刷新。单独刷新不会改写先前回执。

## 用量与数据

| 操作 | Bridge 主动提交的模型对话轮数 |
| --- | --- |
| 安装、查询项目、列表、回读、等待、刷新及侧栏核对 | 0 |
| 创建一个新会话 | 1，直接处理首条任务，空会话初始化不提交模型提示 |
| 原会话发送一条文本 | 1 |
| 读取同请求的成功回执 | 0 |

`prompt_turns` 统计本次原始请求提交的对话轮数，重复取回的回执沿用原值。`usage` 按轮列出 AGY 返回的 token 计数，缺失用 null 表示。系统提示、已有历史和缓存都会影响用量。轮数不代表上游实际请求数或账单金额。直接调用 CLI 无需外层模型理解指令。通过对话使用技能可能额外消耗宿主模型的输入输出额度。

- 插件不会自动登录、切换账号或将资料上传给插件作者。创建和发送会由 AGY 将提示和所需上下文交给当前模型服务。只在信任的项目内使用。
- 插件依赖 AGY 的本机服务接口和目录结构，后续版本可能调整。AGY 自行维护会话。Bridge 只读查询会话索引，通过本机回环接口加载会话。服务认证信息仅在进程内使用。
- 回执独立保存在 `$AGY_BRIDGE_STATE_DIR/requests`，未指定时使用 `${XDG_STATE_HOME:-$HOME/.local/state}/agy-bridge/requests`。请求正文只保存摘要指纹。回执含会话和项目 ID、标题、模型回复及状态，按私有文件保管。避免分发运行目录、命令输出或会话记录。切换回执目录会失去原目录下的去重记录。

## 卸载

插件和 CLI 可各自卸载。卸载独立 CLI 时使用安装所用的前缀。保留 AGY 原会话及本地回执。

```sh
"$AGY" plugin uninstall agy-bridge
./scripts/install-cli --prefix "$HOME/.local" --uninstall
```

## 反馈与许可

遇到问题可以到 [GitHub Issues](https://github.com/raywang5800/agy-bridge/issues) 反馈。请提供客户端和 CLI 版本、命令名及脱敏后的报错。请勿上传会话内容、回执、标识符、凭据或个人路径。

本项目采用 [MIT 许可](LICENSE)。
