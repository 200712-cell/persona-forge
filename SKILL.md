---
name: persona-forge
description: 从一份聊天记录（QQ / 微信 / 任意导出）生成聊天双方各自的「语气包」和一份「共同记忆包」，再跑盲测与判官评分，最后产出三份可离线打开的单文件交互版 HTML。当用户说「根据这个 skill 包与聊天记录，帮我做 甲/乙 的语气包」时使用。
---

# persona-forge · 双人语气包流水线

把一份真实聊天记录蒸馏成三件东西：

| 产物 | 作用 |
|---|---|
| `甲_语气包.md` | 甲怎么说话：条数、长度、标点、笑、问号、口头禅、场合差异 |
| `乙_语气包.md` | 同上，乙的 |
| `共同记忆包_甲×乙.md` | 两人之间**唯一的事实源**：谁是谁、发生过什么、数字都指什么 |

再跑三类评测（接话测试、人机盲测、判官评分），最后生成三份交互版 HTML。

---

## 0 隐私红线（先读，违反就停）

1. **先脱敏，再分析**。手机号、身份证、邮箱、链接、QQ/微信号、群号、金额、@提及由脚本自动替换；人名、校名、单位、地名这类脚本猜不到的，必须让用户给一份名单，或由你从记录里列出候选后让用户确认。
2. **产物里不出现真名**。甲乙用「甲」「乙」或用户指定的化名；第三方统一写成「某老师」「某同学」「她室友」，并保留「这是化名」的说明。
3. **不进正文复述隐私**。语气包只写模式与频率，不摘抄能定位到人的原话；必要的逐字样例只用于语气示范，且必须先替换人名。
4. **不要上传**。整个过程在本机完成，不调用外部接口；生成的 HTML 是纯本地文件。
5. 交付前必须跑 `scripts/06_check.py`，它会扫残留的手机号、长号码、@提及、真名名单，退出码非 0 就不算完成。

如果用户发来的记录**没有脱敏**：先跑第 1 步的 `01_prepare.py`（不带 `--names` 也能遮住号码类），把 `work/prepare_report.md` 里「脱敏命中」和「残留扫描」两节给用户看，请他补人名名单，再继续。

---

## 1 准备输入

支持三种格式，自动识别：

- **QQ 导出 HTML**：文件里有 `const DATA=[...]`，字段 `d`（日期）`t`（时间）`s`（发送者）`x`（内容）
- **JSON / JSONL**：每行或每项含 `date`/`time`/`sender`/`text`（字段名可用 `--map` 指定）
- **纯文本**：每行 `2026-03-01 10:13 名字: 内容`

```bash
python scripts/01_prepare.py --in chat.html --out work
# 甲乙由「谁发第一条」决定；要指定就加：
python scripts/01_prepare.py --in chat.html --a 甲的名字 --b 乙的名字 --out work
# 有第三方人名名单（一行一个）就加：
python scripts/01_prepare.py --in chat.html --names names.txt --out work
```

产出：

- `work/messages.jsonl`：清洗后的消息（`id` 形如 `20260301-007`，下文所有结论都靠它挂证据）
- `work/roles.json`：`{"A": 甲, "B": 乙}`
- `work/prepare_report.md`：原始条数 → 只剩两人 → 去空/系统/刷屏 → 保留条数；各月分布；脱敏命中；残留扫描；15 条抽样（供人工确认角色没反）

**角色反了是最常见的返工原因。** 打开 `prepare_report.md` 的抽样，确认「甲」确实是你要的那个人；反了就加 `--a/--b` 重跑。

### 清洗规则（脚本已内置，别手工删）

- 空消息、系统提示（"撤回了一条消息""加入了群聊"）
- 同一条连续刷屏 ≥5 次、带递增数字的刷屏（`在吗0`…`在吗11`）
- 整段搬运的长文（>200 字的粘贴）不参与语气统计，但保留在事实层候选里

---

## 2 统计

```bash
python scripts/02_stats.py --work work
```

产出 `work/stats.json`、`work/segments.json`、`work/report_stats.md`。口径固定为三档，写任何文档都必须带上：

- 〔消〕= 单条消息
- 〔轮〕= 同一人 3 分钟内的连续几条算一轮
- 〔段〕= 间隔 30 分钟以上算新一段（用来算「谁先开口」）

