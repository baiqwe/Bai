---
title: OC 赛道链接手册：用户在哪 · 竞品在哪 · 资讯源
created: 2026-12-29
updated: 2026-12-29
last_verified: 2026-12-29
category: 行业调研与情报 / 深度研究
tags: [OC, 渠道地图, 竞品清单, 资讯源, 链接手册]
cross_refs:
  - 05-research/deep-dives/oc-management-market-research-2026-12.md
  - 05-research/deep-dives/oc-ai-pet-competitor-research-mvp-2026-12.md
source: Hermes 会话产出（2026-12-29，含 122 条可点链接）
---

# OC 赛道链接手册：用户在哪 · 竞品在哪 · 资讯源
**日期**：2026-12-29 ｜ **用法**：第 1 节是结论与打法建议；第 2–4 节是链接清单，按"用户 → 竞品 → 资讯"排列，数字旁的链接就是原文，可直接点。所有评分/下载/价格均为 2026-12 检索，会变。

---

## 1. "从其他平台无缝导入 + 支持导出"能不能当核心亮点？

### 1.1 结论

- **能当"卖点"，不能当"壁垒"。** 竞品的导出普遍缺失（星野、猫箱、筑梦岛无官方导出；特盐、万叙集连"换手机/双端"都被吐槽；海外 Refsheet 关站、Amino 无导出消失），用户对"数据不是我的"有明确焦虑。谁把"一键搬家 + 一键带走"做成 3 分钟能完成的事，谁就能在拉新和口碑上占位。
- 但**留人靠的是搬进来之后的日子**：会记事、会写日记、关系/时间线不出错、约稿有账本。只做导入导出，用户搬进来待三天还是走。
- 所以定位建议：**"你的 OC，永远是你的"**（数据信托）作为获取口号；**"活的档案"**（记忆 + 一致性 + 养成）作为留存内核。

### 1.2 "无缝"的现实边界（技术可行性）

| 来源 | 是否有导出/API | 我们能怎么做 |
|---|---|---|
| 星野、猫箱、筑梦岛 | 商品页均未见导出入口 | 只能"截图 / 复制文本 → 粘贴导入"；或用屏幕识别/文本抽取粗略还原 |
| 特盐、万叙集、次元箱、OC物语 | 无公开 API；万叙集被吐槽双端不同步 | 同上；可做"设卡图识别"：上传设卡图/截图，OCR + 多模态模型抽出姓名、外貌、性格、关系，人工确认后入库 |
| OCKit / 轻创集 / 叙与 / 织网 | OCKit 支持 iCloud 本地、轻创集被求"导出" | 争取"文件导入"（若其导出格式是通用 JSON/图片）；否则走设卡识别 |
| 海外 Toyhouse / CharacterHub / UnVale | Toyhouse 有第三方 API 封装（非官方）；CharacterHub 有公开档案页 | 只做"用户本人账号 + 用户授权"的导入；不做批量抓取（ToS 风险） |
| 通用工具（备忘录、Word、Notion、Obsidian、Excel） | 可导出 Markdown/CSV/TXT | 一键导入 Markdown / CSV / 纯文本，AI 自动分字段 |
| 角色卡生态（SillyTavern / Tavo / Foreverse 的 PNG、JSON、.charx） | 开放格式，已验证存在 | 直接支持导入；把我们的导出也做成兼容角色卡 + 自有 `.pet/oc` 格式 |

**落地建议（按优先级）**
1. **P0 导出**：一键 zip（json + memories.jsonl + diary.md + 图片）+ 高清设卡 PNG + PDF；**免费、不用登录也能导**。
2. **P0 导入**：① Markdown/CSV/TXT；② 设卡图 OCR 导入；③ 角色卡（PNG/JSON/charx）。
3. **P1 迁移助手**：为每个主流平台做一个"从 X 搬家"的图文教程 + 对应导入模板（SEO/小红书流量入口，如"星野怎么导出 OC"）。
4. **P1 公开格式规范**：把导出格式写成开源文档，允许别的工具读；谁都能带走，反而更敢进来。
5. **P2 共养/协作**：多人编辑、变更记录、权限。

