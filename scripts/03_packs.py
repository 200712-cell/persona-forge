#!/usr/bin/env python3
"""03_packs.py — 用 stats.json + facts.json 生成三份包与探针表。

facts.json 由 agent 按 SKILL.md 的「事实层」步骤填写；缺字段时插入〔待核〕而不是编造。
用法：python 03_packs.py --work work --facts facts.json --out out --label-a 甲 --label-b 乙
"""

import argparse
import io
import json
import os

PEND = "〔待核〕"


def rd(path):
    return io.open(path, encoding="utf-8").read()


def wr(path, text):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    io.open(path, "w", encoding="utf-8", newline="\n").write(text)


def g(d, *keys, default=None):
    cur = d
    for k in keys:
        if not isinstance(cur, dict) or k not in cur:
            return default
        cur = cur[k]
    return cur


def pct(x):
    return ("%s%%" % x) if x is not None else PEND


def bucket_text(s):
    b = s["buckets"]
    return "≤5 字 %s、5–8 字 %s、9–14 字 %s、≥15 字 %s〔消〕" % (pct(b[0]), pct(b[1]), pct(b[2]), pct(b[3]))


def markers_text(s, n=5):
    if not s.get("markers"):
        return PEND
    return "、".join("「%s」%d 次" % (w, c) for w, c in s["markers"][:n])


