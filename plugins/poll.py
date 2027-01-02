command = "poll"
alias = "投票"
description = "群投票 · /poll 新建 主题 | 选项一 | 选项二"


def handle(ctx, args):
    p = ctx.state
    words = args.split(maxsplit=1)
    if args.lower() == "end":
        args = "结束"
    if len(words) == 2 and words[0].lower() in ("新建", "new"):
        if p:
            return "已有投票进行中，发起人可用 /poll 结束 关闭。"
        body = words[1].replace("｜", "|")
        parts = body.split("|") if "|" in body else filter(str.strip, body.splitlines())
        title, *options = [x.strip() for x in parts]
        if (not 2 <= len(options) <= 8 or len(set(options)) != len(options)
                or not all(0 < len(x) <= 48 for x in [title, *options])):
            return "需要主题及 2–8 个不同选项，每项 1–48 字。\n" + description
        p.update(title=title, options=options, owner=ctx.user, votes={})
    elif not p:
        return "当前没有投票。\n" + description
    elif args == "结束":
        if ctx.user != p["owner"]:
            return "只有发起人可以结束投票。"
    elif args.lower() in ("我的", "mine"):
        number = p["votes"].get(ctx.user)
        if number is None:
            return "你还没有投票。"
        return f"你的选择：{number}. {p['options'][number - 1]}"
    elif args.lower() in ("撤票", "undo"):
        if p["votes"].pop(ctx.user, None) is None:
            return "你还没有投票。"
    elif args:
        args = args.translate(str.maketrans("１２３４５６７８", "12345678"))
        if args not in map(str, range(1, len(p["options"])+1)):
            return "请输入选项编号，例如 /poll 1"
        p["votes"][ctx.user] = int(args)
    lines = [p["title"], f"参与人数：{len(p['votes'])} 人"]
    counts = [0] * len(p["options"])
    for vote in p["votes"].values():
        counts[vote - 1] += 1
    for i, item in enumerate(p["options"], 1):
        lines.append(f"{i}. {item} · {counts[i - 1]} 票")
    if args == "结束":
        peak = max(counts)
        if peak:
            leaders = [item for item, count in zip(p["options"], counts) if count == peak]
            label = "并列最高票" if len(leaders) > 1 else "最高票"
            lines.append(f"{label}（{peak} 票）：{'、'.join(leaders)}")
        else:
            lines.append("无人投票")
        lines.append("投票已结束")
        p.clear()
    else:
        lines.append("/poll 1 投票或改票 · /poll 撤票 · /poll 结束")
    return "\n".join(lines)
