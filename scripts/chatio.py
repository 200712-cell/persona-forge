"""chatio.py — 聊天记录读取、清洗、脱敏（stdlib only）。

支持的输入格式：
  1. QQ 导出的 HTML（内部是 `const DATA=[...]` 的 JSON 数组）
  2. JSON / JSONL：数组对象或 {"messages": [...]}，字段名自动识别
  3. 纯文本：`2026-08-02 21:30:15 名字: 内容` 或 `[2026-08-02 21:30] 名字: 内容`

统一结构：{"id","date","time","ts","sender","text"}，id 形如 20260802-001。
"""

import io
import json
import os
import re
import sys
from datetime import datetime

FIELDS = {
    "date": ["d", "date", "day", "日期"],
    "time": ["t", "time", "clock", "时间"],
    "sender": ["s", "sender", "from", "name", "user", "nick", "发送者"],
    "text": ["x", "text", "content", "message", "msg", "body", "正文", "内容"],
}
LONG_TEXT = 300


def pick(d, key):
    for k in FIELDS[key]:
        if k in d and d[k] is not None:
            return d[k]
    return None


# ---------------------------------------------------------------- 读取

def _extract_json_array(text, marker="const DATA="):
    i = text.find(marker)
    if i < 0:
        return None
    i = text.find("[", i)
    if i < 0:
        return None
    depth, j, instr, esc = 0, i, False, False
    while j < len(text):
        c = text[j]
        if instr:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                instr = False
        else:
            if c == '"':
                instr = True
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    return text[i:j + 1]
        j += 1
    return None


def _norm_time(date, time):
    date = str(date).strip()
    if re.fullmatch(r"\d{5}", date):  # Excel 序列号
        date = (datetime(1899, 12, 30) + datetime.timedelta(days=int(date))).strftime("%Y-%m-%d")
    m = re.match(r"(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})", date)
    if m:
        date = "%04d-%02d-%02d" % tuple(int(x) for x in m.groups())
    hm = re.match(r"\s*(\d{1,2}):(\d{2})(?::(\d{2}))?", str(time))
    hh, mm = (int(hm.group(1)), int(hm.group(2))) if hm else (0, 0)
    return date, "%02d:%02d" % (hh, mm)


def load(path, fmt="auto"):
    if fmt == "auto":
        ext = os.path.splitext(path)[1].lower()
        fmt = {".html": "qqhtml", ".htm": "qqhtml", ".json": "json",
               ".jsonl": "jsonl", ".txt": "txt", ".log": "txt"}.get(ext, "txt")
    raw = io.open(path, encoding="utf-8-sig", errors="replace").read()
    if fmt == "qqhtml":
        arr = _extract_json_array(raw)
        if not arr:
            raise SystemExit("找不到 const DATA=[...]，请确认是 QQ 导出的 HTML")
        data = json.loads(arr)
    elif fmt == "json":
        data = json.loads(raw)
        if isinstance(data, dict):
            data = data.get("messages") or data.get("data") or data.get("list") or []
    elif fmt == "jsonl":
        data = [json.loads(l) for l in raw.splitlines() if l.strip()]
    else:
        return _parse_txt(raw)
    return _from_dicts(data)


def _from_dicts(data):
    msgs = []
    for d in data:
        if not isinstance(d, dict):
            continue
        date, time = _norm_time(pick(d, "date") or "1970-01-01", pick(d, "time") or "00:00")
        s = pick(d, "sender")
        x = pick(d, "text")
        if s is None or x is None:
            continue
        msgs.append({"date": date, "time": time, "sender": str(s).strip(),
                     "text": str(x).replace("\r", "")})
    return msgs


def _parse_txt(raw):
    pat = re.compile(r"^\s*\[?\s*(\d{4}[-/.]\d{1,2}[-/.]\d{1,2})[ T]+(\d{1,2}:\d{2}(?::\d{2})?)\s*\]?\s*(.*?)[：:]\s?(.*)$")
    out = []
    for line in raw.splitlines():
        m = pat.match(line)
        if not m:
            continue
        date, time = _norm_time(m.group(1), m.group(2))
        out.append({"date": date, "time": time, "sender": m.group(3).strip(), "text": m.group(4)})
    return out


# ---------------------------------------------------------------- 角色

def assign_roles(msgs, a_name=None, b_name=None):
    """把发送者映射成 甲/乙。a_name 不填时：出现最多的记为乙，出场第二多的记为甲？"""
    freq = {}
    for m in msgs:
        freq[m["sender"]] = freq.get(m["sender"], 0) + 1
    if not freq:
        raise SystemExit("没有解析出任何消息")
    names = [n for n, _ in sorted(freq.items(), key=lambda kv: -kv[1])]
    if a_name and b_name:
        amap, bmap = a_name, b_name
    elif len(names) == 1:
        amap, bmap = names[0], "对方"
    else:
        amap, bmap = names[1], names[0]   # 出场少的当甲，多的当乙（陌生人≠主人时更常见）
    roles = {"A": amap, "B": bmap}
    for m in msgs:
        m["who"] = "A" if m["sender"] == amap else ("B" if m["sender"] == bmap else "A")
    # 只保留 A/B 两人
    keep = [m for m in msgs if m["sender"] in (amap, bmap)]
    return keep, roles


