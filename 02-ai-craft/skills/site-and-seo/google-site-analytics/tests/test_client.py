import sys,unittest,tempfile,os,json,hashlib,base64
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import analytics as a

class Tests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        old=a.ROOT
        self.addCleanup(setattr,a,'ROOT',old)
        a.ROOT=Path(d.name)
        a.write(a.ROOT/'client.json',{'web':{'client_id':'test.apps.googleusercontent.com','client_secret':'dummy','redirect_uris':['http://127.0.0.1:8080']}})
    def begin(self):
        self.q=a.parse.parse_qs(a.parse.urlsplit(a.start()).query)
        return 'http://127.0.0.1:8080/?code=fake&state='+self.q['state'][0]
    def test_consent(self):
        url=self.begin()
        self.assertEqual(set(self.q['scope'][0].split()),a.SCOPES)
        with patch.object(a,'exchange',return_value={'scope':' '.join(a.SCOPES),'refresh_token':'test'}) as ex:
            a.finish(url)
            verifier=ex.call_args.args[0]['code_verifier']
            self.assertEqual(base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('='),self.q['code_challenge'][0])
            self.assertEqual((a.ROOT/'grant.json').stat().st_mode&0o777,0o600)
            with self.assertRaises(a.Failure):a.finish(url)
        with patch.object(a,'exchange',return_value={'access_token':'renewed'}) as ex:
            self.assertEqual(a.refresh(),'renewed');self.assertEqual(ex.call_args.args[0]['grant_type'],'refresh_token')
    def test_callback(self):
        url=self.begin()
        with patch.object(a,'exchange') as ex:
            for bad in (url+'x',url.replace('127.0.0.1','example.org'),url+'&code=again'):
                with self.assertRaises(a.Failure):a.finish(bad)
            ex.assert_not_called()
    def test_scopes(self):
        url=self.begin()
        with patch.object(a,'exchange',return_value={'scope':'wrong','refresh_token':'fake'}):
            with self.assertRaises(a.Failure):a.finish(url)
            self.assertFalse((a.ROOT/'grant.json').exists())
    def test_inventory(self):
        def mock(url,**kwargs):
            if url==a.GSC:return {'siteEntry':[{'siteUrl':'sc-domain:example.org'},{'siteUrl':'https://sub.example.org/'}]}
            if 'accountSummaries' in url:
                n='2' if 'pageToken=second' in url else '1'
                return {'accountSummaries':[{'displayName':n,'propertySummaries':[{'property':'properties/'+n}]}],'nextPageToken':'second' if n=='1' else ''}
            return {'dataStreams':[{'name':'properties/1/dataStreams/11','webStreamData':{'defaultUri':'https://example.org'}}]}
        with patch.object(a,'send',side_effect=mock):
            r=a.match(a.inventory('fake'),'example.org')
            self.assertEqual(r['gsc'],['sc-domain:example.org']);self.assertEqual(len(r['ga4']),2)
    def test_verify(self):
        inventory={'gsc':[{'siteUrl':'sc-domain:example.org'}],'ga4':[{'id':'123'}],'errors':[]}
        with patch.object(a,'inventory',return_value=inventory),patch.object(a,'search',return_value={'rows':[]}),patch.object(a,'ga',side_effect=a.Failure('disabled')):
            r=a.verify('fake')
            self.assertTrue(r['gsc']['sampleReportAccessible'])
            self.assertFalse(r['ga4']['sampleReportAccessible'])
            self.assertEqual(r['errors'],['ga4 disabled'])
    def test_partial(self):
        with patch.object(a,'send',side_effect=[a.Failure('denied'),{}]):
            self.assertEqual(a.inventory('fake')['errors'],['denied'])
    def test_gsc(self):
        row={'keys':['abc'],'clicks':2,'impressions':4,'ctr':0.5,'position':2}
        with patch.object(a,'send',return_value={'rows':[row]}) as api:
            r=a.search('fake','https://example.org/','2026-12-01','2026-12-02',['query'],5,[('country','usa')])
            self.assertEqual(r['rows'][0]['query'],'abc')
            self.assertIn('https%3A%2F%2Fexample.org%2F',api.call_args.args[0])
            self.assertEqual(api.call_args.args[1]['dimensionFilterGroups'][0]['filters'][0]['expression'],'usa')
    def test_ga(self):
        def row(x):return {'rowCount':2,'rows':[{'dimensionValues':[{'value':x}],'metricValues':[{'value':'5'}]}]}
        with patch.object(a,'send',side_effect=[row('a'),row('b')]) as api:
            r=a.ga('fake','123','2026-12-01','2026-12-02',['eventName'],['eventCount'],20)
            self.assertEqual(len(r['rows']),2);self.assertEqual(api.call_args.args[1]['offset'],'1')
        with self.assertRaises(a.Failure):a.propid('../123')
if __name__=='__main__':unittest.main()
