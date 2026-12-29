---
title: OC 管理赛道深度调研：客户画像、需求路径、痛点与竞品（含海外与 PC 端）
created: 2026-12-29
updated: 2026-12-29
last_verified: 2026-12-29
category: 行业调研与情报 / 深度研究
tags: [OC, OC管理, 用户画像, 竞品调研, 海外竞品]
cross_refs:
  - 05-research/deep-dives/oc-ai-pet-competitor-research-mvp-2026-12.md
  - 05-research/deep-dives/oc-community-links-directory-2026-12.md
source: Hermes 会话产出（2026-12-29，两轮调研 + 海外增补）
---

# OC 管理赛道深度调研：客户画像、需求路径、痛点与竞品（含海外与 PC 端）
**日期**：2026-12-29 ｜ **研究问题**：OC（Original Character，原创角色）的"管理"需求由谁在支撑、他们怎么用、痛点是什么、现有竞品做到了哪一步。

**数据口径说明**：本文的规模数字全部来自公开渠道——App Store / 应用宝的评分与下载、公司口径、媒体报道、第三方估算（AppInsider 等）。评分人数不是用户数，安卓下载量不能代表全端；凡属估算都会标注，未披露的写"未披露"。

---

## 0. 一页结论

1. **客户是 00 后女生为主的学生党**：3000 人 QQ 群样本里女性占 70%、00 后占 64% [3]；半月谈直接称养 OC"以女性学生群体为主"[1]；地域集中在沪粤浙苏京川 [3]。
2. **"OC 管理"有真实痛点但没有跑出规模**：管理向头部产品特盐 iOS 3.9 分 / 497 个评分、安卓 2.3 分（2.9 万下载）[10][11]；万叙集 3.9 分 / 45 个评分 [13]；其余工具在 0–19 个评分之间 [12][14][15][17]。与捏Ta 的 1.2 万个评分、估算 50 万+ 安装相比 [8][9]，管理工具只占零头。
3. **钱花在"形象和情绪"上，不在"整理"上**：约稿从几十到上万元 [25]，用户为"女儿"的生日会一次花上千元 [1]，捏Ta 靠 AI 生图和电量付费跑起来 [4][9]——管理只是这些消费的记账本。
4. **最痛的三件事**：①文手/无图 OC 被忽视（特盐多条 1 星评论："必须上传图片才能保存 oc""希望能重视一下文手的体验"）[10]；②数据丢、锁、不同步（Amino 关停且无导出、万叙集双端不同步）[22][13]；③关系/时间线/世界观一致性没人管好（轻创集、万叙集 bug 评论）[15][13]。
5. **结论**：纯"档案管理"是低天花板、可被笔记软件替代的生意；机会在"活的管理"——文字设友好 + 一致性检查 + 可携带/共养 + 约稿账本，并能把档案喂给 AI 角色当记忆。
6. **海外也在经历"关停与迁移"**：经营 10 年的 Refsheet.net 宣布 2026-09-01 关停 [30][31]；Toyhouse 约 78 万账号却只有 1 个管理员 [33][34]；World Anvil 被吐槽自动续费不退款、难用 [44][45]；CharacterHub 因微交易与活动回收宝石被用户发起请愿 [36][38]。海外用户对"数据在你手里"的诉求比国内更明确。

---

## 1. 客户：在哪、是谁、画像

### 1.1 画像

| 维度 | 证据 |
|---|---|
| 年龄 | 一个 3000 人设圈 QQ 群里，00 后占 64%、90 后占 15% [3]；中国作家网称深度参与者"不乏青少年"，且个别人高消费案例屡屡引发关注 [2] |
| 性别 | 同群男女比例约 3:7 [3]；萌娘百科"绘圈"条目称参与者"年龄相对较小和女孩子居多"[28]；半月谈称养 OC"以女性学生群体为主"[1] |
| 地域 | 群样本集中在上海、广东、浙江、江苏等沿海地区及北京、四川 [3] |
| 心理 | 多数人把 OC 当"孩子、家庭成员、朋友或自己" [1]；"养 OC"是数字时代青少年的自我建构与身份表达 [2] |
| 消费 | 画手约稿单次上百元、生日会上千元 [1]；约稿价格从几十元到上万元不等 [25]；2021 年"13 岁女孩花 70 万约稿"全网事件 [3] |
| 使用场景 | 创作设定、约稿、写文、做设卡、发社交平台、进群扩列；"朋友们都在养，我没有就融不进圈子" [1] |

**五类人物画像（Persona）**

- **A 画手型**：会画，主要消耗是"设定 + 作品管理"，约稿少，愿意为工具付费但挑体验。
- **B 文手 / 无图型**：写设定、写文，不画图。**最容易被"必须上传形象图"卡死**——特盐评论区里多条 1 星都是这个原因 [10]。
- **C 约稿型"OC 妈"**：不画不写，靠约稿养"崽"，消费最高，也最需要稿件归档与支出统计（万叙集用户："不用手动计算 OC 身价"）[13][1]。
- **D 共养 / 社交型**：多人共养、扩列、晒设、进企划群；会为了"和朋友一起创作"用工具 [10][21]。
- **E 企划型**：写世界观、人物关系、时间线，甚至组织企划（圈内叫"玩企划"）[19][21]。

**人群规模（口径不同，注意别混用）**
- 全球约千万级核心 OC 用户，中美各数百万（Bside 创始人估算）[5]。
- 小红书 #OC 话题浏览：2026-04 的报道是 169 亿 [4]，2026-09 的报道是 38 亿 [6]——明显是统计口径或标签不同，取"数十亿级"更稳。
- 抖音 OC 相关播放 260 亿次 [6]；微博 OC 超话 5.3 万帖、超 15 万人加入 OC 讨论组 [1]。

### 1.2 客户在哪（渠道地图）

