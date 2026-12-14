---
title: Google正式发布Nano Banana 3：一键拆图层、点选改像素，AI生图终于告别“抽卡”了？
description: 2026年12月8日 Google 正式发布 Nano Banana 3（基于 Gemini 3.6 Flash）：支持物体级精准隔离与3~6层透明PNG拆层，可指定Hex色号并导出可编辑SVG，1K API仅$0.0336且支持8K。
cover: imgs/cover.jpg
---

# Google正式发布Nano Banana 3：一键拆图层、点选改像素，AI生图终于告别“抽卡”了？

用 AI 生图工具做过海报或配图的人，几乎都踩过同一个痛点：

模型第一遍生成的构图与光影明明都很满意，人物表情也自然，唯独杯子颜色不够品牌蓝，或者海报副标题里错了一个字。你试着在对话框里补一句“只把杯子改成深蓝色，其他别动”，结果模型把整张图重新渲染了一遍。杯子倒是变蓝了，旁边的桌子、光影和人物手势全变了样。

就在 2026 年 12 月 8 日，Google 正式发布了新一代图像生成与编辑模型 **[Nano Banana 3](https://blog.google/innovation-and-ai/models-and-research/gemini-models/nano-banana-3/)**（API 模型 ID 为 `gemini-nano-banana-3`）。消息一出，立刻冲上 [Hacker News 热榜](https://news.ycombinator.com/item?id=50810966)，单帖拿下 **905 赞、457 条评论**。

这一次 Google 主推的核心能力是**精确控制**。它支持只改一个物体的局部像素，也能把扁平图片拆成多层透明 PNG，甚至直接导出文字可编辑的分层 SVG。

---

## 一、16 个月迭代 5 代，Nano Banana 3 的底座是什么？

先看时间线。从 2025 年 8 月初代 Nano Banana 靠 3D 手办和一致性出圈，到 2025 年 11 月的 Pro、2026 年 2 月的 2 代、2026 年 10 月的 2.1，再到 12 月 8 日的 Nano Banana 3，Google 仅用 16 个月就完成了 5 次大跨步。据 TechCrunch 转引 Google 官方数据，**用户通过 Nano Banana 系列累计生成的图片已经超过 500 亿张**。

![Nano Banana 家族 16 个月五代演进路线图](imgs/fig1-timeline.png)

在 [Google 官方发布博客](https://blog.google/innovation-and-ai/models-and-research/gemini-models/nano-banana-3/) 中，DeepMind 团队这样定义它的位置：

> "Today we’re introducing Nano Banana 3 — our best image model yet, built to give people more precision and control over their creations."
> （译：“今天我们正式推出 Nano Banana 3——这是我们迄今为止最好的图像模型，旨在让创作者对作品拥有更高的精确度与掌控力。”）

根据 [Google DeepMind 官方模型卡](https://deepmind.google/models/model-cards/nano-banana-3/) 披露的技术细节：
- **底层架构**：Nano Banana 3 基于 **Gemini 3.6 Flash** 适配而来（属于 Gemini 3 原生多模态推理系列，部分扩展能力由 Gemini 4 Hydrogen 等模型协同驱动）。
- **上下文与多图能力**：支持最高 **1M token** 的上下文输入窗口（文本输入 64K token，图像输出 4K token，文本输出 64K token），在 API 中单次可传入最多 **14 张参考图** 来保持角色或品牌风格一致。
- **落地入口**：消费端已同步接入 Gemini App（年满 18 岁用户即可使用）和 Google Search，开发者与创意端则覆盖了 Google AI Studio、Gemini API、Google Flow，以及 Adobe 与 Figma。

---

## 二、五大核心升级：AI 生图开始向 Photoshop 的图层逻辑靠拢

对比前代只能输出一张扁平“死图”，Nano Banana 3 一口气补齐了五个工程级能力，直指设计师和开发者日常最头疼的返工场景：

![咖啡馆物体局部改色与原生透明贴纸效果示意](imgs/fig2-cafe-triptych.jpg)

### 1. 点选/涂鸦/Hard Mask 局部重绘：指哪改哪，其余像素纹丝不动

在新版 Gemini App 编辑器里，Nano Banana 3 会自动识别画面里的独立物体并打上标记点。你只要点一下目标物体（或者随手圈涂、文字描述），就能单独修改它。针对开发者，Gemini API 还开放了更严格的 **Hard Mask（硬遮罩）** 编辑：传入原图与黑白 PNG 遮罩，模型只会修改白色区域，未遮罩像素保持原样。

发布当天，[Fello AI](https://felloai.com/nano-banana-3/) 在 Google AI Pro 账号上做了一次逐像素对比的“咖啡馆实测”：
- 原图是一张带有红陶瓷杯、羊角包和绿植的咖啡桌照片，旁边放着一块写有 `Daily Special: Pumpkin Latte` 的手写黑板菜单。
- 第一步，点击红杯子并输入指令：`Make this mug matte navy blue, hex #1F3A5F.` 结果**全图只有 1.2% 的像素发生变化，其中 99.8% 全部落在杯子内部**。杯口热气、牛角包和桌面光影几乎原封不动。
- 第二步，选中菜单修改文字为 `Daily Special: Gingerbread Mocha`，全图仅 **0.23% 像素变动**，新字母依然保留了原来的手写字体质感。

![Nano Banana 3 五大核心特性与 Fello AI 首日实测数据](imgs/fig2-features.png)

### 2. 扁平图片一键拆成 3~6 个独立图层

你可以直接给一张成品图发指令，要求把背景、前景物体和文字拆成独立图层。在 Gemini API 中，单次请求可返回 **3 到 6 张全画布 PNG 图层**：Layer 0 是移除了前景并自动推理补全后的干净背景，其余图层则把各个主体放在透明画布的原位置上。在 Fello AI 的测试中，模型成功把咖啡馆桌面、物品和菜单文字拆成了三层，并把原本被杯盘挡住的桌面木纹与窗台补了出来。

### 3. 原生真透明背景（Alpha 通道 PNG）

贴纸、图标和 Logo，以及电商白底抠图不用再接第三方服务了。Nano Banana 3 可以直接生成真正带有 Alpha 透明通道的 PNG 素材（Fello AI 实测生成的“墨镜香蕉贴纸”中，**69% 的像素为完全透明**），也可以从实拍图中把人物发丝、动物毛发或玻璃杯边缘干净抠出。*(注：API 调用透明输出时格式必须为 PNG，请求透明 JPEG 会直接报错。)*

### 4. 精确 Hex 色号 + 指定字体 + 实时可编辑分层 SVG

这是品牌设计和工具站开发者最看重的功能。过去写 Prompt 只能说“偏深一点的藏青色”，现在可以直接下达 **`#1F3A5F` 这样的精确 Hex 色号**，或者指定具体字体名称来重排海报文案。

在文件导出上，通过 Gemini API 和 Google Flow，Nano Banana 3 还可以直接输出**分层的可编辑 SVG 文件**（同时附带一张扁平 PNG 预览图）。SVG 里的标题和文案是真正的矢量可编辑文本。发现错别字或需要做多语言本地化时，直接改文本元素即可，不必重跑整张图。官方同时提到支持场景自适应效果，比如移动物体时阴影会随之联动、标签能贴合曲面罐身。

### 5. 8K 超分与 Gemini App 自定义品牌风格

模型原生支持 **1K 与 2K** 分辨率输出，并可超分至 **4K 和全新的 8K**（API 支持传入现有图片保持构图直接放大至 2K/4K/8K）。在面向普通用户的 [Gemini App 新编辑器](https://blog.google/innovation-and-ai/products/gemini-app/nano-banana-3-gemini-app/) 中，还上线了模板画廊与**自定义风格（Custom Styles）**：上传几张参考图或保存品牌配色字体后，以后只要在对话里 `@mybrand` 就能一键套用，免费用户单次可生成 4 张图对比，Pro/Ultra 订阅用户最多一次生成 10 张。

---

## 三、怎么体验与 API 定价：加量不加价，也有 4 个真实短板

很多开发者原本担心多了拆层、SVG 和 8K 之后价格会暴涨，但从 Google AI Studio 公布的数据来看，**Nano Banana 3 在共享分辨率上和 Nano Banana 2.1 完全同价**。

![Nano Banana 3 与前代生成 1,000 张图的 API 费用对比](imgs/fig3-api-pricing-lupi.png)

具体费用、体验入口与权限边界如下：
- **Gemini App 与免配置浏览器体验**：Google 官方已在 Gemini App 向所有 18 岁及以上用户开放体验（具体配额随订阅档位浮动，Google Pics、Docs 与 Slides 深度集成需要 AI Pro / Ultra 或 Workspace 计划）。如果你暂时不想折腾 Google AI Studio 或配置 API Key，只想先在浏览器里零门槛试跑 Nano Banana 系列提示词（商品图、头像、海报或纹理底图），也可以直接访问独立在线工作台 **[NanoBan 3（nanoban3.com）](https://nanoban3.com)**。它免安装、无需绑卡，每天提供免费试用额度，且当前透明标注由 Nano Banana Pro 驱动，后续待 Google 向第三方开放 Nano Banana 3 接口后即可切换，很适合先用“主体 + 场景 + 光线”的短提示词打磨出图效果。
- **Gemini API 阶梯价（无免费 API 额度，Batch 批处理模式半价）**：
  - **1K**：**`$0.0336 / 张`**（约为 Nano Banana Pro `$0.134` 的四分之一，跑 1,000 张 1K 图成本仅约 $33.60）
  - **2K**：**`$0.0504 / 张`**
  - **4K**：**`$0.113 / 张`**
  - **8K（新增）**：**`$0.3402 / 张`**

当然，把 **[DeepMind 模型卡](https://deepmind.google/models/model-cards/nano-banana-3/)、[Fello AI 实测](https://felloai.com/nano-banana-3/) 和 [Hacker News 457 条讨论](https://news.ycombinator.com/item?id=50810966)** 放在一起看，它目前也有 4 个非常清晰的边界：

1. **拆层时的光影分离还不完美**。Fello AI 在咖啡馆拆层测试中发现，杯子和羊角包投射在桌面上的阴影并没有落进单独图层里，把拆出来的 3 个图层重新叠在一起后，画面会比原图略显“发平”。
2. **1K 小字与长段落依然容易糊**。DeepMind 在官方模型卡中明确列出已知短板：1K 分辨率下的小号文字依然容易模糊，长段落密集文本排版仍不稳定。此外，角色跨图一致性虽有提升但非 100% 锁死，涂鸦遮罩（doodle）编辑偶尔会有“墨迹残留”或局部遗漏。
3. **高思考模式耗时偏长**。模型支持 `minimal`、`medium`（默认）和 `high` 三档思考深度，遇到复杂拆层或高思考 4K/8K 输出时，单次请求可能需要等待数分钟甚至超时。
4. **“自动补全被遮挡背景”的本质是合理推理**。在 HN 讨论区，高赞评论 [`rafram`](https://news.ycombinator.com/item?id=50811146) 就专门给宣传话术泼了冷水：
   > "No it doesn't! It guesses what was most likely hidden behind each piece!"
   > （译：“它并没有还原被挡住的画面！它只是在猜测每个物体背后最可能是什么。”）

同时，社区里对技术进步的认可也很直接：
- [`scottlamb`](https://news.ycombinator.com/item?id=50811205) 实测用它生成了一张“汽车拉链式并线”示意图，逻辑完全准确，而此前用 2.x 生成只会画出一堆车相撞或原地打转的混乱场面。
- [`stone_bridge`](https://news.ycombinator.com/item?id=50811304) 认为 Google 这次重点强调创作者掌握控制权，明显是想走出“纯盲盒生图”圈层，真正打动专业设计师。
- [`jmkni`](https://news.ycombinator.com/item?id=50811167) 感慨 Google 这轮节奏很稳，不天天制造焦虑话术，默默憋出好模型直接上线。
- 唯一被全网群嘲的还是名字本身，[`pietz`](https://news.ycombinator.com/item?id=50811295) 直呼：“兄弟们，玩梗归玩梗，真该把‘Nano Banana’这个名字换掉了。”

---

## 四、写在最后：图像生成的下半场，比的是“可修改性”

过去两年，各大图像模型卷的是第一眼好不好看。Nano Banana 3 把竞争拉进了下一个维度：第一眼之后，图片能不能像设计软件里的工程文件一样被低成本反复修改。

对于普通创作者、电商运营以及正在做 AI 工具站或 SaaS 的开发者来说，这套 **`$0.0336` 同价升级 + 原生透明 PNG + 指定 Hex 色号 + 分层可编辑 SVG** 的组合很实用。用它来做贴纸工具、Logo 生成器，或者海报多语言本地化与商品换色工作流，接入成本和后期修图摩擦都会大幅下降。

目前模型已经自带 **SynthID 隐形水印** 与 **C2PA 内容凭证**，并在 Gemini App 向 18 岁以上用户开放，想先零配置体验 Nano Banana 提示词手感的也可以去 **[nanoban3.com](https://nanoban3.com)** 试几张看看效果。

**如果是你，你最想拿 Nano Banana 3 来拆图层、改字改色，还是做透明抠图与直出 SVG？欢迎在评论区聊聊。**
