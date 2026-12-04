#!/usr/bin/env python3
"""01_prepare.py — 读取 → 清洗 → 脱敏 → 对账报告。

用法：
  python 01_prepare.py --in chat.html --a 我 --names names.txt --out work
                      [--a 甲的真实昵称] [--b 乙的真实昵称] [--no-money]

产出：
  work/messages.jsonl     统一结构（id/date/time/who/sender/text）
  work/roles.json         {"A": 原昵称, "B": 原昵称, "A_label": "甲", "B_label": "乙"}
  work/prepare_report.md  对账：原始→清洗→保留、各月、脱敏命中、残留扫描、抽样 15 条
"""

import argparse
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chatio  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--format", default="auto")
    ap.add_argument("--a", default=None, help="甲在记录里的昵称/QQ 名")
    ap.add_argument("--b", default=None, help="乙在记录里的昵称/QQ 名")
    ap.add_argument("--names", default=None, help="待脱敏名单，一行一个（真名/校名/城市/社团）")
    ap.add_argument("--out", default="work")
    ap.add_argument("--no-money", action="store_true")
    ap.add_argument("--sample", type=int, default=15)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    msgs = chatio.load(args.inp, args.format)
    raw_n = len(msgs)

    # 角色
    freq = {}
    for m in msgs:
        freq[m["sender"]] = freq.get(m["sender"], 0) + 1
    if args.a:
        a, b = args.a, (args.b or max((k for k in freq if k != args.a), key=lambda k: freq[k], default="对方"))
    else:
        first = msgs[0]["sender"] if msgs else "甲"
        a = first
        b = max((k for k in freq if k != a), key=lambda k: freq[k], default="乙")
    msgs = [m for m in msgs if m["sender"] in (a, b)]
    for m in msgs:
        m["who"] = "A" if m["sender"] == a else "B"

    msgs, log = chatio.clean(msgs)
    msgs = chatio.make_ids(msgs)

    terms = []
    if args.names and os.path.exists(args.names):
        terms = [l.strip() for l in io.open(args.names, encoding="utf-8") if l.strip()]
    msgs, hits = chatio.redact(msgs, terms=terms, keep_money=not args.no_money)

    chatio.write_jsonl(os.path.join(args.out, "messages.jsonl"), msgs)
    roles = {"A": a, "B": b, "A_label": "甲", "B_label": "乙"}
    io.open(os.path.join(args.out, "roles.json"), "w", encoding="utf-8").write(
        json.dumps(roles, ensure_ascii=False, indent=2))

    # 对账
    by_month, by_who = {}, {"A": 0, "B": 0}
    for m in msgs:
        by_month[m["date"][:7]] = by_month.get(m["date"][:7], 0) + 1
        by_who[m["who"]] += 1
    days = len({m["date"] for m in msgs})
    full_text = "\n".join(m["text"] for m in msgs)
    residual = chatio.scan_pii(full_text)

    L = []
    L.append("# 预处理对账\n")
    L.append("| 步骤 | 条数 |\n|---|---|")
    L.append("| 原始解析 | %d |" % raw_n)
    L.append("| 只剩甲乙两人 | %d |" % (raw_n - (raw_n - len(msgs)) if False else len(msgs) + log["empty"] + log.get("system", 0) + log.get("spam", 0)))
    L.append("| 去空/系统/刷屏 | -%d |" % (log["empty"] + log.get("system", 0) + log.get("spam", 0)))
    L.append("| **保留** | **%d** |" % len(msgs))
    L.append("\n- 甲（A）= %s：%d 条" % (a, by_who["A"]))
    L.append("- 乙（B）= %s：%d 条" % (b, by_who["B"]))
    L.append("- 时间跨度：%s 至 %s，活跃 %d 天" % (
        msgs[0]["date"] if msgs else "?", msgs[-1]["date"] if msgs else "?", days))
    L.append("- 各月：" + "、".join("%s 月 %d" % (k, v) for k, v in sorted(by_month.items())))

    L.append("\n## 脱敏命中\n")
    if hits:
        for k, v in sorted(hits.items(), key=lambda kv: -kv[1]):
            L.append("- %s：%d 次" % (k, v))
    else:
        L.append("- 未命中任何规则（若原文含真名/校名，请补 `--names` 名单后重跑）")

    L.append("\n## 残留扫描（应尽量为空）\n")
    if residual:
        for k, v in residual:
            L.append("- ⚠ %s：%d 处" % (k, v))
    else:
        L.append("- 无")

    L.append("\n## 抽样 15 条（人工核对是否还有可识别信息）\n")
    step = max(1, len(msgs) // max(1, args.sample))
    for m in msgs[::step][: args.sample]:
        L.append("- `%s` %s：%s" % (m["id"], m["who"], m["text"][:80]))

    io.open(os.path.join(args.out, "prepare_report.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L))
    print("\n".join(L[:14]))
    print("\n→ %s" % os.path.join(args.out, "prepare_report.md"))


if __name__ == "__main__":
    main()
