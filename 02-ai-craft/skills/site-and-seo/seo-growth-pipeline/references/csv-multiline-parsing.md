# Multi-line CSV Parsing for Chinese SEO Data

## The Problem

Chinese SEO tools export CSV files where quoted fields span multiple lines. Standard `csv.reader` handles these correctly, but for humans reading the file it looks like interleaved rows. The files have two distinct formats:

### Format 1: Backlink Submission Library

Standard CSV with single-line records. 535 rows × 22 columns. Headers:

```
外链名称,外链URL,域名,分类/类型,导入批次,DA/DR,使用说明,是否曾成功提交,成功提交次数,Approved次数,Submitted次数,Pending次数,人工接管次数,失败次数,阻断次数,总记录数,最近状态,最近提交时间,成功站点,最近结果URL,最近消息
```

### Format 2: Discovered Backlinks (current-page files)

Each CSV has **multi-line quoted fields** in columns 3 and 6 (0-indexed: 1=页面AS, 2=源页面标题和URL, 3=外部链接, 4=内部链接, 5=锚链接和目标URL, 6=首次发现日期, 7=上次发现日期).

Fields 2 (source page) and 5 (anchor link) are multi-line quoted values like:

```
"ENFJ in SBTI: The 'Protagonist' Personality
thesbti.com/blog/enfj-sbti-personality-type-equivalent
EN
移动友好"
```

URLs in these files appear WITHOUT `https://` prefix — they're bare domain paths (e.g. `sbti-test.com/ko/types`). The regex `https?://` finds nothing.

## Parsing Strategy

### Step 1: Use Python's csv.reader (handles quoting)

```python
import csv
with open(path, 'r', encoding='utf-8-sig') as f:
    reader = csv.reader(f)
    rows = list(reader)
```

### Step 2: Detect continuation rows

A row is a "continuation" (additional anchor link for the same source page) when field indices 1-2 are empty:

```python
page_as = row[1].strip()
source_info = row[2].strip()
if not source_info or source_info == '0':
    # continuation — reuse last source page info
```

### Step 3: Extract URLs from bare-domain format

Modified regex: also match lines that look like `domain.tld/path`:

```python
import re
def extract_url(text):
    lines = text.split('\n')
    for l in lines:
        if l.startswith('http://') or l.startswith('https://'):
            return l
        if re.match(r'^[a-zA-Z0-9][-a-zA-Z0-9]*\.[a-zA-Z]{2,}(?:/|$)', l):
            return l
    return ''
```

### Step 4: Import into SQLite

```sql
CREATE TABLE discovered_backlinks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    源页面标题 TEXT,
    源页面URL TEXT,
    源页面分类 TEXT,
    源页面语言 TEXT,
    锚文本 TEXT,
    目标URL TEXT,
    链接属性 TEXT,
    首次发现日期 TEXT,
    上次发现日期 TEXT,
    row_group INTEGER  -- groups anchors sharing the same source page
);
```

## Data Columns Alignment Fix

48 records in the main CSV had their data shifted: the submission URL was in the `分类/类型` column instead of `外链URL`:

```sql
UPDATE backlink_library 
SET 外链URL = 分类类型, 分类类型 = 'AI工具目录'
WHERE 分类类型 LIKE 'http%' AND (外链URL NOT LIKE 'http%' OR 外链URL = '')
```

## Merge into Working Platforms

After import into SQLite, merge new platforms into the existing Playwright-based system:

```python
# working_platforms.json format: [{name, dr, traffic, submitPath}]
existing_names = set(p['name'] for p in existing)
existing_urls = set(p['submitPath'].rstrip('/') for p in existing)
new = [p for p in sqlite_rows if p.url.rstrip('/') not in existing_urls]
merged = existing + new  # write back to working_platforms.json
```

