"""Pull immutable public report files from a fixed project directory."""
import hashlib
import json
import os
import re
import threading
from contextlib import closing, ExitStack
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import HTTPException

from .reports import parse, unique_pairs

ROOT = Path(__file__).resolve().parents[2] / 'docs' / 'btc-reports'
REMOTE = 'https://raw.githubusercontent.com/airlsen/agent-market-radar/refs/heads/feat/btc-report-import/docs/btc-reports/'
LOCK = threading.Lock()
MAX_BYTES = 1048576
BATCH = 20


def fetch(client, name, local):
    if local:
        path = ROOT / name
        if path.is_symlink():
            raise ValueError('不支持符号链接')
        with path.open('rb') as f:
            data = f.read(MAX_BYTES + 1)
    else:
        data = bytearray()
        with client.stream('GET', REMOTE + name) as res:
            res.raise_for_status()
            for chunk in res.iter_bytes(65536):
                data.extend(chunk)
                if len(data) > MAX_BYTES:
                    break
    if len(data) > MAX_BYTES:
        raise ValueError('文件超过 1 MiB')
    return bytes(data)


def manifest(client, local):
    data = json.loads(fetch(client, 'index.json', local), object_pairs_hook=unique_pairs)
    if not isinstance(data, dict) or data.get('version') != 1 or not isinstance(data.get('reports'), dict):
        raise ValueError('索引格式不正确')
    for key, digest in data['reports'].items():
        if not re.fullmatch(r'btc-[A-Za-z0-9_-]{1,124}', key) or not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{64}', digest):
            raise ValueError('报告编号或摘要无效')
    return data['reports']


def store(db, raw, key, digest):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('文件摘要不匹配')
    doc, row = parse(raw)
    if doc['report_id'] != key or doc['schema_version'] != '2.2':
        raise ValueError('报告编号或版本不匹配')
    with db:
        inserted = db.execute("""INSERT OR IGNORE INTO analysis_reports
            (report_id,as_of,price_usd,bias,document,saved_at) VALUES (?,?,?,?,?,?)""",
            (*row, datetime.now(timezone.utc).isoformat())).rowcount
        saved = db.execute('SELECT document FROM analysis_reports WHERE report_id=?', (key,)).fetchone()
        if not saved or json.loads(saved[0]) != doc:
            raise ValueError('同编号内容冲突，已保留原报告')
        db.execute('INSERT OR REPLACE INTO report_sync_state VALUES (?,?)', (key, digest))
    return inserted


def sync(connection):
    if not LOCK.acquire(blocking=False):
        raise HTTPException(409, '正在同步报告，请稍后刷新')
    try:
        return run(connection)
    finally:
        LOCK.release()


def run(connection):
    local = os.getenv('RADAR_REPORT_SOURCE') == 'local'
    warning = ''
    with ExitStack() as stack, closing(connection()) as db:
        client = None
        try:
            if not local:
                client = stack.enter_context(httpx.Client(timeout=8))
            entries = manifest(client, local)
        except (httpx.HTTPError, OSError, ValueError, RecursionError, ImportError):
            if local:
                raise HTTPException(502, '无法读取本地报告索引') from None
            try:
                entries = manifest(client, True)
            except (OSError, ValueError, RecursionError):
                raise HTTPException(502, '远端和本地报告索引均不可用') from None
            local = True
            warning = '远端索引不可用，仅检查了部署目录，可能缺少最新报告'
        db.execute("""CREATE TABLE IF NOT EXISTS report_sync_state (
            report_id TEXT PRIMARY KEY, digest TEXT NOT NULL)""")
        known = dict(db.execute("""SELECT s.report_id, s.digest FROM report_sync_state s
            JOIN analysis_reports a ON a.report_id=s.report_id"""))
        pending = [k for k in sorted(entries, reverse=True) if known.get(k) != entries[k]]
        errors = []
        added = 0
        attempted = 0
        for key in pending[:BATCH]:
            attempted += 1
            try:
                if key in known:
                    raise ValueError('已同步的报告摘要已改变，保留原记录')
                raw = fetch(client, key + '.json', local)
                added += store(db, raw, key, entries[key])
            except (httpx.HTTPError, OSError):
                errors.append(f'{key} 下载失败')
                if not local and len(errors) >= 3:
                    break
            except (ValueError, RecursionError) as exc:
                errors.append(f'{key} {str(exc)[:100]}')
        return dict(added=added, errors=errors, warning=warning,
                    source='local' if local else 'github',
                    remaining=max(0, len(pending)-attempted))
