#!/usr/bin/env python3
"""smoke_eval.py — 用示例数据把 04_eval 的五个子命令串一遍，确认环境没问题。

假的「AI 生成」直接复制真人原话，得分一定虚高（50% 上下随机），
只用来验证管线不报错，**不是**真实评测结果。
"""

import io
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable


def run(*args):
    cmd = [PY] + list(args)
    print("$", " ".join(os.path.basename(a) if a.endswith(".py") else a for a in args))
    subprocess.run(cmd, cwd=ROOT, check=True)


def main():
    work = os.path.join(ROOT, "run", "work")
    ev = os.path.join(ROOT, "run", "ev")
    if not os.path.exists(os.path.join(work, "messages.jsonl")):
        sys.exit("先跑示例流水线（见 README 快速开始），缺 run/work/messages.jsonl")

    run(os.path.join("scripts", "04_eval.py"), "init", "--work", work, "--n", "8", "--out", ev)
    points = json.loads(io.open(os.path.join(ev, "points.json"), encoding="utf-8").read())
    fake = {p["pid"]: p["human"][:2] for p in points}
    io.open(os.path.join(ev, "gen_fake.json"), "w", encoding="utf-8", newline="\n").write(
        json.dumps(fake, ensure_ascii=False))

    run(os.path.join("scripts", "04_eval.py"), "mix", "--items", os.path.join(ev, "points.json"),
        "--gen", os.path.join(ev, "gen_fake.json"), "--out", ev)
    run(os.path.join("scripts", "04_eval.py"), "manual", "--out", ev)

    truth = json.loads(io.open(os.path.join(ev, "blind", "truth.json"), encoding="utf-8").read())
    pred = {rid: ("HUMAN" if i % 2 == 0 else "AI") for i, rid in enumerate(sorted(truth))}
    io.open(os.path.join(ev, "j_fake.json"), "w", encoding="utf-8", newline="\n").write(
        json.dumps(pred, ensure_ascii=False))

    run(os.path.join("scripts", "04_eval.py"), "score",
        "--truth", os.path.join(ev, "blind", "truth.json"), "--pred", os.path.join(ev, "j_fake.json"))
    run(os.path.join("scripts", "04_eval.py"), "road",
        "--items", os.path.join(ev, "route.json"), "--out", ev)
    print("\neval 管线 OK →", ev)


if __name__ == "__main__":
    main()
