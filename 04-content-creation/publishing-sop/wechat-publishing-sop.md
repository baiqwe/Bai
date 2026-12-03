# 微信公众号写稿与推送工作流

- **发布工具**：`skills/baoyu-post-to-wechat/scripts/wechat-api.ts`（通过 `npx -y bun` 调用，读取 `~/.baoyu-skills/.env` 与 `~/.baoyu-skills/baoyu-post-to-wechat/EXTEND.md` 配置，走官方 API 推送草稿箱）。
- **默认排版与样式**：`--theme default --color blue`，Markdown 外链默认自动转为微信友好的文末参考引用。
- **稿件存档结构**：`post-to-wechat/YYYY-MM-DD/<slug>.md`，配套图片放同级 `imgs/` 目录（包含生成的 16:9 无字科技感封面图 `cover.jpg` 及必要的 PNG/JPG 正文对比图，不使用 SVG 作为正文图片）。
- **写作风格规范**（参考 `2026-11-30/apple-harbor-ai.md` 与 `2026-12-02/baidu-unlimited-svg.md`）：
  - YAML Frontmatter 包含 `title` 与 `description`（120 字内摘要）；
  - 开头从具体痛点或事件切入，核实一手官方仓库/博客日期与开源协议；
  - 正文分 `## 一、...` 至 `## 四、写在最后...` 四段结构，结合官方原话引用（附中文翻译）、第三方/社区实测数据与优缺点边界，并以互动提问收尾。
