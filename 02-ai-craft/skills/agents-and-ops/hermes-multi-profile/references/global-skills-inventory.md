# Global Skills Directory — Skill Sources

Skills in `/opt/data/global-skills/` shared across all profiles via `skills.external_dirs`.

## Installed Skills

| Skill | Source Repo | Stars | Format |
|-------|-------------|-------|--------|
| awesome-design-md | VoltAgent/awesome-design-md ⭐92k | design reference collection |
| browser-act | browser-act/skills ⭐2.8k (extracted sub-skill) |
| claude-to-im | op7418/Claude-to-IM-skill ⭐2.7k |
| content-pipeline | OrangeViolin/content-pipeline ⭐193 |
| document-illustrator | op7418/Document-illustrator-skill ⭐556 |
| frontend-design | anthropics/skills (extracted sub-skill) |
| google-site-analytics | custom SKILL.md (no public repo) |
| humanizer-zh | op7418/Humanizer-zh ⭐11.3k |
| hv-analysis | macrochen/hv-analysis ⭐3 |
| khazix-writer | macrochen/khazix-writer ⭐11 |
| last30days | mvanhorn/last30days-skill ⭐46k (extracted sub-skill) |
| markdown-to-html | custom SKILL.md (no public repo) |
| openclaw-backup | LeoYeAI/openclaw-backup ⭐668 |
| ppt-generator-pro | op7418/NanoBanana-PPT-Skills ⭐3k |
| seo-audit | coreyhaines31/marketingskills (extracted sub-skill) |
| site-keyword-research | custom SKILL.md (no public repo) |
| skillx | custom SKILL.md (no public repo) |
| video-wrapper | op7418/Video-Wrapper-Skills ⭐315 |
| wechat-md-publisher | sipingme/wechat-md-publisher-skill ⭐0 |
| youtube-clipper | op7418/Youtube-clipper-skill ⭐2k |

## Installed via npm + skills.sh (non-Git skills)

| Skill | Source | Install Notes |
|-------|--------|---------------|
| cubox | OLCUBO/cubox-cli ⭐43 | npm install -g cubox-cli + npx skills add OLCUBO/cubox-cli -g -y |

These are CLI tools packaged as npm modules with a skills.sh skill. They go through a different install path:
1. `npm install -g <package>` — installs the CLI binary
2. `npx skills add <org>/<repo> -g -y` — installs the SKILL.md into `~/.agents/skills/<name>/`
3. Copy or symlink into `global-skills/` for Hermes access

## Directory Layout

```
/opt/data/global-skills/
├── awesome-design-md/        # VoltAgent/awesome-design-md (design ref library)
├── browser-act/              # browser-act/skills (extracted)
├── claude-to-im/             # op7418/Claude-to-IM-skill (renamed)
├── content-pipeline/         # OrangeViolin/content-pipeline
├── cubox/                    # OLCUBO/cubox-cli (npm + skills.sh)
├── document-illustrator/     # op7418/Document-illustrator-skill (renamed)
├── frontend-design/          # anthropics/skills (extracted)
├── google-site-analytics/    # custom SKILL.md
├── humanizer-zh/             # op7418/Humanizer-zh (renamed)
├── hv-analysis/              # macrochen/hv-analysis
├── khazix-writer/            # macrochen/khazix-writer
├── last30days/               # mvanhorn/last30days-skill (extracted)
├── markdown-to-html/         # custom SKILL.md
├── openclaw-backup/          # LeoYeAI/openclaw-backup
├── ppt-generator-pro/        # op7418/NanoBanana-PPT-Skills (renamed)
├── seo-audit/                # coreyhaines31/marketingskills (extracted)
├── site-keyword-research/    # custom SKILL.md
├── skillx/                   # custom SKILL.md
├── video-wrapper/            # op7418/Video-Wrapper-Skills (renamed)
├── wechat-md-publisher/      # sipingme/wechat-md-publisher-skill (renamed)
└── youtube-clipper/          # op7418/Youtube-clipper-skill (renamed)
```

> ⚠️ Some original repo directories still exist alongside the renamed ones (e.g. `Claude-to-IM-skill/` + `claude-to-im/`). The old names should be cleaned up after verifying the renamed versions work. Use `rm -rf /opt/data/global-skills/<old-name>/` from a terminal session to remove the redundant copies.

