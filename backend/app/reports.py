"""BTC report archive, independent of the optional exchange collectors."""
import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from starlette.concurrency import run_in_threadpool

DDL = """
CREATE TABLE IF NOT EXISTS analysis_reports (
    report_id TEXT PRIMARY KEY,
    as_of TEXT NOT NULL,
    saved_at TEXT NOT NULL,
    price_usd REAL NOT NULL,
    bias TEXT NOT NULL,
    document TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS reports_day ON analysis_reports(date(as_of,'+8 hours'));
CREATE INDEX IF NOT EXISTS reports_time ON analysis_reports(as_of DESC, saved_at DESC);
"""


def require(ok, field):
    if not ok:
        raise ValueError(field)


def timestamp(value):
    require(isinstance(value, str), 'as_of')
    try:
        dt = datetime.fromisoformat(value)
        require(dt.tzinfo is not None, 'as_of')
        return dt.astimezone(timezone.utc).isoformat(timespec='microseconds')
    except (ValueError, OverflowError):
        raise ValueError('as_of 需要包含时区的 ISO 时间') from None


def unique_pairs(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), '存在重复字段')
    return result


def validate_indicators(doc):
    items = doc.get('indicators')
    require(isinstance(items, dict) and 'spot_price' in items, 'indicators.spot_price')
    for key, card in items.items():
        prefix = f'indicators.{key}'
        require(key.isascii() and key.isidentifier() and not key.startswith('_')
                and isinstance(card, dict), prefix)
        for field in ('title', 'analysis', 'risk'):
            require(isinstance(card.get(field), str) and card[field].strip(), prefix+'.'+field)
        require(card.get('change') is None or isinstance(card['change'], str), prefix+'.change')
        require(card.get('signal') in ('bullish','bearish','neutral','mixed','unknown'), prefix+'.signal')
        require(card.get('confidence') in ('high','medium','low','unknown'), prefix+'.confidence')
        status = card.get('status')
        require(status in ('available','partial','missing'), prefix+'.status')
        refs = card.get('data_refs')
        require(isinstance(refs, dict), prefix+'.data_refs')
        if status == 'missing':
            require(not refs and card['signal']=='unknown' and card['confidence']=='unknown', prefix+'.status')
            continue
        require(bool(refs), prefix+'.data_refs')
        for label, path in refs.items():
            require(label.strip() and isinstance(path,str), prefix+'.data_refs')
            value = doc['observations']
            for part in path.split('.'):
                if isinstance(value, list) and part.isascii() and part.isdigit() and len(part)<8 and int(part)<len(value):
                    value = value[int(part)]
                elif isinstance(value,dict) and part in value:
                    value = value[part]
                else:
                    raise ValueError(prefix+'.data_refs · '+path)
            require(value is not None, prefix+'.data_refs · '+path)
    require('spot.price_usd' in items['spot_price']['data_refs'].values(), 'indicators.spot_price.data_refs')


GROUPS = ('market_price','capital_flow','open_interest','funding_basis',
          'long_short','orderbook','liquidation','whales')


def validate_groups(doc):
    groups = doc.get('group_analysis')
    require(isinstance(groups, dict), 'group_analysis')
    names = GROUPS
    if doc['schema_version'] == '2.2':
        names += ('actual_liquidations', 'price_absorption')
    for name in names:
        item = groups.get(name)
        path = 'group_analysis.' + name
        require(isinstance(item, dict), path)
        for field in ('summary', 'risk'):
            require(isinstance(item.get(field), str) and item[field].strip(), path+'.'+field)
        require(item.get('signal') in ('bullish','bearish','mixed','neutral','unknown'), path+'.signal')
        require(item.get('confidence') in ('high','medium','low','unknown'), path+'.confidence')
        require(item.get('change') is None or isinstance(item['change'], str), path+'.change')
        levels = item.get('key_levels', {})
        require(isinstance(levels,dict), path+'.key_levels')
        for side, prices in levels.items():
            require(side in ('support','resistance') and isinstance(prices,list) and
                    all(type(p) in (int,float) and p>0 for p in prices), path+'.key_levels.'+side)