| 场景 | 渠道 | 说明 |
|---|---|---|
| 内容 / 发现 | 小红书、抖音、微博超话、Lofter、B 站、贴吧 | 设卡、立绘、OC 故事的主要展示场 [27][5] |
| 约稿 / 交易 | 米画师（9 万画师入驻）[24]、画加、花甲、小红书、QQ/微信群私下转账 | 私下交易更广泛，靠口头承诺 [27][3] |
| 社群 / 共养 | QQ 群、QQ 空间、微信群、企划群 | QQ 群被称作设圈爱好者的主要聚集地 [3]；有"共养 OC"玩法 [16] |
| 线下 | OC only 展（2.0 于 2025-10 在上海世贸举办）[27] | 圈层线下聚会已出现 |
| 工具 / 工作流 | 手机 App 为主；电脑端 Obsidian、Notion、Google Docs | 大量用户仍用通用笔记/文档工具管设定 [22] |

### 1.3 用户管理的完整路径（从入坑到迁移）

| 阶段 | 用户在做什么 | 核心需求 | 现在用什么 | 痛点（证据） |
|---|---|---|---|---|
| ① 入坑 / 起念 | 刷到别人的 OC，想有自己的 | 低门槛做出形象与设定 | 特盐/捏Ta 捏脸、约稿、自己画、AI 生图 | 不会画又没钱约稿；文字设无图不被支持 [10] |
| ② 建档 | 写名字、外貌、性格、身世、MBTI、标签、世界观 | 一处存全、好找、好改 | 备忘录、QQ 空间、相册、Word、设卡模板 | 信息散落在多个 App，"还要特意用其他软件存 oc 灵感"[10]；换手机就丢 |
| ③ 约稿 | 找画师、比价、排档期、审稿、付款 | 担保、进度可见、稿件与账目归档 | 米画师/画加/花甲/小红书/QQ 群 | 跑单、欺骗、未成年退款争议 [1][3]；稿件、报价、时间线散乱（万叙集用户称"记稿件很舒服""不用手动算身价"）[13] |
| ④ 创作 | 写文、剧情、CP、企划、世界观 | 关系图、时间线、设定关联、灵感 | 文档 + 脑内记忆 + OC资料局小工具 [19] | 关系越写越乱、时间线出错、设定与剧情冲突；撞设争议 [2] |
| ⑤ 展示 / 社交 | 做设卡、发小红书/微博/Lofter、扩列、共养 | 好看的模板、水印、防盗、关系可跳转 | 画世界Pro、美图、万叙集模板、OC资料局 [21][19] | 设卡排版费时；盗图/撞设；共养没有协作工具 [3][2] |
| ⑥ 延续 / 迁移 | 换手机、用新 App、平台关停 | 导出、同步、多端 | 有的只能截图；有的不支持导出 | 数据锁死：Amino 关停无导出，角色和社区一起消失 [22]；万叙集双端不同步 [13] |
| ⑦ 账目（横切） | 统计给 OC 花了多少钱、约了多少稿 | 支出记录、稿件列表、身价计算 | Excel、备忘录、平台内记录 | "不用手动计算 OC 身价"是万叙集被夸的点，说明手动很苦 [13] |

**一句话概括路径**：脑内存档 → 备忘录/相册 → 设卡模板 → 垂直 App → AI 角色。**每一步都在换工具，每一步都在丢数据**。

### 1.4 痛点清单（按优先级）

| 优先级 | 痛点 | 证据 |
|---|---|---|
| P0 | 文字设 / 无图 OC 不被支持 | 特盐评论区："希望不需要强制性上图片才能保存 oc""不是所有人都会画画的，希望能重视一下文手的体验"[10] |
| P0 | 数据丢、被锁、不能迁 | Amino 2025-12 关停无导出、Charahub 2019 关停 [22]；万叙集"双端互通也有毛病，ios 增加的 oc 在安卓看不到"[13] |
| P0 | 设定散落，找不到 | "还要特意用其他软件存 oc 灵感"[10]；"50 多个 OC 全混在一起太难找"[13] |
| P1 | 关系 / 时间线 / 世界观对不上 | 轻创集："修改关系网会变成多重关系网""时间线永远从 0 年开始"[15]；万叙集："世界观关联 oc 一点编辑就全没了"[13] |
| P1 | 数量上限与扩展性 | 万叙集："档案里最多显示 20 个""一个世界只能关联 20 个，但我这里有 50 多个"[13] |
| P1 | 约稿账目 / 稿件归档混乱 | 跑单欺骗 [1]；"记稿件很舒服"被认为是最有用的功能 [13] |
| P2 | 设卡排版费时、模板少 | 博主自述用画世界Pro/美图/万叙集模板拼设卡 [21] |
| P2 | 撞设、盗图、防搬运 | 撞设争议 [2]；水印防盗图 [3] |
| P2 | 共养、协作缺失 | 叙与主打"多人共养"仍只有 1 个评分 [16] |
| P2 | 未成年人消费与监管 | 13 岁女孩 70 万约稿引发退款争议 [3]；AI 生图遭画师抵制 [1] |

---

## 2. 竞品：有谁、份额、强弱和吐槽

### 2.1 市场地图与份额代理指标

**先说清楚：这个细分没有任何一家披露 MAU 或收入**。能公开查到的是 App Store / 应用宝的评分人数与下载量，只能当"活跃度代理"。按类型分五组：

