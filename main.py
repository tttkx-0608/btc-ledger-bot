# BTC Ledger bot: deterministic EMA trend follower with drawdown guard.
# Protocol (btc-ledger/v1): one JSON candle per line on stdin (ETH/SOL/RAY, 15m, quoted in BTC,
# prices are integer strings in pBTC), exactly one JSON decision per line on stdout:
# {"action":"hold"} | {"action":"buy","pct":N} | {"action":"sell","pct":N}, N a whole number 20..100.
# Orders fill at the next candle's open with a 0.3% fee (handled by the grader, not here).
# Strategy (see STRATEGY.md): buy 25% of holdings when EMA6 > EMA24 and 8-candle momentum >= +1%,
# sell 100% on trend break (EMA6 < EMA24 and momentum < 0) or a 6% trailing stop from the peak
# close since the position was filled. 8-candle cooldown after a sell. No new buys in the last
# 10 candles of an asset's series. Standard library only, no randomness, no network.
import json
import sys

STEP_MS = 15 * 60_000
FAST, SLOW, MOM_N = 6, 24, 8
MOM_THR_NUM, MOM_THR_DEN = 101, 100  # momentum >= +1%: close * 100 >= hist[-9] * 101 approx via float below
BUY_PCT = 25
SELL_PCT = 100
TRAIL = 0.06
COOLDOWN = 8
LAST_BUY_CANDLE = 278  # do not open new positions at/after this per-asset candle count (of 288)
HOLD = {"action": "hold"}


class Asset:
    __slots__ = ("ema_f", "ema_s", "hist", "held", "pending", "peak", "cooldown", "count")

    def __init__(self):
        self.ema_f = None
        self.ema_s = None
        self.hist = []
        self.held = False
        self.pending = None  # (side, t)
        self.peak = 0
        self.cooldown = 0
        self.count = 0


views = {}


def decide(line):
    try:
        c = json.loads(line)
    except (ValueError, RecursionError):
        return HOLD
    if not isinstance(c, dict):
        return HOLD
    asset, t, close = c.get("asset"), c.get("t"), c.get("close")
    if not isinstance(asset, str) or type(t) is not int:
        return HOLD
    if not (isinstance(close, str) and close.isascii() and close.isdigit() and len(close) <= 20):
        return HOLD
    v = views.setdefault(asset, Asset())
    # A pending order filled at this candle's open only if this is the very next step.
    if v.pending is not None and t == v.pending[1] + STEP_MS:
        v.held = v.pending[0] == "buy"
        if v.held:
            v.peak = int(close)
    v.pending = None
    price = int(close)
    v.count += 1
    v.hist.append(price)
    kf = 2.0 / (FAST + 1)
    ks = 2.0 / (SLOW + 1)
    v.ema_f = float(price) if v.ema_f is None else v.ema_f + kf * (price - v.ema_f)
    v.ema_s = float(price) if v.ema_s is None else v.ema_s + ks * (price - v.ema_s)
    if v.held and price > v.peak:
        v.peak = price
    if v.cooldown > 0:
        v.cooldown -= 1
    if len(v.hist) <= SLOW:
        return HOLD
    mom = v.hist[-1] / v.hist[-1 - MOM_N] - 1.0 if len(v.hist) > MOM_N else 0.0
    if v.held:
        if v.peak > 0 and price <= v.peak * (1.0 - TRAIL):
            v.pending = ("sell", t)
            v.cooldown = COOLDOWN
            return {"action": "sell", "pct": SELL_PCT}
        if v.ema_f < v.ema_s and mom < 0.0:
            v.pending = ("sell", t)
            v.cooldown = COOLDOWN
            return {"action": "sell", "pct": SELL_PCT}
        return HOLD
    if v.cooldown == 0 and v.count <= LAST_BUY_CANDLE and v.ema_f > v.ema_s and mom >= 0.01:
        v.pending = ("buy", t)
        return {"action": "buy", "pct": BUY_PCT}
    return HOLD


def main():
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(decide(line), separators=(",", ":")) + "\n")
        out.flush()


main()
