#!/usr/bin/env python3
"""05_ui.py — 把三份 md 包变成三个单文件交互页（离线可用、零外部依赖）。

用法：python 05_ui.py --pack out/甲_语气包.md out/乙_语气包.md --memory out/共同记忆包_*.md --out out
"""

import argparse
import base64
import glob
import io
import json
import os
import re

CSS = """
:root{--bg:#faf8f3;--ink:#23211c;--muted:#6b665a;--line:#e2ddd2;--card:#ffffff;--acc:#346b8f;--soft:#f2efe8}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.75 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif}
.wrap{max-width:900px;margin:0 auto;padding:36px 24px 140px}
header{display:flex;justify-content:space-between;align-items:flex-start;gap:16px;margin-bottom:6px}
h1{font-size:26px;line-height:1.3;margin:0;letter-spacing:.01em}
.sub{color:var(--muted);font-size:13px;margin:6px 0 22px}
.links{font-size:13px;color:var(--muted);white-space:nowrap}
.links a{color:var(--acc);text-decoration:none;margin-left:12px;display:inline-block;padding:8px 2px;min-height:28px}
nav.tabs{display:flex;flex-wrap:wrap;gap:6px;border-bottom:1px solid var(--line);padding-bottom:12px;margin-bottom:24px;position:sticky;top:0;background:var(--bg);z-index:5;padding-top:10px}
nav.tabs button{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:999px;padding:8px 16px;font-size:14px;cursor:pointer;min-height:40px}
nav.tabs button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
.panel{display:none}.panel.on{display:block}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px 20px;margin-bottom:16px}
.card h3{margin:0 0 10px;font-size:17px}
.muted{color:var(--muted)}.small{font-size:13px}
pre.prompt{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:20px;white-space:pre-wrap;word-break:break-word;font:13.5px/1.85 ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;max-width:46em}
.badge{display:inline-block;font-size:12px;padding:1px 7px;border-radius:999px;border:1px solid var(--line);color:var(--muted);line-height:1.6}
.badge.M{color:#8f2f2a;border-color:#e3c4c0;background:#fbf0ee}
.badge.S{color:#8a5a1e;border-color:#e6d6b8;background:#fdf6e9}
.badge.F{color:#456b3c;border-color:#cfdccb;background:#f1f6ef}
.rule{display:flex;gap:12px;align-items:flex-start}
.rule .no{font-weight:600;font-size:13px;color:var(--muted);min-width:34px;padding-top:2px}
.rule .body{flex:1;min-width:0}
.rule .head{display:flex;gap:10px;align-items:center;margin-bottom:4px;flex-wrap:wrap}
.rule b{font-size:15.5px}
.rule p{margin:0;color:#3a372f;font-size:15px}
.copy{border:1px solid var(--line);background:var(--card);color:var(--muted);border-radius:8px;padding:4px 10px;font-size:12px;cursor:pointer;min-height:32px}
.copy:hover{color:var(--acc);border-color:var(--acc)}
.sm{display:flex;flex-direction:column;gap:8px;margin:10px 0 4px}
.bub{max-width:78%;padding:7px 12px;border-radius:12px;font-size:15px;white-space:pre-wrap;word-break:break-word;background:var(--soft)}
.bub.b{background:#e6eef3;align-self:flex-end}
.bub .who{font-size:11px;color:var(--muted);display:block;margin-bottom:1px}
table{width:100%;border-collapse:collapse;font-size:14.5px}
th,td{text-align:left;padding:9px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{color:var(--muted);font-weight:500;font-size:13px}
label.check{display:flex;gap:10px;align-items:flex-start;padding:8px 0;border-bottom:1px dashed var(--line);cursor:pointer;font-size:15px}
label.check input{margin-top:4px;width:18px;height:18px;accent-color:var(--acc)}
.prog{height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin:10px 0 18px}
.prog i{display:block;height:100%;width:0;background:var(--acc);transition:width .2s}
.note{background:#fdf6e9;border:1px solid #e6d6b8;border-radius:10px;padding:12px 14px;font-size:14px;margin-bottom:16px}
.note a{color:#8a5a1e}
footer.version{position:fixed;left:0;right:0;bottom:0;background:rgba(250,248,243,.96);border-top:1px solid var(--line);padding:8px 24px;font-size:12px;color:var(--muted);line-height:1.5;z-index:20}
.hidden{display:none!important}
input.search{width:100%;min-height:42px;border:1px solid var(--line);border-radius:10px;padding:0 14px;font-size:15px;background:var(--card);color:var(--ink)}
.chips{display:flex;gap:8px;margin:10px 0 14px;flex-wrap:wrap}
.chips button{border:1px solid var(--line);background:var(--card);border-radius:999px;padding:5px 14px;font-size:13px;cursor:pointer;min-height:34px;color:var(--muted)}
.chips button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
@media (max-width:640px){.wrap{padding:24px 16px 160px}header{flex-direction:column;align-items:flex-start;gap:6px}h1{font-size:19px;letter-spacing:-.2px}.bub{max-width:88%}.links{margin-top:10px;white-space:normal}}
@media (prefers-color-scheme:dark){
 :root{--bg:#1b1a18;--ink:#e9e4d9;--muted:#a49d8f;--line:#3a3733;--card:#242320;--soft:#2e2c28;--acc:#7fa6c2}
 .bub.b{background:#2b3942}
 footer.version{background:rgba(27,26,24,.96)}
 .badge.M{background:#3a2523;border-color:#6b3a35;color:#e8b1aa}
 .badge.S{background:#3a3320;border-color:#6b5a30;color:#e3c98a}
 .badge.F{background:#25302a;border-color:#3f5a45;color:#a9c9ae}
 .note{background:#332e22;border-color:#5a4d2e;color:#e6d3a8}
 pre.prompt{background:#242320}
}
"""