# ---------------------------------------------------------------- 清洗

def clean(msgs, min_len=0, drop_spam=True):
    """去空、去重刷屏、去纯系统提示。返回 (kept, log)。"""
    kept, log = [], {"empty": 0, "system": 0, "spam": 0, "long": 0, "total_in": len(msgs)}
    prev = None
    for m in msgs:
        t = m["text"].strip()
        if not t:
            log["empty"] += 1
            continue
        if re.fullmatch(r"\[(图片|表情|语音|视频|文件|动画表情|位置|卡片|链接|转账|红包)[^\]]*\]", t):
            log["system"] += 1
            continue
        if re.match(r"^(对方已|你已|消息已|以下是|撤回了一条|加入了群聊|退出了群聊)", t):
            log["system"] += 1
            continue
        if drop_spam and prev and prev["sender"] == m["sender"] and prev["text"] == t:
            log["spam"] += 1
            continue
        prev = m
        m["text"] = t
        kept.append(m)
    # 同一人连续同文、且含递增序号的刷屏（≥5 条）
    out, run, i = [], [], 0
    while i < len(kept):
        m = kept[i]
        if run and run[-1]["sender"] == m["sender"] and _same_shape(run[-1]["text"], m["text"]):
            run.append(m)
        else:
            if len(run) >= 5:
                log["spam"] += len(run)
                out.extend([])
            else:
                out.extend(run)
            run = [m]
        i += 1
    if len(run) >= 5:
        log["spam"] += len(run)
    else:
        out.extend(run)
    log["kept"] = len(out)
    return out, log


def _same_shape(a, b):
    sa, sb = re.sub(r"\d+", "#", a), re.sub(r"\d+", "#", b)
    return len(sa) > 3 and sa == sb


# ---------------------------------------------------------------- 脱敏

MASK_RULES = [
    ("邮箱", re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "〔邮箱〕"),
    ("链接", re.compile(r"(https?://|www\.)\S+"), "〔链接〕"),
    ("手机号", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)"), "〔电话〕"),
    ("身份证", re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)"), "〔证件〕"),
    ("群号/长号", re.compile(r"(?<!\d)\d{7,12}(?!\d)"), "〔号码〕"),
    ("@提及", re.compile(r"@[^\s，。！？、]{1,20}"), "〔提及〕"),
    ("金额", re.compile(r"(?<![\d])(\d{2,6}(?:\.\d{1,2})?)\s*(?:元|块|万|千)"), r"\1〔金额单位〕"),
]


def redact(msgs, terms=None, extra=(), keep_money=True):
    """按规则脱敏；terms 是用户提供的名单（真名/校名/城市/社团等），逐条替换。"""
    hits = {}
    terms = [t for t in (terms or []) if t and len(t) >= 2]
    terms = sorted(set(terms + list(extra)), key=len, reverse=True)
    for m in msgs:
        t = m["text"]
        if not keep_money:
            pass
        for name, rx, rep in MASK_RULES:
            t, n = rx.subn(rep, t)
            if n:
                hits[name] = hits.get(name, 0) + n
        for k, term in enumerate(terms, 1):
            if term in t:
                t = t.replace(term, "〔名单%d〕" % k)
                hits["名单%d:%s" % (k, term)] = hits.get("名单%d:%s" % (k, term), 0) + t.count("〔名单%d〕" % k)
        m["text"] = t
    return msgs, hits


def scan_pii(text):
    """返回命中的敏感模式列表（用于验收）。"""
    found = []
    for name, rx, _ in MASK_RULES:
        n = len(rx.findall(text))
        if n:
            found.append((name, n))
    return found


# ---------------------------------------------------------------- 编号 / 写出

def make_ids(msgs):
    seen = {}
    for m in msgs:
        d = m["date"].replace("-", "")
        seen[d] = seen.get(d, 0) + 1
        m["id"] = "%s-%03d" % (d, seen[d])
        try:
            m["ts"] = datetime.strptime(m["date"] + " " + m["time"], "%Y-%m-%d %H:%M").timestamp()
        except ValueError:
            m["ts"] = 0.0
    return msgs


def write_jsonl(path, msgs):
    with io.open(path, "w", encoding="utf-8", newline="\n") as f:
        for m in msgs:
            f.write(json.dumps({"id": m["id"], "date": m["date"], "time": m["time"],
                                "who": m["who"], "sender": m["sender"], "text": m["text"]},
                               ensure_ascii=False) + "\n")


def read_jsonl(path):
    return [json.loads(l) for l in io.open(path, encoding="utf-8") if l.strip()]


if __name__ == "__main__":
    msgs = load(sys.argv[1])
    msgs, roles = assign_roles(msgs)
    msgs, log = clean(msgs)
    msgs = make_ids(msgs)
    print(roles, log, len(msgs))
