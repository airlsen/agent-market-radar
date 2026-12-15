import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient
from app import market, report_sync
from test_report22 import fixture


class SyncTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.doc = fixture()
        self.doc['report_id'] = 'btc-fixture'
        self.write()
        for item in (patch.object(market, 'DB', self.root/'db'),
                     patch.object(report_sync, 'ROOT', self.root),
                     patch.dict('os.environ', RADAR_POLL='0', RADAR_REPORT_SOURCE='local')):
            item.start()
            self.addCleanup(item.stop)
        self.client = self.enterContext(TestClient(market.app))

    def write(self):
        raw = json.dumps(self.doc).encode()
        (self.root/'btc-fixture.json').write_bytes(raw)
        (self.root/'index.json').write_text(json.dumps(dict(
            version=1, reports={'btc-fixture': hashlib.sha256(raw).hexdigest()})))

    def sync(self):
        res = self.client.post('/api/reports/sync')
        self.assertEqual(res.status_code, 200, res.text)
        return res.json()

    def test_duplicate_and_integrity(self):
        path = self.root/'btc-fixture.json'
        path.write_bytes(b'{}')
        self.assertTrue(self.sync()['errors'])
        self.assertEqual(self.client.get('/api/reports').json(), [])
        self.write()
        self.assertEqual(self.sync()['added'], 1)
        path.unlink()
        self.assertFalse(self.sync()['errors'])
        self.assertEqual(self.client.get('/api/reports/btc-fixture').json(), self.doc)

    def test_existing_conflict(self):
        self.assertEqual(self.client.post('/api/reports',json=self.doc).status_code,201)
        self.doc['analysis']['summary']='changed'
        self.write()
        self.assertTrue(self.sync()['errors'])
        self.assertNotEqual(self.client.get('/api/reports/btc-fixture').json(),self.doc)

    def test_github(self):
        def get(req):
            self.assertTrue(str(req.url).startswith(report_sync.REMOTE))
            return httpx.Response(200, content=(self.root/req.url.path.split('/')[-1]).read_bytes())
        client = httpx.Client(transport=httpx.MockTransport(get))
        with patch.dict('os.environ', RADAR_REPORT_SOURCE='github'), patch.object(httpx,'Client',return_value=client):
            result = self.sync()
            self.assertEqual((result['source'],result['added']),('github',1))

    def test_unreachable(self):
        with patch.dict('os.environ', RADAR_REPORT_SOURCE='github'), patch.object(httpx.Client,'stream',side_effect=httpx.ConnectError('offline')):
            self.assertTrue(self.sync()['warning'])

    def test_traversal(self):
        (self.root/'index.json').write_text(json.dumps(dict(version=1,reports={'../bad':'a'*64})))
        self.assertEqual(self.client.post('/api/reports/sync').status_code,502)