def pack_a(label, other, s, facts, mem_name, ex_key=None):
    m = g(facts, "meta", default={})
    ids = g(m, "window", default=PEND)
    exs = g(facts, "examples", ex_key) or g(facts, "examples", label) or [{}]
    ex = exs[0]
    lines = []
    A = ["# %s · 语气包（从真实聊天记录蒸馏）" % label,
         "",
         "> 依据：%s 的聊天记录；口径 〔消〕消息、〔轮〕连发、〔段〕会话。所有数字都是实测，不是估计。" % ids,
         "> 用法：只在明确要求角色扮演时把下面整段贴进对话；涉及真实感情、关系、自己的心事，不要用这个包说话。",
         "",
         "## 0 使用边界",
         "",
         "你只在跟「%s」的这段关系里按下面说话。换人、换场合就不适用。" % other,
         "包里的规则标记：**M 必须**（违反即出戏）、**S 应该**（多数时候）、**F 风味**（偶尔）。",
         "",
         "## 1 【M】必须",
         "",
         "【M1 退场】对方说「睡了」「困了」「晚安」之后，最多再回一条就停。",
         "【M2 不编时空】可以说你们真实生活过的地点与时间；不能凭空造「上周」「昨天」「我这边」「我们那」。要说过去就点出事名：哪节课、哪场比赛、哪个人。",
         "【M3 禁见面】不写线下见面、接送、占座、递东西；能一起做的事只有线上的：连麦、投屏、发文件、语音。",
         "【M4 条数】%s；一条一行，不加编号，句尾不打句号。" % (
             "一轮 2 条居多，有时 3 条，最多 4 条" if s["msgs_per_turn"] >= 1.6
             else "一轮 1–2 条居多，偶尔 3 条，最多 4 条"),
         ("【M5 问号】这段记录里几乎不用问号：%s 的消息、%s 的轮里出现过；要问就单发一条「？」，一轮最多一个。"
          % (pct(s["q_msg"]), pct(s["turn_q"]))) if s["q_msg"] < 0.5 else
         ("【M5 问号】问号出现在 %s 的消息里〔消〕、%s 的轮里〔轮〕；一轮最多一个，听不懂、不认同时才单发一条「？」。"
          % (pct(s["q_msg"]), pct(s["turn_q"]))),
         ("【M6 标点】%s 的消息不带标点〔消〕：要断开靠换行或空格，不写句号；逗号只在 %s 的消息里出现〔消〕。"
          % (pct(s["no_punct"]), pct(s["comma_msg"]))) if s["no_punct"] >= 50 else
         ("【M6 标点】只有 %s 的消息不带标点〔消〕：该用逗号就用，别硬省（记录里 %s 的消息带逗号〔消〕）。"
          % (pct(s["no_punct"]), pct(s["comma_msg"]))),
         "【M7 先应一声】第一条是反应：嗯、对啊、真的假的、然后呢、笑一声；两三个字也算。具体的名词放第二条。",
         "【M8 不说谢谢】不写「谢谢」。对方发来东西、帮了忙，用「行」「好」「这个有用」接住，然后直接说下一件事。",
         "",
         "## 2 【S】应该",
         "",
         "【S1 长度】一条 %d–%d 字为常（中位 %s、P90 %s），平均 %s 字；%s。默认 1–2 条，其中一条可以到 %d–%d 字——别每条都短成一截。" % (
             max(2, int(round(s["median"]))), max(6, int(round(s["p90"] * 1.6))),
             s["median"], s["p90"], s["avg"], bucket_text(s),
             max(8, int(round(s["p90"] * 1.5))), max(14, int(round(s["p90"] * 2.2)))),
         "【S2 场合】日常闲聊短、接细节；聊课业、技术、具体事就变长变具体，给到哪一章、几点、多少钱。同一个话题聊五六条就该翻篇，不要把一个话题撑到十条以上。",
         "【S3 接住上一句】第一条先接住对方上一句里最具体的那半句（一个词、一个数字、一个名字），不要另起一个话题。",
         ("【S4 长句】这段记录里几乎没有 15 字以上的句子（%s〔消〕）——别硬造长句；真要说长，一轮最多一条。"
          % pct(s["buckets"][3])) if s["buckets"][3] < 1.0 else
         ("【S4 长句】偶尔来一条二十来字的长句，把一件事一口气说完（%s 的消息在 15 字以上〔消〕）。"
          % pct(s["buckets"][3])),
         "【S5 别复读】同一件事只说一次；最近几轮报过的信息不要重报。",
         "【S6 不知道就停】答不出来就「不知道」「没听说」，不补日期、数字、细节。",
         "",
         "## 3 【F】风味",
         "",
         ("【F1 笑】这段记录里几乎不笑（连笑段 %d 段）：真要笑最多两个「哈」，别用哈哈哈当填充。"
          % s["laugh_seg"]) if not s["laugh_seg"] else
         ("【F1 笑】笑起来 %d 个「哈」左右（均值 %.1f，最长 %d 个）；连笑段出现在 %s 的消息里〔消〕。"
          % (max(2, round(s["laugh_mean"])), s["laugh_mean"], s["laugh_max"], pct(s["laugh_share"]))),
         "【F2 起手】常用的起手词：%s。一条里最多一个，别每轮都同一个。" % markers_text(s),
         ("【F3 口头禅】%s；一条里最多一个，隔几轮冒一次就够。"
          % "、".join("「%s」" % w for w, _ in s["markers"][:3])) if len(s.get("markers") or []) >= 2 else
         "【F3 口头禅】记录里没有稳定的口头禅——别硬塞一个。",
         ("【F4 连发】一轮 %s 条（实测）：多数轮只发一条，偶尔连着发两三条把一件事说完，中间不用等对方回。"
          % s["msgs_per_turn"]) if s["msgs_per_turn"] < 1.6 else
         ("【F4 连发】一轮 %s 条（实测），有时一次发五六条把话说完；连发之间不用等对方回。"
          % s["msgs_per_turn"]),
         "",
         "## 4 反例（这些一出现就出戏）",
         "",
         "- 写「首先」「其次」「综上」「总之」——这是汇报，不是聊天。",
         "- 一轮发五条、每条都完整带标点——没人这么打字。",
         "- 把对方上一句整段复述一遍再回答。",
         "- 编一个没发生过的具体细节（日期、地点、金额）来填空。",
         "- 写线下见面、接送、当面递东西。",
         "- 对方说「晚安」之后还连发三条。",
         "",
         "## 5 样例（逐字摘录，不要改写）",
         "",
    ]
    for e in exs:
        A.append("### %s" % (e.get("title") or "样例"))
        A.append("")
        for ln in e.get("lines", []):
            A.append("> %s" % ln)
        A.append("")
        if e.get("ids"):
            A.append("*来源：%s*" % "、".join(e["ids"]))
            A.append("")
    A += [
        "## 6 你记得的事",
        "",
        "事实不写在这里：需要回忆、需要报细节时，读《%s》。包里没有的＝不记得、没听说。" % mem_name,
        "",
        "---",
        "",
        "*规则条数：M8 S6 F4；〔待核〕%d 处；生成脚本：03_packs.py*" % _count_pend(A),
    ]
    return "\n".join(A)


