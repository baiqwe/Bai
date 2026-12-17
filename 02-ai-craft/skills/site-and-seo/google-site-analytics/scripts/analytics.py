#!/usr/bin/env python3
"""Read-only Google Search Console and GA4 client. Python 3.10+, standard library."""
import argparse, base64, datetime as dt, getpass, hashlib, hmac, json, os, re, secrets, sys, tempfile, time
from pathlib import Path
from urllib import request, parse, error

ROOT=Path.home()/'.config/google-site-analytics'
SCOPES={'https://www.googleapis.com/auth/'+x+'.readonly' for x in ('webmasters','analytics')}
TOKEN='https://oauth2.googleapis.com/token'
GSC='https://www.googleapis.com/webmasters/v3/sites'
ADMIN='https://analyticsadmin.googleapis.com/v1beta/'
DATA='https://analyticsdata.googleapis.com/v1beta/'
class Failure(Exception): pass
class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self,*args): return None

def send(url,body=None,bearer=None):
    headers={'Accept':'application/json'}
    if bearer: headers['Authorization']='Bearer '+bearer
    if isinstance(body,dict):
        headers['Content-Type']='application/json'
        body=json.dumps(body).encode()
    for attempt in range(3):
        try:
            req=request.Request(url,body,headers)
            with request.build_opener(NoRedirect).open(req,timeout=35) as reply:
                return json.load(reply)
        except error.HTTPError as e:
            if e.code in (429,500,502,503,504) and attempt<2 and url!=TOKEN:
                time.sleep(2**attempt);continue
            try: detail=json.loads(e.read()).get('error',{})
            except (ValueError,AttributeError): detail={}
            if isinstance(detail,dict):
                reasons=[v.get('reason','') for v in detail.get('details',[]) if isinstance(v,dict)]
                reason=detail.get('status','')+' '+','.join(reasons)
                if 'SERVICE_DISABLED' in reason:
                    reason+=' 请在对应 Google Cloud 项目启用该 API'
            else: reason=detail if detail in ['invalid_grant','invalid_client','redirect_uri_mismatch','access_denied','invalid_scope'] else 'OAuth error'
            raise Failure(f'{parse.urlsplit(url).hostname} HTTP {e.code} {reason}') from None
        except (OSError,ValueError):
            if attempt>=2 or url==TOKEN:raise Failure('Network or JSON error at '+parse.urlsplit(url).hostname) from None
            time.sleep(2**attempt)

def write(path,value):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as f:
        json.dump(value,f,ensure_ascii=False,indent=2)
    os.replace(f.name,path)

def read(path):
    if not path.is_file():raise Failure('Missing '+path.name)
    if path.stat().st_mode&0o077:raise Failure('Restrict permissions to 600 on '+path.name)
    return json.loads(path.read_text())

def client():
    raw=read(ROOT/'client.json')
    cfg=raw.get('web') or raw.get('installed',{})
    if not cfg.get('client_id','').endswith('.apps.googleusercontent.com') or not cfg.get('client_secret'):
        raise Failure('Invalid Google OAuth client file')
    uri=next((x for x in cfg.get('redirect_uris',[]) if re.fullmatch(r'http://(?:localhost|127\.0\.0\.1):[0-9]+/?',x)),None)
    if not uri and 'installed' in raw:uri='http://127.0.0.1:8080'
    if not uri:raise Failure('Register loopback redirect URI in Google Cloud')
    return {k:cfg[k] for k in ('client_id','client_secret')},uri

def start():
    c,uri=client()
    state=secrets.token_urlsafe(32)
    verifier=secrets.token_urlsafe(48)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    write(ROOT/'pending.json',dict(state=state,verifier=verifier,created=time.time(),client=c['client_id'],uri=uri))
    return 'https://accounts.google.com/o/oauth2/v2/auth?'+parse.urlencode(dict(
        client_id=c['client_id'],redirect_uri=uri,response_type='code',scope=' '.join(sorted(SCOPES)),
        access_type='offline',prompt='select_account consent',include_granted_scopes='false',
        state=state,code_challenge=challenge,code_challenge_method='S256'))

def exchange(data):
    return send(TOKEN,parse.urlencode(data).encode())

def finish(callback):
    c,uri=client()
    pending=ROOT/'pending.json'
    p=read(pending)
    if time.time()-p['created']>3600 or p['client']!=c['client_id'] or p['uri']!=uri:raise Failure('Run auth again')
    u=parse.urlsplit(callback.strip());q=parse.parse_qs(u.query)
    if u._replace(query='',fragment='').geturl().rstrip('/')!=uri.rstrip('/') or not hmac.compare_digest(q.get('state',[''])[0],p['state']):
        raise Failure('Callback address or state mismatch')
    if len(q.get('code',[]))!=1:raise Failure('No authorization code provided')
    result=exchange(dict(c,grant_type='authorization_code',code=q['code'][0],redirect_uri=uri,code_verifier=p['verifier']))
    if not result.get('refresh_token') or set(result.get('scope','').split())!=SCOPES:
        raise Failure('Missing offline access or unexpected scopes. Check both read-only permissions.')
    write(ROOT/'grant.json',dict(client=c['client_id'],refresh_token=result['refresh_token'],issued=time.time(),expires_in=result.get('refresh_token_expires_in')))
    pending.unlink()
    return 'Google read-only authorization saved.'

