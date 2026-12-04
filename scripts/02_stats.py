#!/usr/bin/env python3
"""02_stats.py — 全量统计，产出 stats.json 与 report_stats.md。

只量「形态」，不判内容；每个数字都带口径：
  〔消〕= 清洗后消息；〔轮〕= 同人连续 3 分钟内的连发算一轮；〔段〕= 一段连续对话。
"""

import argparse
import io
import json
import os
import re
import statistics as st
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chatio  # noqa: E402

GAP_TURN = 180      # 3 分钟内的连发算一轮
GAP_SESSION = 1800  # 30 分钟没说话 = 新会话
BUCKETS = [(1, 5), (6, 8), (9, 14), (15, 10 ** 9)]
LAUGH = re.compile(r"哈{2,}|h{3,}|H{3,}|嘿{2,}")
MARKERS = ("其实 所以 不过 反正 确实 我觉得 就是 然后 但是 因为 可能 应该 好像 感觉 有点 真的 "
           "还行 绝了 笑死 无语 服了 离谱 神了 没招了 说白了 你懂吗 对吧 是吧 好吧 行吧 算了 "
           "随便 困了 睡了 晚安 对了 话说 我靠 厉害 懂了 行").split()


def has_punct(t):
    return bool(re.search(r"[，。！？、；：,.!?;:]", t))


def is_q(t):
    return "？" in t or t.strip() == "?"


def turns_of(msgs):
    turns = []
    for m in msgs:
        if turns and m["who"] == turns[-1]["who"] and m["ts"] - turns[-1]["end"] <= GAP_TURN:
            turns[-1]["msgs"].append(m)
            turns[-1]["end"] = m["ts"]
        else:
            turns.append({"who": m["who"], "msgs": [m], "start": m["ts"], "end": m["ts"]})
    return turns


def person_stats(msgs, who):
    mine = [m for m in msgs if m["who"] == who]
    texts = [m["text"] for m in mine]
    lens = [len(t) for t in texts]
    s = {"n": len(mine), "avg": round(sum(lens) / len(lens), 2) if lens else 0,
         "median": st.median(lens) if lens else 0,
         "p90": sorted(lens)[int(len(lens) * 0.9)] if lens else 0}
    s["buckets"] = []
    for lo, hi in BUCKETS:
        s["buckets"].append(round(100.0 * sum(1 for x in lens if lo <= x <= hi) / max(1, len(lens)), 1))
    s["no_punct"] = round(100.0 * sum(1 for t in texts if not has_punct(t)) / max(1, len(texts)), 1)
    s["comma_msg"] = round(100.0 * sum(1 for t in texts if "，" in t) / max(1, len(texts)), 1)
    s["exclaim"] = round(100.0 * sum(1 for t in texts if "！" in t) / max(1, len(texts)), 1)
    s["q_msg"] = round(100.0 * sum(1 for t in texts if is_q(t)) / max(1, len(texts)), 1)
    s["bare_q"] = sum(1 for t in texts if t.strip() in ("？", "?", "?.", "？。"))

    laughs = [(len(x.group(0)), m["id"]) for m in mine for x in LAUGH.finditer(m["text"])]
    s["laugh_seg"] = len(laughs)
    s["laugh_mean"] = round(sum(n for n, _ in laughs) / max(1, len(laughs)), 1)
    s["laugh_max"] = max([n for n, _ in laughs], default=0)
    s["laugh_share"] = round(100.0 * len({i for _, i in laughs}) / max(1, len(texts)), 1)

    t = [x for x in turns_of(msgs) if x["who"] == who]
    s["turns"] = len(t)
    s["msgs_per_turn"] = round(sum(len(x["msgs"]) for x in t) / max(1, len(t)), 2)
    s["turn_1_2"] = round(100.0 * sum(1 for x in t if len(x["msgs"]) <= 2) / max(1, len(t)), 1)
    s["turn_q"] = round(100.0 * sum(1 for x in t if any(is_q(m["text"]) for m in x["msgs"])) / max(1, len(t)), 1)
    s["turn_short5"] = round(100.0 * sum(1 for x in t if any(len(m["text"]) <= 5 for m in x["msgs"])) / max(1, len(t)), 1)
    s["turn_comma"] = round(100.0 * sum(1 for x in t if any("，" in m["text"] for m in x["msgs"])) / max(1, len(t)), 1)
    s["comma_turn_any"] = s["turn_comma"]

    # 连发串
    bursts, cur = [], 1
    for i in range(1, len(mine)):
        if mine[i]["ts"] - mine[i - 1]["ts"] <= GAP_TURN:
            cur += 1
        else:
            bursts.append(cur)
            cur = 1
    bursts.append(cur)
    s["burst_ge5"] = sum(1 for b in bursts if b >= 5)
    s["burst_max"] = max(bursts) if bursts else 0
    gaps = [mine[i]["ts"] - mine[i - 1]["ts"] for i in range(1, len(mine))
            if 0 < mine[i]["ts"] - mine[i - 1]["ts"] <= GAP_TURN]
    s["gap_median_s"] = int(st.median(gaps)) if gaps else 0

    # 发起
    s["initiations"] = 0
    for i, m in enumerate(msgs):
        if m["who"] == who and (i == 0 or m["ts"] - msgs[i - 1]["ts"] >= GAP_SESSION):
            s["initiations"] += 1
    s["hours"] = [0] * 24
    for m in mine:
        s["hours"][int(m["time"][:2])] += 1
    s["markers"] = [(w, sum(t.count(w) for t in texts)) for w in MARKERS]
    s["markers"] = [x for x in sorted(s["markers"], key=lambda kv: -kv[1]) if x[1] >= 3][:12]
    s["openers"] = _openers(msgs, who)
    return s


