#!/usr/bin/env python3
"""make_synthetic.py — 造一份完全虚构的示例聊天，用于 CI 与上手演示。

产出：
  examples/synthetic.jsonl      {"date","time","sender","text"}（甲：阿青 / 乙：小满）
  examples/facts.example.json   与 synthetic.jsonl 对应的示例事实层
  examples/names.example.txt    示例待脱敏名单

所有人物、学校、城市、事件都是编的；不对应任何真实的人。
"""

import io
import json
import os
import random

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples")
os.makedirs(OUT, exist_ok=True)

A, B = "阿青", "小满"
PLAN = [
    ("2026-03-01", [
        (B, ["你今天有课吗"]),
        (A, ["有", "下午一节", "睡得有点久"]),
        (B, ["哈哈哈哈哈哈", "我也刚起"]),
        (A, ["我早上在食堂碰见你室友了"]),
        (B, ["他干啥了"]),
        (A, ["没干啥", "就是打了个招呼"]),
        (B, ["哦哦", "我下午要去图书馆", "你来吗"]),
        (A, ["来", "几点的"]),
        (B, ["三点", "北门那个"]),
    ]),
    ("2026-03-03", [
        (A, ["在吗"]),
        (B, ["在", "咋了"]),
        (A, ["那个表格你填完了吗"]),
        (B, ["填了", "但是不知道对不对"]),
        (A, ["我看看"]),
        (B, ["发你了"]),
        (A, ["你这列填反了"]),
        (B, ["啊"]),
        (B, ["那咋整"]),
        (A, ["我帮你改一下", "两分钟"]),
        (B, ["好", "谢谢"]),
        (A, ["别谢我", "下次你自己来"]),
        (B, ["哈哈哈行"]),
        (B, ["对了王姐问你要电话", "13800138000"]),
    ]),
    ("2026-03-07", [
        (B, ["我今天买了个新键盘"]),
        (A, ["多少钱"]),
        (B, ["一百五"]),
        (A, ["有点贵"]),
        (B, ["但是手感好"]),
        (A, ["你就说好用不好用"]),
        (B, ["好用", "真的", "我打了一下午字"]),
        (A, ["那你论文写完了吗"]),
        (B, ["……"]),
        (A, ["我就知道"]),
        (B, ["哈哈哈哈哈", "别提了"]),
    ]),
    ("2026-03-12", [
        (A, ["我今晚可能要早睡"]),
        (B, ["咋了"]),
        (A, ["有点累", "明天早八"]),
        (B, ["那你睡吧"]),
        (A, ["嗯"]),
        (B, ["明早叫你"]),
        (A, ["不用", "我自己能醒"]),
        (B, ["行吧", "那晚安"]),
        (A, ["晚安"]),
    ]),
    ("2026-03-15", [
        (B, ["你猜我今天碰见谁了"]),
        (A, ["不知道"]),
        (B, ["你猜"]),
        (A, ["不说拉倒"]),
        (B, ["哈哈哈", "我们高数老师", "在超市"]),
        (A, ["他买东西吗"]),
        (B, ["买了三袋米"]),
        (A, ["一个人吃三袋米"]),
        (B, ["哈哈哈哈哈哈"]),
    ]),
    ("2026-03-21", [
        (A, ["你那个项目怎么样了"]),
        (B, ["卡住了", "有个bug"]),
        (A, ["什么bug"]),
        (B, ["数据读不出来", "我查了一晚上"]),
        (A, ["是不是编码问题"]),
        (B, ["有可能", "我去试试"]),
        (A, ["试完告诉我"]),
        (B, ["好"]),
        (B, ["好了", "就是编码"]),
        (A, ["我说什么来着"]),
        (B, ["你厉害"]),
    ]),
]

def main():
    rnd = random.Random(20260301)
    rows = []
    for date, seq in PLAN:
        h, m = 9, 12
        for who, lines in seq:
            for t in lines:
                h += rnd.choice([0, 0, 1, 2])
                m = (m + rnd.choice([0, 1, 3, 7])) % 60
                rows.append({"date": date, "time": "%02d:%02d" % (min(h, 23), m),
                             "sender": who, "text": t})
    with io.open(os.path.join(OUT, "synthetic.jsonl"), "w", encoding="utf-8", newline="\n") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    # 用真实生成的 id 填示例事实层
    idx, cur = {}, {}
    for r in rows:
        d = r["date"].replace("-", "")
        cur[d] = cur.get(d, 0) + 1
        idx[(r["date"], r["text"])] = "%s-%03d" % (d, cur[d])

    def i(date, text):
        return idx.get((date, text), "〔待核〕")

    facts = {
        "meta": {"window": "2026-03-01 至 2026-03-21", "note": "示例数据，人物与事件均为虚构。"},
        "now": [{"text": "最近一次联系：项目 bug 解决", "id": i("2026-03-21", "好了")}],
        "timeline": [
            {"month": "2026-03", "text": "开学第一个月：食堂、图书馆、填表、买键盘、早八、项目 bug",
             "id": i("2026-03-01", "你今天有课吗")},
        ],
        "l0": [
            {"text": "两人同校，线上为主，没线下见过", "id": i("2026-03-01", "北门那个")},
            {"text": "甲帮乙改过表格", "id": i("2026-03-03", "你这列填反了")},
            {"text": "乙买过一百五的键盘", "id": i("2026-03-07", "一百五")},
            {"text": "甲有早八", "id": i("2026-03-12", "明天早八")},
            {"text": "乙的高数老师在超市买米", "id": i("2026-03-15", "买了三袋米")},
            {"text": "乙的项目 bug 是编码问题", "id": i("2026-03-21", "就是编码")},
            {"text": "甲不爱听谢谢", "id": i("2026-03-03", "别谢我")},
            {"text": "记录止于 2026-03-21", "id": i("2026-03-21", "你厉害")},
        ],
        "people": [{"name": "高数老师", "note": "乙的课任老师，在超市买过三袋米"}],
        "memes": [{"name": "三袋米", "level": "L2", "note": "高数老师一个人吃三袋米", "id": i("2026-03-15", "一个人吃三袋米")}],
        "numbers": [
            {"value": "一百五", "what": "乙的新键盘价格", "id": i("2026-03-07", "一百五")},
            {"value": "三点", "what": "去图书馆的时间", "id": i("2026-03-01", "三点")},
        ],
        "thanks": [{"line": "谢谢", "reply": "别谢我，下次你自己来"}],
        "anchors": [
            "甲帮乙改表格时说的是「你这列填反了」",
            "乙的键盘是一百五",
            "高数老师买了三袋米",
            "bug 的成因是编码",
        ],
        "examples": {
            "甲": [{"title": "改完表格之后", "ids": [i("2026-03-03", "别谢我")],
                    "lines": ["甲：别谢我", "甲：下次你自己来"]}],
            "乙": [{"title": "买键盘", "ids": [i("2026-03-07", "好用")],
                    "lines": ["乙：好用", "乙：真的", "乙：我打了一下午字"]}],
        },
        "pending": ["示例数据，无需补"],
    }
    with io.open(os.path.join(OUT, "facts.example.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(facts, f, ensure_ascii=False, indent=2)
    with io.open(os.path.join(OUT, "names.example.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write("王姐\n")
    print("写出 synthetic.jsonl / facts.example.json / names.example.txt →", os.path.abspath(OUT))


if __name__ == "__main__":
    main()
