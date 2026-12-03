"""Resume public-source enrichment and export the historical workbook."""
import argparse
import json
import re
import sqlite3
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
import requests
import tldextract
from openpyxl import Workbook, load_workbook
from domains import rdap

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'deliverables/旧词复审'
OUT.mkdir(exist_ok=True)
db = sqlite3.connect(OUT / 'cache.sqlite')
db.execute('create table if not exists cache(kind,q,data,primary key(kind,q))')
session = requests.Session()
extract = tldextract.TLDExtract(suffix_list_urls=())
def now():
    return datetime.now(timezone.utc).isoformat()
def saved(kind,q):
    row=db.execute('select data from cache where kind=? and q=?',(kind,q)).fetchone()
    return json.loads(row[0]) if row else None
def save(kind,q,value):
    db.execute('insert or replace into cache values(?,?,?)',(kind,q,json.dumps(value,ensure_ascii=False)))
    db.commit()
def get(url,params):
    r=session.get(url,params=params,timeout=12)
    r.raise_for_status()
    return r
def translate(batch):
    r=get('https://translate.googleapis.com/translate_a/single',dict(client='gtx',sl='auto',tl='zh-CN',dt='t',q='\n'.join(batch)))
    parts=r.json()[0]
    src=''.join(i[1] or '' for i in parts).splitlines()
    dst=''.join(i[0] or '' for i in parts).splitlines()
    if src!=batch or len(dst)!=len(batch):
        if len(batch)>1:
            mid=len(batch)//2
            translate(batch[:mid])
            translate(batch[mid:])
        return
    for q,z in zip(batch,dst):
        if z.strip(): save('翻译',q,z)
def classify(q,root):
    if q in ('5k pace calculator','512x512 image converter'):
        return 4,'跑步配速' if q.startswith('5k') else '图片处理','合并功能页','同类已有分段配速表或透明补边，仅作为现有工具预设入口'
    if re.search(r'\b(adobe|canva|microsoft|capcut|ilovepdf)\b',q):
        return 1,'品牌意图','淘汰','查询指定品牌，独立工具承接意图弱'
    if re.search(r'\b(19\d\d|20[0-2]\d) inflation calculator',q):
        return 3,'通胀计算','合并功能页','按年份预填同一通胀工具，避免重复建设'
    if len(q)>95 or re.search(r'hugging face|royalty free|\s[|·]\s|#\d{4}',q):
        return 0,'页面标题','淘汰','抓取标题或素材编号'
    if re.search(r'\b(login|sign in|download crack|reddit|youtube|near me)\b',q):
        return 1,'导航或本地','淘汰','目标站点或地域明确'
    if re.match(r'^(how (to|does)|what (is|are)|who is|when (is|does)|why (is|does))\b',q):
        return 2,'信息查询','内容页','围绕具体问题编写教程或释义，并关联工具'
    if re.search(r'\b(wordle hint|nyt crossword|nyt connections|promo codes?|redeem codes?|cheat codes?)\b',q):
        return 1,'时效答案','淘汰','依赖持续更新答案或第三方兑换码'
    for pattern,group,product in [
        (r'\b(analyzer|tester|detector|optimizer|tracker)\b','检测分析','提供可验证输入及解析报告'),
        (r'\b(paraphraser|summarizer|translator|transcriber|humanizer)\b','文本处理','提供原文与改写、翻译或摘要的并排比较'),
        (r'\b(photo enhancer|voice changer|face swap|resizer|image to video|video to audio)\b','媒体转换','上传素材，预览并导出处理结果'),
        (r'\b(planner|scheduler|recorder|simulator)\b','规划记录','输入约束条件，生成可保存的计划或记录'),
        (r'\b(convert(?:er)?|to (?:pdf|jpg|png|mp3|webp|excel))\b','格式转换','提供输入预览与转换文件下载'),
        (r'\b(resize|crop|compress|remove background|add text to image)\b','图片处理','提供浏览器内编辑与导出'),
        (r'\b(calculator|estimator)\b','数值计算','提供可调整参数、公式说明与计算结果'),
        (r'\b(generator|maker|builder)\b','生成工具','提供参数化生成、预览与导出'),
        (r'\b(checker|validator|formatter|counter|parser)\b','检查解析','提供输入校验、错误定位及结果复制')]:
        if re.search(pattern,q):
            return 3+(2<=len(q.split())<=6),group,'初筛候选',product
    return 2,root or q,'待判','缺少可由独立工具完成的明确动作'
def trend(q):
    scope=dict(comparisonItem=[dict(keyword=k,geo='US',time='today 12-m') for k in [q,'gpts']],category=0,property='')
    p=dict(hl='en-US',tz=0,req=json.dumps(scope))
    widgets=json.loads(get('https://trends.google.com/trends/api/explore',p).text[5:])['widgets']
    w=next(i for i in widgets if i['id']=='TIMESERIES')
    r=get('https://trends.google.com/trends/api/widgetdata/multiline',dict(hl='en-US',tz=0,req=json.dumps(w['request']),token=w['token']))
    series=[i['value'] for i in json.loads(r.text[5:])['default']['timelineData'] if not i.get('isPartial')]
    base=sum(i[1] for i in series)
    return dict(value=sum(i[0] for i in series)/base if base else None,reason='基准为零' if not base else ('基准超过半数周期为零' if sum(not i[1] for i in series)>len(series)/2 else ''),series=series)