def _openers(msgs, who):
    c = Counter()
    for i, m in enumerate(msgs):
        if m["who"] == who and (i == 0 or m["ts"] - msgs[i - 1]["ts"] >= GAP_SESSION):
            t = re.sub(r"[^\u4e00-\u9fffA-Za-z？?哦啊哈]", "", m["text"])
            c[t[:4] if len(t) >= 2 else m["text"][:4]] += 1
    return c.most_common(8)


def context_segments(msgs):
    """话题段：同一方连发算一段内的消息；这里按「连续 6 条为一段」的滑动窗口给出抽样给 agent 标注。"""
    segs = []
    i = 0
    while i < len(msgs):
        j = i + 1
        while j < len(msgs) and j - i < 12:
            j += 1
        segs.append({"ids": [m["id"] for m in msgs[i:j]],
                     "lines": ["%s:%s" % (m["who"], m["text"][:40]) for m in msgs[i:j][:6]]})
        i = j
    return segs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work")
    args = ap.parse_args()
    inp = os.path.join(args.work, "messages.jsonl")
    msgs = chatio.read_jsonl(inp)
    for m in msgs:
        m["ts"] = float(m["ts"]) if "ts" in m else 0.0
    # jsonl 没存 ts，用日期+时间补
    from datetime import datetime
    for m in msgs:
        if not m.get("ts"):
            try:
                m["ts"] = datetime.strptime(m["date"] + " " + m["time"], "%Y-%m-%d %H:%M").timestamp()
            except ValueError:
                m["ts"] = 0.0

    turns = turns_of(msgs)
    stats = {"n": len(msgs), "days": len({m["date"] for m in msgs}),
             "first": msgs[0]["date"] if msgs else "", "last": msgs[-1]["date"] if msgs else "",
             "turns": len(turns), "A": person_stats(msgs, "A"), "B": person_stats(msgs, "B")}
    segs = context_segments(msgs)
    stats["segments"] = len(segs)
    io.open(os.path.join(args.work, "stats.json"), "w", encoding="utf-8", newline="\n").write(
        json.dumps(stats, ensure_ascii=False, indent=2))
    io.open(os.path.join(args.work, "segments.json"), "w", encoding="utf-8", newline="\n").write(
        json.dumps(segs, ensure_ascii=False, indent=1))

    A, B = stats["A"], stats["B"]
    rows = [
        ("条数〔消〕", A["n"], B["n"]),
        ("平均条长", A["avg"], B["avg"]),
        ("中位 / P90", "%s / %s" % (A["median"], A["p90"]), "%s / %s" % (B["median"], B["p90"])),
        ("≤5 字", "%s%%" % A["buckets"][0], "%s%%" % B["buckets"][0]),
        ("≥15 字", "%s%%" % A["buckets"][3], "%s%%" % B["buckets"][3]),
        ("无标点消息", "%s%%" % A["no_punct"], "%s%%" % B["no_punct"]),
        ("逗号〔消〕/〔轮〕", "%s%% / %s%%" % (A["comma_msg"], A["turn_comma"]), "%s%% / %s%%" % (B["comma_msg"], B["turn_comma"])),
        ("感叹号", "%s%%" % A["exclaim"], "%s%%" % B["exclaim"]),
        ("问号〔消〕/〔轮〕", "%s%% / %s%%" % (A["q_msg"], A["turn_q"]), "%s%% / %s%%" % (B["q_msg"], B["turn_q"])),
        ("单发「？」", A["bare_q"], B["bare_q"]),
        ("连笑段 / 均值 / 最长", "%s / %s / %s" % (A["laugh_seg"], A["laugh_mean"], A["laugh_max"]),
         "%s / %s / %s" % (B["laugh_seg"], B["laugh_mean"], B["laugh_max"])),
        ("每轮条数〔轮〕", A["msgs_per_turn"], B["msgs_per_turn"]),
        ("1–2 条轮", "%s%%" % A["turn_1_2"], "%s%%" % B["turn_1_2"]),
        ("≥5 条连发串", A["burst_ge5"], B["burst_ge5"]),
        ("先开口〔段〕", A["initiations"], B["initiations"]),
        ("词表 Top", "、".join("%s%d" % (w, n) for w, n in A["markers"][:6]),
         "、".join("%s%d" % (w, n) for w, n in B["markers"][:6])),
    ]
    L = ["# 统计（口径：〔消〕消息 /〔轮〕连发 /〔段〕会话）\n"]
    L.append("共 %d 条，%s 至 %s，活跃 %d 天。\n" % (stats["n"], stats["first"], stats["last"], stats["days"]))
    L.append("| 指标 | 甲（A） | 乙（B） |\n|---|---|---|")
    for r in rows:
        L.append("| %s | %s | %s |" % r)
    L.append("\n## 时长分布（每 3 小时）\n")
    L.append("| 时段 | 甲 | 乙 |\n|---|---|---|")
    for h in range(0, 24, 3):
        L.append("| %02d–%02d | %d | %d |" % (h, h + 2, sum(A["hours"][h:h + 3]), sum(B["hours"][h:h + 3])))
    L.append("\n## 开场方式 Top\n")
    L.append("- 甲：" + "、".join("%s×%d" % (w, n) for w, n in A["openers"]))
    L.append("- 乙：" + "、".join("%s×%d" % (w, n) for w, n in B["openers"]))
    L.append("\n## 下一步\n")
    L.append("1. 打开 `segments.json`，给 20 个段标语境（闲扯/学业/技术/情绪/事件…）；")
    L.append("2. 把分布与跨语境差异写进 `facts.json` 的 `ctx` 字段；")
    L.append("3. 跑 `03_packs.py` 生成三份包。")
    io.open(os.path.join(args.work, "report_stats.md"), "w", encoding="utf-8", newline="\n").write("\n".join(L))
    print("\n".join(L[:20]))


if __name__ == "__main__":
    main()
