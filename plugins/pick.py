from secrets import choice

command = "pick"
alias = "抽选"
description = "随机选择 · /pick 火锅 拉面 披萨"


def handle(ctx, args):
    items = args.split()
    if len(items) < 2:
        return "请给出至少两个选项，用空格分开。"
    return "就选「" + choice(items) + "」吧！"
