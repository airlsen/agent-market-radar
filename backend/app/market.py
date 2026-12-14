"""Read-only exchange polling. Every metric retains its exchange and instrument."""
from __future__ import annotations

import asyncio
import json
import os
import sqlite3
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

DB = Path(os.getenv("RADAR_DB", str(Path(__file__).parents[2] / "radar.db")))
BINANCE = "https://api.binance.com"
FUTURES = "https://fapi.binance.com"
OKX = "https://www.okx.com"

# Display buckets for /api/history. "raw" returns the sampled points as collected.
INTERVALS = {"raw": None, "15m": 15 * 60 * 1000, "1h": 60 * 60 * 1000, "4h": 4 * 60 * 60 * 1000}
# Flow metrics accumulate over a bucket (net taker imbalance / volume); levels keep the last sample.
FLOW_METRICS = {"spot_delta", "spot_volume", "perp_delta"}


def connection():
    db = sqlite3.connect(DB, timeout=15)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    return db


def init_db():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with connection() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS samples (
                exchange TEXT NOT NULL, instrument TEXT NOT NULL, metric TEXT NOT NULL,
                event_ms INTEGER NOT NULL, received_ms INTEGER NOT NULL,
                value REAL NOT NULL, unit TEXT NOT NULL, source TEXT NOT NULL,
                raw TEXT NOT NULL,
                PRIMARY KEY(exchange, instrument, metric, event_ms)
            );
            CREATE INDEX IF NOT EXISTS samples_metric_time
                ON samples(metric, event_ms DESC);
            CREATE TABLE IF NOT EXISTS collection_runs (
                source TEXT PRIMARY KEY, last_attempt_ms INTEGER NOT NULL,
                last_success_ms INTEGER, error TEXT
            );
        """)


def save_rows(rows):
    received = int(time.time() * 1000)
    with connection() as db:
        db.executemany("""
            INSERT OR REPLACE INTO samples
            (exchange,instrument,metric,event_ms,received_ms,value,unit,source,raw)
            VALUES (?,?,?,?,?,?,?,?,?)
        """, [(ex, inst, metric, ts, received, float(value), unit, source,
               json.dumps(raw, ensure_ascii=False))
              for ex, inst, metric, ts, value, unit, source, raw in rows])


def record_run(source, error=None):
    now = int(time.time() * 1000)
    with connection() as db:
        db.execute("""INSERT INTO collection_runs(source,last_attempt_ms,last_success_ms,error)
            VALUES (?,?,?,?) ON CONFLICT(source) DO UPDATE SET
            last_attempt_ms=excluded.last_attempt_ms,
            last_success_ms=CASE WHEN excluded.error IS NULL THEN excluded.last_success_ms
                                 ELSE collection_runs.last_success_ms END,
            error=excluded.error""", (source, now, now if error is None else None, error))


async def fetch(client, base, path, params):
    response = await client.get(base + path, params=params)
    response.raise_for_status()
    data = response.json()
    if isinstance(data, dict) and data.get("code") not in (None, "0"):
        raise ValueError(f"Exchange error: {data.get('code')} {data.get('msg', '')}")
    return data


async def collect_binance_spot(client):
    source = "binance:spot:klines"
    data = await fetch(client, BINANCE, "/api/v3/klines",
                       {"symbol": "BTCUSDT", "interval": "5m", "limit": 288})
    rows = []
    for bar in data:
        # Ignore incomplete bars; quote volume and taker buy quote volume are USDT.
        if int(bar[6]) >= int(time.time() * 1000):
            continue
        ts, close, volume, taker_buy = int(bar[0]), float(bar[4]), float(bar[7]), float(bar[10])
        for metric, value, unit in (("price", close, "USDT/BTC"), ("spot_volume", volume, "USDT"),
                                    ("spot_delta", 2 * taker_buy - volume, "USDT")):
            rows.append(("binance", "BTCUSDT:spot", metric, ts, value, unit, source, bar))
    save_rows(rows)


async def collect_binance_perp(client):
    source = "binance:perp"
    ticker, interest, premium, ratio, bars = await asyncio.gather(
        fetch(client, FUTURES, "/fapi/v1/ticker/price", {"symbol": "BTCUSDT"}),
        fetch(client, FUTURES, "/fapi/v1/openInterest", {"symbol": "BTCUSDT"}),
        fetch(client, FUTURES, "/fapi/v1/premiumIndex", {"symbol": "BTCUSDT"}),
        fetch(client, FUTURES, "/futures/data/globalLongShortAccountRatio",
              {"symbol": "BTCUSDT", "period": "5m", "limit": 2}),
        fetch(client, FUTURES, "/fapi/v1/klines", {"symbol": "BTCUSDT", "interval": "5m", "limit": 288}),
    )
    now = int(time.time() * 1000)
    mark = float(premium["markPrice"])
    rows = [
        ("binance", "BTCUSDT:perp", "oi_usd", int(interest.get("time", now)),
         float(interest["openInterest"]) * mark, "USD-est", source, interest),
        ("binance", "BTCUSDT:perp", "funding_latest", int(premium["time"]),
         float(premium["lastFundingRate"]), "fraction", source, premium),
        ("binance", "BTCUSDT:perp", "mark_price", int(premium["time"]),
         mark, "USDT/BTC", source, premium),
        ("binance", "BTCUSDT:perp", "perp_price", int(ticker.get("time", now)),
         float(ticker["price"]), "USDT/BTC", source, ticker),
    ]
    for item in ratio:
        rows.append(("binance", "BTCUSDT:perp", "account_long_short_ratio", int(item["timestamp"]),
                     float(item["longShortRatio"]), "ratio", source, item))
    for bar in bars:
        if int(bar[6]) >= now:
            continue
        vol, buy = float(bar[7]), float(bar[10])
        rows.append(("binance", "BTCUSDT:perp", "perp_delta", int(bar[0]),
                     2 * buy - vol, "USDT", source, bar))
    save_rows(rows)


async def collect_okx(client):
    source = "okx:perp"
    oi, funding, ticker = await asyncio.gather(
        fetch(client, OKX, "/api/v5/public/open-interest", {"instType": "SWAP", "instId": "BTC-USDT-SWAP"}),
        fetch(client, OKX, "/api/v5/public/funding-rate", {"instId": "BTC-USDT-SWAP"}),
        fetch(client, OKX, "/api/v5/market/ticker", {"instId": "BTC-USDT-SWAP"}),
    )
    rows = []
    for item in oi["data"]:
        if item["instId"] == "BTC-USDT-SWAP":
            rows.append(("okx", "BTC-USDT-SWAP", "oi_usd", int(item["ts"]),
                         float(item["oiUsd"]), "USD", source, item))
    for item in funding["data"]:
        rows.append(("okx", "BTC-USDT-SWAP", "funding_estimate", int(item["ts"]),
                     float(item["fundingRate"]), "fraction", source, item))
    for item in ticker["data"]:
        rows.append(("okx", "BTC-USDT-SWAP", "perp_price", int(item["ts"]),
                     float(item["last"]), "USDT/BTC", source, item))
    save_rows(rows)


async def poll_once():
    async with httpx.AsyncClient(timeout=12, headers={"User-Agent": "btc-market-radar/0.1"}) as client:
        for source, collector in (("binance:spot:klines", collect_binance_spot),
                                  ("binance:perp", collect_binance_perp),
                                  ("okx:perp", collect_okx)):
            try:
                await collector(client)
                record_run(source)
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                record_run(source, f"{type(exc).__name__}: {str(exc)[:180]}")


async def polling_loop():
    while True:
        await poll_once()
        await asyncio.sleep(60)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    task = asyncio.create_task(polling_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass


app = FastAPI(title="BTC Market Radar", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["GET"], allow_headers=["*"])


@app.get("/api/health")
def health():
    return {"status": "ok", "database": str(DB)}


@app.get("/api/overview")
def overview():
    with connection() as db:
        latest = db.execute("""SELECT s.exchange,s.instrument,s.metric,s.event_ms,s.value,s.unit
            FROM samples s JOIN (
                SELECT exchange,instrument,metric,MAX(event_ms) AS event_ms FROM samples
                GROUP BY exchange,instrument,metric
            ) l ON s.exchange=l.exchange AND s.instrument=l.instrument
                AND s.metric=l.metric AND s.event_ms=l.event_ms""").fetchall()
        runs = db.execute("SELECT * FROM collection_runs ORDER BY source").fetchall()
    return {"metrics": [dict(row) for row in latest], "sources": [dict(row) for row in runs],
            "server_ms": int(time.time() * 1000)}


@app.get("/api/history")
def history(metric: str, exchange: str = "binance", hours: int = 24, interval: str = "raw"):
    allowed = {"price", "spot_volume", "spot_delta", "oi_usd", "funding_latest", "funding_estimate",
               "account_long_short_ratio", "perp_delta", "perp_price", "mark_price"}
    if (metric not in allowed or exchange not in {"binance", "okx"}
            or hours not in {1, 4, 24, 168} or interval not in INTERVALS):
        raise HTTPException(status_code=400, detail="Unsupported metric, exchange, window, or interval")
    since = int(time.time() * 1000) - hours * 3600 * 1000
    bucket = INTERVALS[interval]
    with connection() as db:
        if bucket is None:
            # Raw points: keep the most recent samples if the window overflows the cap.
            rows = db.execute("""SELECT event_ms,value,unit,instrument FROM samples
                WHERE metric=? AND exchange=? AND event_ms>=?
                ORDER BY event_ms DESC LIMIT 3000""", (metric, exchange, since)).fetchall()
            points = [dict(row) for row in reversed(rows)]
            aggregation = "none"
        elif metric in FLOW_METRICS:
            rows = db.execute("""SELECT (event_ms/?)*? AS bucket_ms, SUM(value) AS value, unit, instrument
                FROM samples WHERE metric=? AND exchange=? AND event_ms>=?
                GROUP BY bucket_ms, unit, instrument ORDER BY bucket_ms ASC""",
                (bucket, bucket, metric, exchange, since)).fetchall()
            points = [{"event_ms": row["bucket_ms"], "value": row["value"],
                       "unit": row["unit"], "instrument": row["instrument"]} for row in rows]
            aggregation = "sum"
        else:
            rows = db.execute("""SELECT bucket_ms, value, unit, instrument FROM (
                    SELECT (event_ms/?)*? AS bucket_ms, value, unit, instrument,
                        ROW_NUMBER() OVER (PARTITION BY (event_ms/?)*? ORDER BY event_ms DESC) AS rn
                    FROM samples WHERE metric=? AND exchange=? AND event_ms>=?
                ) WHERE rn=1 ORDER BY bucket_ms ASC""",
                (bucket, bucket, bucket, bucket, metric, exchange, since)).fetchall()
            points = [{"event_ms": row["bucket_ms"], "value": row["value"],
                       "unit": row["unit"], "instrument": row["instrument"]} for row in rows]
            aggregation = "last"
    return {"metric": metric, "exchange": exchange, "interval": interval,
            "aggregation": aggregation, "points": points}
