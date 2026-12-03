import json
from pathlib import Path
import unittest
from unittest.mock import patch

from domains import rdap
from review import calibrate, evaluate, ratio, volumes

EXAMPLES = Path(__file__).parent / 'examples'


def load(name):
    return json.loads((EXAMPLES / name).read_text())


class ReviewTests(unittest.TestCase):
    def test_gpts_pool_is_exact_and_conflicts_abstain(self):
        baseline, candidate, _, _, mismatch, *_ = load('external.json')
        self.assertEqual(ratio([baseline], volumes([baseline]))[0]['ratio'], 1)
        self.assertEqual(ratio([candidate], volumes([baseline]))[0]['ratio'], 2.9)
        self.assertEqual(ratio([mismatch], volumes([baseline])), [])
        self.assertEqual(ratio([candidate], volumes([baseline, dict(baseline, value=999)])), [])
        self.assertEqual(ratio([candidate], volumes([dict(baseline, value=0)])), [])
        self.assertEqual(ratio([dict(candidate, metric='trends_top')], volumes([baseline])), [])

    def test_serp_and_four_tiers(self):
        assessments, serps = load('assessment.json'), load('serp.json')
        data = load('external.json')
        base = volumes(data[:1])
        expected = {'csv invoice generator': '优先做', 'invoice template editor': '试验',
                    'brand movie downloader': '淘汰', 'glitch text generator': '观察'}
        for row in data[1:5]:
            key = row['query']
            result = evaluate(key, [row], base, serps.get(key, {}), assessments.get(key, {}), {})
            self.assertEqual(result['tier'], expected[key])
        result = evaluate('csv invoice generator', data[1:2], base, serps['csv invoice generator'],
                          assessments['csv invoice generator'], {})
        self.assertEqual(len(result['organic']), 10)
        self.assertEqual(result['pressure'], 3)
        self.assertEqual(result['intents'], {'使用工具': 6, '学习教程': 4})

    def test_no_feedback_from_small_or_unindexed_cohort(self):
        model = calibrate(load('feedback.json'))
        self.assertEqual(list(model), ['csv invoice generator'])
        self.assertGreater(model['csv invoice generator'][0]['delta'], 0)

    def test_registry_date_requires_matching_identity(self):
        from io import BytesIO
        raw = b'{"ldhName":"example.com","events":[{"eventAction":"registration","eventDate":"1995-08-14T04:00:00Z"}]}'
        rdap.cache_clear()
        with (patch('domains.registries', return_value={'com':'https://registry.example/'}),
             patch('domains.urlopen', side_effect=lambda *a, **kw: BytesIO(raw))):
            self.assertEqual(rdap('example.com')['registered'], '1995-08-14T04:00:00+00:00')
            self.assertIsNone(rdap('other.com')['registered'])


if __name__ == '__main__':
    unittest.main()