def refresh():
    c,_=client();g=read(ROOT/'grant.json')
    if c['client_id']!=g['client']:raise Failure('Client changed. Reauthorize.')
    result=exchange(dict(c,grant_type='refresh_token',refresh_token=g['refresh_token']))
    if result.get('scope') and set(result['scope'].split())!=SCOPES:raise Failure('Scope mismatch')
    if result.get('refresh_token'):
        write(ROOT/'grant.json',dict(g,refresh_token=result['refresh_token']))
    return result['access_token']

def pages(url,field,token):
    seen=set();params={'pageSize':200}
    while True:
        j=send(url+'?'+parse.urlencode(params),bearer=token)
        yield from j.get(field,[])
        cursor=j.get('nextPageToken')
        if not cursor:return
        if cursor in seen:raise Failure('Repeated page token')
        seen.add(cursor);params['pageToken']=cursor

def propid(x):
    if not re.fullmatch('[0-9]+',x):raise Failure('Numeric property ID required')
    return x

def inventory(token,streams=True):
    out={'gsc':[],'ga4':[],'errors':[]}
    try:
        out['gsc']=send(GSC,bearer=token).get('siteEntry',[])
    except Failure as e:out['errors'].append(str(e))
    try:
        for a in pages(ADMIN+'accountSummaries','accountSummaries',token):
            for p in a.get('propertySummaries',[]):
                pid=propid(p['property'].split('/')[-1])
                entry={'id':pid,'name':p.get('displayName'),'account':a.get('displayName'),'streams':[]}
                out['ga4'].append(entry)
                if streams:
                    try:
                        for s in pages(ADMIN+'properties/'+pid+'/dataStreams','dataStreams',token):
                            w=s.get('webStreamData')
                            if w:entry['streams'].append({'url':w.get('defaultUri',''),'measurementId':w.get('measurementId',''),'streamId':s['name'].split('/')[-1]})
                    except Failure as e:out['errors'].append(pid+' '+str(e))
    except Failure as e:out['errors'].append(str(e))
    return out

def host(raw):
    u=raw.removeprefix('sc-domain:')
    return (parse.urlsplit(u if '://' in u else '//'+u).hostname or '').lower().rstrip('.')

def match(inv,raw):
    h=host(raw)
    if not h:raise Failure('Invalid hostname')
    sites=[x['siteUrl'] for x in inv['gsc'] if x.get('permissionLevel')!='siteUnverifiedUser' and host(x['siteUrl'])==h]
    props=[p for p in inv['ga4'] if any(host(s['url'])==h for s in p['streams'])]
    return {'domain':h,'gsc':sites,'ga4':props}

def search(token,site,start,end,dims,limit,filters=(),fresh=False):
    url=GSC+'/'+parse.quote(site,safe='')+'/searchAnalytics/query'
    base={'startDate':start,'endDate':end,'dimensions':dims,'type':'web','dataState':'all' if fresh else 'final'}
    if filters:base['dimensionFilterGroups']=[{'filters':[{'dimension':k,'operator':'equals','expression':v} for k,v in filters]}]
    result={'source':'GSC','site':site,'timezone':'America/Los_Angeles','request':base,'rows':[]}
    while len(result['rows'])<limit:
        pos=len(result['rows']);size=min(limit-pos,25000)
        j=send(url,dict(base,startRow=pos,rowLimit=size),token)
        if 'metadata' in j:result['metadata']=j['metadata']
        rows=j.get('rows',[])
        for r in rows:
            result['rows'].append({**dict(zip(dims,r.get('keys',[]))),**{k:r[k] for k in ('clicks','impressions','ctr','position')}})
        if not dims or len(rows)<size:break
    result['limitReached']=len(result['rows'])>=limit
    return result

