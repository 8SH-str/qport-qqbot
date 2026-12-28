# QPort · Python QQ bot framework for OneBot v11

[简体中文](README.md) · English · [Download v0.1.0](https://github.com/8SH-str/qport-qqbot/releases/tag/v0.1.0) · [Issues](https://github.com/8SH-str/qport-qqbot/issues)

Write Python command plugins and test them in a local browser playground before connecting a QQ account. QPort uses only the Python standard library. Commands accept English or Chinese names. The dashboard and built-in replies are in Chinese.

![Plugin switches and a simulated group poll](docs/console.png)

## Try a poll without a QQ account

Install Python 3.10 or later. On Windows you can also unzip the release and run `start.cmd`.

```sh
git clone https://github.com/8SH-str/qport-qqbot.git
cd qport-qqbot
python app.py
```

The browser opens automatically. If needed, copy the full URL from your terminal. Keep it private because it contains the admin token.

1. As A, type `/poll new Lunch | Noodles | Pizza` and press Enter.
2. Select B from the dropdown and send `/poll 1`. Send `/poll 2` to change your vote.
3. Switch back to A and send `/poll end`. Only the creator can close the poll.
4. Try `/pick tea coffee` or `/help`. Disable a plugin on the left, then check the help list again.

Plugin switches persist and affect both live and simulated chats. Playground state is separate and resets when the process exits. Stop the server with Ctrl+C.

## Connect a local OneBot v11 client

QPort does not log into QQ. Use an authorized client supporting [signed HTTP POST and quick replies](https://github.com/botuniverse/onebot-11/blob/master/communication/http-post.md). Set the environment variable `QPORT_SECRET` to the same random secret as the client before starting QPort. Configure the client to post to `http://127.0.0.1:8765/onebot`. Send `/help` in a test chat to check delivery.

The endpoint rejects events when no secret is set. Keep the server on loopback. Use `QPORT_PORT` to change the port or `QPORT_NO_BROWSER=1` to skip browser launch. Only private and group text messages are handled. Mixed media arrays and messages from the bot itself are ignored. Duplicate commands are suppressed for ten minutes. WebSocket and direct QQ Open Platform connections are unsupported.

Protect `qport.sqlite` and its backups. The database can contain account and group IDs, poll contents, votes and deduplication keys. No full chat logs are written by default.

## Write a plugin

Save this as `plugins/count.py`, restart and try `/count` or `/计数`.

```python
command = "count"
alias = "计数"
description = "Count calls in this chat"


def handle(ctx, args):
    ctx.state["n"] = ctx.state.get("n", 0) + 1
    return f"Calls in this chat: {ctx.state['n']}"
```

Use a unique command matching `[a-z][a-z0-9_]{0,23}`. A Chinese alias is optional. The handler receives a string argument and a context with user and room identifiers, enabled commands and a JSON-compatible state dictionary scoped to the chat and command. Return 1–2000 characters of plain text. Exceptions roll back database changes.

Plugins run serially with full process privileges. Only install trusted code. Disabled plugins are still imported at startup. Keep handlers fast.

Run `python -m unittest discover -s tests -v` before submitting a pull request. Use synthetic accounts and messages in bug reports.

[MIT License](LICENSE)
