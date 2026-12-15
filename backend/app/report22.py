"""Optional, venue-scoped observations for manually imported BTC reports."""
from datetime import datetime

WINDOWS = ('5m', '15m', '30m', '1h', '4h', '24h')
MARKETS = ('spot', 'futures')
REGIME = ('state', 'trend', 'demand', 'leverage', 'support', 'liquidation', 'reversal')
# Suffix ? means optional. All series use the closing timestamp of completed bars.
FIELDS = {
    'oi_by_exchange': 'oi_usd:+ oi_btc:+',
    'oi_price_alignment': 'window:w price_pct:n oi_pct:n change_usd:n change_btc?:n btc_pct?:n reading?:s',
    'cvd_series': 'price:+ spot_buy:u spot_sell:u futures_buy:u futures_sell:u',
    'cvd_divergence': 'window:w reading:s',
    'liquidation_series': 'long:u short:u price:+ oi_usd:+',
    'funding_history_stats': 'interval_hours:+ settled_pct:n settled_at:t predicted_pct?:n next_at?:t p7?:p p30?:p streak_hours?:n',
    'basis_structure': 'perp_pct:n quarterly_annual_pct?:n expiry?:t',
    'depth_levels': 'market:m distance_pct:+ bid:u ask:u',
    'wall_changes': 'market:m side:b price:+ previous_usd:u current_usd:u age_min?:u',
    'price_absorption': 'market:m window:w price:+ buy_usd:u sell_usd:u reaction:s reading:s',
}


def validate_extensions(doc, timestamp, require):
    end = timestamp(doc['as_of'])
    obs = doc['observations']
    regime = doc['analysis'].get('market_regime', {})
    require(isinstance(regime, dict), 'analysis.market_regime')
    for key, value in regime.items():
        require(key in REGIME and isinstance(value, str) and value.strip(), 'analysis.market_regime.' + key)

    def check(value, kind, path):
        if kind == 's':
            require(isinstance(value, str) and value.strip(), path)
        elif kind == 't':
            try:
                timestamp(value)
            except ValueError:
                raise ValueError(path) from None
        elif kind in ('w', 'm', 'b'):
            require(value in {'w': WINDOWS, 'm': MARKETS, 'b': ('bid', 'ask')}[kind], path)
        else:
            require(type(value) in (float, int), path)
            if kind == '+':
                require(value > 0, path)
            if kind in ('u', 'p'):
                require(value >= 0 and (kind != 'p' or value <= 100), path)

    for name, spec in FIELDS.items():
        rows = obs.get(name, [])
        require(isinstance(rows, list), 'observations.' + name)
        last = {}
        series = name.endswith('_series')
        fields = 'venue:s at:t ' + spec + (' interval_min:+' if series else '')
        for i, row in enumerate(rows):
            path = f'observations.{name}[{i}]'
            require(isinstance(row, dict), path)
            for field in fields.split():
                key, kind = field.split(':')
                if key.endswith('?') and key[:-1] not in row:
                    continue
                key = key.rstrip('?')
                check(row.get(key), kind, path + '.' + key)
            at = timestamp(row['at'])
            require(at <= end, path + '.at 晚于报告时间')
            venue = row['venue']
            if series:
                current = datetime.fromisoformat(at)
                step = row['interval_min']
                require(type(step) is int, path + '.interval_min')
                if venue in last:
                    previous, interval = last[venue]
                    require(step == interval and (current-previous).total_seconds() == step*60,
                            path + ' 周期必须连续且不重叠')
                last[venue] = current, step
            if name == 'funding_history_stats':
                require(timestamp(row['settled_at']) <= at, path + '.settled_at')
                if 'next_at' in row:
                    require(timestamp(row['next_at']) > at, path + '.next_at')
            if name == 'basis_structure' and 'quarterly_annual_pct' in row:
                require('expiry' in row and timestamp(row['expiry']) > at, path + '.expiry')

    d = obs.get('derivatives', {})
    require(isinstance(d, dict), 'derivatives')
    for w in WINDOWS:
        amounts = d.get('reported_liquidations_' + w + '_usd')
        if amounts is not None:
            require(isinstance(amounts, dict), 'reported_liquidations_' + w)
            for side in ('long', 'short'):
                if side in amounts:
                    check(amounts[side], 'u', w + '.' + side)