| 组别 | 产品 | 可核查数据 | 形态 |
|---|---|---|---|
| 纯管理工具 | OCKit | iOS 4.9 分 / 11 个评分 [14] | 人设 + 关系图 + 世界观；本地 + iCloud；不含生成式 AI |
| 纯管理工具 | 轻创集 | iOS 3.9 分 / 17 个评分 [15] | 世界观 + 关系网 + 属性雷达 + 时间线 |
| 纯管理工具 | 叙与 | iOS 1 个评分 [16][29] | OC 档案 + 多人共养 + 世界观设定集 |
| 纯管理工具 | 织网 OC Linker | iOS 暂无评分 [17] | 地图、设定集、关系图、时空图；纯本地 |
| 管理 + 社区 | 特盐 | iOS 3.9 分 / 497 个评分 [10]；应用宝 2.3 分 / 2.9 万下载 [11] | OC 社区 + 档案卡 + 捏脸 + 关系图 |
| 管理 + 社区 | 次元箱 | iOS 4.7 分 / 19 个评分 [12] | OC 社区 + AI 角色 + "设定卡"当长期记忆 |
| 管理 + 社区 | 万叙集 | iOS 3.9 分 / 45 个评分 [13] | 设定 + 存稿 + 约稿记录 + 支出分析 + 设卡模板 |
| 管理 + 社区 | OC物语 | 应用宝 1156 下载 [18] | 档案 + AI 聊天 / 群聊 / 动态 |
| 管理 + 社区 | OC资料局 | 自述上万名创作者使用（2026-01 上线）[19] | 网页工具矩阵：设定卡、40 小剧场、IF 剧情、CP 工坊、撞型检测、抽卡 |
| 管理 + 社区 | OC Hub | 未披露 [20] | 网页角色卡 + 图库 + 关系图谱 + 社区 |
| AI 生成 / 陪伴 | 捏Ta | iOS 4.6 分 / 1.2 万评分 [8]；估算 50 万+ 安装 [9]；应用宝 9.8 万下载 | AI 出图 + 角色 + 社区 + 电量付费 |
| AI 生成 / 陪伴 | Bside | 全平台 20 万+ 玩家（2026-07）；次日留存约 60%、7 日约 25% [6] | 捏 OC + 换装 + 冒险 + 朋友圈 |
| AI 生成 / 陪伴 | 星野 / 猫箱 | 星野 4.76 分 / 49.3 万评分；猫箱 4.65 分 / 40.3 万评分 [7] | 角色聊天平台 |
| 海外 | Toyhouse | 邀请制，无公开规模 [22] | 角色画廊 |
| 海外 | World Anvil | 免费 + $7/$12/$34 每月 [23] | 世界观百科（跑团/写作向） |
| 通用替代 | 备忘录、相册、QQ 空间、Notion、Obsidian、Google Docs、Excel | 不可计量 | 用户自建体系 [22] |
| 历史 | Amino | 2025-12 关停且无导出 [22] | 社区 |
| 历史 | Charahub | 2019 年关停 [22] | OC 档案站 |

**"市场占有率"粗算（仅有代理指标，非收入口径）**
- 若以 iOS 评分人数作为可观测活跃度代理：管理向产品合计约 580 个评分（特盐 497 + 万叙集 45 + 次元箱 19 + 轻创集 17 + OCKit 11 + 叙与 1 + 织网 0）[10][13][12][15][14][16][17]；同期捏Ta 一个产品 1.2 万 [8]，星野 49 万、猫箱 40 万 [7]。**管理类产品在 OC 相关 App 的评分池里占比不到 1%。**
- 安卓侧：特盐应用宝 2.9 万下载 [11]，OC物语 1156 下载 [18]，特盐是安卓端管理/社区类里唯一上万的。
- 第三方对特盐的估算：月收入约 $1K 级、月下载约 1K 级（低置信度，仅作量级参考，未作为结论）。
- 结论：**这是一个"需求真实、玩家分散、没有赢家"的市场**——没有一家管理工具突破十万级用户，且口碑最好（OCKit 4.9）的产品评价数只有 11 个 [14]。

### 2.2 竞品实现了什么：优势与不足

**A. 纯管理工具（OCKit、轻创集、叙与、织网）**
- 实现：人设字段、关系图、世界观、时间线、属性雷达、Markdown 长文、画廊署名、专属配色、塔罗牌；OCKit 支持 100 种 OC 圈关系、@ 提及反链、本地 + iCloud、明确不接生成式 AI [14]。轻创集另加属性雷达图与时间线 [15]。叙与主打"多人共养"与故事绑定多个角色 [16]。
- 优势：口碑高（OCKit 4.9）[14]、无广告、不上传云端隐私好、开发者响应快（多条评论提到开发者秒回）[14][15]。
- 不足：**规模极小**（评分 0–19）[14][15][17]；功能深度不够——不能建文件夹、关系网不能缩放、不能排序、会员与免费差别小、没有 iCloud 同步/导出 [15]；没有社区与分发，只能靠用户自己找；叙与甚至无法在无图情况下顺畅建档的体验也未见好评 [16]。

**B. 管理 + 社区（特盐、次元箱、万叙集、OC物语、OC资料局、OC Hub）**
- 实现：特盐把捏脸、档案、关系图、社区动态、OC 宇宙做全 [10][11]；次元箱把"设定卡"做成 AI 角色的长期记忆，并可群聊 [12]；万叙集把"存稿 + 约稿记录 + 支出分析 + 设卡模板"一体 [13][21]；OC资料局用网页矩阵覆盖设定卡、小剧场、IF 剧情、CP 工坊、撞型检测、抽卡 [19]；OC Hub 做角色卡 + 图库 + 关系图谱 + 社区 [20]。
- 优势：**离钱更近**——设卡模板、约稿记录、AI 聊天是高频使用场景；社区能带来自然增长；特盐的"星球/少女心"审美和"一起创作世界观"被用户点名喜欢 [10]。
- 不足：特盐安卓评分 2.3 [11]——社区化带来的是"好看但难用"，用户吐槽注册、封面必须传图、新手无引导 [10]；万叙集功能全但 **bug 多**："约稿流程传图和修改时间无法保存""世界观关联一编辑就全没了""双端不同步"，且上限 20 个 [13]；次元箱遭"收不到验证码、登不上"[12]；OC物语下载量仅 1156 [18]。