**风险**
- 反向抓取他人平台数据可能违反其条款；只做"用户自己的数据、自己授权、在自己设备/服务器上解析"。
- 图片版权与画师署名必须保留（AI 圈"喂图"敏感）；导入的图默认只存不训练，明确声明。
- 未成年人数据：设圈 00 后占 64%、大量未成年，需监护人同意/青少年模式。

### 1.3 痛点 → 功能补足对照表

| 用户痛点（证据见上一份报告） | 我们的补足 | 阶段 |
|---|---|---|
| 文字设 / 无图 OC 不被支持（特盐被刷 1 星） | 无图可建档；纯文字字段完整；文字设专属模板 | P0 |
| 数据丢、锁、不同步（Amino 关停、万叙集双端不同步） | 免费一键导出、多端同步、无账号本地模式 | P0 |
| 设定散落找不到（"特意用别的软件存灵感"） | OCR 导入、全局搜索、标签、合集、提及反链 | P0 |
| 关系/时间线/世界观对不上（轻创集、万叙集 bug） | 关系图、时间线、世界观关联；冲突检查（谁几岁、谁认识谁）；导入时自动校验 | P1 |
| 上限 20 个不够（万叙集用户有 50+ OC） | 不设数量上限；文件夹/多世界 | P0 |
| 约稿账目、稿件归档乱 | 约稿账本：稿件、画师、档期、金额、阶段、支出统计、身价计算 | P1 |
| 设卡排版费时 | 设卡模板 + 一键生成分享图/水印 | P1 |
| 防撞设、盗图 | 撞设检测（对比常见设定要素）、水印、可关下载 | P2 |
| 共养协作缺失（叙与起步） | 共养：邀请、权限、共写记录 | P2 |
| 反感 AI 吞设/喂图 | AI 全可关闭、不训练声明、导入图片只存不用 | P0（声明）+ P1 |

---

## 2. 用户在哪（链接清单）

### 2.1 内容 / 发现平台

| 平台 | 入口 | 规模/备注 |
|---|---|---|
| 小红书 | https://www.xiaohongshu.com/search_result?keyword=OC | OC 话题浏览数十亿级（2026 两篇报道分别为 38 亿与 169 亿，口径不同） |
| 抖音 | https://www.douyin.com/search/OC | OC 相关播放 260 亿次 |
| 微博 OC 超话 | https://s.weibo.com/weibo?q=%23OC%23 | 半月谈：OC 超话 5.3 万帖、超 15 万人加入讨论组 |
| Lofter | https://www.lofter.com/tag/OC | 同人/OC 图文主阵地 |
| B 站 | https://www.bilibili.com/ | 手书、OC 视频、企划宣传 |
| 贴吧 | https://tieba.baidu.com/f?kw=oc | 老阵地，活跃度下滑 |
| 米游社 | https://www.miyoushe.com/ | 二次元社区，OC 与二创 |
| X / Twitter | https://x.com/search?q=%23OC | 海外 OC 分享 |
| Pinterest | https://www.pinterest.com/search/pins/?q=original%20character | 海外灵感搜集 |
| DeviantArt | https://www.deviantart.com/ | 海外 OC 画廊/约稿 |

### 2.2 社群 / 共养 / 讨论

| 社群 | 入口 | 备注 |
|---|---|---|
| Reddit r/OriginalCharacter | https://www.reddit.com/r/OriginalCharacter/ | 约 20 万会员（2026 第三方统计）；主要英文 OC 社区 |
| Reddit r/Toyhouse | https://www.reddit.com/r/toyhouse/ | Toyhouse 吐槽、封号申诉、邀请码 |
| Reddit r/WorldAnvil | https://www.reddit.com/r/WorldAnvil/ | World Anvil 吐槽集中地 |
| Toyhouse 论坛 | https://toyhou.se/~forums | 海外 OC 圈最深的水池：交易、评论、吐槽 |
| Art Fight | https://artfight.net/ | 每年 7 月的 OC 互画活动，海外 OC 圈最大流量事件之一 |
| QQ 群（设圈/企划/共养） | QQ → 找群，搜"OC 企划""设圈""共养""扩列" | 国内交易与共养主场；小红书/微博搜"设圈群号"可找到入口 |
| QQ 频道 / 群聊 | https://pd.qq.com/ | QQ 的兴趣社群 |
| Discord（OC 服务器） | https://discord.com/ | 海外 OC 群、约稿、共养 |
| VGen | https://www.vgen.co/ | 海外画师约稿平台（VTuber/OC） |