JS = """
(function(){
  function $(s,r){return (r||document).querySelector(s);}
  function $$(s,r){return Array.prototype.slice.call((r||document).querySelectorAll(s));}
  function show(id){
    $$('.panel').forEach(function(p){p.classList.toggle('on',p.id===id);});
    $$('nav.tabs button').forEach(function(b){b.classList.toggle('on',b.dataset.t===id);});
    try{history.replaceState(null,'','#'+id);}catch(e){location.hash=id;}
  }
  function copyText(t,btn){
    function ok(){var o=btn.textContent;btn.textContent='已复制';setTimeout(function(){btn.textContent=o;},1400);}
    if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(ok,function(){fallback(t,ok);});}
    else fallback(t,ok);
  }
  function fallback(t,ok){
    var ta=document.createElement('textarea');ta.value=t;ta.style.position='fixed';ta.style.opacity='0';
    document.body.appendChild(ta);ta.select();
    try{document.execCommand('copy');ok();}catch(e){alert('复制失败，请手动选中');}
    ta.remove();
  }
  window.__copy=copyText;
  $$('nav.tabs button').forEach(function(b){b.addEventListener('click',function(){show(b.dataset.t);});});
  $$('[data-copy]').forEach(function(b){b.addEventListener('click',function(){
    var el=$(b.dataset.copy);
    copyText(el?el.innerText:'',b);
  });});
  $$('.copy').forEach(function(b){b.addEventListener('click',function(){
    var t=b.dataset.text||b.closest('.card').innerText;
    copyText(t,b);
  });});
  // 规则搜索与筛选
  var search=$('#rulesearch'), chips=$$('.chips button'), cards=$$('.rule-card');
  var lv='all';
  function filt(){
    var q=(search?search.value:'').trim().toLowerCase();
    var n=0;
    cards.forEach(function(c){
      var t=c.dataset.txt.toLowerCase(), m=(lv==='all'||c.dataset.lv===lv);
      var vis=m&&(!q||t.indexOf(q)>=0);
      c.style.display=vis?'':'none'; if(vis)n++;
    });
    var empty=$('#ruleempty'); if(empty)empty.classList.toggle('hidden',n>0);
  }
  if(search)search.addEventListener('input',filt);
  chips.forEach(function(b){b.addEventListener('click',function(){
    chips.forEach(function(x){x.classList.remove('on');});b.classList.add('on');lv=b.dataset.lv;filt();
  });});
  // 勾选持久化
  var KEY=document.body.dataset.store||'packs';
  $$('input[type=checkbox]').forEach(function(c){
    var k=c.dataset.key; var v=null;
    try{v=localStorage.getItem(KEY+':'+k);}catch(e){}
    if(v==='1')c.checked=true;
    c.addEventListener('change',function(){
      try{localStorage.setItem(KEY+':'+k,c.checked?'1':'0');}catch(e){}
      prog();
    });
  });
  function prog(){
    $$('[data-group]').forEach(function(g){
      var box=$$('input[type=checkbox]',g);
      var done=box.filter(function(c){return c.checked;}).length;
      var bar=$('.prog i',g.parentNode), txt=$('[data-count]',g.parentNode);
      if(bar)bar.style.width=(box.length?Math.round(done*100/box.length):0)+'%';
      if(txt)txt.textContent=done+' / '+box.length;
    });
  }
  prog();
  // 深链
  if(location.hash){var p=location.hash.slice(1);if($('#'+p))show(p);}
  window.addEventListener('hashchange',function(){
    var p=location.hash.slice(1);if(p&&$('#'+p)){$$('.panel').forEach(function(x){x.classList.toggle('on',x.id===p);});
      $$('nav.tabs button').forEach(function(b){b.classList.toggle('on',b.dataset.t===p);});}
  });
})();
"""


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def inline(t):
    t = esc(t)
    t = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    return t


