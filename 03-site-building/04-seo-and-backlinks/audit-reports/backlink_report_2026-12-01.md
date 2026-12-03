# 外链资源池反查报告（近 30 天 & 近 7 天新留外链站点）

> **统计基准日期**：`2026-12-01`  
> **数据来源**：[342e2c4cd7fc435da2e1681771645397.xlsx](file:///opt/data/home/.config/orca/agent-session-attachments/324ebe42-4b63-41ea-8b57-d344be54023a/342e2c4cd7fc435da2e1681771645397.xlsx)（全量 226 条 URL：159 条 `blog_comment` + 67 条 `profile`）

---

## 一、抓取与数据总览

| 指标 | 数值 | 说明 |
| :--- | :---: | :--- |
| 表格总 URL 数 | **226** | 全量并发抓取，耗时 52.3 秒 |
| 成功抓取（HTTP 200） | **154** | 44 个返回 403/404/429/5xx，28 个连接超时/SSL 异常已自动跳过 |
| 命中评论区页面数 | **117** | 共提取 70,617 条评论区外链（含 64,452 条带精确日期） |
| **近 30 天留链（11/01 ～ 12/01）** | **1,672 个独立域名** | 合计 **4,548 条**评论区留链 |
| **其中：近 7 天留链（11/24 ～ 12/01）** | **533 个独立域名** | 合计 **1,313 条**评论区留链 |
| **其中：近 8–30 天留链（11/01 ～ 11/23）** | **1,139 个独立域名** | 仅在 11/01–11/23 出现、近 7 天未再出现的站 |

### 完整数据导出文件（CSV，UTF-8 可直接用 Excel 打开）
- **近 7 天去重域名全表（533 个站）**：[backlinks_last_7d_domains_2026-12-01.csv](file:///opt/data/home/.orca/bots/bot/reports/backlinks_last_7d_domains_2026-12-01.csv)
- **近 30 天去重域名全表（1,672 个站，含近 7 天标记）**：[backlinks_last_30d_domains_2026-12-01.csv](file:///opt/data/home/.orca/bots/bot/reports/backlinks_last_30d_domains_2026-12-01.csv)
- **近 30 天逐条留链明细（4,548 条）**：[backlinks_last_30d_raw_2026-12-01.csv](file:///opt/data/home/.orca/bots/bot/reports/backlinks_last_30d_raw_2026-12-01.csv)

---

## 二、近 7 天高频留链站点 Top 35（2026-11-24 ～ 2026-12-01）

按**近 7 天出现在多少个不同资源页**降序排列（越靠前说明正在密集批量铺外链）：

| # | 主域名 | 赛道/类型 | 近7天资源页数 (次数) | 近30天资源页数 | 最近留链日期 | 常见锚文本 / 备注 |
| :-: | :--- | :--- | :-: | :-: | :-: | :--- |
| 1 | `squillion.live` | 游戏/每日挑战 | 17 (19) | 17 | 2026-12-01 | Play Squillion, explore daily challenges |
| 2 | `middleword.net` | 文字解谜游戏 | 16 (16) | 16 | 2026-11-28 | middle word |
| 3 | `squilliongame.app` | 游戏/每日挑战 | 16 (16) | 16 | 2026-11-26 | squillion game |
| 4 | `studytimely.com` | 效率小工具 | 14 (19) | 14 | 2026-12-01 | study timer / studytimely |
| 5 | `middlewordgame.live` | 文字解谜游戏 | 14 (14) | 14 | 2026-11-26 | A daily word puzzle based on alphabetical order |
| 6 | `posewear.net` | AI 图像工具 | 14 (14) | 14 | 2026-11-30 | AI Pose / AI Pose Generator |
| 7 | `sherlock-search.net` | 搜索/信息工具 | 14 (14) | 27 | 2026-11-27 | 人名锚文本批量铺链（Owen Parker 等） |
| 8 | `koolairint.com` | 外贸/B2B 站 | 14 (14) | 14 | 2026-11-28 | RTFANS（工业风扇） |
| 9 | `aisvg-generator.com` | AI 图像/矢量工具 | 12 (12) | 12 | 2026-11-26 | VectorMint |
| 10 | `clipboard.im` | 在线实用工具 | 12 (12) | 12 | 2026-11-25 | Clipboard.im（在线剪贴板） |
| 11 | `petthecatonline.com` | 休闲小游戏 | 12 (12) | 12 | 2026-11-25 | petthecatonline |
| 12 | `southparkmaker.com` | 头像/角色生成器 | 12 (12) | 12 | 2026-11-27 | southparkmaker |
| 13 | `designtoscale.org` | 设计/比例工具 | 11 (11) | 11 | 2026-11-25 | Design to Scale |
| 14 | `tenebraeluxsolver.com` | 游戏攻略/Solver | 11 (11) | 11 | 2026-12-01 | Tenebrae Lux Solver |
| 15 | `ti84-calculator.cc` | 在线计算器 | 11 (11) | 13 | 2026-11-26 | TI-84 在线计算器（人名锚文本铺链） |
| 16 | `aicharacterswap.org` | AI 图像/换角色 | 10 (10) | 10 | 2026-11-30 | AI Character Swap |
| 17 | `robotics-lab.si` | 科技/应用站 | 10 (10) | 10 | 2026-11-25 | Robotics Lab App |
| 18 | `relaxing-game.com` | 休闲游戏聚合 | 9 (10) | 9 | 2026-11-30 | Ant Sand Sort / Middle Word Game |
| 19 | `gta6browser.com` | GTA 6 热点游戏站 | 9 (9) | 9 | 2026-11-24 | GTA 6 Browser Online |
| 20 | `teaonher.net` | 垂直信息/社区站 | 9 (9) | 26 | 2026-11-26 | 持续 30 天高频铺链 |
| 21 | `streakdle.com` | Wordle 类游戏 | 8 (16) | 8 | 2026-11-30 | Streakdle / Krillion Unlimited |
| 22 | `copysymbols.io` | 符号复制工具 | 8 (9) | 8 | 2026-11-30 | Copy Symbols（人名锚文本铺链） |
| 23 | `duolingo-pokemongo.org` | 热点活动词站 | 8 (8) | 8 | 2026-12-01 | Duolingo GO Offer Code |
| 24 | `gta6aivideo.com` | AI 视频 + GTA 6 热点 | 8 (8) | 8 | 2026-12-01 | Gta 6 Ai Video |
| 25 | `minellion.wiki` | 游戏 Wiki | 8 (8) | 8 | 2026-11-24 | Minellion Wiki |
| 26 | `playhorsle.com` | 文字猜词游戏 | 8 (8) | 8 | 2026-11-30 | Horsle five-letter word game |
| 27 | `viralreel.app` | AI 短视频工具 | 8 (8) | 8 | 2026-11-25 | viralreel.app |
| 28 | `luma-dream-machine.com` | AI 视频模型词站 | 7 (8) | 12 | 2026-11-26 | Luma Dream Machine 精准词站 |
| 29 | `celeblookalike.org` | AI 人脸/明星脸 | 7 (7) | 7 | 2026-11-30 | CelebLookAlike Team |
| 30 | `enginillion.fyi` | 热点新词站 | 7 (7) | 7 | 2026-12-01 | Enginillion |
| 31 | `mochihopmaker.com` | 趣味图/表情生成器 | 7 (7) | 7 | 2026-11-27 | mochi hop maker |
| 32 | `personaduo.org` | AI 双人/角色工具 | 7 (7) | 7 | 2026-12-01 | PersonaDuo |
| 33 | `pictaco.com` | 图像/创意工具 | 7 (7) | 7 | 2026-11-30 | Pictaco |
| 34 | `timeintokyo.net` | 时区/时间查询工具 | 7 (7) | 10 | 2026-11-26 | Time in Tokyo（人名锚文本铺链） |
| 35 | `erasermagiceraser.com` | AI 消除/修图工具 | 6 (14) | 6 | 2026-11-28 | Magic Eraser 精准词站 |

---

## 三、近 8–30 天高频留链站点 Top 25（2026-11-01 ～ 2026-11-23，不含近 7 天重复项）

| # | 主域名 | 赛道/类型 | 近30天资源页数 (次数) | 最近留链日期 | 常见锚文本 / 备注 |
| :-: | :--- | :--- | :-: | :-: | :--- |
| 1 | `tooloteca.com` | 工具导航/聚合站 | 25 (25) | 2026-11-23 | tooloteca |
| 2 | `poopstep.com` | 趣味/健康记录站 | 24 (26) | 2026-11-09 | PoopStep |
| 3 | `huntereyes.net` | 颜值/面部测试站 | 21 (21) | 2026-11-14 | Hunter Eyes |
| 4 | `postertiler.com` | 海报拼图/打印工具 | 20 (20) | 2026-11-15 | Block Poster Maker |
| 5 | `faceshapeatlas.com` | AI 脸型检测/分析 | 18 (22) | 2026-11-18 | face shape / faceshapeatlas |
| 6 | `souldub.ai` | AI 音频配音/翻译 | 17 (17) | 2026-11-06 | SoulDub |
| 7 | `nanobananas.si` | AI 图像模型词站 | 16 (22) | 2026-11-17 | NanoBananas（蹭 Nano Banana 词） |
| 8 | `texttogif.com` | 文字转 GIF 工具 | 16 (16) | 2026-11-13 | Text to GIF |
| 9 | `idolmax.net` | 娱乐/颜值评分站 | 15 (15) | 2026-11-22 | Idol Max |
| 10 | `pokebonkgame.com` | 游戏/Tier List 站 | 15 (15) | 2026-11-20 | PokeBonk / Bonkfield |
| 11 | `randomtopicgenerator.net` | 随机话题生成器 | 14 (14) | 2026-11-15 | Random Topic Generator |
| 12 | `snapmatic.org` | GTA 6 截图/社区站 | 14 (14) | 2026-11-23 | Snapmatic — GTA 6 Screenshots |
| 13 | `videoframelab.com` | AI 视频/抽帧工具 | 14 (14) | 2026-11-18 | VideoFrameLab |
| 14 | `aiclipmaker.org` | AI 视频剪辑工具 | 13 (13) | 2026-11-20 | Flora / AI Clip Maker |
| 15 | `memevideomaker.app` | AI 梗视频制作 | 13 (13) | 2026-11-17 | Meme Video Maker |
| 16 | `tatsketch.com` | AI 纹身草图生成 | 13 (13) | 2026-11-02 | TatSketch |
| 17 | `playrotaterings.com` | 休闲解谜小游戏 | 13 (13) | 2026-11-09 | Rotate Rings |
| 18 | `exactmec.com` | 外贸/B2B 站 | 13 (13) | 2026-11-09 | Custom Die Casting Molds |
| 19 | `nextjson.com` | 开发者 JSON 工具 | 12 (12) | 2026-11-09 | NextJSON |
| 20 | `quoves.net` | AI 颜值/面部评估 | 12 (12) | 2026-11-23 | Qoves AI |
| 21 | `mandapi.com` | API/开发者工具 | 11 (19) | 2026-11-07 | MandAPI |
| 22 | `murdokuguide.com` | 解谜攻略站 | 11 (17) | 2026-11-19 | murdokuguide |
| 23 | `imgunmark.com` | AI 图片去水印 | 11 (14) | 2026-11-08 | ImgUnmark |
| 24 | `time2decimal.com` | 时间换算计算器 | 11 (14) | 2026-11-15 | time2decimal |
| 25 | `motihoppemaker.online` | 趣味照片变形工具 | 11 (11) | 2026-11-20 | squish and reshape photos |

---

## 四、重点赛道拆解：近期活跃的 AI / 图像 / 视频工具站（近 30 天）

如果你重点关注 AI 模型和多媒体工具站，这批在这张外链池里高频铺链的站非常值得拆解：

- **图像生成 / 编辑 / 换脸 / 姿势**：`posewear.net`（14页，11/30）、`aifoto.ai`（17页，11/24）、`nanobananas.si`（16页，11/17）、`aisvg-generator.com`（12页，11/26）、`photo-enhancer.net`（13页，11/30）、`aicharacterswap.org`（10页，11/30）、`tatsketch.com`（13页，11/02）、`imgunmark.com`（11页，11/08）、`erasermagiceraser.com`（6页14次，11/28）、`celeblookalike.org`（7页，11/30）、`faceshapeatlas.com`（18页，11/18）、`quoves.net`（12页，11/23）
- **视频生成 / 剪辑 / 配音**：`souldub.ai`（17页，11/06）、`gatsbyai.app`（15页，11/30）、`videoframelab.com`（14页，11/18）、`aiclipmaker.org`（13页，11/20）、`memevideomaker.app`（13页，11/17）、`luma-dream-machine.com`（12页，11/26）、`removebackgroundmusic.app`（11页，11/24）、`storyreel.site`（10页，11/29）、`viralreel.app`（8页，11/25）、`gta6aivideo.com`（8页，12/01）

---

## 五、从外链池反推的 4 个实操发现

1. **同一批自动化外链团队在批量推新站**：从评论者人名锚文本（如 `Owen Parker`、`Grace Turner`、`Emily Carter`、`Lily Foster`、`Lucas Ward` 等反复出现）可以看出，同一套发链脚本近期集中推了 `sherlock-search.net`、`teaonher.net`、`aifoto.ai`、`luma-dream-machine.com`、`ti84-calculator.cc`、`copysymbols.io`、`timeintokyo.net`、`temporizador.cc`、`storyreel.site` 等一批矩阵站。
2. **近期新冒头的游戏/热点新词集中抢注**：
   - **Squillion / -illion 系列**：`squillion.live`（17页）、`squilliongame.app`（16页）、`minellion.wiki`（8页）、`enginillion.fyi`（7页）
   - **Middle Word**：`middleword.net`（16页）、`middlewordgame.live`（14页）
   - **GTA 6 衍生**：`gta6browser.com`（9页）、`gta6aivideo.com`（8页）、`snapmatic.org`（14页）
   - **Mochi Hop**：`mochihopmaker.com`（7页）、`motihoppemaker.online`（11页）
3. **长尾工具词站依然在稳定吃外链**：`studytimely.com`、`postertiler.com`、`texttogif.com`、`ti84-calculator.cc`、`padcheck.io`（13页，手柄测试）、`copysymbols.io`、`timeintokyo.net`、`nextjson.com`、`time2decimal.com`。
4. **外链池有效性说明**：表格里的 159 个 `blog_comment` 贡献了绝大多数有效新链；67 个 `profile` 页多为历史单人主页或已 404/403，后续如果要做定期监控（例如每周自动扫一次挖新站），只需盯住本次成功命中评论区的 **117 个活跃页面**即可，速度更快且零浪费。
