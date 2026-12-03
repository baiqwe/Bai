---
title: 只剩一张 PNG，还能改 Logo 吗？百度开源了一个新模型
description: 百度文心多模态团队以 MIT 协议开源 Unlimited-SVG：仅靠 0.5B 激活参数，将 2048×2048 位图重绘为带真实文字与分层的可编辑 SVG 代码。结合官方架构与第三方实测，拆解它到底能改哪里。
---

# 只剩一张 PNG，还能改 Logo 吗？百度开源了一个新模型

网站准备换个主题色，或者临时要改一张宣传物料，旧 Logo 的源文件却怎么也找不到了，手里只剩一张透明底 PNG。如果只是整张图换个滤镜还不算难，偏偏你只想把左边的图标改成深蓝色，旁边那行小字必须原封不动——做过设计或独立开发的朋友，大概都体验过这种抓狂时刻。

北京时间 2026 年 12 月 1 日，百度文心多模态团队（Baidu ERNIE Multimodal Team）悄然在 [GitHub](https://github.com/baidu/Unlimited-SVG)、[Hugging Face](https://huggingface.co/baidu/Unlimited-SVG) 与 [ModelScope](https://modelscope.cn/models/baidu/Unlimited-SVG) 上以 **MIT 协议**开源了一款专门解决这类痛点的新模型——**Unlimited-SVG**，并同步上线了 [官方技术博客](https://unlimited-svg.github.io/) 与 [Hugging Face 在线体验 Space](https://huggingface.co/spaces/akhaliq/Unlimited-SVG-ZeroGPU)。

官方给它的定位非常直接：用仅约 **0.5B（5 亿）激活参数**的轻量级多模态模型，把任意输入图片逐笔重绘为**结构化、可分层编辑的 SVG 矢量代码**。消息放出后迅速在开源社区引发关注，那对普通创作者和开发者来说，最核心的问题其实只有一个：**转完之后，鼠标到底能不能单独点中那个图标和那行字？**

## 一、Unlimited-SVG 是什么？不是“描边缘”，而是重写矢量代码

把位图转成 SVG 并不是一个新需求。无论是设计师常用的 Adobe Illustrator「图像描摹（Image Trace）」，还是开源社区流行的 Rust 工具 `VTracer`、`Potrace`，都能在不到一秒内沿着像素边界拟合出平滑曲线。

但传统描摹工具一直有个致命短板：**它们只认像素色块，不理解画面结构。** 一行原本很简单的英文字母或中文标注，描摹完会变成几十个毫无语义的不规则墨团（`<path>`），图层混作一团，既没法双击改字，也很难单独选中被遮挡的背景图形。

而 [Unlimited-SVG 官方博客](https://unlimited-svg.github.io/) 提出的核心思路，是让多模态模型像人类画师一样按图层逻辑重写代码：

> "Instead of copying flat pixels, it works like a human artist—separating foreground from background, reasoning about hidden parts behind overlapping shapes, and rebuilding the whole scene layer by layer in a clean, logical order."
> （它不是照搬扁平像素，而是像人类画师一样工作——分离前景与背景，推理重叠图形背后被遮挡的部分，并按干净、合乎逻辑的顺序逐层重建整个画面。）

为了在本地小模型上跑通这件事，百度团队基于 **DeepSeek-OCR** 从输入和输出两端同时做了瘦身：

1. **输入端整图高密压缩（DeepEncoder）**
   模型不对高清大图做切块（No Tiling），而是直接把整张 **2048 × 2048** 画布压缩进仅 **1,024 个视觉 Token**，同时保留微小文字、细线条与精确空间坐标，大幅缩短解码前的视觉前缀。
2. **输出端 MoE 稀疏激活（每 Token 仅激活 0.5B）**
   根据 Hugging Face 模型文件，Unlimited-SVG 总参数量约为 **3.3B**（BF16 权重体积约 **6.7 GB**），采用混合专家（MoE）架构，每生成一个 Token 仅激活约 **0.5B 参数**。
3. **撑起万级 Token 的长程 SVG 输出**
   一张复杂图表的完整 SVG 源码动辄超过 **10,000 个 Token**（官方推理脚本默认上限给到了 `30,000 Token`）。靠着“1,024 视觉前缀 + 0.5B 稀疏解码”，它不再依赖云端重型旗舰 API，单张消费级显卡甚至纯 CPU 环境就能跑起来。

## 二、“看起来一样”和“改起来顺手”差多少？第三方实测拆解

由于官方技术报告目前仍标注为 *Coming soon*（暂未放出公开跑分表），独立技术媒体 [Sulat AI & Tech News](https://news.sulat.com/2026/12/01/baidu-unlimited-svg/) 作者 JP Caparas 在发布当天直接租了一台**没有 GPU 的 4 核 CPU 容器（15 GB 内存）**，把 Unlimited-SVG 与 `Claude Opus 5.5`、`GPT-6.2 Sol`、`Gemini 4 Neon` 以及传统描摹工具 `VTracer 1.0` 拉到同一套测试图上做了硬核横评。

实测结果把这款模型的长板和怪癖展现得非常清楚：

### 1. 纯净 Logo 与户型图：体积袖珍，文字真能双击修改

在第一项 `1Password` 蓝色圆形标志测试中，Unlimited-SVG 生成了一个仅有 **713 字节**的极简 SVG 文件——外圆、蓝色填充与中间锁孔立柱结构干净分离，只有上下两处微小斜切口位置比原图略微偏移；相比之下，`VTracer` 虽然瞬间完成，却切出了 5,441 字节的碎路径。

![左：原图 Logo；右：Unlimited-SVG 生成的 713 字节可编辑矢量图（图源：Sulat 实测）](./imgs/logo-test.png)

差距在第二项**五居室手绘户型图**测试里拉得更大。面对包含 5 个房间名称、两扇窗、一扇门弧线以及 `9000`、`12000` 两处尺寸标注的图纸，Unlimited-SVG 输出了 **1,455 字节**的源码，**把全部 5 个房间名和两处尺寸数字都写成了真正可编辑的 `<text>` 标签**；而 `VTracer` 吐出了 18,130 字节、75 条纯图形路径，连一个字母都改不了：

> "VTracer is instant and pixel-faithful, but it returns 75 paths for the floor plan and 338 for the infographic, with no text elements, so you can't edit a word. The three API models and Unlimited SVG return real text elements and a handful of shapes, which is the point of the exercise."
> （VTracer 速度极快且忠实于像素，但它给户型图返回了 75 条路径、给信息图返回了 338 条路径，没有任何文本元素，所以你一个词也改不了。三个云端 API 大模型和 Unlimited-SVG 返回的则是真正的 `<text>` 文本元素与少量规整图形——这才是重绘 SVG 的意义所在。）
> —— [JP Caparas, Sulat AI & Tech News](https://news.sulat.com/2026/12/01/baidu-unlimited-svg/)

### 2. 手绘信息图翻车现场：字全认对了，却写成了“白底白字”

最耐人寻味的一幕出现在第三张**三步式手绘信息卡片**测试上。乍看渲染结果，前两张白色步骤卡片里一片空白，第三张浅蓝底卡片上隐约能看见几个白色字母——像是模型把字漏掉了。

![左：手绘信息图原图；右：Unlimited-SVG 渲染结果，文字被误设为白色填充（图源：Sulat 实测）](./imgs/infographic-test.png)

但打开生成的 SVG 源码一看，作者哭笑不得：**标题、副标题和三步正文其实一个词都没少，只是模型给步骤文字配上了白色填充（`fill="#ffffff"`）**，叠在白色卡片背景上直接“隐身”了：

> "The model wrote every word correctly, including the title, the subtitle and all three steps... But it gave the step text a white fill, so on the white cards the first two steps look empty... The words are in the file. You can't see them."
> （模型把包括标题、副标题和三个步骤在内的每一个词都准确写进了代码……但它给步骤文字设了白色填充，所以在白底卡片上前两步看起来是空的……字全在文件里，只是你看不见。）

这个瑕疵恰恰说明了“代码级矢量化”的容错优势：如果是传统位图生成模型把字画丢了，只能抽卡重画；但在结构化 SVG 里，文字内容和坐标都在 DOM 树上，哪怕手动或用脚本把 `fill` 改成深色，整张图立刻就能救回来。

### 3. 复杂渲染图与“重复死循环”：温度参数不能乱设

到了第四张带有拉丝金属字母、红色光束与电路板的复杂 3D 渲染图时，Unlimited-SVG 在默认贪婪解码（`temperature=0`）下撞上了长序列模型的通病：跑到约 14,000 Token 时陷入死循环，连续几百次重复输出同一个字母形状引用，直到超限也没能闭合 `</svg>` 标签。

这正应了 [百度官方 README](https://github.com/baidu/Unlimited-SVG) 里专门写下的调参警告：

- **CAD、流程图、统计图表等追求几何与文字精度的图像**：保持低温（`temperature = 0–0.3`）；
- **自然风景、摄影与复杂光影图像**：需要调高温度（`temperature = 0.5–0.8`），打断模型的重复循环倾向。

当测试者把温度调到 `0.6` 重跑后，死循环立刻消失，金属字体、机柜与电路板主轮廓均被正常分层还原（仅发光纹理等极细碎细节因 Token 截断未能画完）。

## 三、哪些场景真能落地？给设计师与工具开发者的实用判断

除了常规图标与信息图，国内工业软件技术社区 [汇智网 Software 2.0](https://www.hubwiz.com/blog/unlimited-svg-industrial-vectorization/) 也专门扒开了百度官方示例库里那张 **1:10 非标自动化机架 CAD 工程图**的 SVG 输出源码：图纸右下角标题栏里的比例 `1:10`、日期 `2021/3/19`、材料“普通碳钢”以及各处尺寸数字，确实全部作为独立 `<text>` 节点被保留下来，支持全选、搜索、字号调整与批量翻译。

结合官方架构与多方实测，如果你打算拿 Unlimited-SVG 干活，或者想基于它封装一个垂直小工具，边界其实非常清晰：

1. **最值得优先用起来的三类场景**
   - **旧 Logo、扁平图标与简单徽章局部改色**：图形边界干净，几百到两千字节就能拿到结构清爽的矢量文件，直接拖进 Figma 或 Illustrator 就能点选换色。
   - **扫描版户型图、流程图、老旧标牌与工程图底稿复原**：省去了人工描线和重新打字的苦力活，尤其适合把死截图变成“可搜索、可改字”的电子副本。
   - **独立开发者自建垂直工具站**：MIT 许可证允许商用与二次开发，6.7 GB 权重配合官方提供的 `vLLM` 部署方案门槛不高。如果做成在线工具，完全可以在模型输出后加一段几十行的脚本，自动检测“浅色背景上的白色 `<text>`”并修正对比度，用户体验会比裸跑模型稳得多。

2. **现阶段别硬上的两类场景**
   - **追求像素级高保真的复杂摄影或厚涂插画**：如果你不需要改字，只想要一张放大不糊的矢量轮廓，传统 `VTracer` 0.1 秒的像素描摹依然更快更准。
   - **要求严格工程语义的工业软件直通**：正如工控评测所提醒的，Unlimited-SVG 还原的是视觉上的“长什么样”，并不理解电气或机械语义上的“是什么”——一条竖线在代码里只是一条 `<path>`，不能指望把 PLC 梯形图截图直接喂给它变成可编译程序，重要图纸进生产前也必须经过人工尺寸复核。

## 四、写在最后：SVG 正在成为多模态模型的“视觉草稿纸”

更有意思的是，百度文心多模态团队在技术博客末尾聊到了一个超出“修图工具”本身的野心：**把 SVG 合成作为通用视觉语言模型（VLM）的预训练任务。**

过去训练多模态模型看图，主要靠自然语言图片描述（Caption）；但语言天生是模糊的，写不出精确的坐标、曲率与遮挡层级。而当模型被迫用一段可渲染的 SVG 代码把原图重新画出来时，“看懂每一个像素的位置关系”与“亲手写出生成它的代码”就合二为一了——画得准不准，渲染出来跟原图一比便知。

从这个角度看，Unlimited-SVG 既是一个今天就能拿来救急的开源矢量重绘小模型，也是多模态 AI 走向精细空间感知的一次漂亮试水。

**你平时遇到过“手里只剩一张 PNG 或扫描件，却急着改字、改颜色”的场景吗？如果把 Unlimited-SVG 做成一个趁手的小工具，你最想拿它处理哪类图片？欢迎在评论区聊聊。**