### 2.3 约稿 / 交易

| 平台 | 入口 | 规模/备注 |
|---|---|---|
| 米画师 | https://www.mihuashi.com/ | 约 9 万画师入驻；平台抽成 5%；2018 年 Pre-A（米哈游） |
| 网易画加 | https://huajia.163.com/ | 官网称 50 万+ 画师及创作者入驻 |
| 花甲 | App Store / 小红书搜"花甲约稿" | 用户口中的"价格白菜"平台，有手续费 |
| 小红书 / QQ 群 / 闲鱼 | 私单为主 | 私下转账更普遍，也是跑单高发区 |
| Art Fight | https://artfight.net/ | 免费互画（不是交易，但带来大量 OC 曝光） |
| VGen | https://www.vgen.co/commission | 海外约稿 |
| Ko-fi / Patreon | https://ko-fi.com/ | 画师、工具开发者收费渠道 |

### 2.4 产品内社区（用户已经在里面）

| 产品 | 入口 | 备注 |
|---|---|---|
| 特盐 | https://www.teyan.xyz/ | OC 社区+档案；iOS 3.9/497 评分，安卓 2.3 |
| 次元箱 | https://apps.apple.com/cn/app/id6755145284 | OC 社区+AI 记忆卡；4.7/19 评分 |
| 妖异界 ElfArtWorld | https://yaoyijie.com/ | OC 企划社区（"玩企划"主阵地） |
| OC物语 | https://sj.qq.com/appdetail/com.ocwuyu.comics | 档案+AI 聊天；1156 下载 |
| 捏Ta | https://apps.apple.com/cn/app/id6468493515 | AI 出图+社区；4.6/1.2 万评分 |
| Bside | https://bside.app/ | OC 养成+冒险；20 万玩家、次日留存 60% |
| 独响 | https://www.duxiangai.com/ | AI 朋友圈/日记；iOS 4.8/1.2 万评分；报道称 5 万 DAU |
| 心光 | https://apps.apple.com/cn/app/%E5%BF%83%E5%85%89-ai%E7%94%9F%E6%B4%BB%E8%AE%B0%E5%BD%95%E4%BC%B4%E4%BE%A3/id1631169735 | AI 记录伴侣；4.8/1.3 万评分 |
| 狸谱 | https://watcha.cn/products/li-pu | 二次元 AI 创作社区；报道称百万月活 |

### 2.5 线下 / 活动

| 活动 | 入口 | 备注 |
|---|---|---|
| OC only 展 | 小红书/微博搜"OC only 展" | 2.0 于 2025-10 在上海世贸举办 |
| CP 展（无差别同人站） | https://www.cpp.com.cn/ | 同人/OC 摊位居多 |
| Art Fight（线上） | https://artfight.net/info/about | 7 月；2026 年三队总分均破 1 亿 |

### 2.6 怎么"混进去"（三周行动建议）

1. **第 1 周**：每天刷小红书 `#OC`、`#设卡`、`#oc管理` 三个关键词，记录"谁在问工具推荐"（最高频的求助帖就是需求）。
2. **第 2 周**：混进 3–5 个设圈/企划 QQ 群（从微博超话、小红书"群号"帖找），潜水看他们怎么存设定、怎么算约稿账、怎么抱怨 App。
3. **第 3 周**：把 500 个 OC 相关帖子和 20 个群聊记录做成表格，标注"用户在用什么、抱怨什么、想要什么"，这比问卷更真。

---

