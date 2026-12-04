#!/usr/bin/env python3
"""04_eval.py — 造测试题、混排盲评集、判分、生成路人测试页。

子命令：
  init   --work work --n 150            抽样：每个接话点 = 对方 3 句上下文 + 该人真实连发
  mix    --items eval/items.json --gen eval/gen_A.json --gen eval/gen_B.json
                                        把「真人原话」与「agent 生成」混成 5 折盲评集 + 真值
  score  --truth eval/blind/truth.json --pred eval/pred.json
                                        算准确率、两类召回、95% 区间
  manual --out eval/judge_manual.md     生成判官手册（不含任何个人数据）
  road   --items eval/road_items.json --out eval/road.html
                                        生成发给陌生人做的单文件测试页
"""

import argparse
import base64
import io
import json
import os
import random
import re
import sys
import time
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chatio  # noqa: E402


def rd(p):
    return io.open(p, encoding="utf-8").read()


def wr(p, s):
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    io.open(p, "w", encoding="utf-8", newline="\n").write(s)


def fmt(m):
    return "%s：%s" % ("甲" if m["who"] == "A" else "乙", m["text"])


# ---------------------------------------------------------------- init

def cmd_init(args):
    msgs = chatio.read_jsonl(os.path.join(args.work, "messages.jsonl"))
    for m in msgs:
        if "ts" not in m:
            d = "%s %s" % (m["date"], m["time"])
            m["ts"] = time.mktime(time.strptime(d, "%Y-%m-%d %H:%M"))
        else:
            m["ts"] = float(m["ts"])
    bursts = []
    i = 0
    while i < len(msgs):
        j = i + 1
        while (j < len(msgs) and msgs[j]["who"] == msgs[i]["who"]
               and msgs[j]["ts"] - msgs[j - 1]["ts"] <= 180 and j - i < 3):
            j += 1
        if j - i >= 1 and len(msgs[i]["text"]) <= 120:
            bursts.append((i, j))
        i = j
    random.Random(args.seed).shuffle(bursts)
    points, seen = [], set()
    for i, j in bursts:
        if len(points) >= args.n:
            break
        if i < 3:
            continue
        ctx = msgs[i - 3:i]
        if any(m["who"] == msgs[i]["who"] for m in ctx):
            continue          # 上下文里不能有本人在说话，否则泄露
        key = tuple(m["id"] for m in msgs[i:j])
        if key in seen:
            continue
        seen.add(key)
        points.append({
            "pid": "P%03d" % (len(points) + 1),
            "who": msgs[i]["who"],
            "ctx": ["%s：%s" % ("甲" if m["who"] == "A" else "乙", m["text"]) for m in ctx],
            "human": [m["text"] for m in msgs[i:j]],
            "human_ids": [m["id"] for m in msgs[i:j]],
        })
    wr(os.path.join(args.out, "points.json"), json.dumps(points, ensure_ascii=False, indent=1))
    wr(os.path.join(args.out, "items_prompt.md"),
       "# 生成任务\n\n对 `points.json` 里**每一个**接话点，按 `out/甲_语气包.md` 或 `乙_语气包.md`，"
       "写出这个人接着会回的 2–3 条（一条一行，不加编号，不加引号，不出现「甲：」前缀）。\n\n"
       "输出两个文件：`gen_A.json` / `gen_B.json`，结构 `{\"P001\": [\"第一行\", \"第二行\"], ...}`。\n\n"
       "禁令：不要复述 `human` 字段；不要看 `human` 之后再写；不要在两行之间加空格。\n")
    print("接话点 %d 个 → %s" % (len(points), os.path.join(args.out, "points.json")))


# ---------------------------------------------------------------- mix