def split_sections(md):
    secs, cur, buf = [], "（开头）", []
    for line in md.split("\n"):
        m = re.match(r"^##\s+(.*)$", line)
        if m:
            secs.append((cur, buf))
            cur, buf = m.group(1).strip(), []
        else:
            buf.append(line)
    secs.append((cur, buf))
    return secs


def page(cfg, panels, source_md, title, subtitle, footer, store, links):
    body = []
    body.append('<div class="wrap">')
    body.append('<header><div><h1>%s</h1><div class="sub">%s</div></div><div class="links">%s</div></header>' % (
        esc(title), esc(subtitle), links))
    body.append('<nav class="tabs">%s</nav>' % "".join(
        '<button data-t="%s"%s>%s</button>' % (pid, ' class="on"' if i == 0 else "", esc(label))
        for i, (pid, label, _) in enumerate([(p[0], p[1], p[2]) for p in panels])))
    for i, (pid, label, html) in enumerate(panels):
        body.append('<section class="panel%s" id="%s">%s</section>' % (" on" if i == 0 else "", pid, html))
    body.append('</div>')
    body.append('<footer class="version">%s</footer>' % footer)
    body.append('<script type="text/plain" id="src">%s</script>' % source_md.replace("</script>", "<\\/script>"))
    html = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title><style>%s</style></head>
