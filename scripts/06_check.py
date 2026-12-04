#!/usr/bin/env python3
"""06_check.py — 交付前验收：敏感信息扫描 + 完整性 + 体积 + 规则数。

用法：python 06_check.py --out out --work work [--names names.txt]
退出码非 0 表示有硬错误（可用于 CI）。
"""

import argparse
import glob
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chatio  # noqa: E402

FORBIDDEN = ["我说过的话", "实测转录"]
PEND = re.compile(r"〔待核[^〕]*〕")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="out")
    ap.add_argument("--work", default="work")
    ap.add_argument("--names", default=None)
    ap.add_argument("--max-pack", type=int, default=4000, help="单个包字数上限（可调）")
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.out, "*.md"))) + sorted(glob.glob(os.path.join(args.out, "*.html")))
    problems, warns = [], []

    labels = set()
    for p in files:
        for part in os.path.splitext(os.path.basename(p))[0].split("_"):
            if part and part not in ("语气包", "共同记忆包", "探针"):
                labels.add(part)

    terms = []
    if args.names and os.path.exists(args.names):
        terms = [l.strip() for l in io.open(args.names, encoding="utf-8") if l.strip()]
    roles = {}
    rp = os.path.join(args.work, "roles.json")
    if os.path.exists(rp):
        roles = json.loads(io.open(rp, encoding="utf-8").read())
        for k in ("A", "B"):
            # 甲乙本人就是包的主角，不算要脱敏的第三方
            if roles.get(k) and len(roles[k]) >= 2 and roles[k] not in labels:
                terms.append(roles[k])

    print("检查 %d 个文件（主角名不扫描：%s）\n" % (len(files), "、".join(sorted(labels)) or "无"))
    for p in files:
        name = os.path.basename(p)
        txt = io.open(p, encoding="utf-8").read()
        # 1 敏感信息（扫描前先去掉我们自己生成的 ID 与页面的 style/script）
        scan = re.sub(r"\d{8}-\d{3}", " ", txt)
        if p.endswith(".html"):
            scan = re.sub(r"(?is)<(style|script)\b.*?</\1>", " ", scan)
        hits = chatio.scan_pii(scan)
        for t in terms:
            if t in txt:
                hits.append(("名单:" + t, txt.count(t)))
        if hits:
            problems.append("%s 含敏感信息：%s" % (name, hits))
        # 2 禁用页名
        for f in FORBIDDEN:
            if f in txt:
                problems.append("%s 出现禁用字符串「%s」" % (name, f))
        # 3 体积
        if p.endswith(".md") and os.path.basename(os.path.dirname(p)) == os.path.basename(args.out) \
                and ("语气包" in name) and len(txt) > args.max_pack:
            warns.append("%s 有 %d 字（>%d），可能太臃肿" % (name, len(txt), args.max_pack))
        # 4 待核
        n = len(PEND.findall(txt))
        print("  %-32s %6d 字  待核 %d" % (name, len(txt), n))

    # 5 规则数与原文逐字
    for p in files:
        if not p.endswith(".html"):
            continue
        base = os.path.splitext(os.path.basename(p))[0]
        md = os.path.join(args.out, base + ".md")
        if not os.path.exists(md):
            warns.append("%s 找不到同名 md，跳过逐字校验" % base)
            continue
        src = io.open(md, encoding="utf-8").read().strip()
        html = io.open(p, encoding="utf-8").read()
        emb = re.search(r'<script type="text/plain" id="src">(.*?)</script>', html, re.S)
        if not emb:
            problems.append("%s 没有嵌入原文" % base)
            continue
        got = emb.group(1).replace("<\\/script>", "</script>").replace("\r\n", "\n").strip()
        if got != src.replace("\r\n", "\n").strip():
            problems.append("%s 嵌入原文与 md 不一致" % base)
        n_md = len(re.findall(r"^【[MSF]\d+\s", src, re.M))
        n_html = len(re.findall(r'class="card rule-card"', html))
        if n_md != n_html:
            problems.append("%s 规则卡 %d 条 ≠ 原文 %d 条" % (base, n_html, n_md))

    print()
    for w in warns:
        print("⚠", w)
    for p in problems:
        print("✗", p)
    if problems:
        print("\n验收失败：%d 个错误" % len(problems))
        sys.exit(1)
    print("验收通过（%d 个文件，0 错误，%d 条提醒）" % (len(files), len(warns)))


if __name__ == "__main__":
    main()
