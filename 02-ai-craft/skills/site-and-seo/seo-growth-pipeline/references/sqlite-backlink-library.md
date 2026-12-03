# SQLite Backlink Library

The backlink library database at `/opt/data/backlinks.db` stores all submission platforms and discovered backlinks.

## Tables

### `backlink_library` — 535 submission platforms
Imported from CSV export. Columns:
| Column | Description |
|--------|-------------|
| `外链名称` | Platform name (e.g. "Human or not") |
| `外链URL` | Full submission URL |
| `域名` | Domain only |
| `分类类型` | Category (AI工具目录, 博客投稿, 社交媒体, etc.) |
| `导入批次` | Import batch tag |
| `DADR` | DA/DR score (mostly empty — filled by bot over time) |
| `是否曾成功提交` | Whether ever submitted successfully |
| `成功提交次数` | Successful submission count |
| `Submitted次数` | Submitted count |
| `Pending次数` | Pending approval count |
| `失败次数` | Failed attempts |
| `人工接管次数` | Manual intervention required |
| `总记录数` | Total records for this platform |
| `最近状态` | Latest status (Submitted/Needs Human/Pending/Failed) |
| `最近提交时间` | Last submission time |
| `成功站点` | Pipe-separated site names that succeeded |
| `最近结果URL` | Latest result URL |
| `最近消息` | Latest result message |

### `discovered_backlinks` — 701 discovered backlinks
Imported from 8 `current-page-*.csv` files. Columns:
| Column | Description |
|--------|-------------|
| `source_file` | Original CSV filename |
| `页面AS` | Page Authority score |
| `源页面标题` | Title of referring page |
| `源页面URL` | URL of referring page |
| `源页面分类` | Category (博客/产品目录 etc.) |
| `源页面语言` | Language code |
| `外部链接数` | External links on source page |
| `内部链接数` | Internal links on source page |
| `锚文本` | Anchor text |
| `目标URL` | Target URL (the linked page) |
| `链接类型` | Link type (文本/图片 etc.) |
| `链接属性` | Nofollow/Dofollow/新增/丢失 |
| `首次发现日期` | First discovered date |
| `上次发现日期` | Last seen date |

## Merging Into working_platforms.json

The cron bot uses `working_platforms.json` (585 platforms). To merge new platforms from SQLite:

```bash
cd /opt/data/.backlink-bot/results
python3 -c "
import sqlite3, json

with open('working_platforms.json') as f:
    existing = json.load(f)
existing_urls = set(p['submitPath'].rstrip('/') for p in existing)

conn = sqlite3.connect('/opt/data/backlinks.db')
c = conn.cursor()
c.execute(\"SELECT 外链名称,外链URL,域名,DADR FROM backlink_library WHERE 外链URL LIKE 'http%'\")
rows = c.fetchall()
conn.close()

new_platforms = []
for name, url, domain, dr in rows:
    if url.rstrip('/') in existing_urls:
        continue
    n = domain if domain and not domain.startswith('http') else name
    new_platforms.append({
        'name': n,
        'dr': dr if dr and dr.replace('.','').isdigit() else '',
        'traffic': '',
        'submitPath': url
    })

merged = existing + new_platforms
with open('working_platforms.json', 'w') as f:
    json.dump(merged, f, ensure_ascii=False, indent=2)
print(f'Merged: {len(existing)} → {len(merged)} (+{len(new_platforms)} new)')
"
```

## CSV Import Pitfalls

### Multi-line quoted fields
The `current-page` CSV files use quoted multi-line cells (Excel-style). Python's `csv.reader` handles this natively:

```python
import csv
with open(path, 'r', encoding='utf-8-sig') as f:
    reader = csv.reader(f)
    rows = list(reader)  # multi-line cells correctly joined
```

### Bare URLs without protocol
SEO tool exports often contain URLs without `https://` prefix:
```
thesbti.com/blog/enfj-sbti-personality-type-equivalent
sbti-test.com/en/types/mum
```

Use a regex that matches both with and without protocol:
```python
def extract_url(text):
    if re.match(r'^https?://[^\s]+', text): return text
    if re.match(r'^[a-zA-Z0-9][-a-zA-Z0-9]*\.[a-zA-Z]{2,}(?:/|$)', text): return text
    return ''
```

### Misaligned columns
Some rows have the submission URL in the `分类类型` column instead of `外链URL`. Fix with:
```sql
UPDATE backlink_library 
SET 外链URL = 分类类型, 分类类型 = 'AI工具目录'
WHERE 分类类型 LIKE 'http%' AND 外链URL NOT LIKE 'http%'
```

### BOM marker
CSV files exported from Chinese tools often have UTF-8 BOM. Use `encoding='utf-8-sig'` when opening.