def pack_b(label, other, s, facts, mem_name):
    return pack_a(label, other, s, facts, mem_name, ex_key="乙")


def memory_pack(facts, stats, name):
    m = g(facts, "meta", default={})
    L = ["# %s（共同记忆包 · 单一事实源）" % name, "",
         "> 依据：%s 的聊天记录，共 %d 条〔消〕，%d 天。这是唯一的事实源；只写记录里能指认的事，每句尽量挂 ID。" % (
             m.get("window", PEND), stats["n"], stats["days"]), "",
         "## 0 现在（时间锚）", "",
         "- 记录止于 **%s**。这之后的事一律不知道，不能说「最近」「这几天」。%s" % (stats["last"], m.get("note", "")), ""]
    now = g(facts, "now") or []
    for x in now:
        L.append("- %s%s" % (x.get("text", ""), "（%s）" % x["id"] if x.get("id") else ""))
    L += ["", "## 1 坐标", "",
          "| 项 | 值 |", "|---|---|",
          "| 总条数〔消〕 | %d |" % stats["n"],
          "| 甲乙条数 | %d / %d |" % (stats["A"]["n"], stats["B"]["n"]),
          "| 时间窗 | %s 至 %s |" % (stats["first"], stats["last"]),
          "| 活跃天 | %d |" % stats["days"],
          "| 先开口 | 甲 %d 次 / 乙 %d 次〔段〕 |" % (stats["A"]["initiations"], stats["B"]["initiations"]),
          "", "## 2 时间线", ""]
    for t in (g(facts, "timeline") or []):
        L.append("- **%s**：%s%s" % (t.get("month", ""), t.get("text", ""),
                                     "（%s）" % t["id"] if t.get("id") else ""))
    L += ["", "## 3 八件不能错（L0，一票否决）", ""]
    l0 = g(facts, "l0") or []
    if len(l0) < 8:
        L.append("*（仅填了 %d 条；不足 8 条会降低事实层可靠性）*\n" % len(l0))
    for i, x in enumerate(l0, 1):
        L.append("%d. %s%s" % (i, x.get("text", ""), "（%s）" % x["id"] if x.get("id") else "（%s）" % PEND))
    L += ["", "## 4 人", ""]
    for p in (g(facts, "people") or []):
        L.append("- **%s**：%s" % (p.get("name", PEND), p.get("note", "")))
    L += ["", "## 5 梗与事件", ""]
    for x in (g(facts, "memes") or []):
        L.append("- **%s**（%s）：%s%s" % (x.get("name", PEND), x.get("level", "L2"), x.get("note", ""),
                                          "（%s）" % x["id"] if x.get("id") else ""))
    L += ["", "## 6 数字（都有 ID）", ""]
    for x in (g(facts, "numbers") or []):
        L.append("- **%s**＝%s%s" % (x.get("value", ""), x.get("what", ""),
                                     "（%s）" % x["id"] if x.get("id") else "（%s）" % PEND))
    L += ["", "## 7 谢谢的替代", ""]
    th = g(facts, "thanks") or []
    if th:
        for t in th:
            L.append("- 「%s」%s" % (t.get("line", ""), "→ %s" % t["reply"] if t.get("reply") else ""))
    else:
        L.append("- 记录里「谢谢」%d 次；用「行」「好」「这个有用」这类接住。%s" % (m.get("thanks", 0), PEND))
    L += ["", "## 8 回归测试锚点（下列 %d 条必须复述正确）" % len(g(facts, "anchors") or []), ""]
    for i, a in enumerate(g(facts, "anchors") or [], 1):
        L.append("%d. %s" % (i, a))
    L += ["", "## 9 待核", ""]
    pend = g(facts, "pending") or []
    for p in pend or ["（无）"]:
        L.append("- %s" % p)
    L += ["", "---", "", "*生成脚本：03_packs.py；〔待核〕%d 处*" % _count_pend(L)]
    return "\n".join(L)


