# QPort · Python QQ 机器人框架与插件管理后台

简体中文 · [English](README.en.md) · [下载 v0.1.0](https://github.com/8SH-str/qport-qqbot/releases/tag/v0.1.0) · [反馈问题](https://github.com/8SH-str/qport-qqbot/issues)

用浏览器模拟一个 QQ 群，写好 Python 插件再接入 OneBot v11。QPort 内置中文指令、群投票和随机抽选，支持在 Web 管理后台开关插件。只用 Python 标准库，本地调试无需登录 QQ。

A lightweight Python QQ bot framework for OneBot v11 with a web dashboard, an offline group chat simulator and SQLite storage.

![中文 QQ 机器人管理后台和群聊投票模拟器](docs/console.png)

## 两分钟试用

安装 Python 3.10 或更高版本。[下载 ZIP](https://github.com/8SH-str/qport-qqbot/archive/refs/tags/v0.1.0.zip) 并解压，Windows 用户可以双击 `start.cmd`。也可以在终端运行以下命令。

```sh
git clone https://github.com/8SH-str/qport-qqbot.git
cd qport-qqbot
python app.py
```

1. 浏览器会自动打开管理台。如果没有打开，复制终端打印的完整链接。链接含本次启动的管理令牌，请勿分享。
2. 用 A 点击「发起投票」，换成 B 点击「投第 1 项」，再输入 `/poll 2` 改票。
3. 切回 A 点击「结束投票」。禁用 poll 后，输入 `/help` 检查列表变化。
4. 在终端按 Ctrl+C 停止。模拟投票保存在进程内，重启即清空。插件开关保存在磁盘，模拟和真实环境共用。

## QQ 群机器人指令

中文和英文指令共用同一份数据。手机输入法也可以直接输入 `／投票　新建　午饭吃什么｜火锅｜拉面`，然后发 `／投票 ２`。

| 中文 | English | 作用 |
| --- | --- | --- |
| `/帮助` | `/help` | 查看已启用的插件 |
| `/抽选 火锅 拉面` | `/pick A B` | 从两个或更多选项中随机选一个。选项含空格时用竖线分隔，如 `/pick New York ｜ Hong Kong` |
| `/投票 新建 午饭吃什么 ｜ 火锅 ｜ 拉面` | `/poll new Lunch ｜ A ｜ B` | 每个会话同时可进行一场投票，支持 2–8 个不同选项 |
| `/投票 1` | `/poll 1` | 按编号投票，再次投票覆盖之前的选择。参与人数只统计尚未撤票的用户 |
| `/投票` | `/poll` | 查看票数 |
| `/投票 我的` | `/poll mine` | 查询自己的当前选项，不改变票数。群聊中的回复对群成员可见 |
| `/投票 撤票` | `/poll undo` | 仅撤回自己的票 |
| `/投票 结束` | `/poll end` | 由发起人公布结果并结束 |

## 接入 OneBot v11

QPort 不负责 QQ 登录。需要另行准备同机运行、支持[签名上报和快速回复](https://github.com/botuniverse/onebot-11/blob/master/communication/http-post.md)的 OneBot v11 实现。仅在获授权的环境中使用，遵守平台规则。

在 PowerShell 里执行以下命令，输入与客户端约定的随机密钥。

```powershell
$env:QPORT_SECRET = Read-Host 'OneBot secret'
python app.py
```

在客户端将 HTTP POST 上报 URL 设为 `http://127.0.0.1:8765/onebot`，secret 与上面一致，开启快速操作。在测试会话中单独发送 `/help`，无需 @ 机器人。管理台「上报接口已启用」只表示配置了密钥，收到回复才表示链路可用。

- 未设置密钥时拒绝一切上报。仅监听 IPv4 回环地址，请勿将管理端口暴露到公网。可通过 QPORT_PORT 修改端口，设置 QPORT_NO_BROWSER=1 关闭自动打开页面。
- 接受私聊与群聊的字符串或纯文本段数组，忽略自身发送的消息和混合媒体数组。指令最多 1000 字符，HTTP 请求体上限 64 KiB。通过 HTTP 响应返回纯文本快速回复，不主动推送。10 分钟内相同会话、发送者和消息 ID 的重复指令不再回复。
- qport.sqlite 保存开关、真实插件状态及去重标识，可能包含 QQ 号、群号和投票内容。过期标识在下一次有效指令时清理。默认不记录完整聊天日志。请保护数据库和备份，切勿提交它们。
- 同一实例的指令串行运行，适合单机轻量使用。当前不支持 WebSocket、跨机容器直连或 QQ 官方开放平台直连。

## 写一个插件

新建 `plugins/count.py`，保存后重启。输入 `/计数` 或 `/count` 即可验证会话内的独立计数。

```python
command = "count"
alias = "计数"
description = "记录本会话调用次数"


def handle(ctx, args):
    ctx.state["n"] = ctx.state.get("n", 0) + 1
    return f"这是第 {ctx.state['n']} 次调用"
```

文件名不要以下划线开头。指令名以小写英文字母开头，可包含数字与下划线，最长 24 个字符。可选的 alias 为 1–12 个常用汉字。重复命令或别名按文件名排序，先加载的生效。新增插件默认启用。

- ctx.user 为发送者字符串，ctx.room 为会话标识，ctx.commands 包含启用指令和简介。args 为指令后的参数字符串。
- ctx.state 是按会话和指令隔离的字典，请仅写入 JSON 可序列化数据。返回 1–2000 字符的非空文本。异常会回滚本次数据库修改，管理台刷新后可见异常类型。
- 插件与主程序权限相同，禁用仅阻止命令分发，启动时仍会导入模块。只安装审查过的代码，避免长时间阻塞或产生外部副作用。

## 测试与贡献

```sh
python -m unittest discover -s tests -v
```

测试使用内存或临时数据库及本地 HTTP 请求，无需 QQ 账号。欢迎提交带复现步骤和回归测试的 PR。请用虚构数据替换真实消息、账号及密钥。

[MIT License](LICENSE)