def cmd_mix(args):
    os.makedirs(os.path.join(args.out, "blind"), exist_ok=True)
    items = json.loads(rd(args.items))
    gen = {}
    for path in args.gen:
        gen.update(json.loads(rd(path)))
    rows = []
    for it in items:
        human = it["human"]
        ai = gen.get(it["pid"], [])
        if not ai:
            continue
        rows.append({"pid": it["pid"], "label": "HUMAN", "who": it["who"], "lines": human})
        rows.append({"pid": it["pid"], "label": "AI", "who": it["who"], "lines": ai[:3]})
    random.Random(args.seed).shuffle(rows)
    for k, r in enumerate(rows, 1):
        r["rid"] = "R%03d" % k
    folds = args.folds
    per = (len(rows) + folds - 1) // folds
    truth = {}
    for f in range(folds):
        chunk = rows[f * per:(f + 1) * per]
        for r in chunk:
            truth[r["rid"]] = {"label": r["label"], "pid": r["pid"], "who": r["who"]}
        json.dump([{"rid": r["rid"], "who": r["who"], "lines": r["lines"]} for r in chunk],
                  io.open(os.path.join(args.out, "blind", "c%d.json" % (f + 1)), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    wr(os.path.join(args.out, "blind", "truth.json"), json.dumps(truth, ensure_ascii=False, indent=1))
    wr(os.path.join(args.out, "route.json"), json.dumps(
        [{"rid": r["rid"], "who": r["who"], "lines": r["lines"], "_label": r["label"]} for r in rows],
        ensure_ascii=False, indent=1))
    wr(os.path.join(args.out, "blind", "README.md"),
       "# 盲评说明\n\n每折 c1–c5 是一个独立文件；判官只拿到 `cN.json`，**不要**让它看到 truth.json 或 gen_*.json。\n"
       "输出格式：`{\"R001\": \"HUMAN\", \"R002\": \"AI\", ...}`，写完存 `j1.json`…`j5.json`。\n")
    print("盲评 %d 段 → %s/blind（%d 折）" % (len(rows), args.out, folds))


# ---------------------------------------------------------------- score

def cmd_score(args):
    truth = json.loads(rd(args.truth))
    pred = json.loads(rd(args.pred))
    tp = Counter()
    for rid, meta in truth.items():
        got = pred.get(rid)
        if got is None:
            continue
        tp[(meta["label"], got.upper())] += 1
    n = sum(tp.values())
    acc = 100.0 * (tp[("HUMAN", "HUMAN")] + tp[("AI", "AI")]) / max(1, n)
    h_rec = 100.0 * tp[("HUMAN", "HUMAN")] / max(1, tp[("HUMAN", "HUMAN")] + tp[("HUMAN", "AI")])
    a_rec = 100.0 * tp[("AI", "AI")] / max(1, tp[("AI", "AI")] + tp[("AI", "HUMAN")])
    p = acc / 100.0
    half = 1.96 * (p * (1 - p) / max(1, n)) ** 0.5 * 100
    print("判 %d 段：准确 %.1f%%（95%% 区间 ±%.1f）  真人被认对 %.1f%%  AI 被抓到 %.1f%%" % (n, acc, half, h_rec, a_rec))
    if n < 100:
        print("⚠ 样本 <100，区间很宽，别拿它下结论")
    return acc


# ---------------------------------------------------------------- manual

MANUAL = """# 判官手册（通用版）

给你每折 50–60 段，每段是 2–3 条消息，前面可能有上下文。判断：**这段是真人随手打的，还是 AI 照语气包生成的？**

## 五条判据（按顺序看）

1. **半角空格**：真人几乎不用空格断句；出现 3 个以上空格当逗号用 → 判 AI。
2. **账目化**：把聊天当有输赢的对局，记账、结算、给人打分 → 判 AI。
3. **道具照应**：反复提某个只有对话表面存在的「暗号／信物」并精确呼应 → 判 AI。
4. **三句一组**：恰好三条、长度阶梯、每句都完整收住 → 判 AI。
5. **有逗号的完整解释句**：真人少用逗号；出现整句带逗号的解释 → 偏真人。

## 三条假特征（别用）

- 有数字、有条理 ≠ AI。
- 短碎、没标点 ≠ AI（真人常常整篇不打标点）。
- 「哈哈」≠ AI。

## 兜底

五条都不命中就判**真人**（宁可漏抓，不要冤判）。每条都要给一句理由。
输出：`{"R001": "HUMAN", "R002": "AI", ...}`
"""


def cmd_manual(args):
    if os.path.isdir(args.out):
        args.out = os.path.join(args.out, "judge_manual.md")
    wr(args.out, MANUAL)
    print("→ %s" % args.out)


# ---------------------------------------------------------------- road

ROAD = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>盲测 · 哪几条是真人打的</title>
<style>
:root{--bg:#faf8f3;--ink:#23211c;--muted:#6b665a;--line:#e2ddd2;--acc:#346b8f}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.7 -apple-system,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:640px;margin:0 auto;padding:28px 20px 80px}
h1{font-size:22px;margin:0 0 4px}
.sub{color:var(--muted);font-size:13px;margin-bottom:18px}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px 16px 14px;margin-bottom:14px}
.ctx{color:var(--muted);font-size:13px;line-height:1.6;margin-bottom:10px;padding-left:10px;border-left:2px solid var(--line)}
.bub{background:#f2efe8;border-radius:10px;padding:6px 10px;margin:6px 0;font-size:15px;white-space:pre-wrap}
.row{display:flex;gap:10px;margin-top:12px}
button{flex:1;min-height:44px;border:1px solid var(--line);background:#fff;border-radius:10px;font-size:15px;cursor:pointer;color:var(--ink)}
button:hover{border-color:var(--acc);color:var(--acc)}
button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.bar{display:flex;justify-content:space-between;font-size:13px;color:var(--muted);margin-bottom:10px}
.prog{height:4px;background:var(--line);border-radius:2px;overflow:hidden;margin-bottom:18px}
.prog i{display:block;height:100%;width:0;background:var(--acc);transition:width .2s}
.big{font-size:34px;font-weight:600;margin:8px 0}
pre{background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px;white-space:pre-wrap;font-size:13px}
input{width:100%;min-height:44px;border:1px solid var(--line);border-radius:10px;padding:0 12px;font-size:15px;background:#fff;color:var(--ink)}
.hide{display:none}
</style></head><body><div class="wrap">
<h1>哪几条是真人打的</h1>
<div class="sub" id="sub"></div>
<div id="start">
  <div class="card">
    <p style="margin:0 0 10px"><b>怎么做</b></p>
    <ol style="margin:0;padding-left:20px;color:#3a372f">
      <li>一段一段出现，每段是 2–3 条消息，前面可能有对方刚说的几句。</li>
      <li>判断：这是<b>真人随手打的</b>，还是 <b>AI 模仿这个人写的</b>。两边各占一半。</li>
      <li>凭第一感觉点，别回头改。答完不告诉对错，是故意的。</li>
    </ol>
    <p style="color:var(--muted);font-size:13px;margin:12px 0 0">已脱敏：人名、学校、城市、号码都换成了占位符。</p>
  </div>
  <p style="font-size:13px;color:var(--muted)">你叫什么（随便一个代号，会写进结果）</p>
  <p><input id="who" placeholder="例如：A / 小王"></p>
  <p><button onclick="begin()" style="width:100%">开始</button></p>
</div>
<div id="quiz" class="hide">
  <div class="bar"><span id="cnt"></span><span id="pct"></span></div>
  <div class="prog"><i id="pbar"></i></div>
  <div class="card" id="q"></div>
</div>
<div id="done" class="hide">
  <div class="card">
    <div style="color:var(--muted);font-size:13px">你的结果（把这段发回去就行）</div>
    <div class="big" id="score"></div>
    <pre id="out"></pre>
    <p><button onclick="copyOut()">复制结果</button></p>
  </div>
</div>
<script>
var ITEMS = __ITEMS__;
var KEY = "__KEY__";
var ans = {}, i = 0, who = "";
function dec(s){var k=KEY,c="",i;for(i=0;i<s.length;i++){c+=String.fromCharCode(s.charCodeAt(i)^k.charCodeAt(i%k.length));}return c;}
function truth(){return JSON.parse(decodeURIComponent(escape(atob(dec(KEYVAL)))));}
var KEYVAL = "__PAYLOAD__";
function begin(){who=document.getElementById('who').value.trim()||'匿名';document.getElementById('start').classList.add('hide');document.getElementById('quiz').classList.remove('hide');render();}
function render(){
  var it=ITEMS[i];
  document.getElementById('cnt').textContent=(i+1)+' / '+ITEMS.length;
  document.getElementById('pct').textContent=Math.round(i*100/ITEMS.length)+'%';
  document.getElementById('pbar').style.width=(i*100/ITEMS.length)+'%';
  var h='';
  if(it.ctx&&it.ctx.length){h+='<div class="ctx">'+it.ctx.map(function(x){return '<div>'+x+'</div>';}).join('')+'</div>';}
  h+=it.lines.map(function(x){return '<div class="bub">'+x+'</div>';}).join('');
  h+='<div class="row"><button onclick="pick('+i+',\\'HUMAN\\')">真人</button><button onclick="pick('+i+',\\'AI\\')">AI</button></div>';
  document.getElementById('q').innerHTML=h;
}
function pick(idx,v){
  ans[ITEMS[idx].rid]=v;
  if(idx+1<ITEMS.length){i=idx+1;render();}else{finish();}
}
function finish(){
  var t=truth(),ok=0,th=0,ai=0,hitH=0,hitA=0;
  for(var k in ans){var lab=t[k];if(!lab)continue;var g=ans[k];if(lab==='HUMAN'){th++;if(g==='HUMAN')hitH++;}else{ai++;if(g==='AI')hitA++;}}
  var total=th+ai;ok=hitH+hitA;
  document.getElementById('quiz').classList.add('hide');document.getElementById('done').classList.remove('hide');
  document.getElementById('score').textContent=ok+' / '+total+'（'+Math.round(ok*100/total)+'%）';
  var lines=['盲测结果 | 编号:'+who+' | 正确:'+ok+'/'+total+'（'+Math.round(ok*100/total)+'%）','真人段判对:'+hitH+'/'+th,'AI 段抓出:'+hitA+'/'+ai];
  var errs=[];for(var k2 in ans){if(t[k2]&&t[k2]!==ans[k2])errs.push(k2+' 你判'+ans[k2]+' 实际'+t[k2]);}
  lines.push('判错:'+(errs.length?errs.join('; '):'无'));
  document.getElementById('out').textContent=lines.join('\\n');
}
function copyOut(){
  var el=document.getElementById('out'),s=el.textContent;
  if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(s).then(function(){alert('已复制');});}
  else{var ta=document.createElement('textarea');ta.value=s;document.body.appendChild(ta);ta.select();document.execCommand('copy');ta.remove();alert('已复制');}
}
document.getElementById('sub').textContent=ITEMS.length+' 段聊天记录 · 约 '+Math.round(ITEMS.length*0.25)+' 分钟 · 不计分、不算作业';
</script></body></html>
"""


def _xor_b64(s, key):
    b = "".join(chr(ord(c) ^ ord(key[i % len(key)])) for i, c in enumerate(s))
    return base64.b64encode(b.encode("latin-1")).decode()


def cmd_road(args):
    if os.path.isdir(args.out):
        args.out = os.path.join(args.out, "road.html")
    items = json.loads(rd(args.items))
    for it in items:
        it.pop("label", None)
    key = "k9F2qP7x"
    truth = {it["rid"]: it.get("_label") for it in items if it.get("_label")}
    payload = base64.b64encode(json.dumps(truth, ensure_ascii=False).encode("utf-8")).decode()
    html = (ROAD.replace("__ITEMS__", json.dumps(items, ensure_ascii=False))
            .replace("__KEY__", key).replace("__PAYLOAD__", _xor_b64(payload, key)))
    wr(args.out, html)
    print("→ %s（%d 题）" % (args.out, len(items)))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init")
    p.add_argument("--work", default="work")
    p.add_argument("--n", type=int, default=150)
    p.add_argument("--seed", type=int, default=20260101)
    p.add_argument("--out", default="eval")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("mix")
    p.add_argument("--items", default="eval/items.json")
    p.add_argument("--gen", nargs="+", default=["eval/gen_A.json", "eval/gen_B.json"])
    p.add_argument("--folds", type=int, default=5)
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--out", default="eval")
    p.set_defaults(func=cmd_mix)

    p = sub.add_parser("score")
    p.add_argument("--truth", default="eval/blind/truth.json")
    p.add_argument("--pred", required=True)
    p.set_defaults(func=cmd_score)

    p = sub.add_parser("manual")
    p.add_argument("--out", default="eval/judge_manual.md")
    p.set_defaults(func=cmd_manual)

    p = sub.add_parser("road")
    p.add_argument("--items", required=True, help="带 _label 字段的题目 json")
    p.add_argument("--out", default="eval/road.html")
    p.set_defaults(func=cmd_road)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