## 3. 竞品在哪（链接清单）

### 3.1 国内 · 纯管理工具

| 产品 | 入口 | 看评价 |
|---|---|---|
| OCKit（4.9/11） | https://apps.apple.com/cn/app/ockit-oc%E8%AE%BE%E5%AE%9A%E9%9B%86%E4%B8%8E%E5%8E%9F%E5%88%9B%E8%A7%92%E8%89%B2%E7%AE%A1%E7%90%86/id6797638693 | https://apps.apple.com/cn/app/ockit-oc%E8%AE%BE%E5%AE%9A%E9%9B%86%E4%B8%8E%E5%8E%9F%E5%88%9B%E8%A7%92%E8%89%B2%E7%AE%A1%E7%90%86/id6797638693?see-all=reviews |
| 轻创集（3.9/17） | https://apps.apple.com/cn/app/bubu-oc/id6741865023 | https://apps.apple.com/cn/app/bubu-oc/id6741865023?see-all=reviews |
| 叙与（1 个评分） | https://apps.apple.com/us/app/id6814320891 | 同上页面 |
| 织网 OC Linker（暂无评分） | https://apps.apple.com/cn/app/id6797490142 | 同上页面 |

### 3.2 国内 · 管理 + 社区

| 产品 | 入口 | 看评价 |
|---|---|---|
| 特盐 | https://www.teyan.xyz/ ｜ https://sj.qq.com/appdetail/com.haikeyingzhou.dudianxiaoshuo | https://apps.apple.com/cn/app/1568689293?see-all=reviews |
| 万叙集 | https://apps.apple.com/cn/app/id6756862051 | https://apps.apple.com/cn/app/id6756862051?see-all=reviews |
| 次元箱 | https://apps.apple.com/cn/app/id6755145284 | https://apps.apple.com/cn/app/id6755145284?see-all=reviews |
| OC物语 | https://sj.qq.com/appdetail/com.ocwuyu.comics | 同上页面 |
| 妖异界 ElfArtWorld | https://yaoyijie.com/ ｜ https://elfartworld.com/ | App Store 搜索"妖异界" |
| OC资料局 | https://ocfun.online | 工具矩阵，无评分体系 |
| OC Hub | https://ochub.io/zh | 网页版，无评分 |
| 吱吱OC（设卡） | https://profileoc.com/cn | 网页设卡工具 |

### 3.3 国内 · AI 生成 / 陪伴（抢走 OC 用户的"时间与钱"）

| 产品 | 入口 | 看评价 |
|---|---|---|
| 捏Ta | https://apps.apple.com/cn/app/id6468493515 | https://apps.apple.com/cn/app/id6468493515?see-all=reviews |
| Bside | https://bside.app/ | Steam：Bside: Desktop Mate；App Store 搜 "Bside" |
| 星野 | https://apps.apple.com/cn/app/id6463076337 | 4.76/49.3 万评分 |
| 猫箱 | https://apps.apple.com/cn/app/id6475000292 | 4.65/40.3 万评分；评论区"失忆/记不住"高频 |
| 筑梦岛 | App Store 搜"筑梦岛" | 3.58/4280 评分 |
| 独响 | https://www.duxiangai.com/ | 4.8/1.2 万评分 |
| 心光 | https://apps.apple.com/cn/app/id1631169735 | 4.8/1.3 万评分 |
| 狸谱 | https://watcha.cn/products/li-pu | 报道称百万月活 |

### 3.4 海外 · 角色托管 / 画廊

| 平台 | 入口 | 看评价 |
|---|---|---|
| Toyhouse | https://toyhou.se/ | 论坛吐槽：https://toyhou.se/~forums/11.general-off-topic/789717.the-future-of-toyhouse |
| CharacterHub | https://characterhub.com/ | Trustpilot：https://trustpilot.com/review/characterhub.com ｜ 请愿：https://change.org/p/characterhub-social-spark-revert-rewards-back-to-their-former-glory |
| UnVale | https://unvale.io/ ｜ 定价 https://unvale.io/ultra | Reddit：https://www.reddit.com/r/OriginalCharacter/comments/1lrbpmt/is_unvale_any_good/ |
| Refsheet.net（2026-09-01 关停） | https://refsheet.net/ ｜ 公告 https://www.patreon.com/refsheet/posts/its-time-to-say-135636939 | ArchiveTeam：https://wiki.archiveteam.org/index.php/Refsheet.net |
| Amino（2025-12 关停） | — | https://fictioncore.app/en/journal/amino-alternatives-roleplay/ |

