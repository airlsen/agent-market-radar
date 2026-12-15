import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from app import market

DOC = dict(schema_version='1.0', asset='BTC', report_id='test-1',
           as_of='2026-12-15T22:16:00+08:00',
           observations={'spot': {'price_usd': 45405.4}},
           analysis=dict(summary='历史观察', bias='bearish', confidence='medium'))


class ReportsTest(unittest.TestCase):
    def test_archive(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(market, 'DB', Path(tmp)/'test.db'), \
                patch.dict('os.environ', RADAR_POLL='0'):
            url = '/api/reports'
            with TestClient(market.app) as c:
                for bad in [dict(asset='ETH'), dict(as_of='2026-12-15'),
                            dict(observations={}), dict(analysis={}),
                            dict(analysis={**DOC['analysis'], 'watch_zones_usd':['bad']})]:
                    self.assertEqual(c.post(url, json={**DOC, **bad}).status_code, 422)
                self.assertEqual(c.post(url+'/validate', json=DOC).json(), DOC)
                self.assertEqual(c.get(url).json(), [])
                self.assertEqual(c.post(url, json=DOC).status_code, 201)
                self.assertEqual(c.post(url, json={**DOC,'kind':'duplicate'}).status_code, 409)
                earlier = {**DOC, 'report_id':'old', 'as_of':'2026-12-15T14:00:00Z'}
                self.assertEqual(c.post(url, json=earlier).status_code, 201)
            with TestClient(market.app) as c:
                self.assertEqual(c.get(url+'/test-1').json(), DOC)
                self.assertEqual([r['report_id'] for r in c.get(url).json()], ['test-1','old'])
