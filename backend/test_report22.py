"""Synthetic data only. Do not treat the fixture as a market observation."""
import json
import unittest
from datetime import datetime, timedelta, timezone
from app.reports import parse, GROUPS


def fixture():
    end = datetime(2026, 1, 1, tzinfo=timezone.utc)
    def at(minutes):
        return (end + timedelta(minutes=minutes)).isoformat()

    def row(**values):
        return dict(venue='Demo', at=at(0), **values)

    def bars(**values):
        return [dict(row(price=100+i, interval_min=5, **values), at=at(i*5))
                for i in range(-14, 1)]

    observations = dict(
        spot={'price_usd': 100, 'depth_1pct_usd': {'bid': 10, 'ask': 15}},
        derivatives={'exchanges': {'Demo': {'accounts': 1}},
                     'reported_liquidations_5m_usd': {'long': 0, 'short': 0}},
        oi_by_exchange=[row(oi_usd=200, oi_btc=2)],
        oi_price_alignment=[row(window='5m', price_pct=2, oi_pct=1,
                                change_usd=2, change_btc=-0.02, btc_pct=-1)],
        cvd_series=bars(spot_buy=2, spot_sell=1, futures_buy=3, futures_sell=4),
        cvd_divergence=[row(window='5m', reading='模拟背离')],
        liquidation_series=bars(long=10, short=20, oi_usd=200),
        funding_history_stats=[row(interval_hours=8, settled_pct=0, settled_at=at(-60),
                                   next_at=at(420), predicted_pct=-0.01, p7=5, p30=0, streak_hours=0)],
        basis_structure=[row(perp_pct=0, quarterly_annual_pct=4, expiry=at(14400))],
        depth_levels=[row(market='futures', distance_pct=0.5, bid=0, ask=0)],
        wall_changes=[row(market='futures', side='bid', price=99, previous_usd=20, current_usd=0)],
        price_absorption=[row(market='spot', window='5m', price=99, buy_usd=2,
                              sell_usd=8, reaction='模拟横盘', reading='待确认')],
        heatmap=dict(unit='displayed_intensity_M', window='24h', snapshots=[
            dict(at=at(-10), upper=[[101, 1]], lower=[[98, 3]]),
            dict(at=at(0), upper=[[101, 2]], lower=[[99, 3]])]),
        wallet_activity=dict(events=[dict(venue='Demo', event_at=at(0), market='BTC', event='模拟')]))
    group = dict(summary='模拟数据', risk='仅测试', signal='unknown', confidence='unknown')
    card = dict(title='价格', status='available', signal='neutral', confidence='low',
                analysis='模拟', risk='仅测试', data_refs={'USD': 'spot.price_usd'})
    return dict(schema_version='2.2', asset='BTC', report_id='synthetic-22', as_of=at(0),
                analysis=dict(summary='仅测试', bias='neutral', confidence='low',
                              market_regime={'state': '模拟状态', 'support': '模拟支撑'}),
                group_analysis={k: group.copy() for k in (*GROUPS, 'actual_liquidations', 'price_absorption')},
                indicators={'spot_price': card}, observations=observations)


class Report22(unittest.TestCase):
    def test_full_and_sparse(self):
        doc = fixture()
        for obs in [doc['observations'], {'spot': {'price_usd': 1}}]:
            doc['observations'] = obs
            self.assertEqual(parse(json.dumps(doc).encode())[0], doc)

    def test_reject_invalid_observations(self):
        for name, patch in [
            ('cvd_series', dict(at=fixture()['as_of'])), ('cvd_series', dict(interval_min=15)),
            ('cvd_series', dict(spot_sell=-1)), ('liquidation_series', dict(short=True)),
            ('funding_history_stats', dict(p30=101)), ('basis_structure', dict(expiry='bad')),
            ('depth_levels', dict(distance_pct=0)), ('price_absorption', dict(window='3h')),
            ('wall_changes', dict(current_usd=-1)), ('oi_by_exchange', dict(oi_btc='2'))]:
            doc = fixture()
            doc['observations'][name][0].update(patch)
            with self.subTest(name=name, patch=patch), self.assertRaisesRegex(ValueError, name):
                parse(json.dumps(doc).encode())

    def test_required_group(self):
        doc = fixture()
        del doc['group_analysis']['actual_liquidations']
        with self.assertRaisesRegex(ValueError, 'actual_liquidations'):
            parse(json.dumps(doc).encode())
