command = "help"
alias = "帮助"
description = "列出当前可用的指令"


def handle(ctx, args):
    return "\n".join(f"/{k}  {v}" for k, v in ctx.commands.items())