**C. AI 生成 / 陪伴（捏Ta、Bside、星野、猫箱）**
- 实现：捏Ta 用 AI 出图 + 角色 + 社区 + 电量付费，1.2 万评分、估算 50 万安装 [8][9]；Bside 把 OC 变成可换装、出门冒险、发朋友圈的 Biibit，20 万玩家、次日留存 60%、7 日 25%，41% 月活几乎不聊天（去聊化）[6]；星野、猫箱是聊天平台，评分数 40–49 万 [7]。
- 优势：分发、留存、付费都强；Bside 证明"养成 + 冒险 + 关系网络"比聊天更留人 [6]。
- 不足：用户会抱怨生图/电量（"每次生成耗电，很快就用完""24 小时无限电量反而生不出图"）[8]；陪伴类普遍"失忆、吞设定"[26]；星野、猫箱没有官方角色导出 [7]；AI 生图在画师圈遭抵制（"个别平台把我们的 OC 喂给 AI"）[1]。

**D. 海外（Toyhouse、World Anvil、Campfire）**
- Toyhouse：邀请制角色画廊，艺术展示强，但拿不到邀请码就进不去 [22]。
- World Anvil：免费 + $7/$12/$34 每月，世界观百科、地图、时间线强，但偏 TTRPG/长篇写作，不是 OC 圈日常 [23]。
- 共同问题：解决的是"世界观写作"不是"OC 日常管理"；国内用户往往不知道或不用 [22]。

**E. 通用替代（备忘录、相册、QQ 空间、Notion、Obsidian）**
- 优势：免费、零学习成本、跨端；Obsidian 本地文件可携带 [22]。
- 不足：没有 OC 领域字段、关系图、设卡模板、约稿记录；容易被手机清理、不易检索，也就是用户说的"全靠脑内存档"[14]。

### 2.3 竞品吐槽汇总（用户原声）

| 产品 | 用户吐槽（原文/摘录） | 反映的痛点 |
|---|---|---|
| 特盐 | "希望不需要强制性上图片才能保存 oc""不是所有人都会画画的，希望能重视一下文手的体验""还要特意用其他软件存 oc 灵感""希望有个大致的新手教程"[10] | 文字设受限、无引导、设定外溢 |
| 特盐（安卓） | 应用宝评分 2.3，用户差评中提到注册/网络问题 [11] | 可用性差 |
| 万叙集 | "bug 好多 但是记稿件很舒服""oc 档案里最多显示 20 个""价格 0.9 会跳成 0.89""约稿流程传图和修改时间无法保存""世界观关联 oc 一点编辑就全没了""ios 增加的 oc 在安卓看不到"[13] | 稳定性、上限、多端同步 |
| 轻创集 | "oc 一栏添加不了文件夹""会员跟不开用起来没什么区别""修改关系网会变成多重关系网""希望能新增 iCloud 同步或者导出数据""时间线永远从 0 年开始"[15] | 扩展性、编辑性、数据导出 |
| 次元箱 | "收不到验证码""必须手机号登录吗？那我登不上去"[12] | 注册门槛 |
| OCKit | "有没有使用的视频教程哇，好多东西找不到咋用"[14] | 学习成本 |
| 捏Ta | "每次生成都要耗电量，很快就用完""开了 24 小时无限电量…现在完全生不了图""撑死就是个 AI 图生成器"[8] | 付费与体验落差 |
| 星野 / 猫箱 | "失忆""记不住""吞设定"是评论区高频词 [26] | 记忆不持久 |
| 约稿圈 | 跑单、欺骗、未成年退款争议 [1][3] | 交易无担保 |
| 画师圈 | "个别平台明目张胆把我们的 OC 喂给 AI"[1] | 数据与版权信任 |
| 海外历史 | Amino 关停且无导出 [22] | 平台关停风险 |

---

### 2.4 海外竞品详解（含 PC / 桌面端）

海外没有"OC 管理"这个独立品类，只有三类工具：**角色托管/画廊平台**（Web 为主）、**世界观/写作软件**（Web + 桌面端）、**桌面端个人档案工具**。以下价格均为公开页面（2026-12 检索）。

#### A. 角色托管 / 画廊平台（Web）

| 平台 | 定位与规模 | 价格 | 机制亮点 | 主要问题（证据） |
|---|---|---|---|---|
| Toyhouse | 邀请制角色托管 + 画廊 + 社区；约 78 万注册账号（2025-10 论坛估算）[34] | Premium $4.95/月、$24.95/年，购买即送邀请码 [35] | 角色页、画廊、文件夹、角色交易/转让、论坛；OC 圈事实标准 | 只有 1 个管理员，封号申诉无人回 [33][43]；批量举报后账号被封、多年作品丢失 [42]；用户担心"鬼城化"和站长弃站 [33] |
| CharacterHub | OC 档案 + 世界观 + 社区 + 活动 + 约稿/集市 [48] | 免费 + 多档付费/虚拟物品（具体价目未公开）[48] | 字段丰富（音乐播放列表、物品、时间线等）、社区事件多 | "UI 糟糕、核心功能锁在过贵的会员档、微交易多" [36]；功能多到"让人不知所措" [40]；2026-10 活动回收宝石被用户发起请愿 [38]；Reddit 有人质疑"是否可信" [39]；Trustpilot 上也有用户称赞其比 Toyhouse 清净 [37] |
| UnVale | 画师向、反 AI 的 OC 社区 [60]，常被拿来与 CharacterHub 对比讨论 [41] | Ultra Basic $3.99/月、Ultra Pro $9.99/月（年付约 7 折）[49] | 免费建档 + 外观（主题/边框/用户名 flair）付费，角色主题永久保留 [49] | 体量小；收费点集中在外观装饰，管理能力弱 |
| Refsheet.net | 角色参考表 + 画廊，运营 10 年 | 免费/捐助 | 参考表模板、图库 | **2026-09-01 关停**：2025-08 公告，2025-10 起只读 [30][31]；用户发帖"用了 5 年，因关站和不满决定离开" [32] |
| Amino | 兴趣社区 | 免费 | 社区+角色 | 2025-12 关停且**无导出**，社区和资料一起消失 [22] |

#### B. 世界观 / 写作向（Web + 桌面端）