def serp(q):
    p=dict(q=q,gl='us',hl='en',num=10)
    from html.parser import HTMLParser
    class Parser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.href=''
            self.links=[]
        def handle_starttag(self,tag,attrs):
            if tag=='a': self.href=dict(attrs).get('href','')
            if tag=='h3' and self.href.startswith('https://') and self.href not in self.links:
                self.links.append(self.href)
        def handle_endtag(self,tag):
            if tag=='a': self.href=''
    parser=Parser()
    try:
        r=get('https://www.google.com/search',p)
        parser.feed(r.text)
        if parser.links: return dict(source='Google HTML',ref=r.url,at=now(),items=[[u,''] for u in parser.links[:10]],reason='')
        reason='Google HTML 无可解析自然结果'
    except requests.RequestException as e: reason=str(e)
    r=get('https://www.bing.com/search',dict(q=q,format='rss',mkt='en-US',cc='US'))
    items=[[i.findtext('link'),i.findtext('title')] for i in ET.fromstring(r.content).findall('./channel/item')[:10]]
    return dict(source='Bing RSS 返回顺序',at=now(),ref=r.url,items=items,reason=reason)
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--limit',type=int,default=24)
    args=ap.parse_args()
    w=load_workbook(next((ROOT/'deliverables/old-keyword-audit').glob('*/*.xlsx')),read_only=True)
    old=list(w.worksheets[0].values)[1:]
    sources=defaultdict(set)
    evidence=list(w.worksheets[1].values)
    for q,channel,*_ in evidence[1:]: sources[q].add(channel)
    missing=[r[0] for r in old if not r[1] and not saved('翻译',r[0])]
    for n in range(0,len(missing),18):
        try: translate(missing[n:n+18])
        except Exception as e: print('翻译批次',n,type(e).__name__,flush=True)
        time.sleep(.25)
    for q,z in list(db.execute("select q,data from cache where kind='翻译'")):
        if q.startswith(('com.','io.')) and json.loads(z)==q: save('翻译',q,q+'（软件命名空间标识）')
    for q,z in {'lfm3':'LFM3（名称缩写）','pembuat kolaj adobe: cipta kolaj menarik dengan mudah':'Adobe 拼贴制作工具：轻松制作精美拼贴','youtube mp3':'YouTube 视频转 MP3 音频'}.items():
        save('翻译',q,z)
    rows=[]
    for r in old:
        q=r[0]
        score,group,decision,why=classify(q,r[2])
        rows.append((score,len(sources[q]),q,group,decision,why,r))
    def order(x):
        t=saved('趋势',x[2]) or {}
        demand=t.get('value') or 0
        return (-x[0],-x[1],-min(demand,4),x[2])
    rows.sort(key=order)
    # Sample distinct tasks before taking adjacent variants.
    eligible=[x for x in rows if x[0]>=3]
    chosen=list({x[3]:next(y for y in eligible if y[3]==x[3]) for x in eligible}.values())
    chosen=[x for x in eligible if x[2] in ('512x512 image converter','5k pace calculator')]+chosen
    chosen+= [x for x in eligible if x not in chosen]
    stop=''
    for _,_,q,*_ in chosen[:args.limit]:
        if not saved('趋势',q) and not stop:
            try: save('趋势',q,trend(q))
            except Exception as e:
                reason=str(e).split(' for url')[0]
                save('趋势失败',q,reason)
                if '429' in reason: stop='Google Trends HTTP 429，后续请求暂停'
        if not saved('搜索',q):
            try: save('搜索',q,serp(q))
            except Exception as e: save('搜索失败',q,str(e)[:200])
        s=saved('搜索',q) or {}
        hosts=[extract(urlparse(u).hostname).top_domain_under_public_suffix for u,_ in s.get('items',[])]
        stem=re.sub('[^a-z0-9]','',q)
        if re.fullmatch('[a-z0-9 -]+',q) and len(stem)<=63: hosts.append(stem+'.com')
        for host in dict.fromkeys(hosts):
            if host and not saved('域名',host):
                save('域名',host,rdap(host))
                time.sleep(.25)
        time.sleep(.4)
    out=Workbook(write_only=True)
    sheet=out.create_sheet('逐词优先表')
    sheet.append(['顺序','关键词','中文','意图簇','旧词根','初筛','用途或淘汰原因','历史通道','绝对量对比','Trends相对gpts','趋势说明（美国近12月）','搜索证据','搜索说明','精确匹配.com','精确域名状态','RDAP证据'])
    serp_sheet=out.create_sheet('搜索结果')
    serp_sheet.append(['词','来源','返回顺序','地区参数','采集时间UTC','URL','标题','页面类型线索','点击空间','内容差距','域名','注册状态','注册日期','RDAP来源','页面首次出现'])
    counts=Counter()
    for idx,(_,_,q,group,decision,why,r) in enumerate(rows,1):
        s=saved('搜索',q) or {}
        t=saved('趋势',q) or {}
        name=re.sub('[^a-z0-9]','',q)+'.com' if re.fullmatch('[a-z0-9 -]+',q) else ''
        d=saved('域名',name) or {}
        z=r[1] or saved('翻译',q)
        counts[decision]+=1
        counts['有译文']+=bool(z)
        counts['有搜索结果']+=bool(s.get('items'))
        counts['有可算趋势倍数']+=t.get('value') is not None
        sheet.append([idx,q,z,group,r[2],decision,why,', '.join(sorted(sources[q])),r[8] if r[8]!='[]' else '缺同源同期同地区绝对量',t.get('value'),(t.get('reason') or ('词指数全零，低于采样分辨率' if t.get('value')==0 else '同期完整周期指数总和之比')) if t else (saved('趋势失败',q) or stop or '未采集；批量请求遇 HTTP 429'),s.get('ref'),s.get('reason',saved('搜索失败',q) or '未进入本轮采集'),name,d.get('status'),d.get('ref')])
        for i,(u,title) in enumerate(s.get('items',[]),1):
            host=extract(urlparse(u).hostname).top_domain_under_public_suffix
            d=saved('域名',host) or {}
            label=classify((title or '').lower(),None)[1]
            serp_sheet.append([q,s['source'],i,'US',s['at'],u,title,(label if label!=(title or '').lower() else '未判定') if set(re.findall(r'[a-z0-9]{3,}',q)) & set(re.findall(r'[a-z0-9]{3,}',(title or '').lower())) else '标题无查询词匹配，相关性未证实','未测得广告或摘要占位','需审阅页面功能',host,d.get('status') or '未核实',d.get('registered'),d.get('ref'),'未取得独立页面首见证据'])
    ts=out.create_sheet('趋势原始序列')
    ts.append(['词','Google Trends 对比链接','请求地区','请求窗口','时间戳或周期序号','词指数','gpts指数'])
    from urllib.parse import urlencode
    for q,data in db.execute("select q,data from cache where kind='趋势'"):
        item=json.loads(data)
        link=item.get('ref') or 'https://trends.google.com/trends/explore?'+urlencode(dict(geo='US',date='today 12-m',q=q+',gpts'))
        for i,point in enumerate(item['series'],1):
            ts.append([q,link,'US','近12个月',*(point if len(point)==3 else [i,*point])])
    case=out.create_sheet('单词评审')
    case.append(['词','去向','页面证据与结论','页面证据'])
    case.append(['512x512 image converter','合并到图片尺寸工具','竞品支持指定尺寸和格式。另一工具提供透明补边。可作为现有工具的尺寸预设。','https://easy-image-tools.com/tools/change-canvas-size-png'])
    case.append(['5k pace calculator','合并到配速工具','已有竞品提供公里和英里分段、负分段计算。单独上线相同计算器的差异不足。','https://vmax.run/tools/race-pace-calculator/'])
    raw=out.create_sheet('原始证据')
    for row in evidence: raw.append(row)
    out.save(OUT/'写入中.xlsx')
    (OUT/'写入中.xlsx').replace(OUT/'旧词逐词审核.xlsx')
    report='\n'.join(['# 旧词复审','',f'全库 {len(rows)} 词。']+[f'- {k}：{v}' for k,v in counts.items()]+['','初筛先按明确工具动作与词长，再按历史通道数与已测相对热度排序。同档按字母排列。Google Trends 采用同请求完整周期指数之和相除。替代搜索只记录 Bing RSS 返回顺序。域名日期采用注册局 registration 事件。','',stop,'','避坑：导航词、素材编号和长页面标题不单独建站。金融及税务计算需先核验公式与适用年份。'])
    report+='\n\n## 单词决策\n\n- 512x512 image converter：并入图片尺寸工具作为预设。竞品已有 [512 像素透明补边](https://easy-image-tools.com/tools/change-canvas-size-png)。\n- 5k pace calculator：并入配速工具。竞品已有[公里和英里分段、负分段计算](https://vmax.run/tools/race-pace-calculator/)。\n\nBing RSS 可能返回偏题内容，逐条保留供复查；无法据此判断 Google 广告、AI 摘要占位或整页点击空间。已采样以外的词仅有本地证据。\n'
    domains=[json.loads(v) for v, in db.execute("select data from cache where kind='域名'")]
    report+='\n## 采集覆盖\n\n'
    for label,n in Counter(d.get('status') or '注册局未返回可核实状态' for d in domains).items():
        report+=f'- {label}：{n} 个域名。\n'
    report+='\n## 已测需求样本\n\n|关键词|相对 gpts 热度|用途|\n|---|---:|---|\n'
    measured=[(json.loads(v).get('value'),q) for q,v in db.execute("select q,data from cache where kind='趋势'") if json.loads(v).get('value') is not None]
    for val,q in sorted(measured,reverse=True)[:10]:
        report+=f'|{q}|{val:.4f}|{classify(q,q)[3]}|\n'
    (OUT/'复审报告.md').write_text(report)
    print(report)
if __name__=='__main__': main()
