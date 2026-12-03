"""Comparable-volume, SERP and calibration rules."""
import math
import re
from datetime import date
from urllib.parse import urlsplit

from inputs import norm

VERSION = '1.0.0'
FEATURES = {'ads_top': 2, 'ai_overview': 2, 'featured_snippet': 1,
            'shopping': 2, 'local_pack': 2, 'video': 1, 'people_also_ask': 1,
            'knowledge_panel': 1, 'instant_answer': 2}
TOOL = re.compile(r'\b(generator|converter|calculator|checker|editor|maker|compressor|validator|resizer|transcriber)\b')
AVOID = ['先核查以品牌导航、单次热点或争议版权素材为核心的词，存在明确阻断时淘汰。',
         '广义大词、疑似标题噪声、趋势飙升百分比都需要单独验证真实需求。',
         '前十被同类成熟工具占满且缺乏可验证差异、或维护成本显著超预算时淘汰。',
         '域名状态只用于排查命名冲突，注册日期与页面首见分别取证。']


def number(value):
    try:
        n = float(value)
        return n if math.isfinite(n) and n >= 0 and not isinstance(value, bool) else None
    except (ValueError, TypeError, OverflowError):
        return None


def iso(value):
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        return None


def volume_key(row):
    fields = tuple(norm(row.get(key)) for key in
                   ('provider', 'region', 'period', 'unit', 'method'))
    return fields if row.get('metric') == 'search_volume' and all(fields) else None


def volumes(rows):
    groups = {}
    for row in rows:
        key, value = volume_key(row), number(row.get('value'))
        if key and value is not None and row.get('ref'):
            groups.setdefault(key, set()).add(value)
    return groups


def ratio(rows, baseline):
    comparisons = []
    for key, values in sorted(volumes(rows).items()):
        base = baseline.get(key, ())
        if len(values) == len(base) == 1 and next(iter(base)) > 0:
            comparisons.append(dict(scope=key, ratio=round(next(iter(values)) / next(iter(base)), 4)))
    return comparisons


def calibrate(rows):
    """Use one latest eligible cohort per property/page/query; overlapping windows never sum."""
    cohorts = {}
    seen = {}
    for row in rows:
        key = (str(row.get('property') or '').strip(), norm(row.get('query')),
               str(row.get('page') or '').strip()) + tuple(
            row.get(k) for k in ('start', 'end'))
        seen.setdefault(key, []).append(row)
    for key, candidates in seen.items():
        row = candidates[0]
        if len(candidates) != 1:
            continue
        start, end, launch = [iso(row.get(k)) for k in ('start', 'end', 'launched')]
        values = [number(row.get(k)) for k in ('impressions', 'clicks', 'tool_visits', 'conversions')]
        if (not all(key[:3]) or not all((start, end, launch)) or row.get('indexed') is not True
                or start < launch or (end - start).days < 27 or end > date.today()
                or None in values):
            continue
        impressions, clicks, visits, conversions = values
        if impressions < 500 or not 30 <= clicks <= impressions or visits < 30 or conversions > visits:
            continue
        if key[:3] not in cohorts or end > cohorts[key[:3]][0]:
            cohorts[key[:3]] = (end, impressions, clicks, visits, conversions)
    model = {}
    for (_, keyword, _), (_, imp, clicks, visits, conv) in cohorts.items():
        ctr = (clicks + 20) / (imp + 1000)
        cvr = (conv + 2) / (visits + 100)
        delta = max(-8, min(8, 80 * (ctr - 0.02) + 100 * (cvr - 0.02)))
        model.setdefault(keyword, []).append(dict(ctr=ctr, cvr=cvr, delta=round(delta, 2)))
    return model