| 工具 | 平台 | 价格 | 实现的能力 | 吐槽与限制 |
|---|---|---|---|---|
| World Anvil | Web | 免费 + $7 / $12 / $34 每月 [23] | 世界观百科、地图、时间线、关系、战役管理 | 续费不提醒自动扣款、不退款 [45][46][47]；"每 5 分钟碰到一个路障，难用到无法导航" [44] |
| Campfire | Web + 桌面 + 移动 | 免费版限制：25,000 字、10 角色、5 地点、2 关系网；Standard $12/月（原价 $19）[54] | 18 个模块：角色、关系网、时间线、地图、魔法、语言、文化等 [54] | 社区评价 4.3/5：免费限制多、学习曲线陡、价格贵、移动/桌面功能有限、支持不足 [53] |
| Fantasia Archive | 桌面（Windows/macOS/Linux） | 100% 免费、开源（GPLv3）[50][51] | 离线运行、角色/地点/关系/世界数据，适合"不想上云"的用户 | 更新慢（最新 v0.1.15，2025-01），界面硬核；421 stars，小众 [51] |
| Charactry | 桌面（Windows）+ Web | 免费；外观/ Wiki 导出为付费扩展 [52] | 个人 OC 档案、宇宙、关系；可导出 HTML/PDF Wiki | 独立开发者、用户极少；功能不如 Toyhouse 全 |
| Scrivener | 桌面（Mac/Win）+ iOS | $59.99 买断 [55] | 长篇写作、角色卡、资料夹 | 不是 OC 圈工具、无关系图、无社区 |
| Plottr | 桌面（Win/Mac） | $60/年或 $150 买断；Pro $9.99/月 [56] | 大纲、时间线、角色卡 | 面向小说大纲，不是 OC 日常管理 |
| Aeon Timeline | 桌面 | $65 买断 [57] | 复杂时间线、人物/事件关联 | 单独工具，需与写作软件配合 |
| Novelcrafter | Web | $4–$20/月 [58] | 角色自动识别（正文提及）、世界观代码库 | 偏小说写作，AI 另计费 |
| Obsidian / Notion | 桌面 + Web | 免费起 | 本地 Markdown 文件可携带；数据库/看板自建 | 无 OC 专用字段与设卡，需自己搭模板 [22] |

Deckle 的横评把这类工具分成三派：**档案卡型**（Plottr、Scrivener、Notion、bibisco）、**世界观平台型**（Campfire、World Anvil）、**能读正文的写作软件**（Novelcrafter、Deckle）[59]。对 OC 创作者来说，前两派"存得下"，第三派"找得到"，但没有一派覆盖"关系图 + 设卡 + 约稿账本"。

#### C. 海外用户反馈原声（重点）

| 平台 | 用户原话 / 反馈 | 链接 |
|---|---|---|
| Toyhouse | "My account was falsely banned 3 weeks ago... 2 emails → no response" | [43] |
| Toyhouse | "Her account got banned and she lost years of work and characters." | [42] |
| Toyhouse | "There's only one mod... The number of people using the site has gone down considerably... it is still invite-only, which has led to a more cliquey atmosphere" | [33] |
| Refsheet.net | "I've been using Refsheet.net for 5 years... with the shutdown looming — and my frustration with this decision — I can't keep using it anymore." | [32] |
| CharacterHub | "ui is horrible, essential features are locked behind an insanely overpriced fee for multiple kinds of premium plans, microtransactions" | [36] |
| CharacterHub | "There's a LOT of features, to the point I found it overwhelming." | [40] |
| CharacterHub | 请愿帖：活动上线后"we had all been scammed out of gems" | [38] |
| World Anvil | "Every 5 minutes, I run into another roadblock... I have to spend 10 minutes troubleshooting" | [44] |
| World Anvil | 忘记取消订阅被扣 $106；"WA doesn't accept refund request" | [45][47] |
| Campfire | 社区常见抱怨：免费限制多、学习曲线陡、价格、移动/桌面功能有限、支持不足 | [53] |

#### D. 海外给国内的四条启示

1. **关停与迁移是常态**：10 年的 Refsheet 也会关，Amino 直接无导出消失 [22][30]。这验证了"导出/可携带"不是加分项而是刚需——国内也刚经历了 Amino 用户外迁。
2. **单人维护的平台会让用户不安**：Toyhouse 只有一个管理员，用户已经在讨论"站长不干了怎么办" [33]。小团队做工具，公开"数据可导出 + 本地副本"能直接缓解这个焦虑。
3. **付费在外观与身份，不在存储**：UnVale 卖主题/边框/用户名 flair [49]，Toyhouse 靠 Premium 卖邀请码 [35]；纯"存储容量"收不上钱，这点和国内捏Ta 的电量/会员一致 [4]。
4. **PC 端有需求但没人做 OC 圈专用**：海外桌面端写作/世界观工具能卖 $60–$150 买断（Scrivener、Aeon Timeline、Plottr、Campfire 终身档）[54][55][56][57]，但都是作家/跑团向，不做关系图 + 设卡 + 约稿账本；国内 PC 端几乎空白，如果做桌面版，"离线 + 买断 + 可携带"是现成的卖点。

### 2.5 原文链接速查表（想自己看时用）