<body data-store="%s">%s<script>%s</script></body></html>
<!-- 生成时间：%s | 源文件：%s | 规则：%d 条 | 待核：%d 处 -->
""" % (esc(title), CSS, store, "\n".join(body), JS, cfg["now"], cfg["src_name"], cfg["rules"], cfg["pend"])
    return html


def parse_rules(md):
    rules = []
    for line in md.split("\n"):
        m = re.match(r"^【([MSF])(\d+)\s+([^】]+)】(.*)$", line.strip())
        if m:
            rules.append({"lv": m.group(1), "no": m.group(1) + m.group(2),
                          "title": m.group(3).strip(), "body": m.group(4).strip()})
    return rules


def rules_panel(rules):
    out = ['<input class="search" id="rulesearch" placeholder="搜索规则（标题或正文）">',
           '<div class="chips"><button class="on" data-lv="all">全部</button>'
           '<button data-lv="M">M 必须</button><button data-lv="S">S 应该</button>'
           '<button data-lv="F">F 风味</button></div>']
    for r in rules:
        out.append('<div class="card rule-card" data-lv="%s" data-txt="%s">'
                   '<div class="rule"><div class="no">%s</div><div class="body">'
                   '<div class="head"><b>%s</b><span class="badge %s">%s</span>'
                   '<button class="copy" data-text="%s">复制</button></div>'
                   '<p>%s</p></div></div></div>' % (
                       r["lv"], esc(r["no"] + r["title"] + r["body"]), esc(r["no"]), esc(r["title"]),
                       r["lv"], r["lv"], esc("【%s %s】%s" % (r["no"], r["title"], r["body"])),
                       inline(r["body"])))
    out.append('<div id="ruleempty" class="card muted hidden">没有匹配的规则</div>')
    return "".join(out)


def samples_panel(md):
    out, cur = [], None
    for line in md.split("\n"):
        h = re.match(r"^###\s+(.*)$", line)
        if h:
            if cur:
                out.append(_sample_html(cur))
            cur = {"title": h.group(1).strip(), "lines": [], "ids": ""}
            continue
        if re.match(r"^##\s+", line):
            if cur:
                out.append(_sample_html(cur))
                cur = None
            continue
        if cur is not None:
            if line.startswith(">"):
                cur["lines"].append(re.sub(r"^>\s?", "", line))
            elif line.strip().startswith("*来源"):
                cur["ids"] = line.strip().strip("*")
    if cur:
        out.append(_sample_html(cur))
    return "".join(out) or '<div class="card muted">这份包没有逐字样例。</div>'


def _sample_html(s):
    prev = None
    bubs = []
    for ln in s["lines"]:
        if not ln.strip():
            continue
        m = re.match(r"^(甲|乙|我|他|她|[^：:]{1,8})[：:]\s*(.*)$", ln)
        if m and len(m.group(1)) <= 8:
            side = "b" if m.group(1) in ("乙", "她") else ""
            bubs.append('<div class="bub %s"><span class="who">%s</span>%s</div>' % (side, esc(m.group(1)), esc(m.group(2))))
        else:
            bubs.append('<div class="bub">%s</div>' % esc(ln))
    return ('<div class="card"><div class="head" style="display:flex;justify-content:space-between;align-items:center">'
            '<h3>%s</h3><button class="copy" data-text="%s">复制这组</button></div>'
            '<div class="sm">%s</div><div class="small muted">%s</div></div>') % (
        esc(s["title"]), esc("\n".join(s["lines"])), "".join(bubs), esc(s["ids"]))


def checks_panel(rules, extra=None):
    rows = []
    for r in rules:
        rows.append('<label class="check"><input type="checkbox" data-key="%s"><span><b>%s</b> %s</span></label>'
                    % (r["no"], esc(r["no"]), esc(r["title"])))
    for i, e in enumerate(extra or [], 1):
        rows.append('<label class="check"><input type="checkbox" data-key="x%d"><span>%s</span></label>' % (i, inline(e)))
    return ('<div class="card"><div style="display:flex;justify-content:space-between"><b>逐条自检</b>'
            '<span class="muted small" data-count></span></div><div class="prog"><i></i></div>'
            '<div data-group="rules">%s</div></div>') % "".join(rows)


def build_pack(cfg, md, label, other, links):
    rules = parse_rules(md)
    pend = len(re.findall(r"〔待核[^〕]*〕", md))
    title = "%s · 语气包" % label
    panels = [
        ("prompt", "提示词", '<p class="small muted">整段复制，只在明确要求角色扮演时用。</p>'
                             '<p><button class="copy" data-text="" onclick="var p=document.getElementById(\'prompttext\');'
                             '__copy(p.innerText,this)">复制全文</button></p>'
                             '<pre class="prompt" id="prompttext">%s</pre>' % esc(md)),
        ("rules", "规则", rules_panel(rules)),
        ("samples", "样例", samples_panel(md) if "###" in md else '<div class="card muted">没有样例。</div>'),
        ("check", "自检", checks_panel(rules)),
    ]
    footer = ("本文件：%s · 规则 %d 条 · 待核 %d 处<br>同一套另两份：%s<br>若三者版本不一致，请重新生成。" % (
        cfg["ver"], len(rules), pend, other))
    cfg.update({"rules": len(rules), "pend": pend})
    return page(cfg, panels, md, title, "%s 对 %s · 交互版 · 离线可用" % (label, other), footer,
                "packs-" + cfg["ver"], links)


def _numbered(text):
    return [m.group(1).strip() for m in re.finditer(r"(?m)^\d+\.\s+(.+)$", text)]


def build_memory(cfg, md, name, links):
    secs = split_sections(md)
    pend = len(re.findall(r"〔待核[^〕]*〕", md))

    def sec_text(prefix):
        return "\n".join("\n".join(b) for t, b in secs if t.startswith(prefix))

    l0 = _numbered(sec_text("3"))
    anchors = _numbered(sec_text("8"))

    nums = []
    for line in md.split("\n"):
        m = re.match(r"^-\s+\*\*(.+?)\*\*[＝=](.+)$", line.strip())
        if not m:
            continue
        raw = m.group(2).strip()
        ids = list(dict.fromkeys(re.findall(r"\d{8}-\d{3}", raw)))
        what = re.sub(r"\s*[（(][^（）()]*(?:\d{8}-\d{3})[^（）()]*[）)]", "", raw).strip()
        nums.append((m.group(1), what, "、".join(ids) or "—"))
    num_html = ('<table><thead><tr><th>数值</th><th>是什么的多少</th><th>ID</th></tr></thead><tbody>%s</tbody></table>'
                % "".join("<tr><td><b>%s</b></td><td>%s</td><td class='muted small'>%s</td></tr>"
                          % (esc(a), inline(b), esc(c)) for a, b, c in nums)) if nums else \
        '<span class="muted">没有数字条目</span>'

    def checklist(items, key, tag, empty):
        if not items:
            return '<div class="muted small">%s</div>' % empty
        return "".join('<label class="check"><input type="checkbox" data-key="%s%d"><span>%s%s</span></label>'
                       % (key, i, tag, inline(a)) for i, a in enumerate(items, 1))

    panels = [
        ("all", "全文", '<pre class="prompt">%s</pre>' % esc(md)),
        ("grade", "分级", '<div class="card"><div class="small muted">§3 标 L0；§5 的梗按出现频率标 L1/L2</div>%s</div>'
         % checklist(l0, "l0", "<b>L0</b> ", "这一版还没有分级条目")),
        ("nums", "数字", '<div class="card">%s</div>' % num_html),
        ("anchors", "回归锚点", '<div class="card"><div class="small muted">下列 %d 条必须复述正确</div>%s</div>'
         % (len(anchors), checklist(anchors, "a", "", "还没有锚点"))),
        ("check", "自检", '<div class="card"><b>L0 · 八件不能错</b>%s</div>'
                          '<div class="card"><b>§8 · 回归锚点</b>%s</div>'
         % (checklist(l0, "p", "", "暂无"), checklist(anchors, "q", "", "暂无"))),
    ]
    footer = ("本文件：%s · 待核 %d 处<br>另两份应为同一版本<br>若三者不一致，请重新生成。" % (cfg["ver"], pend))
    cfg.update({"rules": 0, "pend": pend})
    return page(cfg, panels, md, "%s · 共同记忆包" % name, "唯一事实源 · 交互版 · 离线可用", footer,
                "mem-" + cfg["ver"], links)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", nargs="+", action="append", required=True, help="两份语气包 md")
    ap.add_argument("--memory", required=True, help="共同记忆包 md")
    ap.add_argument("--out", default="out")
    ap.add_argument("--ver", default="v1.0")
    ap.add_argument("--now", default="")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    args.pack = [p for g in args.pack for p in g]
    names = [os.path.splitext(os.path.basename(p))[0] for p in args.pack]
    links = "".join('<a href="./%s.html">%s</a>' % (n, n.split("_")[0]) for n in names) + \
            '<a href="./%s.html">共同记忆包</a>' % os.path.splitext(os.path.basename(args.memory))[0]
    outs = []
    for p, n in zip(args.pack, names):
        md = io.open(p, encoding="utf-8").read()
        label = n.split("_")[0]
        other = [nn.split("_")[0] for nn in names if nn != n][0]
        cfg = {"ver": args.ver, "now": args.now or __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M"),
               "src_name": os.path.basename(p)}
        html = build_pack(cfg, md, label, other, links)
        path = os.path.join(args.out, n + ".html")
        io.open(path, "w", encoding="utf-8", newline="\n").write(html)
        outs.append(path)
    md = io.open(args.memory, encoding="utf-8").read()
    cfg = {"ver": args.ver, "now": args.now or __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M"),
           "src_name": os.path.basename(args.memory)}
    mname = os.path.splitext(os.path.basename(args.memory))[0]
    path = os.path.join(args.out, mname + ".html")
    io.open(path, "w", encoding="utf-8", newline="\n").write(build_memory(cfg, md, mname.split("_")[-1] if "_" in mname else mname, links))
    outs.append(path)
    print("\n".join(outs))


if __name__ == "__main__":
    main()