def ga(token,pid,start,end,dims,metrics,limit,filters=()):
    url=DATA+'properties/'+propid(pid)+':runReport'
    base={'dateRanges':[{'startDate':start,'endDate':end}],'dimensions':[{'name':x} for x in dims],
          'metrics':[{'name':x} for x in metrics],'orderBys':[{'metric':{'metricName':metrics[0]},'desc':True}]+[{'dimension':{'dimensionName':x}} for x in dims]}
    expressions=[{'filter':{'fieldName':k,'stringFilter':{'matchType':'EXACT','value':v,'caseSensitive':True}}} for k,v in filters]
    if expressions:base['dimensionFilter']=expressions[0] if len(expressions)==1 else {'andGroup':{'expressions':expressions}}
    out={'source':'GA4','property':pid,'request':base,'rows':[]}
    while len(out['rows'])<limit:
        pos=len(out['rows'])
        j=send(url,dict(base,offset=str(pos),limit=str(min(10000,limit-pos))),token)
        out.update(metadata=j.get('metadata',{}),rowCount=j.get('rowCount',0))
        for row in j.get('rows',[]):
            vals=row.get('dimensionValues',[])+row['metricValues']
            out['rows'].append(dict(zip(dims+metrics,[v.get('value') for v in vals])))
        if not j.get('rows') or len(out['rows'])>=out['rowCount']:break
    out['limitReached']=len(out['rows'])<out['rowCount']
    return out

def verify(token):
    inv=inventory(token,False)
    sites=[s['siteUrl'] for s in inv['gsc'] if s.get('permissionLevel')!='siteUnverifiedUser']
    ids=[p['id'] for p in inv['ga4']]
    result={'gscSiteCount':len(sites),'ga4PropertyCount':len(ids),'errors':inv['errors']}
    end=dt.date.today()-dt.timedelta(days=2)
    start=(end-dt.timedelta(days=6)).isoformat()
    for key,resources in [('gsc',sites),('ga4',ids)]:
        if not resources:
            result[key]='No accessible resources returned'
            continue
        try:
            if key=='gsc': r=search(token,sites[0],start,end.isoformat(),['date'],7)
            else:r=ga(token,ids[0],start,end.isoformat(),['date'],['sessions'],7)
            result[key]={'sampleReportAccessible':True,'daysReturned':len(r['rows'])}
        except Failure as e:
            result[key]={'sampleReportAccessible':False}
            result['errors'].append(key+' '+str(e))
    return result

def run(a):
    if a.action=='auth':return start()
    if a.action=='status':
        state={'clientReady':bool(client()),'authorized':(ROOT/'grant.json').is_file()}
        if state['authorized']:
            g=read(ROOT/'grant.json');state.update(issued=g['issued'],refreshLifetime=g.get('expires_in'))
        return state
    token=refresh()
    if a.action=="verify":return verify(token)
    if a.action in ('list','find'):
        inv=inventory(token,not a.no_streams)
        if a.action=='find':return {'matches':[match(inv,h) for h in a.domains],'errors':inv['errors']}
        return inv
    if a.start>a.end:raise Failure('Start date must precede end date')
    if not 1<=a.limit<=500000:raise Failure('Limit must be 1..500000')
    filters=[]
    for expr in a.filter:
        key,sep,value=expr.partition('=')
        if not sep or not key:raise Failure('Expected dimension=value')
        filters.append((key,value))
    dims=[s.strip() for s in a.dims.split(',') if s.strip()]
    if a.action=='gsc':return search(token,a.site,a.start,a.end,dims,a.limit,filters,a.fresh)
    return ga(token,a.property,a.start,a.end,dims,a.metrics.split(','),a.limit,filters)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    for command in ('auth','status','verify','list','find','gsc','ga4'):
        s=sub.add_parser(command)
        if command not in ('auth','status'):s.add_argument('--out',type=Path)
        if command in ('list','find'):s.add_argument('--no-streams',action='store_true')
        if command=='find':s.add_argument('domains',nargs='+')
        if command in ('gsc','ga4'):
            s.add_argument('--start',required=True,type=lambda x:dt.date.fromisoformat(x).isoformat())
            s.add_argument('--end',required=True,type=lambda x:dt.date.fromisoformat(x).isoformat())
            s.add_argument('--limit',type=int,default=1000)
            s.add_argument('--dims',default='date')
            s.add_argument('--filter',action='append',default=[])
        if command=='gsc':
            s.add_argument('--site',required=True)
            s.add_argument('--fresh',action='store_true')
        if command=='ga4':
            s.add_argument('--property',required=True)
            s.add_argument('--metrics',default='sessions,totalUsers,screenPageViews,engagedSessions')
    a=p.parse_args()
    result=run(a)
    if getattr(a,'out',None):
        if a.out.exists() or a.out.is_symlink():raise Failure('Choose a new output file')
        write(a.out,result);print('Saved',a.out)
    elif isinstance(result,str):print(result)
    else:print(json.dumps(result,ensure_ascii=False,indent=2))
    if isinstance(result,dict) and result.get('errors'):return 2
    return 0

if __name__=='__main__':
    try:sys.exit(main())
    except (Failure,OSError,ValueError,KeyError) as e:
        sys.exit(str(e) if isinstance(e,Failure) else 'Invalid or unreadable config, output path, or response.')
