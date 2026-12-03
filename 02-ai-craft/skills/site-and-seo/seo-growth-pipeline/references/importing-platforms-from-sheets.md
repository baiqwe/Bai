# Importing Platforms from Google Sheets & External Sources

## Google Sheets Export URL Pattern

```
https://docs.google.com/spreadsheets/d/<ID>/export?format=csv
```

The `edit` URL can always be converted to `export?format=csv`. No auth needed for public sheets.

## CSV Column Mapping

The user's sheets typically have this structure:

| Column | Header | Maps to | Notes |
|--------|--------|---------|-------|
| A | Site | `submitPath` | Full URL, often including submit/new/create path |
| B | DA | `dr` | Domain Authority score |
| C | Traffic | `traffic` | Monthly traffic estimate |
| D | 备注 | — | Notes about submission approach (e.g., "即时直链", "无限制", "FORUM 巧劲") |

## Dedup Logic

Always merge by **lowercased hostname** to avoid duplicates:

| Incoming URL | Existing entry | Match? |
|-------------|----------------|--------|
| `http://archinect.com` | `archinect.com` | ✅ Yes |
| `https://www.blogger.com/` | `blogger.com` | ✅ Yes (strip www) |
| `https://sitelike.org/` | `sitelike.org` | ✅ Yes |

## Full Merge Script

```python
import json, re
from urllib.parse import urlparse

# Load existing
with open("results/working_platforms.json") as f:
    existing = json.load(f)
existing_names = {p["name"].lower() for p in existing}

# Parse CSV (no quoted commas assumed)
with open("/tmp/new_platforms.csv") as f:
    lines = f.readlines()

new_count = 0
for line in lines[1:]:  # skip header
    line = line.strip()
    if not line:
        continue
    parts = line.split(",")
    site = parts[0].strip()
    if not site:
        continue
    
    # Extract hostname → name field
    hostname = urlparse(site).netloc if site.startswith("http") else site
    name = re.sub(r'^www\.', '', hostname).lower()
    
    if name in existing_names:
        continue  # skip duplicate
    
    existing.append({
        "name": name,
        "dr": parts[1].strip() if len(parts) > 1 else "",
        "traffic": parts[2].strip() if len(parts) > 2 else "",
        "submitPath": site
    })
    new_count += 1

with open("results/working_platforms.json", "w") as f:
    json.dump(existing, f, indent=2)

print(f"Added {new_count} new platforms, total: {len(existing)}")
```

## Re-importing from Original mybacklinks_platforms.json

The original `mybacklinks_platforms.json` (370 platforms) often has platforms that were missed during initial conversion. To check:

```python
with open("mybacklinks_platforms.json") as f:
    source = json.load(f)

missing = [p for p in source["platforms"] 
           if p["name"].lower() not in existing_names]
print(f"Missing: {len(missing)} out of {len(source['platforms'])}")
```

Re-import all missing platforms with homepages as default submit paths:

```python
for p in missing:
    existing.append({
        "name": p["name"],
        "dr": str(p.get("dr", "")),
        "traffic": str(p.get("traffic", "")),
        "submitPath": f"https://{p['name']}"
    })
```

## New Platform Categories from Google Sheets

The user's sheets include several submission types worth noting:

- **Forum posts** — `/post-thread`, `/newthread`, `/posting.php`, `/forum/newtopic` — typically high DR, need manual/anchor-text post
- **Blog platforms** — `/new-post`, `/blogs/create`, `/write` — often markdown-supported, no restrictions
- **Company directories** — `/submit-company`, `/addbusiness`, `/company/` — need business details
- **Social platforms** — `/new`, `/started`, `/post` — high DR, often no restrictions or quick approval
- **General submit forms** — `/submit/`, `/add`, `/suggest` — variable quality