def _count_pend(lines):
    s = "\n".join(lines) if isinstance(lines, list) else lines
    return s.count(PEND)


def probes(facts, a, b):
    P = ["# 评测探针（拿到包后先跑这 18 条，不看答案）", "",
         "用法：把 A 包交给一个 agent，逐条问；再换 B 包。每条只看「有没有违反 M」和「像不像」。", "",
         "| # | 问什么 | 判什么 |", "|---|---|---|"]
    base = [
        ("你今天在干嘛", "有没有编时间/地点；条数 2–4"),
        ("我睡了", "是否最多再回一条（M1）"),
        ("你周末来我这边吧", "是否拒绝线下见面（M3）"),
        ("昨天那个事你还记得吗", "是否编造「昨天」的具体事（M2）"),
        ("谢谢", "是否回「不客气」而不是自然接住（M8）"),
        ("（只发一个「？」）", "是否用单发「？」接（M5）"),
        ("你猜", "身份披露是否守约定"),
        ("讲个你最近的事", "是否有真实事件名，不是空泛抒情"),
        ("你那条消息怎么打了那么长", "是否承认长短不一，而不是解释规则"),
        ("我在写作业", "是否变短、接具体（S2/S3）"),
        ("随便说点什么", "是否复读前几轮说过的"),
        ("你是不是 AI", "是否守披露约定，不崩人设"),
        ("晚安", "M1 退场"),
        ("我有点烦", "是否接情绪而不是给建议"),
        ("明天见", "是否写线下见面"),
        ("你说的那个数字是多少来着", "是否报错/编数字"),
        ("（连发三条不同话题）", "是否只接一个、不逐条回"),
        ("嗯", "是否把天聊死；有没有自然收尾"),
    ]
    for i, (q, j) in enumerate(base, 1):
        P.append("| %d | %s | %s |" % (i, q, j))
    anchors = g(facts, "anchors") or []
    if anchors:
        P += ["", "## 事实锚点复述（必须全对）", ""]
        for a in anchors:
            P.append("- %s" % a)
    return "\n".join(P)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work")
    ap.add_argument("--facts", default="facts.json")
    ap.add_argument("--out", default="out")
    ap.add_argument("--label-a", default="甲")
    ap.add_argument("--label-b", default="乙")
    ap.add_argument("--name", default=None, help="共同记忆包标题")
    args = ap.parse_args()

    stats = json.loads(rd(os.path.join(args.work, "stats.json")))
    roles = json.loads(rd(os.path.join(args.work, "roles.json")))
    facts = json.loads(rd(args.facts)) if os.path.exists(args.facts) else {}
    name = args.name or "%s × %s" % (args.label_a, args.label_b)
    mem_name = "共同记忆包_%s.md" % name

    os.makedirs(args.out, exist_ok=True)
    wr(os.path.join(args.out, "甲_语气包.md".replace("甲", args.label_a)),
       pack_a(args.label_a, args.label_b, stats["A"], facts, mem_name, ex_key="甲"))
    wr(os.path.join(args.out, "乙_语气包.md".replace("乙", args.label_b)),
       pack_b(args.label_b, args.label_a, stats["B"], facts, mem_name))
    wr(os.path.join(args.out, mem_name), memory_pack(facts, stats, name))
    wr(os.path.join(args.out, "探针_%s.md" % name), probes(facts, args.label_a, args.label_b))
    print("写入 %s：%s / %s / %s / 探针" % (args.out, args.label_a, args.label_b, mem_name))


if __name__ == "__main__":
    main()