| 类型 | 内容 | 链接 |
|---|---|---|
| 国内用户反馈 | 特盐 App Store 评论（"必须上传图片才能保存 oc"、文手体验） | https://apps.apple.com/cn/app/1568689293?see-all=reviews |
| 国内用户反馈 | 万叙集 App Store 评论（bug、20 个上限、双端不同步） | https://apps.apple.com/cn/app/id6756862051?see-all=reviews |
| 国内用户反馈 | 轻创集 App Store 评论（文件夹、会员区别、关系网 bug） | https://apps.apple.com/cn/app/bubu-oc/id6741865023?see-all=reviews |
| 国内用户反馈 | 次元箱 App Store 评论（验证码收不到） | https://apps.apple.com/cn/app/id6755145284?see-all=reviews |
| 国内用户反馈 | OCKit App Store 评论（找不到功能、缺教程） | https://apps.apple.com/cn/app/ockit-oc%E8%AE%BE%E5%AE%9A%E9%9B%86%E4%B8%8E%E5%8E%9F%E5%88%9B%E8%A7%92%E8%89%B2%E7%AE%A1%E7%90%86/id6797638693?see-all=reviews |
| 国内用户反馈 | 捏Ta App Store 评论（电量、24h 无限生不出图） | https://apps.apple.com/cn/app/%E6%8D%8Fta-ai%E7%94%BB%E5%9B%BE%E6%8D%8F%E6%A2%97%E6%8D%8F%E6%BC%AB/id6468493515?see-all=reviews |
| 国内用户反馈 | 特盐 应用宝 2.3 分 / 2.9 万下载 | https://sj.qq.com/appdetail/com.haikeyingzhou.dudianxiaoshuo |
| 国内用户反馈 | 夜雨聆风：一个 OC 用户用过的工具清单与吐槽 | https://www.yeyulingfeng.com/142963.html |
| 海外用户反馈 | Reddit r/toyhouse：被封号、多年作品丢失 | https://www.reddit.com/r/toyhouse/comments/1sj40t7/account_banned_after_mass_reporting/ |
| 海外用户反馈 | Reddit r/toyhouse：误封、邮件无人回复 | https://www.reddit.com/r/toyhouse/comments/1rtkns5/account_banned/ |
| 海外用户反馈 | Toyhouse 论坛：The Future Of ToyHouse（鬼城化担忧） | https://toyhou.se/~forums/11.general-off-topic/789717.the-future-of-toyhouse |
| 海外用户反馈 | Toyhouse 论坛：Thoughts on Characterhub? | https://toyhou.se/~forums/11.general-off-topic/535720.thoughts-on-characterhub |
| 海外用户反馈 | Toyhouse 论坛：Alternatives to toyhouse, pros and cons | https://toyhou.se/~forums/11.general-off-topic/663643.alternatives-to-toyhouse-pros-and-cons |
| 海外用户反馈 | Reddit：Is CharacterHub a trustworthy website? | https://www.reddit.com/r/OriginalCharacter/comments/1jbutfo/is_characterhub_a_trustworthy_website/ |
| 海外用户反馈 | Reddit：UnVeil or CharacterHub?（功能太多、不知所措） | https://reddit.com/r/OriginalCharacter/comments/1ioccf4/unveil_or_characterhub |
| 海外用户反馈 | Reddit：Is unvale any good?（画师向、反 AI） | https://www.reddit.com/r/OriginalCharacter/comments/1lrbpmt/is_unvale_any_good/ |
| 海外用户反馈 | Reddit：how good are characterhub and unvale? | https://www.reddit.com/r/OriginalCharacter/comments/1jejfxx/how_good_are_characterhub_and_unvale |
| 海外用户反馈 | Trustpilot：CharacterHub 评价 | https://trustpilot.com/review/characterhub.com |
| 海外用户反馈 | Change.org：CharacterHub 活动回收宝石请愿 | https://change.org/p/characterhub-social-spark-revert-rewards-back-to-their-former-glory |
| 海外用户反馈 | Reddit：World Anvil 难用到无法导航 | https://reddit.com/r/WorldAnvil/comments/1p9l2xw/how_does_anyone_navigate_this_mess |
| 海外用户反馈 | Reddit：World Anvil 续费无提醒、自动扣款 | https://reddit.com/r/WorldAnvil/comments/1pmfkq4/please_let_people_know_their_subscription_is |
| 海外用户反馈 | Reddit：World Anvil 年费扣款且不退款 | https://reddit.com/r/WorldAnvil/comments/ms4ul5/annual_subscription_charged_and_no_refund |
| 海外用户反馈 | Reddit：World Anvil 会员反馈（不退款） | https://reddit.com/r/WorldAnvil/comments/1tn1uiy/feedback_on_guild_membership |
| 海外案例 | Refsheet.net 关站公告（Patreon） | https://www.patreon.com/refsheet/posts/its-time-to-say-135636939 |
| 海外案例 | ArchiveTeam：Refsheet.net 归档页（含时间线） | https://wiki.archiveteam.org/index.php/Refsheet.net |
| 海外案例 | Threads：用了 5 年 Refsheet 的用户抱怨关站 | https://www.threads.com/@xxsixtailxx/post/DS8vLa-lcE9/ive-been-using-refsheet-net-for-years-to-safely-store-and-share-my-o-cs-but?hl=en |
| 海外定价 | UnVale Ultra（$3.99 / $9.99 月） | https://unvale.io/ultra |
| 海外定价 | Campfire 定价（免费额度、$12/月） | https://campfirewriting.com/pricing |
| 海外定价 | World Anvil 定价 | https://worldanvil.com/pricing |
| 海外定价 | Scrivener（$59.99 买断） | https://projectruminate.com/blog/scrivener-pricing |
| 海外定价 | Plottr（$60/年、$150 买断） | https://plottr.com/pricing/ |
| 海外定价 | Aeon Timeline（$65 买断） | https://www.aeontimeline.com/pricing |
| 海外定价 | Novelcrafter（$4–$20/月） | https://www.novelcrafter.com/pricing |
| 海外桌面端 | Fantasia Archive 官网（免费离线） | https://fantasiaarchive.com/ |
| 海外桌面端 | Fantasia Archive GitHub（GPLv3） | https://github.com/vishiri/fantasia-archive |
| 海外桌面端 | Charactry（桌面 OC 档案，免费） | https://enjouakuma.neocities.org/charactry |
| 海外横评 | Deckle：8 款角色管理工具对比 | https://deckle.studio/wiki/workflow/software/character-tracking-app/ |

---

## 3. 总结

