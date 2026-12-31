from secrets import choice

command = "pick"
alias = "抽选"
description = "随机选择（支持每行一个选项） · /pick 火锅 拉面 披萨"


def handle(ctx, args):
    # Pipes keep spaces inside an option, e.g. /pick New York | Hong Kong.
    if "|" in args or "｜" in args:
        items = [part.strip() for part in args.replace("｜", "|").split("|")]
        if not all(items):
            return "选项不能为空，请用 | 分隔完整选项。"
    elif "\n" in args or "\r" in args:
        items = [line.strip() for line in args.splitlines() if line.strip()]
    else:
        items = args.split()
    if len(items) < 2:
        return "请给出至少两个选项，用空格分开。"
    return "就选「" + choice(items) + "」吧！"
