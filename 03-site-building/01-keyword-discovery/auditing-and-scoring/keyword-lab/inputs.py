"""Read legacy exports without running their collectors."""
import csv
import gzip
import html
import json
import re
import unicodedata
import xml.etree.ElementTree as ET
from urllib.parse import parse_qs, unquote, urlsplit


def norm(value):
    return ' '.join(unicodedata.normalize('NFKC', str(value or '')).casefold().split())


def load(path):
    if path.suffix.lower() == '.csv':
        with path.open(encoding='utf-8-sig', newline='') as stream:
            return list(csv.DictReader(stream))
    if path.suffix.lower() == '.xlsx':
        from openpyxl import load_workbook
        book = load_workbook(path, read_only=True, data_only=True)
        try:
            rows = book.active.values
            headers = next(rows, ())
            return [dict(zip(headers, row)) for row in rows]
        finally:
            book.close()
    return json.loads(path.read_text(encoding='utf-8-sig'))


def signals(kind, path):
    if kind == 'sitemap':
        if path.suffix == '.md':
            for line in path.read_text().splitlines():
                match = re.match(r'^- \*\*(.+?)\*\* — `([^\s`]+)` \((.+)\)$', line)
                if match:
                    title, host, category = match.groups()
                    yield dict(query=html.unescape(title), host=host, category=category,
                               metric='页面标题线索', observed=path.stem)
        elif path.suffix in {'.xml', '.gz'}:
            opener = gzip.open if path.suffix == '.gz' else open
            with opener(path, 'rb') as stream:
                root = ET.parse(stream).getroot()
            if root.tag.rsplit('}', 1)[-1] != 'urlset':
                raise ValueError('请传入 sitemapindex 引用的各 urlset 文件')
            for item in root:
                fields = {child.tag.rsplit('}', 1)[-1]: child.text for child in item}
                url = fields.get('loc') or ''
                slug = unquote(urlsplit(url).path.rstrip('/').rsplit('/', 1)[-1])
                if slug:
                    yield dict(query=re.sub(r'[-_]+', ' ', slug), url=url,
                               lastmod=fields.get('lastmod'), metric='URL 路径线索')
        else:
            yield from load(path)
        return

    data = load(path)
    if kind == 'trends':
        for seed, groups in data.items():
            if not isinstance(groups, dict):
                continue
            for signal in ('top', 'rising'):
                for row in groups.get(signal) or []:
                    params = parse_qs(urlsplit(row.get('link', '')).query)
                    yield dict(row, root=seed, metric='trends_' + signal,
                               region=params.get('geo', [''])[0],
                               period=params.get('date', [''])[0], observed=path.stem)
    elif kind == 'radar':
        for row in data.get('leads', []):
            yield dict(row, query=row.get('term'), metric='雷达线索', observed=path.stem)
    elif kind == 'easystarter':
        for row in (data.get('items', []) if isinstance(data, dict) else data):
            yield dict(row, query=row.get('关键词(EN)') or row.get('query'),
                       zh=row.get('中文翻译'), root=row.get('词根') or row.get('rootKeyword'),
                       metric='easystarter_' + str(row.get('信号') or row.get('queryType') or ''),
                       value=row.get('热度值') or row.get('value'),
                       period=row.get('时间范围') or row.get('timeRanges'),
                       observed=row.get('首次发现'))
    else:
        yield from (data.get('items', []) if isinstance(data, dict) else data)
