"""Fetch US 12-month comparisons, four candidates and gpts on one scale."""
from audit_live import ROOT, save, saved, session, get, classify, now
from openpyxl import load_workbook
from urllib.parse import urlencode
import json
import time
import requests

def main():
    rows=load_workbook(next((ROOT/'deliverables/old-keyword-audit').glob('*/*.xlsx')),read_only=True).worksheets[0].values
    next(rows)
    ordered=['5k pace calculator','512x512 image converter']+[r[0] for r in sorted(rows,key=lambda r:-classify(r[0],r[2])[0])]
    pending=[q for q in dict.fromkeys(ordered) if q!='gpts' and not saved('趋势',q)]
    session.get('https://trends.google.com/trends/',timeout=12)
    for offset in range(0,len(pending),4):
        batch=pending[offset:offset+4]
        scope=dict(comparisonItem=[dict(keyword=k,geo='US',time='today 12-m') for k in batch+['gpts']],category=0,property='')
        try:
            p=dict(hl='en-US',tz=0,req=json.dumps(scope))
            widgets=json.loads(get('https://trends.google.com/trends/api/explore',p).text[5:])['widgets']
            widget=next(i for i in widgets if i['id']=='TIMESERIES')
            params=dict(hl='en-US',tz=0,req=json.dumps(widget['request']),token=widget['token'])
            timeline=json.loads(get('https://trends.google.com/trends/api/widgetdata/multiline',params).text[5:])['default']['timelineData']
            series=[i for i in timeline if not i.get('isPartial')]
            base=sum(i['value'][-1] for i in series)
            for idx,q in enumerate(batch):
                save('趋势',q,dict(value=sum(i['value'][idx] for i in series)/base if base else None,reason='基准全零' if not base else ('基准过半周期为零' if sum(i['value'][-1]==0 for i in series)>len(series)/2 else ''),at=now(),series=[[i['time'],i['value'][idx],i['value'][-1]] for i in series],ref='https://trends.google.com/trends/explore?'+urlencode(dict(geo='US',date='today 12-m',q=','.join(batch+['gpts'])))))
        except (requests.RequestException,ValueError,KeyError,StopIteration) as e:
            for q in batch: save('趋势失败',q,str(e).split(' for url')[0] or type(e).__name__)
            if isinstance(e,requests.HTTPError) and e.response.status_code==429: break
        time.sleep(6)
if __name__=='__main__': main()