### 3.5 海外 · 世界观 / 写作 / PC 桌面端

| 工具 | 入口 | 看评价 |
|---|---|---|
| World Anvil | https://worldanvil.com/ ｜ 定价 https://worldanvil.com/pricing | Reddit：https://reddit.com/r/WorldAnvil/comments/1p9l2xw/how_does_anyone_navigate_this_mess |
| Campfire | https://campfirewriting.com/ ｜ 定价 https://campfirewriting.com/pricing | AI Tool Truth：https://www.aitooltruth.com/tools/campfire-write |
| Fantasia Archive（免费/开源/离线桌面） | https://fantasiaarchive.com/ ｜ https://github.com/vishiri/fantasia-archive | GitHub 421 stars |
| Charactry（桌面 OC 档案） | https://enjouakuma.neocities.org/charactry | 独立开发者 |
| Scrivener | https://www.literatureandlatte.com/scrivener | 定价：https://projectruminate.com/blog/scrivener-pricing |
| Plottr | https://plottr.com/ | 定价：https://plottr.com/pricing/ |
| Aeon Timeline | https://www.aeontimeline.com/ | 定价：https://www.aeontimeline.com/pricing |
| Novelcrafter | https://www.novelcrafter.com/ | 定价：https://www.novelcrafter.com/pricing |
| Deckle（8 款横评） | https://deckle.studio/wiki/workflow/software/character-tracking-app/ | 作者自评，注意立场 |
| Obsidian | https://obsidian.md/ | 本地 Markdown，可携带 |
| Notion | https://www.notion.com/ | 模板自建 |

### 3.6 通用替代（真正的"隐形竞品"）

备忘录（系统自带）、手机相册、QQ 空间、微信收藏、WPS/Word、Excel、飞书文档、Obsidian、Notion、Google Docs。

---

## 4. 资讯源（持续跟踪）

### 4.1 中文媒体 / 公众号

| 媒体 | 入口 | 看什么 |
|---|---|---|
| 白鲸出海 | https://www.baijing.cn/ | 出海 AI 陪伴、OC/二次元产品访谈（Kotoko AI 那篇在这里） |
| 扬帆出海 | https://www.yfchuhai.com/ | Bside 次留 60% 复盘就出自这里 |
| Founder Park | https://news.qq.com/ 搜 Founder Park | 创始人访谈（乔海鑫：用 OC 链接 05 后） |
| 36氪 | https://36kr.com/ | 新消费、二次元、AI 陪伴融资 |
| AI新榜 | https://newrank.cn/ | 捏Ta 商业模式、OC 生意拆解 |
| 三文娱 | https://www.3wyu.com/ | 二次元产业分析 |
| 游戏葡萄 | https://youxiputao.com/ | 游戏/二次元用户研究 |
| 触乐 | https://www.chuapp.com/ | 亚文化、玩家社区深度稿 |
| 界面新闻 | https://www.jiemian.com/ | 设圈、AI 捏角色报道 |
| 深燃 | https://www.shenrancaijing.com/ | 设圈 70 万事件原发 |
| 半月谈 | https://www.banyuetan.org/ | 养 OC 社会观察 |
| 三联生活实验室 | https://www.sohu.com/ 搜"画在课桌上的小人" | 2026-09 的 OC 文化深度稿 |
| 萌娘百科 | https://zh.moegirl.org.cn/ | 圈内术语（绘圈、OC、企划） |

### 4.2 海外媒体 / 数据

