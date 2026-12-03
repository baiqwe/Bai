#!/usr/bin/env python3
"""Keyword discovery and review CLI."""
import argparse
from collections import Counter, defaultdict
import hashlib
from html import escape
import json
from pathlib import Path
import sqlite3
import sys
from datetime import datetime, timezone
from urllib.parse import urlsplit

from domains import enrich
from inputs import load, norm, signals
from review import AVOID, VERSION, TOOL, calibrate, evaluate, iso, volumes

LEGACY = {
    'sitemap': '/opt/data/sitemap_monitor/unified/reports/*.md',
    'easystarter': '/opt/data/easystarter_trends/output/easystarter_all_words.csv',
    'trends': '/opt/data/profiles/work/cron/output/trends_raw_[0-9][0-9][0-9][0-9][0-9][0-9][0-9][0-9].json',
    'radar': '/opt/data/new-term-radar/reports/report-*.json',
}
TIERS = ['优先做', '试验', '观察', '淘汰']


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def digest(payload):
    return hashlib.sha256(dump(payload).encode()).hexdigest()


def connect(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=60)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS evidence(id TEXT PRIMARY KEY, keyword TEXT, payload TEXT);
    CREATE TABLE IF NOT EXISTS first_seen(keyword TEXT PRIMARY KEY, run TEXT);
    CREATE TABLE IF NOT EXISTS feedback(id TEXT PRIMARY KEY, payload TEXT);
    CREATE TABLE IF NOT EXISTS page_observations(url TEXT PRIMARY KEY, observed TEXT, ref TEXT);
    CREATE TABLE IF NOT EXISTS snapshots(id TEXT PRIMARY KEY, version TEXT, payload TEXT);
    """)
    return db


def ingest(db, files):
    stamp = datetime.now(timezone.utc).isoformat()
    stats = {}
    for kind, path in files:
        count = new = 0
        for raw in signals(kind, path):
            keyword = norm(raw.get('query') or raw.get('keyword') or raw.get('term'))
            if not keyword:
                continue
            row = dict(raw, origin=kind, file=str(path), ref=raw.get('ref') or raw.get('url') or str(path))
            row.setdefault('metric', '线索')
            ident = digest(row)
            new += db.execute('INSERT OR IGNORE INTO evidence VALUES (?,?,?)',
                              (ident, keyword, dump(row))).rowcount
            db.execute('INSERT OR IGNORE INTO first_seen VALUES (?,?)', (keyword, stamp))
            count += 1
        stats[str(path)] = [count, new]
    return stats


def cluster(keyword, rows, aliases):
    if keyword in aliases:
        return aliases[keyword], '人工映射'
    roots = {norm(row.get('root')) for row in rows if norm(row.get('root'))}
    if len(roots) == 1:
        return next(iter(roots)), '来源词根'
    match = TOOL.search(keyword)
    if match:
        return keyword[:match.end()], '工具词规则'
    return keyword, '独立词'


def index(db):
    indexed = defaultdict(list)
    for key, payload in db.execute('SELECT keyword,payload FROM evidence ORDER BY id'):
        indexed[key].append(json.loads(payload))
    return indexed


def feedback(db, args):
    data = load(args.file)
    if isinstance(data, dict) and 'rows' in data:
        if not all((args.property, args.start, args.end)) or not args.dimensions:
            raise ValueError('GSC API JSON 需要 --property --start --end --dimensions（按 keys 顺序）')
        dimensions = args.dimensions.split(',')
        if set(dimensions) != {'query', 'page'} or len(dimensions) != 2:
            raise ValueError('校准导入要求 GSC 按 query,page 或 page,query 汇总')
        data = [dict(zip(dimensions, row['keys']), property=args.property,
                     start=args.start, end=args.end, clicks=row['clicks'],
                     impressions=row['impressions']) for row in data['rows']]
    else:
        data = data.get('items', []) if isinstance(data, dict) else data
    for original in data:
        row = dict(original)
        if row.get('indexed') in ('true', 'false'):
            row['indexed'] = row['indexed'] == 'true'
        for field in ('clicks', 'impressions', 'tool_visits', 'conversions'):
            if row.get(field) not in (None, ''):
                row[field] = float(row[field])
        required = ('property', 'query', 'page', 'start', 'end')
        if not all(row.get(k) for k in required) or not iso(row['start']) or not iso(row['end']):
            raise ValueError('反馈须含 property,query,page,start,end')
        key = (str(row['property']).strip(), norm(row['query']), str(row['page']).strip(),
               row['start'], row['end'])
        row = {k: value for k, value in row.items() if value is not None and value != ''}
        old = db.execute('SELECT payload FROM feedback WHERE id=?', (digest(key),)).fetchone()
        db.execute('INSERT OR REPLACE INTO feedback VALUES (?,?)',
                   (digest(key), dump(dict(json.loads(old[0]) if old else {}, **row))))
    return len(data)


def review_options(parser):
    parser.add_argument('--assessment', type=Path)
    parser.add_argument('--serp', type=Path)
    parser.add_argument('--translation', type=Path, action='append', default=[])
    parser.add_argument('--translation-queue', type=Path)
    parser.add_argument('--aliases', type=Path)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--rdap', action='store_true')
    parser.add_argument('--rdap-limit', type=int, default=5)
    parser.add_argument('--suffixes', default='com,ai,io')
    parser.add_argument('--keyword', action='append', default=[])


def discovery_options(parser):
    parser.add_argument('--legacy', action='store_true')
    for kind in (*LEGACY, 'external'):
        parser.add_argument('--' + kind, action='append', type=Path, default=[])


def paths(args):
    import glob
    result = []
    for kind, pattern in LEGACY.items():
        if args.legacy:
            matches = sorted(glob.glob(pattern))
            if not matches:
                print('缺少旧输入 ' + kind, file=sys.stderr)
            else:
                result.append((kind, Path(matches[-1])))
    for kind in (*LEGACY, 'external'):
        result.extend((kind, path) for path in getattr(args, kind))
    return result


def reviews(db, args, stats):
    terms = index(db)
    def mapping(path):
        return {norm(k): v for k, v in load(path).items()} if path else {}
    assessments = mapping(args.assessment)
    comparisons = volumes(terms.get('gpts', []))
    serps = mapping(args.serp)
    aliases = mapping(args.aliases)
    translations = {}
    if args.legacy:
        cache = Path('/opt/data/easystarter_trends/state/translations.json')
        if cache.is_file():
            translations.update(mapping(cache))
    for path in args.translation:
        translations.update(mapping(path))
    feedback_rows = [json.loads(row[0]) for row in db.execute('SELECT payload FROM feedback ORDER BY id')]
    model = calibrate(feedback_rows)
    first = dict(db.execute('SELECT keyword,run FROM first_seen'))
    requested = sorted({norm(k) for k in args.keyword}) if args.keyword else sorted(set(terms) | set(assessments) | set(serps))
    for serp in serps.values():
        observed, ref = serp.get('observed'), serp.get('ref')
        if norm(serp.get('engine')) != 'google' or not iso(observed) or not ref:
            continue
        for result in serp.get('organic', []):
            url = result.get('url', '')
            if urlsplit(url).scheme in {'https', 'http'} and urlsplit(url).hostname:
                db.execute("""INSERT INTO page_observations VALUES (?,?,?)
                              ON CONFLICT(url) DO UPDATE SET observed=excluded.observed,ref=excluded.ref
                              WHERE excluded.observed < page_observations.observed""",
                           (url, observed, ref))
    pages = {url: (observed, ref) for url, observed, ref in
             db.execute('SELECT url,observed,ref FROM page_observations')}
    output = []
    for key in requested:
        rows = terms.get(key, [])
        label = translations.get(key) or next((row['zh'] for row in rows if row.get('zh')), '')
        group, rule = cluster(key, rows, aliases)
        serp = serps.get(key, {})
        if norm(serp.get('engine')) != 'google':
            serp = {}
        item = evaluate(key, rows, comparisons, serp, assessments.get(key, {}), model)
        for result in item['organic']:
            supplied = result.get('page_first_seen')
            observed, ref = pages.get(result['url'], (None, None))
            if not iso(supplied) or not result.get('page_first_seen_ref') or (observed and observed < supplied):
                result['page_first_seen'], result['page_first_seen_ref'] = observed, ref
        item.update(zh=label, cluster=group, cluster_rule=rule, first_seen=first.get(key),
                    evidence=rows, exploration=False, calibration_samples=model.get(key, []))
        output.append(item)
    output.sort(key=lambda row: (TIERS.index(row['tier']), -(row['score'] or 0), row['keyword']))
    explore = [i for i in output if i['tier'] in {'试验', '观察'}]
    for item in sorted(explore, key=lambda row: digest(row['cluster'] + row['keyword']))[:max(1, len(explore) // 10)]:
        item['exploration'] = True
    for i, item in enumerate(output):
        lookup = args.rdap and i < args.rdap_limit and (bool(args.keyword) or bool(item['organic']))
        enrich(item, args.suffixes.split(','), lookup)
    missing = [r['keyword'] for r in output if not r['zh']]
    if args.translation_queue:
        args.translation_queue.parent.mkdir(parents=True, exist_ok=True)
        args.translation_queue.write_text(dump(missing), encoding='utf-8')
    payload = dict(version=VERSION, reviews=output, baseline=[dict(scope=k, values=sorted(v))
                   for k, v in sorted(comparisons.items())], model=model, feedback=feedback_rows)
    ident = digest(payload)
    db.execute('INSERT OR IGNORE INTO snapshots VALUES (?,?,?)', (ident, VERSION, dump(payload)))
    return ident, output, missing, stats


def export(args, ident, rows, missing, stats):
    from openpyxl import Workbook
    target = args.out / ident[:16]
    target.mkdir(parents=True, exist_ok=True)
    book = Workbook(write_only=True)
    def sheet(name, columns, data):
        ws = book.create_sheet(name)
        ws.append(columns)
        for row in data:
            values = [dump(x) if isinstance(x, (dict, list, tuple)) else x for x in row]
            from openpyxl.cell import WriteOnlyCell
            cells = []
            for value in values:
                cell = WriteOnlyCell(ws, value=value)
                if isinstance(value, str):
                    cell.data_type = 's'
                cells.append(cell)
            ws.append(cells)
    sheet('关键词', ['关键词','中文释义','聚类','聚类依据','首次入库','优先级','分数','置信度','gpts 倍率',
                    'SERP 环境','点击挤压','页面意图','内容缺口','分项依据','校准','探索'],
          ([r[k] for k in ('keyword','zh','cluster','cluster_rule','first_seen','tier','score','confidence',
                           'gpts','serp_context','pressure','intents','gaps','assessment','calibration','exploration')] for r in rows))
    sheet('原始证据', ['关键词','通道','来源','指标','数值','地区','周期','原始记录'],
          ([r['keyword'], e.get('origin'), e.get('ref'), e.get('metric'), e.get('value'),
            e.get('region'), e.get('period'), e] for r in rows for e in r['evidence']))
    sheet('Trends 相对指标', ['关键词','指标','统计值','地区','周期','种子词','来源'],
          ([r['keyword'], e.get('metric'), e.get('value'), e.get('region'),
            e.get('period'), e.get('root'), e.get('ref')] for r in rows for e in r['trends']))
    sheet('SERP 自然结果', ['关键词','位次','地址','意图','内容缺口','域名注册证据','页面首见','页面首见来源','记录'],
          ([r['keyword'], p['rank'], p['url'], p['intent'], p.get('gap'), p.get('domain_registration'),
            p.get('page_first_seen'), p.get('page_first_seen_ref'), p] for r in rows for p in r['organic']))
    sheet('精确匹配域名', ['关键词','域名','状态','注册日期','查询时间','来源'],
          ([r['keyword'], d['domain'], d.get('status'), d.get('registered'), d.get('checked'),
            d.get('ref')] for r in rows for d in r['exact_domains']))
    sheet('避坑', ['规则'], ([entry] for entry in AVOID))
    from tempfile import NamedTemporaryFile
    with NamedTemporaryFile(dir=target, suffix='.xlsx', delete=False) as stream:
        temp = Path(stream.name)
    try:
        book.save(temp)
        temp.replace(target / '关键词数据.xlsx')
    finally:
        temp.unlink(missing_ok=True)
    summary = Counter(r['tier'] for r in rows)
    parts = ['<!doctype html><html lang="zh"><meta charset="utf-8"><title>关键词价值评审</title>',
             '<style>body{font:16px system-ui;max-width:1100px;margin:2rem auto;padding:0 1rem}td,th{padding:.5rem;text-align:left;border-bottom:1px solid #ddd}table{border-collapse:collapse}</style>',
             '<h1>关键词价值评审</h1>',
             f'<p>快照 {ident} · 规则 {VERSION} · 共 {len(rows)} 词 · 待翻译 {len(missing)} 词</p>',
             '<p>' + ' · '.join(f'{tier} {summary[tier]}' for tier in TIERS) + '</p>']
    for tier in TIERS:
        parts.append(f'<h2>{tier}</h2><table><tr><th>关键词</th><th>中文释义</th><th>评分</th><th>置信度</th><th>依据</th></tr>')
        for r in [row for row in rows if row['tier'] == tier][:25]:
            reason = r['blocker'] or f"Google 自然结果 {len(r['organic'])}/10，匹配基准 {len(r['gpts'])} 组"
            if r['pressure'] is not None:
                reason += f"；点击挤压 {r['pressure']}/5"
            if r['gaps']:
                reason += '；' + (r['gaps'][0].get('gap') or '待复核页面缺口')
            if r['exploration']:
                reason += '；探索样本'
            content = [r['keyword'], r['zh'] or '待翻译', r['score'], r['confidence'], reason]
            parts.append('<tr>' + ''.join('<td>' + escape(str(v) if v is not None else '—') + '</td>' for v in content) + '</tr>')
        parts.append('</table>')
    parts.append('<h2>避坑清单</h2><ul>' + ''.join('<li>' + escape(v) + '</li>' for v in AVOID) + '</ul></html>')
    with NamedTemporaryFile(dir=target, suffix='.html', delete=False, mode='w', encoding='utf-8') as stream:
        stream.write('\n'.join(parts))
    Path(stream.name).replace(target / '评审报告.html')
    print(dump(dict(snapshot=ident, output=str(target), tiers=summary, translations_missing=len(missing), input=stats)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=Path(__file__).parent / 'state' / 'keywords.sqlite')
    sub = parser.add_subparsers(dest='command', required=True)
    discovery_options(sub.add_parser('ingest'))
    review_options(sub.add_parser('review'))
    run = sub.add_parser('run', aliases=['scheduled'])
    discovery_options(run)
    review_options(run)
    fb = sub.add_parser('feedback')
    fb.add_argument('file', type=Path)
    for name in ['property', 'start', 'end', 'dimensions']:
        fb.add_argument('--' + name)
    args = parser.parse_args()
    if not hasattr(args, 'legacy'):
        args.legacy = False
    db = connect(args.db)
    with db:
        db.execute('BEGIN IMMEDIATE')
        if args.command == 'feedback':
            print(dump(dict(feedback_rows=feedback(db, args))))
            return
        stats = ingest(db, paths(args)) if args.command != 'review' else {}
        if args.command == 'ingest':
            print(dump(stats))
            return
        result = reviews(db, args, stats)
    export(args, *result)


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, ImportError) as exc:
        identifier = type(exc).__name__
        print('运行失败 ' + identifier + '，请检查输入格式、文件权限与依赖。', file=sys.stderr)
        sys.exit(1)