必须看的量：条数、均长、中位、P90、长度四段、无标点比例、问号〔消〕/〔轮〕两套、单发「？」次数、连笑段的长度分布、每轮条数、1–2 条轮占比、≥5 条连发串、先开口〔段〕、词表 Top、开场句、3 小时分布。

**两条铁律：**

- 分布型指标（均长、问号率）是**验收指标**，不是生成指令。把它写成「每条 9 字」会让模型机械执行。
- 同一个人的句长会随场合差 40%（技术/学业 vs 日常），所以「一条固定多少字」一定是错的。要按场合给区间。

---

## 3 写事实层 `facts.json`

这一步只能由你（agent）读 `work/messages.jsonl` 来写，脚本不会替你编。字段表、最小骨架、四条硬规则和常见错误见 [`references/FACTS.md`](references/FACTS.md)，可运行样例见 `examples/facts.example.json`。

只有一条底线：**每条事实挂 `YYYYMMDD-NNN`，挂不上就写〔待核〕，不许推测。**

---

## 4 生成三份文档

```bash
python scripts/03_packs.py --work work --facts facts.json --out out \
  --label-a 甲 --label-b 乙
```

产出 `out/甲_语气包.md`、`out/乙_语气包.md`、`out/共同记忆包_甲×乙.md`、`out/探针_甲×乙.md`。

三份文档的结构是固定的：

**语气包**（约 1,500–2,200 字）

- 头部：依据（时间窗、条数）、用法（只在明确要求角色扮演时用；谈真实感情用自己语气）
- `## 0 使用边界`
- `## 1 【M】必须`：M1 退场 / M2 不编时空 / M3 禁见面 / M4 条数 / M5 问号 / M6 分条 / M7 先接住那一句 / M8 身份披露
- `## 2 【S】应该`：长度四段、标点、笑的分层、口头禅、场合切换、话题长度
- `## 3 【F】风味`：低频梗、开场、算账、自嘲
- `## 4 反例`：三组「像 AI 但不像本人」的对照
- `## 5 逐字样例`：两段，带说话人标注
- `## 6 自检`：8 条可勾选

**共同记忆包**（约 2,500–3,800 字）：§0 时间锚 / §1 坐标 / §2 时间线 / §3 八件不能错 / §4 人 / §5 梗 / §6 数字 / §7 谢谢的替代 / §8 回归锚点 / §9 待核。

写完后自己过一遍 `06_check.py` 的检查项，再人工读一遍这三件事：

1. 两包里的数字是不是**全部**来自 `stats.json`（不许手写估计值）
2. 每一个「他说过」是不是都能在 `messages.jsonl` 里搜到
3. 记忆包里的每条事实是不是都有 ID

---

## 5 评测（三类，按顺序做）

### 5.1 接话测试（量表）

```bash
python scripts/04_eval.py init --work work --n 150 --out eval
# 让模型按语气包对 eval/points.json 里每个点写 2–3 条，输出 eval/gen_A.json / gen_B.json
python scripts/04_eval.py mix --items eval/points.json --gen eval/gen_A.json eval/gen_B.json --out eval
```

`init` 从真实记录里抽「对方说 3 句、本人接 1–3 条」的接话点，上下文里绝不会出现本人，避免泄题。生成时给模型的提示词见 `eval/items_prompt.md`。

`mix` 把「真人原话」和「模型生成」混成 5 折盲评（`eval/blind/c1..c5.json`），真值单独放 `eval/blind/truth.json`。**盲评目录里不要放 gen 文件**，判官会去翻。

### 5.2 判官评分

```bash
python scripts/04_eval.py manual --out eval/judge_manual.md   # 通用判官手册
# 5 个独立 agent 各判一折，输出 {"R001":"HUMAN","R002":"AI",...}
python scripts/04_eval.py score --truth eval/blind/truth.json --pred eval/j1.json
```

判官手册的写法（`04_eval.py manual` 已内置）：5 条判据 + 3 条**假特征**（有数字有条理 ≠ AI；短碎没标点 ≠ AI；哈哈哈 ≠ AI）+ 判据全空时判人 + 允许翻案。

**判分纪律：**

- 每次改包都用**同一批接话点**，否则数字不可比。
- 5 个判官的均值才有效；单判官抖动可达 ±10 点。
- 300 条样本的噪声带约 **±5.7 点**；两版差 2 点以内等于没差。
- 判官和生成器同源时，「准确率下降」可能只是过拟合判官。要配一个**路人版**（`04_eval.py road`）做外部锚点。