1. **客户明确、在增长，但"管理"不是他们的主需求**：核心人群是 00 后女生学生党，活跃在小红书/抖音/QQ 群/米画师 [1][3][6]。她们把预算给约稿、设卡、装扮和 AI 生成，管理只是顺带需求——这解释了为什么捏Ta 1.2 万评分 [8]、特盐 497 个评分 [10]，而纯管理工具只有 11–19 个评分 [14][15][12]。
2. **现有竞品的共同短板是"不好用"而不是"不好看"**：特盐安卓 2.3 分 [11]、万叙集 3.9 [13]、轻创集 3.9 [15]——口碑都卡在 bug、上限、同步、注册、无引导这些工程问题；反而口碑最好的 OCKit 4.9 是因为"轻、稳、无 AI、本地存"[14]，说明用户对稳定和无侵入的重视高于功能数量。
3. **最大的三个未被满足的需求**：①文字设/无图 OC 的完整支持（特盐因这一点被刷 1 星）[10]；②数据可携带、多端同步、可导出（Amino 关停教训 + 万叙集吐槽）[22][13]；③关系/时间线/世界观的一致性与规模（50 个 OC 关联不进去）[13]。
4. **差异化机会（按可验证的付费意愿排序）**：
   - **约稿账本**：记录稿件、价格、档期、支出统计、身价计算，接画师平台/私下交易记录——万叙集对此的收费已被验证（用户说"记稿件很舒服""不用手动计算身价"）[13][21]；
   - **一致性引擎**：关系图、时间线、世界观冲突检测、撞设检测（OC资料局已经在做撞型检测）[19]；
   - **文字设优先 + 可携带**：无图建档、Markdown、导出开放格式、多端同步、多人共养（叙与起步但未验证）[16]；
   - **AI 只做辅助，不做替身**：用户反感"被喂 AI"（画师圈原话）[1]，如果做 AI，要能关闭、要声明不拿数据训练、要保留人工创作感。
5. **不建议的打法**：做一个"更全的档案库"，或再做一个"社区 + 管理"——特盐、万叙集、次元箱、OC物语已经证明这条路要么小、要么靠 bug 维持；正面对抗捏Ta/星野的 AI 生成更不现实。
6. **海外的教训**：Toyhouse 单人维护、Refsheet 关停、World Anvil 续费争议说明——用户最终会把"数据存续"和"不被锁"当成选平台的第一原则 [30][33][45]；国内工具谁先做到"一键导出、可迁移、多端同步"，谁就有口碑优势。
7. **与 AI 宠物 MVP 的关系**：OC 管理最好作为"记忆底座"而不是产品主体——领养时支持导入 OC 设定卡，把 50 个 OC 与关系网、时间线变成宠物的长期记忆；反过来，宠物/角色会写日记、会记事，就能解决"文档是死的"这一根本问题。管理功能是护城河，不是卖点。

---

*说明：本文数据检索于 2026-12-29；评分、下载、价格会随时间变化；第三方估算已标注且置信度有限。海外平台的规模多来自论坛估算或公开页面，没有官方 MAU。*

## Sources

## Sources