def analyze_serp(row):
    if not row:
        return [], None, [], {}, []
    results = [r for r in row.get('organic', []) if type(r.get('rank')) is int
               and 1 <= r['rank'] <= 10 and urlsplit(r.get('url', '')).scheme in {'http', 'https'}
               and urlsplit(r.get('url', '')).hostname]
    results.sort(key=lambda r: r['rank'])
    if len({r['rank'] for r in results}) != len(results) or len({r['url'] for r in results}) != len(results):
        raise ValueError('同一 SERP 有重复自然位次或 URL')
    features = row.get('features')
    pressure = (min(5, sum(FEATURES[f] for f in set(features)))
                if isinstance(features, list) and all(f in FEATURES for f in features) else None)
    intents = {}
    gaps = []
    for result in results:
        title = norm(result.get('title'))
        intent = result.get('intent') or ('使用工具' if TOOL.search(title) else
                  '学习教程' if re.search(r'\b(how to|guide|tutorial)\b', title) else '待人工判定')
        result['intent'] = intent
        intents[intent] = intents.get(intent, 0) + 1
        if result.get('gap'):
            gaps.append({'rank': result['rank'], 'gap': result['gap'], 'url': result['url']})
    return results, pressure, features, intents, gaps


def evaluate(keyword, rows, baseline, serp, assessment, model):
    comparisons = ratio(rows, baseline)
    organic, pressure, features, intents, gaps = analyze_serp(serp)
    excerpts = [norm(' '.join(str(r.get(k) or '') for k in ('title', 'snippet'))) for r in organic]
    if len(excerpts) == 10 and all(r.get('snippet') for r in organic):
        for requirement in assessment.get('requirements', []):
            labels = [norm(label) for label in requirement.get('terms', []) if norm(label)]
            if labels and not any(label in excerpt for label in labels for excerpt in excerpts):
                gaps.append({'gap': requirement.get('label'), 'evidence': '前十标题和摘要未见相关词，待检查页面正文'})
    names = ('commercial', 'competition', 'site_fit', 'maintenance')
    ratings = {name: number(assessment.get(name)) for name in names}
    ratings = {key: val if val is not None and val <= 5 and
               assessment.get(key + '_evidence') else None for key, val in ratings.items()}
    commercial, competition, fit, cost = (ratings[key] for key in names)
    trusted = iso(serp.get('observed')) and all(serp.get(key) for key in ('region', 'device', 'ref'))
    full_serp = len(organic) == 10 and pressure is not None and trusted
    eligible = model.get(keyword, [])
    correction = round(sum(x['delta'] for x in eligible) / len(eligible), 2) if eligible else 0
    enough = None not in ratings.values()
    score = None
    if enough:
        signal = min(15, 8 * math.log2(1 + min(x['ratio'] for x in comparisons))) if comparisons else 0
        score = round(max(0, min(100, 5 * commercial + 4 * (5 - competition) + 4 * fit
                           + 3 * (5 - cost) + signal - 2 * (pressure or 0) + correction)), 1)
    blocker = assessment.get('blocker') if assessment.get('blocker_evidence') else ''
    confidence = '高' if enough and full_serp and comparisons else '中' if enough and full_serp else '低'
    if blocker or (confidence == '高' and score < 30):
        tier = '淘汰'
    elif confidence == '高' and score >= 65:
        tier = '优先做'
    elif confidence != '低' and score >= 45:
        tier = '试验'
    elif TOOL.search(keyword) and len({r.get('origin') for r in rows if r.get('origin') and r.get('ref')}) >= 2:
        tier = '初筛候选'
    else:
        tier = '观察'
    return dict(keyword=keyword, tier=tier, score=score, confidence=confidence,
                gpts=comparisons, organic=organic, pressure=pressure, features=features,
                intents=intents, gaps=gaps, ratings=ratings, assessment=assessment,
                calibration=correction, blocker=blocker, serp_context={k: serp.get(k) for k in
                ('region', 'device', 'observed', 'ref')},
                trends=[row for row in rows if row.get('metric', '').startswith('trends_')])