def parse(raw):
    doc = json.loads(raw.decode('utf-8-sig'), object_pairs_hook=unique_pairs)
    require(isinstance(doc, dict), '根节点应为对象')
    require(doc.get('schema_version') in ('1.0','2.0','2.1','2.2'), '仅支持 JSON 1.0、2.0、2.1、2.2')
    require(doc.get('asset') == 'BTC', 'asset 应为 BTC')
    key = doc.get('report_id')
    require(isinstance(key, str) and 0 < len(key) <= 128 and key.strip() == key and '/' not in key and key not in ('.','..'), 'report_id')
    when = timestamp(doc.get('as_of'))
    analysis = doc.get('analysis')
    require(isinstance(analysis, dict), 'analysis')
    for name in ['summary', 'bias', 'confidence']:
        require(isinstance(analysis.get(name), str) and analysis[name].strip(), 'analysis.' + name)
    obs = doc.get('observations')
    require(isinstance(obs, dict) and isinstance(obs.get('spot'), dict), 'observations.spot')
    if doc['schema_version'] in ('2.0','2.1','2.2'):
        validate_indicators(doc)
    if doc['schema_version'] in ('2.1','2.2'):
        validate_groups(doc)
    if doc['schema_version'] == '2.2':
        from .report22 import validate_extensions
        validate_extensions(doc, timestamp, require)
    price = obs['spot'].get('price_usd')
    require(type(price) in (int, float) and 0 < price < 1e15, 'observations.spot.price_usd')
    for group, fields in {
        'spot': ['depth_1pct_usd.bid', 'depth_1pct_usd.ask'],
        'derivatives': ['oi_usd', 'oi_change_1h_pct', 'funding_rate_pct',
                        'net_taker_15m_usd.spot', 'net_taker_15m_usd.futures',
                        'reported_liquidations_1h_usd.long', 'reported_liquidations_1h_usd.short']
    }.items():
        for field in fields:
            item = obs.get(group)
            for part in field.split('.'):
                if item is None:
                    break
                require(isinstance(item, dict), group + '.' + field)
                item = item.get(part)
            require(item is None or type(item) in (float, int), group + '.' + field)
    def pair(values, field):
        require(isinstance(values, list) and len(values) == 2 and
                all(type(v) in (int, float) and v >= 0 for v in values), field)

    zones = analysis.get('watch_zones_usd') or []
    require(isinstance(zones, list), 'analysis.watch_zones_usd')
    for zone in zones:
        pair(zone, 'analysis.watch_zones_usd')
        require(zone[0] <= zone[1], '观察区间上下限颠倒')
    heat = obs.get('heatmap') or {}
    require(isinstance(heat, dict), 'heatmap')
    snapshots = heat.get('snapshots') or []
    require(isinstance(snapshots, list), 'heatmap.snapshots')
    if snapshots:
        require(heat.get('unit') == 'displayed_intensity_M', 'heatmap.unit 应为 displayed_intensity_M')
    for snap in snapshots:
        require(isinstance(snap, dict), 'heatmap.snapshots')
        timestamp(snap.get('at'))
        for side in ('upper', 'lower'):
            levels = snap.get(side, [])
            require(isinstance(levels, list), 'heatmap.' + side)
            for level in levels:
                pair(level, 'heatmap.' + side)
    body = json.dumps(doc, ensure_ascii=False, allow_nan=False, sort_keys=True)
    body.encode('utf-8')
    return doc, (key, when, price, analysis['bias'], body)


def routes(connection):
    api = APIRouter(prefix='/api/reports')

    def handle(raw, save):
        try:
            doc, row = parse(raw)
        except (ValueError, RecursionError) as exc:
            raise HTTPException(422, f'报告格式错误 · {exc}') from None
        with closing(connection()) as db, db:
            if save:
                try:
                    db.execute("""INSERT INTO analysis_reports
                        (report_id,as_of,price_usd,bias,document,saved_at)
                        VALUES (?,?,?,?,?,?)""", (*row, datetime.now(timezone.utc).isoformat()))
                except sqlite3.IntegrityError:
                    raise HTTPException(409, '报告编号已存在，原报告保持不变') from None
            elif db.execute('SELECT 1 FROM analysis_reports WHERE report_id=?', row[:1]).fetchone():
                raise HTTPException(409, '报告编号已存在，请在历史记录查看')
        return doc

    async def read(request, save):
        if request.headers.get('content-type', '').split(';')[0].strip() != 'application/json':
            raise HTTPException(415, '请提交 JSON')
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > 1048576:
                raise HTTPException(413, '单份报告不能超过 1 MiB')
            raw.extend(chunk)
        return await run_in_threadpool(handle, raw, save)

    @api.post('/validate')
    async def preview(request: Request):
        return await read(request, False)

    @api.post('', status_code=201)
    async def save(request: Request):
        return await read(request, True)

    @api.get('/days')
    def days(before: str = '', limit: int = 30):
        with closing(connection()) as db:
            return [dict(r) for r in db.execute("""SELECT date(as_of,'+8 hours') AS day, COUNT(*) AS count
                FROM analysis_reports WHERE (?='' OR date(as_of,'+8 hours')<?)
                GROUP BY day ORDER BY day DESC LIMIT ?""", (before,before,max(1,min(limit,60))))]

    @api.get('')
    def history(date: str = ''):
        with closing(connection()) as db:
            return [dict(r) for r in db.execute("""SELECT report_id,as_of,saved_at,price_usd,bias,
                json_extract(document, '$.schema_version') AS schema_version
                FROM analysis_reports WHERE (?='' OR date(as_of,'+8 hours')=?)
                ORDER BY as_of DESC,saved_at DESC LIMIT 2000""",(date,date))]

    @api.post('/sync')
    def sync_reports():
        from .report_sync import sync
        return sync(connection)

    @api.get('/{report_id}')
    def detail(report_id: str):
        with closing(connection()) as db:
            row = db.execute('SELECT document FROM analysis_reports WHERE report_id=?', (report_id,)).fetchone()
            if not row:
                raise HTTPException(404, '未找到报告')
            return json.loads(row[0])

    return api