[1] https://m.gmw.cn/2024-11/22/content_1303903210.htm — 半月谈｜年轻人为什么爱上养OC（2024-11-22）
[2] https://wyb.chinawriter.com.cn/content/202604/10/content83433.html — 中国作家网｜“养OC”：数字时代青少年的自我建构（2026-04-10）
[3] https://m.21jingji.com/article/20210412/herald/ef104fdda9c51c5cf8136b0861b5b91b.html — 21财经/深燃｜13岁女孩花70万买图的设圈（2021-04-12）
[4] https://newrank.cn/article/detail/34261 — AI新榜｜用AI“养OC”是一门什么生意（2026-04-20）
[5] https://news.qq.com/rain/a/20260928A0BT4W00 — Founder Park｜Kotoko AI 乔海鑫：用OC链接05后（2026-09-28）
[6] https://www.yfchuhai.com/article/10229011.html — 扬帆出海｜Bside 次留60%：在“养”不在“聊”（2026-09-12）
[7] https://foreverse.cn/zh/ai-roleplay-apps — Foreverse｜AI角色扮演App横评（2026-12-14）
[8] https://apps.apple.com/cn/app/%E6%8D%8Fta-ai%E7%94%BB%E5%9B%BE%E6%8D%8F%E6%A2%97%E6%8D%8F%E6%BC%AB/id6468493515 — App Store｜捏Ta（4.6分/1.2万评分）
[9] https://appinsider.io/app/nieta-ai-hua-tu-nie-geng-nie-man-6468493515 — AppInsider｜捏Ta 下载与收入估算（2026-12）
[10] https://apps.apple.com/cn/app/1568689293?see-all=reviews — App Store 评论｜特盐（3.9分/497评分）
[11] https://sj.qq.com/appdetail/com.haikeyingzhou.dudianxiaoshuo — 应用宝｜特盐 2.3分/2.9万下载
[12] https://apps.apple.com/cn/app/id6755145284?see-all=reviews — App Store｜次元箱 评分与评论（4.7/19）
[13] https://apps.apple.com/cn/app/id6756862051?see-all=reviews — App Store 评论｜万叙集（3.9/45）
[14] https://apps.apple.com/cn/app/ockit-oc%E8%AE%BE%E5%AE%9A%E9%9B%86%E4%B8%8E%E5%8E%9F%E5%88%9B%E8%A7%92%E8%89%B2%E7%AE%A1%E7%90%86/id6797638693?see-all=reviews — App Store｜OCKit 评分与评论（4.9/11）
[15] https://apps.apple.com/cn/app/bubu-oc/id6741865023?see-all=reviews — App Store 评论｜轻创集（3.9/17）
[16] https://apps.apple.com/us/app/%E5%8F%99%E4%B8%8E-oc%E6%A1%A3%E6%A1%88%E9%A6%86%E5%8E%9F%E5%88%9B%E8%A7%92%E8%89%B2%E4%BA%BA%E8%AE%BE%E5%88%9B%E4%BD%9C/id6814320891?l=zh-Hant-TW — App Store｜叙与（多人共养OC）
[17] https://apps.apple.com/cn/app/%E7%BB%87%E7%BD%91-oc%E5%88%9B%E9%80%A0/id6797490142 — App Store｜织网-OC创造
[18] https://sj.qq.com/appdetail/com.ocwuyu.comics — 应用宝｜OC物语（1156下载）
[19] https://ocfun.online — OC资料局｜OC创作者一站式工具平台
[20] https://ochub.io/zh — OC Hub｜角色管理平台
[21] https://www.yeyulingfeng.com/142963.html — 夜雨聆风｜分享一些用过的搞OC软件
[22] https://fictioncore.app/en/journal/where-to-keep-ocs-and-worldbuilding — FictionCore｜Where to keep your OCs in 2026
[23] https://worldanvil.com/pricing — World Anvil｜定价（/2/4 每月）
[24] https://apps.apple.com/mo/app/%E7%B1%B3%E7%94%BB%E5%B8%88/id1146790989 — App Store｜米画师（9万画师入驻）
[25] https://post.smzdm.com/p/avgw84m4 — 什么值得买｜OC约稿行情与避坑（Q版20、立绘几百、高端2000+）
[26] https://m.36kr.com/p/4073526981153671 — 36氪/亿欧｜给AI充钱，只为它别忘了我（2026-11-17）
[27] https://m.36kr.com/p/3517300869863810 — 36氪｜新一代二次元，不搞同人搞原创（2025-10）
[28] https://zh.moegirl.org.cn/%E7%BB%98%E5%9C%88 — 萌娘百科｜绘圈（年龄较小、女性居多）
[29] https://apps.apple.com/cn/app/%E5%8F%99%E4%B8%8E-oc%E4%B8%96%E7%95%8C%E8%A7%82%E8%AE%BE%E5%AE%9A%E9%9B%86/id6814320891 — App Store｜叙与-OC世界观设定集
[30] https://www.patreon.com/refsheet/posts/its-time-to-say-135636939 — Patreon｜Refsheet.net 关站公告（2025-08-03）
[31] https://wiki.archiveteam.org/index.php/Refsheet.net — ArchiveTeam｜Refsheet.net 归档记录
[32] https://www.threads.com/@xxsixtailxx/post/DS8vLa-lcE9/ive-been-using-refsheet-net-for-years-to-safely-store-and-share-my-o-cs-but?hl=en — Threads 用户｜用了5年 Refsheet 的用户抱怨关站
[33] https://toyhou.se/~forums/11.general-off-topic/789717.the-future-of-toyhouse — Toyhouse 论坛｜The Future Of ToyHouse（担忧与吐槽）
[34] https://toyhou.se/~forums/11.general-off-topic/715396.how-many-people-on-toyhouse-ya-think — Toyhouse 论坛｜约 78 万注册账号
[35] https://toyhou.se/~forums/thread/41.regarding-invite-code-trading/1 — Toyhouse 论坛｜Premium 价格 .95/月、4.95/年
[36] https://toyhou.se/~forums/11.general-off-topic/535720.thoughts-on-characterhub — Toyhouse 论坛｜Thoughts on Characterhub?
[37] https://trustpilot.com/review/characterhub.com — Trustpilot｜CharacterHub 评价
[38] https://change.org/p/characterhub-social-spark-revert-rewards-back-to-their-former-glory — Change.org 请愿｜CharacterHub 活动回收宝石
[39] https://www.reddit.com/r/OriginalCharacter/comments/1jbutfo/is_characterhub_a_trustworthy_website — Reddit｜Is CharacterHub a trustworthy website?
[40] https://reddit.com/r/OriginalCharacter/comments/1ioccf4/unveil_or_characterhub — Reddit｜UnVeil or CharacterHub?
[41] https://www.reddit.com/r/OriginalCharacter/comments/1jejfxx/how_good_are_characterhub_and_unvale — Reddit｜how good are characterhub and unvale?
[42] https://www.reddit.com/r/toyhouse/comments/1sj40t7/account_banned_after_mass_reporting — Reddit｜Toyhouse 被封号、多年作品丢失
[43] https://www.reddit.com/r/toyhouse/comments/1rtkns5/account_banned — Reddit｜Toyhouse 账号被误封、邮件无人回复
[44] https://reddit.com/r/WorldAnvil/comments/1p9l2xw/how_does_anyone_navigate_this_mess — Reddit｜World Anvil 难用到无法导航
[45] https://reddit.com/r/WorldAnvil/comments/1pmfkq4/please_let_people_know_their_subscription_is — Reddit｜World Anvil 到期自动续费无提醒
[46] https://reddit.com/r/WorldAnvil/comments/ms4ul5/annual_subscription_charged_and_no_refund — Reddit｜World Anvil 年费自动扣款且不退款
[47] https://reddit.com/r/WorldAnvil/comments/1tn1uiy/feedback_on_guild_membership — Reddit｜World Anvil 不退款的会员反馈
[48] https://characterhub.com — CharacterHub 官网
[49] https://unvale.io/ultra — UnVale 官网｜Ultra .99/.99 每月
[50] https://fantasiaarchive.com — Fantasia Archive 官网（免费离线桌面端）
[51] https://github.com/vishiri/fantasia-archive — GitHub｜vishiri/fantasia-archive（GPLv3，421 stars）
[52] https://enjouakuma.neocities.org/charactry — Charactry｜桌面端 OC 档案管理（免费）
[53] https://www.aitooltruth.com/tools/campfire-write — AI Tool Truth｜Campfire Write 社区评价（4.3/5）
[54] https://campfirewriting.com/pricing — Campfire 官网定价（免费额度 + 2/月）
[55] https://projectruminate.com/blog/scrivener-pricing — Scrivener 定价（9.99 买断）
[56] https://plottr.com/pricing — Plottr 定价（0/年、50 买断、Pro .99/月）
[57] https://www.aeontimeline.com/pricing — Aeon Timeline 定价（5 买断）
[58] https://www.novelcrafter.com/pricing — Novelcrafter 定价（–0/月）
[59] https://deckle.studio/wiki/workflow/software/character-tracking-app — Deckle｜8 款写作角色管理工具横评（2026-11）
[60] https://www.reddit.com/r/OriginalCharacter/comments/1lrbpmt/is_unvale_any_good — Reddit｜Is unvale any good?（反 AI、画师向）
