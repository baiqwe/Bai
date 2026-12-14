---
title: GPT-6.3 Astra发布：性能追平Claude Fable 5.2，单任务成本却只要四分之一？
description: 2026年12月11日 OpenAI 发布 GPT-6.3 Astra：AA智能指数64分仅差Fable 5.2一分，单任务成本低约4倍，新增最长24小时Persistent Mode与原生音视频理解，但幻觉率升至64%。
---

# GPT-6.3 Astra发布：性能追平Claude Fable 5.2，单任务成本却只要四分之一？

距离 GPT-6.2 Astra 发布还不到一个月，OpenAI 就急着交出了一张“补考卷”。

11 月中旬的 6.2 版本上线后，开发者社区里的吐槽声一直没断过：写长代码经常写到一半就停手，高档位推理慢且贵，面对 Anthropic 的 Claude Fable 5.2 和 Google 的 Gemini 4 Neon 占不到便宜。于是就在 **2026 年 12 月 11 日**，OpenAI 正式推出旗舰更新 **[GPT-6.3 Astra](https://openai.com/index/introducing-gpt-6-3-astra/)**（API 模型 ID 为 `gpt-6.3-astra`）。

新模型发布后，当天就在 Hacker News 引发两波集中讨论（[官方发布帖](https://news.ycombinator.com/item?id=50857431) 1,765 赞、1,000 条评论，[Artificial Analysis 评测帖](https://news.ycombinator.com/item?id=50859326) 525 赞、243 条评论）。把官方数据和第三方实测摊开来看，这次更新最扎眼的结论是：**智力总分只差第一名 1 分，但跑完一轮复杂任务的账单直接省了大约四分之三。**

---

## 一、不卷盲目堆参数，先打“单位任务性价比”和 3 倍额度

如果只看价格表，GPT-6.3 Astra 的单价其实没有降。在 272K 输入 token 以内，它依然保持 **输入 $8 / 百万 token（缓存 $0.40）、输出 $40 / 百万 token**，和 6.2 Astra 完全持平。但 OpenAI 同时做了两件立刻让开发者感知到变化的事：

1. **Plus / Pro / Business 订阅用户的 6.3 Astra 额度直接提升 3 倍**（对比 6.2 Astra），API 的标准与快速模式吞吐速度也提升了 **25%**。
2. **输出极其克制，不再靠狂吐废话凑思考分**。

独立评测机构 [Artificial Analysis（AA）](https://artificialanalysis.ai/articles/gpt-6-3-astra-new-number-two-intelligence) 在发布当天给出了完整对比数据：
- **智能总榜（Intelligence Index v5.0.2）**：GPT-6.3 Astra 在 `max` 推理档拿到 **64 分**（比 6.2 涨 2 分），排在总榜第二，仅落后 **Claude Fable 5.2（65 分）** 1 分，领先 **Gemini 4 Neon（62 分）**。
- **单任务实际花销**：同样跑完 `max` 档的 Intelligence Index 测评集，GPT-6.3 Astra 平均单任务花费 **$6.13**（略低于 Gemini 4 Neon 的 **$6.44**），而 Claude Fable 5.2 高达 **$26.54**。原因很直观：为了多拿那 1 分，Claude Fable 5.2 平均每次任务要多烧掉约 **23 万个输出 token**。

在代码与科学评测单项上，GPT-6.3 Astra 也抢回了不少山头：
- **Terminal-Bench 4.1（Agent 编程）**：OpenAI 公布得分 **67.3%**，压过 Fable 5.2 与 Gemini 4 Neon。
- **Terminal-Bench-Science 0.1（科研推理）**：AA 实测 **83%**，位列第一（第二名是 78% 的 6.2 Astra）。
- **Vals Code Migration v1.1（跨语言代码迁移）**：创下 **89.6%** 的新高。
- **前端审美与沟通风格**：OpenAI 内部测试 855 个网页提示词，评审在近五分之四的盲测中更偏好 6.3 生成的界面。AA-PersonalityBench 显示，它的“温度（Warmth）”分位从 6.2 的 63% 跳到 **81%**，“想象力（Imagination）”从 59% 跳到 **83%**，同时 AI 味废话依然保持在很低水平。

---

## 二、三大新特性：能连续干 24 小时的“持久模式”和原生音视频

除了跑分和速度，GPT-6.3 Astra 在工程能力上带来了三个以前没有的新东西：

### 1. Persistent Mode（持久推理模式）：最长独立推进 24 小时

此前用 6.2 Astra 跑大型代码库重构时，开发者最头疼的是模型在工具调用几轮后容易过早收工。OpenAI 这次在 Responses API 和 Codex 测试版中加入了 **Persistent Reasoning Mode**：不再按静态 `effort` 档位限制思考，而是由你指定一个时间上限（最长支持 **24 小时**），让模型自己决定何时深入排查、何时调用工具验证。

OpenAI 给出的内部数据很有说服力：给足 24 小时窗口后，数学研究题集得分从 `max` 档的 **67.3%** 升至 **78.5%**，KernelGen 1P 从 **60.8%** 升至 **76.5%**。AA 实测也显示，在 FrontierCode-AA 2.0 上，Codex 搭配 6.3 Astra 开启持久模式能拿到 **48 分**（比 `max` 高 3 分，仅差 Claude Code + Fable 5.2 一分）。

但持久模式是一把双刃剑：**它的平均单任务花费是 `max` 档位的 3 倍**，而且在 Terminal-Bench-Science 上得分（**79%**）反而略低于 `max` 档（**83%**）。盲目开最长窗口既烧钱，也未必在所有学科都能提分。

### 2. 首次原生“看视频 + 听声音”

过去大多数模型理解视频，底层依赖“语音转文字 + 抽帧截图”两条管线，说话语气、环境杂音和连续动作衔接都会丢失。GPT-6.3 Astra 首次像处理文本一样直接把**原生音频流**作为 token 吃进去，并把多帧视频联合压缩编码，觉得哪几秒没看清还能自己倒回去重看（LVBench 长视频测试）。OpenAI 展示了一个有意思的案例：只给模型一段单机位视角的网球对打视频，它通过结合听到的击球声响与画面里的球路动态，直接重建出了球在三维空间里的飞行轨迹。

### 3. 更克制、懂上下文的协作感

从工程反馈来看，6.3 在“遇到报错时自己先查原因、拿不准时再问开发者”的节奏上比 6.2 稳了不少。AMD 的硬件工程师实测后评价它处理复杂硬件任务很快，而且缺上下文时会主动问出关键问题。

---

## 三、别只看捷报：幻觉率升高、长上下文翻倍计价，以及 HN 真实吐槽

把官方光环放一边，对照 [Artificial Analysis](https://artificialanalysis.ai/articles/gpt-6-3-astra-new-number-two-intelligence) 的细项和 [Hacker News 上千条评论](https://news.ycombinator.com/item?id=50857431)，有四个潜在踩坑点非常值得开发者注意：

1. **幻觉率不降反升，飙到 64%**
   AA-Omniscience 评测（答对加分，不会时老实说不知道不扣分，瞎猜则重罚）中，GPT-6.3 Astra 的幻觉率上升了 5 个百分点，达到 **64%**，高于 6.2 Astra 和 Claude Fable 5.2（两者均为 **59%**）。AA 分析认为，**6.3 面对冷门知识时更不爱拒答，更喜欢自信地蒙一个答案。** 做严谨事实检索和法务或医疗场景时必须加外部校验。

2. **长上下文“计费悬崖”与缓存占比**
   API 定价里藏着一条分界线：一旦单次请求的输入超过 **272K tokens**，**整笔请求**的单价直接跳涨为 **$16 输入 / $60 输出**（分别涨到 2 倍和 1.5 倍）。而且 AA 拆解 6.3 单任务 $6.13 的账单时发现，其中 **$4.28** 都花在多轮 Agent 交互的缓存读写上，真正的推理和回答只花了 $1.79。想省钱，依然得严控 `reasoning_effort` 和上下文膨胀。

3. **编码 Agent 榜仍排在 Gemini 4 Neon 和 Claude Code 之后**
   虽然单模型总分很高，但在 AA 的 Coding Agent Index 综合榜单上，Codex + GPT-6.3 Astra（55 分，第 5 名）仍然排在 **Antigravity CLI + Gemini 4 Neon（59 分）** 和 **Claude Code + Claude Fable 5.2（58 分）** 之后。自动化操作测试 AutomationBench-AA 也小幅滑落 1 分至 **76%**。

4. **订阅用户的真实限额体感依然两极分化**
   HN 评论区里，一位同时订阅了 $200 档 ChatGPT 与 Claude 的开发者 [`drusepth`](https://news.ycombinator.com/item?id=50860597) 提出疑问：虽然 6.3 号称单任务成本低 4 倍、额度翻了 3 倍，但在他实际重度写代码时，Astra 还是经常在一个工作日内就撞到每周总上限，而 Claude 往往能撑 2 到 3 天。另一位用户 [`anuptalwalkar`](https://news.ycombinator.com/item?id=50860750) 则干脆调侃起当下的订阅焦虑：
   > "I just canceled my claude subscription. gemini neon looks pretty impressive for the cost, plus youtube premium family plan added to it. Well, until now, 6.3 Astra is launched. Give me a break and let me breathe and decide where to pay. /s"
   > （译：“我刚取消了 Claude 订阅，本来觉得 Gemini Neon 性价比很高还送 YouTube 家庭会员。结果 6.3 Astra 又发了。求你们让我喘口气再决定把钱充给谁吧。”）

---

## 四、写在最后：现在的“御三家”格局越来越清晰了

GPT-6.3 Astra 是一次非常务实的“正名之战”。它没有试图靠一个遥遥领先的孤立跑分去吓唬谁，而是用 **64 分的接近顶配智力 + 四分之一的单任务总成本 + 原生音视频 + 24 小时持久模式**，把 6.2 丢掉的开发者信任重新拉了回来。

放在 2026 年底的格局里看，各家的分工其实越来越清楚：
- 追求极限推理上限、不在乎高耗费输出，**Claude Fable 5.2** 依然顶在最前面。
- 看重高性价比自动化、生态配套和均衡 Agent 表现，**Gemini 4 Neon** 很稳。
- 需要大规模跑编码迁移、科学计算或长程多轮任务且算得精明账，**GPT-6.3 Astra** 成了眼下最难绕开的主力选项。

**如果要在主力工作流里三选一，你现在更倾向把每月预算投给 GPT-6.3 Astra、Claude Fable 5.2，还是 Gemini 4 Neon？欢迎在评论区聊聊你的真实用量和体感。**