### 5.3 改包的顺序（别一次改十处）

一次只改**一类**参数，然后重跑 5.1–5.2。历史数据表明：一次改十处，准确率会从 55% 跳到 69%，但你不知道是哪一处造成的，而且新特征会变成新指纹。

---

## 6 交互版

```bash
python scripts/05_ui.py \
  --pack out/甲_语气包.md out/乙_语气包.md \
  --memory out/共同记忆包_甲×乙.md \
  --out out --ver v1.0
```

产出三份单文件 HTML（零外部依赖、离线可用、深浅色自适应）：

- 语气包页：提示词（原文 + 一键复制）/ 规则（解析成卡片，可按 M/S/F 筛、搜索、单条复制）/ 样例（解析成左右气泡）/ 自检（勾选存 localStorage）
- 记忆包页：全文 / 数字表 / 回归锚点 / 自检

**实现要求：** 原文逐字塞进 `<script type="text/plain" id="src">`，页面只从这段原文解析，不二次改写；三份页共用同一份 CSS，只换主色。

---

## 7 验收

```bash
python scripts/06_check.py --out out --work work --names names.txt
```

检查：敏感信息残留、禁用页名（"我说过的话"这类）、单包体积、待核数量、HTML 里的原文与 md 是否逐字一致、规则卡数是否等于原文规则数。**退出码非 0 就是没做完。**

最后交付前，把 `out/` 里三份 md + 三份 html 一起给用户，并说明：

- 哪几条是〔待核〕（没有原话出处的）
- 这一版跑了多少条评测，准确率多少，噪声带多少
- 哪几条规则是**软规则**（模型不一定执行），需要在实测里验证

---

## 8 反模式（都是从真实项目里踩出来的）

1. **把连发的几条算成一条**。会让均长翻倍。必须先切轮。
2. **规则给分类不给频率**。「先判断对方是挑衅还是提问」模型判不准；改成「十次里七次直接答」立刻正常。
3. **风格包不配事实层**。模型会用「最可能的细节」填空，编出没发生过的事。
4. **把分布写成指令**。「每条 9 字」会变成机械短句；要给区间 + 场合差异。
5. **一次改十处**。无法归因，且新特征会变成新指纹。
6. **指标对上就以为对了**。总字数 1.00x 也可能是靠「条数变多、单条变短」凑的。
7. **让判官兼教练**。每折重写一次手册会过拟合上一折，规则膨胀、互相打架。
8. **样本 <100 就下结论**。区间比效应大。
9. **盲评目录泄漏**。判官会翻同目录的 `gen_*.json` 和 `_sys.json` 找标签。
10. **只测单轮**。真实对话里 AI 往往前 30 轮不露馅、60 轮后才 100% 被认出；单轮测试会高估。
11. **样例改写**。逐字样例一旦被「润色」，包就废了——它同时是验收基准。
12. **不写退场规则**。不给收尾规则，模型会一直自问自答。

---

## 9 目录

```
persona-forge/
├── SKILL.md                  ← 本文件
├── README.md
├── LICENSE
├── scripts/
│   ├── chatio.py             解析 / 清洗 / 脱敏 / 分轮 / ID
│   ├── 01_prepare.py
│   ├── 02_stats.py
│   ├── 03_packs.py
│   ├── 04_eval.py            init / mix / score / manual / road
│   ├── 05_ui.py
│   └── 06_check.py
├── examples/
│   ├── make_synthetic.py     造一份虚构聊天（CI 用）
│   ├── synthetic.jsonl
│   ├── facts.example.json
│   └── names.example.txt
├── references/
│   ├── FACTS.md               facts.json 字段、规则、常见错误
│   └── METHOD.md              方法论、评测史、为什么这么做
```

跑一遍完整示例：

```bash
python examples/make_synthetic.py
python scripts/01_prepare.py --in examples/synthetic.jsonl --a 阿青 --names examples/names.example.txt --out run/work
python scripts/02_stats.py --work run/work
python scripts/03_packs.py --work run/work --facts examples/facts.example.json --out run/out --label-a 阿青 --label-b 小满
python scripts/05_ui.py --pack run/out/阿青_语气包.md run/out/小满_语气包.md --memory "run/out/共同记忆包_阿青 × 小满.md" --out run/out
python scripts/06_check.py --out run/out --work run/work
```

只需要 Python 3.8+ 标准库，不需要任何第三方包。
