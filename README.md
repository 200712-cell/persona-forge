# persona-forge

把两个人的真实聊天记录，蒸馏成三件可交付的东西：

- **甲 的语气包** —— 他/她怎么说话：几条一发、多长、怎么标点、怎么笑、什么时候问问题、口头禅、不同场合的差别
- **乙 的语气包** —— 同上
- **共同记忆包** —— 两人之间的事实源：谁是谁、发生过什么、每个数字都指什么

再跑接话测试、人机盲测、判官评分，最后输出三份**单文件、离线可打开**的交互版 HTML。

> 只处理你自己有权处理的聊天记录。工具默认脱敏，产物里不写真名；但它不能替你判断你有没有这个权利。

> 第一次用，先读 **[USAGE.md](USAGE.md)**：每一步要你做什么、拿到的东西怎么用。

## 使用边界

这个包用来**理解**一段关系里的说话方式，不用来**冒充**那个人。

- 不把生成的语气包用于假冒本人发言、诈骗、骚扰、伪造证据或规避身份核验。
- 只处理你有权处理的数据：聊天记录的另一方同样受《个人信息保护法》保护，你手里有截图不等于你拿到了对方的同意。
- 对外发布由本工具生成的内容，按当地规定标识为 AI 生成（中国境内适用《互联网信息服务深度合成管理规定》《人工智能生成合成内容标识办法》）。
- 使用者对自己处理的数据和产出的内容负全部责任；作者不对滥用后果负责。

违反以上任一条，都不属于本工具的用途。

---

## 它长什么样

```
提示词页：完整包原文 + 一键复制
规则页：  【M1 退场】解析成卡片，可按 M/S/F 筛选、搜索、单条复制
样例页：  「甲：」「乙：」解析成左右气泡
自检页：  规则逐条勾选，进度存本地
```

三份页面共用同一份 CSS、零外部依赖，手机上也能看。

## 快速开始

```bash
git clone <this-repo> persona-forge && cd persona-forge

# 1. 解析 + 清洗 + 脱敏 + 编号
python scripts/01_prepare.py --in 聊天记录.html --out work

# 2. 统计（均值/分布/连笑/问号/轮次…）
python scripts/02_stats.py --work work

# 3. 读记录，手写事实层 facts.json（模板见 examples/facts.example.json）
#    这一步必须由模型或人来做，脚本不会替你编事实

# 4. 生成三份文档
python scripts/03_packs.py --work work --facts facts.json --out out --label-a 甲 --label-b 乙

# 5. 评测
python scripts/04_eval.py init  --work work --n 150 --out eval
#   让模型按包写 eval/gen_A.json、eval/gen_B.json
python scripts/04_eval.py mix   --items eval/points.json --gen eval/gen_A.json eval/gen_B.json --out eval
python scripts/04_eval.py manual --out eval/judge_manual.md

# 6. 交互版 + 验收
python scripts/05_ui.py --pack out/甲_语气包.md out/乙_语气包.md \
                        --memory "out/共同记忆包_甲 × 乙.md" --out out --ver v1.0
python scripts/06_check.py --out out --work work
```

先跑一遍**虚构示例**确认环境没问题：

```bash
python examples/make_synthetic.py
python scripts/01_prepare.py --in examples/synthetic.jsonl --a 阿青 --names examples/names.example.txt --out run/work
python scripts/02_stats.py --work run/work
python scripts/03_packs.py --work run/work --facts examples/facts.example.json --out run/out --label-a 阿青 --label-b 小满
python scripts/05_ui.py --pack run/out/阿青_语气包.md run/out/小满_语气包.md --memory "run/out/共同记忆包_阿青 × 小满.md" --out run/out
python scripts/06_check.py --out run/out --work run/work
```

依赖：**Python 3.8+，标准库**。没有第三方包，不用联网。

`examples/demo/` 里是这份示例数据跑出来的成品，可以直接打开看长什么样：

- `阿青_语气包.html` / `小满_语气包.html`
- `共同记忆包_阿青 × 小满.html`
- 同名 `.md` 是 HTML 里逐字嵌入的源文件

## 当 skill 用

这是一个标准 skill 目录：入口只有 `SKILL.md`（YAML frontmatter 里的 `name` / `description` 决定何时触发），其余都是它按需读取的 `scripts/`、`references/`、`examples/`。装法二选一：

```bash
# 方式一：解压到 agent 的 skills 目录（Claude Code / 兼容 Agent Skills 的客户端）
unzip persona-forge.zip -d ~/.claude/skills/
# Windows: %USERPROFILE%\.claude\skills\

# 方式二：当普通仓库用
git clone <this-repo> persona-forge && cd persona-forge
```

装好后说：

> 根据这个 skill 包与聊天记录，帮我做甲/乙的语气包

agent 会读 `SKILL.md`，按第 0–7 步走：脱敏 → 解析 → 统计 → 写事实层 → 生成三份文档 → 评测 → 交互版 → 验收。

`SKILL.md` 是入口（249 行），细节按需展开：`references/FACTS.md` 是事实层字段与常见错误，`references/METHOD.md` 是方法论与评测史。

## 输入格式

- **QQ 导出 HTML**（`const DATA=[...]`，字段 `d/t/s/x`）
- **JSON / JSONL**（`date`/`time`/`sender`/`text`，字段名可映射）
- **纯文本**（`2026-03-01 10:13 名字: 内容`）

清洗会去掉空消息、系统提示、连续刷屏（≥5 次同一句）、带递增数字的刷屏、以及 >200 字的整段粘贴。脱敏会替换邮箱、链接、手机号、身份证、7–12 位长号码、@提及、金额；人名/校名要靠 `--names` 名单。

## 评测怎么读

| 数字 | 含义 |
|---|---|
| 人机盲测准确率 | 判官在「真人原话」和「模型按包生成」之间二选一的正确率。50% = 分不出 |
| 真人召回 | 真人段被判成真人的比例（越高越好） |
| AI 召回 | AI 段被抓出来的比例（越高说明包越假） |
| 噪声带 | 300 条样本约 ±5.7 点；两版差 2 点以内等于没差 |

跑分只是体检，不是目标。**包是给人用的，不是给判官刷分的**——把指标调到「最像真人」但每轮都固定一条长句，反而更容易被认出来。

## 已知限制

- 事实层要人/模型读记录来写，脚本只负责把格式和 ID 管住。
- 语气包管「怎么说话」，不管「说什么」；共同任务、长期关系这类要靠记忆包。
- 单轮测试会高估效果：真实对话里 AI 常常前 30 轮不露馅、60 轮后才被认出。
- 判官与生成器同源时，分数会偏向「过拟合判官」。用 `04_eval.py road` 生成路人版做外部锚点。

## 目录

```
SKILL.md              给 agent 的完整流程（含隐私红线与 12 个反模式）
scripts/              01–06 流水线 + chatio 公共库
examples/             虚构示例数据（可直接跑通全流程）
references/           细节文档（FACTS 字段 / METHOD 方法论）
.github/workflows/    每次 push 跑一遍示例流水线
```

## License

MIT
