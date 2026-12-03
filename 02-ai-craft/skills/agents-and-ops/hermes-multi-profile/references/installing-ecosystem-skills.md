# Installing OpenCodex/Codex Ecosystem Skills into Hermes

Many skills from the OpenCodex / Codex / OpenClaw ecosystem can be installed into Hermes.

## Best Approach: Clone + external_dirs

```bash
cd /opt/data/global-skills
git clone --depth 1 https://github.com/<author>/<repo>.git <skill-name>
```

Then you MUST ensure the directory has a `SKILL.md` at top level — Hermes' `external_dirs` scans for `*/SKILL.md`.

## Alternative: hermes skills install

```bash
hermes skills install "https://raw.githubusercontent.com/<author>/<repo>/main/SKILL.md" --name "<skill-name>" --yes
```
This works for standalone repos. Note: may timeout if it runs security scans on large repos.

## Handling Multi-Skill Repos

Some repos contain multiple sub-skills (e.g. `anthropic-skills/skills/frontend-design/SKILL.md`). These need to be extracted:

```bash
cd /opt/data/global-skills
mkdir -p frontend-design
cp anthropic-skills/skills/frontend-design/SKILL.md frontend-design/
cp -r anthropic-skills/skills/frontend-design/* frontend-design/ 2>/dev/null
```

Then the multi-skill parent repo directory can be deleted.

## Common Authors (OpenCodex ecosystem)

| Author | Notable Skills |
|--------|---------------|
| op7418 (歸藏) | claude-to-im, humanizer-zh, document-illustrator, ppt-generator-pro, video-wrapper, youtube-clipper |
| macrochen / kkkkhazix | hv-analysis, khazix-writer |
| coreyhaines31 | seo-audit (in marketingskills repo) |
| anthropics (official) | frontend-design (in general skills repo) |
| browser-act | browser-act (in browser-act/skills) |
| mvanhorn | last30days |

## Skills Without Public Repos

If a GitHub repo isn't found, create a minimal SKILL.md:
```yaml
---
name: skill-name
description: "Description of what this skill does"
---
# Skill Name
Brief description and usage instructions.
```

## Installing CLI-based Skills (npm + skills.sh)

Some ecosystem skills bundle a CLI tool distributed via npm and a skill definition on skills.sh. Example: **Cubox CLI**.

```bash
# Step 1: Install the CLI binary
npm install -g cubox-cli

# Step 2: Install the skill definition (SKILL.md) for AI agents
npx skills add OLCUBO/cubox-cli -g -y

# Step 3: Copy into Hermes global-skills directory
cp -r ~/.agents/skills/cubox /opt/data/global-skills/
```

The skill is installed to `~/.agents/skills/<name>/` by skills.sh.
After step 3, it becomes available to all profiles via `skills.external_dirs`.