| 来源 | 入口 | 看什么 |
|---|---|---|
| Sensor Tower Blog | https://sensortower.com/blog | AI 陪伴/社交应用收入与下载 |
| Deconstructor of Fun | https://www.deconstructoroffun.com/ | Bside 留存复盘原始出处 |
| Naavik | https://naavik.co/ | 游戏/应用商业分析 |
| a16z Consumer | https://a16z.com/ | 消费级 AI 趋势 |
| TechCrunch | https://techcrunch.com/ | 融资、产品发布 |
| Trustpilot | https://www.trustpilot.com/ | 产品口碑（看差评最有价值） |
| Reddit r/OriginalCharacter | https://www.reddit.com/r/OriginalCharacter/ | 用户原声 |
| Reddit r/worldbuilding | https://www.reddit.com/r/worldbuilding/ | 世界观工具讨论 |
| Toyhouse 论坛 | https://toyhou.se/~forums | OC 圈最真实的吐槽与需求 |

### 4.3 数据工具（自己查评分/下载/排名）

- App Store 中国区：https://apps.apple.com/cn/
- 应用宝：https://sj.qq.com/
- 七麦数据：https://www.qimai.cn/
- 点点数据：https://www.diandian.com/
- AppInsider（海外估算）：https://appinsider.io/
- AppRank：https://apprank.io/
- SimilarWeb：https://www.similarweb.com/
- 黑猫投诉：https://tousu.sina.com.cn/（看付费纠纷）

### 4.4 必读的 12 篇文章（直接打开）

1. 三联生活实验室｜那些画在课桌上的小人，终于被几亿人看见了（2026-09）— https://timeline.sohu.com/news/Q6n2TfoBt2
2. 半月谈｜年轻人为什么爱上养 OC（2024-11）— https://m.gmw.cn/2024-11/22/content_1303903210.htm
3. 中国作家网｜"养 OC"：数字时代青少年的自我建构（2026-04）— https://wyb.chinawriter.com.cn/content/202604/10/content83433.html
4. 21 财经｜13 岁女孩花 70 万买图的设圈（2021-04）— https://m.21jingji.com/article/20210412/herald/ef104fdda9c51c5cf8136b0861b5b91b.html
5. 36氪｜新一代二次元，不搞同人搞原创（2025-10）— https://36kr.com/p/3517300869863810
6. AI新榜｜用 AI"养 OC"是一门什么生意（2026-04）— https://newrank.cn/article/detail/34261
7. 扬帆出海｜Bside 次留 60%：二次元 AI 陪伴在"养"不在"聊"（2026-09）— https://www.yfchuhai.com/article/10229011.html
8. Founder Park｜Kotoko AI 乔海鑫：用 OC 链接 05 后（2026-09）— https://news.qq.com/rain/a/20260928A0BT4W00
9. 白鲸出海｜Kotoko AI 访谈（英文/中文版）— https://www.baijing.cn/article/52809
10. 36氪/亿欧｜给 AI 充钱，只为它"别忘了我"（2026-11）— https://m.36kr.com/p/4073526981153671
11. Patreon｜Refsheet.net 关站公告（2025-08）— https://www.patreon.com/refsheet/posts/its-time-to-say-135636939
12. Toyhouse 论坛｜The Future Of ToyHouse（鬼城化担忧）— https://toyhou.se/~forums/11.general-off-topic/789717.the-future-of-toyhouse

---

## 5. 下一步（把链接变成决定）

1. **本周**：按 2.6 的三周法开一个共享表格，只记"谁在抱怨什么"；同时把特盐/万叙集/轻创集/OCKit 四个 App 各下载用 30 分钟，亲自走一遍"建档 → 导出"。
2. **下周**：验证导入/导出是不是真需求——在 3 个群里发一句"如果一个工具能一键把星野/特盐的 OC 导出来，还能随时导出带走，你会用吗？"看回复数量与追问。
3. **再下周**：做技术预研——设卡图 OCR 抽取准确率、角色卡（PNG/JSON/charx）解析、导出格式规范。若三项都能一周内跑通，导入导出就可以写进 MVP 的第一句话。
