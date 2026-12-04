#!/usr/bin/env python3
"""BTC Ledger bot (make.fun btc-ledger/v1) — slow-trend follower, BTC-denominated.

Strategy (see STRATEGY.md for the full reasoning):
  * The score is final_BTC x (1 - worst_drawdown), so drawdown is as costly
    as lost return. Trade rarely, only with a slow trend behind the move,
    keep most of the book in BTC, and cut losers fast.
  * Per asset (ETH, SOL, RAY quoted in BTC) keep 2h and 8h EMAs of the
    15-minute closes. Buy 30% of total holdings when the fast EMA is above
    the slow EMA, the close is above the slow EMA, and the last 8 hours
    gained at least 1.5% (a real trend, not flat chop); sell 100% when
    the close falls back under the slow EMA or a trailing stop (4% under
    the peak since entry) is hit. No trade before step 96 (24h warm-up):
    the EMAs need a full day to settle.
  * Portfolio drawdown guard: if equity falls 2% under its peak, sell
    everything and stand down for 24 steps.
  * No new buys in the last 6 hours (fills + the forced closing sale would
    eat any edge); positions are exited by step 276 at the latest.
  * Fully deterministic: integer ledger mirroring the harness, float EMAs
    only (same inputs give the same answers), no randomness, no network,
    no clock, no environment dependence. One decision line per candle line.

Protocol: stdin = one JSON candle line per 15m step, in ETH/SOL/RAY order;
stdout = exactly one JSON decision line per input line.
Run: python3 -P -s main.py
"""
import json
import os
import sys

STEP_MS = 900_000
START_PBTC = 1_000_000_000_000
FEE_NUM = 9970  # keep 99.7% after the 0.3% fee
QTY = 10 ** 12
ASSETS = ("ETH", "SOL", "RAY")


def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _env_float(name, default):
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


# ---- Strategy parameters (defaults = the tuned configuration) ----
FAST_N = _env_int("BOT_FAST_N", 8)          # 2h EMA
SLOW_N = _env_int("BOT_SLOW_N", 32)          # 8h EMA
WARMUP = _env_int("BOT_WARMUP", 96)          # steps before first trade (24h)
BUY_PCT = _env_int("BOT_BUY_PCT", 30)        # % of total holdings per entry
STOP_PCT = _env_float("BOT_STOP_PCT", 4.0)   # trailing stop under entry peak, %
DD_GUARD = _env_float("BOT_DD_GUARD", 2.0)   # equity drawdown that triggers panic, %
COOLDOWN = _env_int("BOT_COOLDOWN", 32)      # steps after an exit before re-entry
PANIC_COOLDOWN = _env_int("BOT_PANIC_COOLDOWN", 24)
LAST_BUY_STEP = _env_int("BOT_LAST_BUY_STEP", 264)  # no new buys after this step
EXIT_STEP = _env_int("BOT_EXIT_STEP", 276)    # force-exit holdings from here
# Exit rule: "slow" = close under the slow EMA; "reversal" = fast EMA under
# slow EMA; "fast" = close under the fast EMA (v1, whipsaws in chop).
EXIT_MODE = os.environ.get("BOT_EXIT_MODE", "slow")
# Minimum 32-step (8h) return, in %, required to enter a trend.
ENTRY_MIN_RET = _env_float("BOT_ENTRY_MIN_RET", 1.5)
RET_LOOKBACK = _env_int("BOT_RET_LOOKBACK", 32)


def value(qty, price):
    return qty * price // QTY


class AssetState:
    __slots__ = ("closes", "ema_fast", "ema_slow", "held", "pending",
                 "peak_since_entry", "cooldown_until")

    def __init__(self):
        self.closes = []
        self.ema_fast = None
        self.ema_slow = None
        self.held = False
        self.pending = None  # (side, t, amount) amount: buy spend / sell qty
        self.peak_since_entry = 0
        self.cooldown_until = -1


class Bot:
    def __init__(self):
        self.balance = START_PBTC
        self.pos = {a: 0 for a in ASSETS}
        self.latest = {}
        self.views = {a: AssetState() for a in ASSETS}
        self.step = -1
        self.last_t = None
        self.peak_equity = START_PBTC
        self.panic_until = -1

    def total_holdings(self):
        e = self.balance
        for a in ASSETS:
            q = self.pos[a]
            if q and a in self.latest:
                e += value(q, self.latest[a])
        return e

    def pending_buy_spend(self):
        s = 0
        for a in ASSETS:
            p = self.views[a].pending
            if p is not None and p[0] == "buy":
                s += p[2]
        return s

    def settle_pending(self, asset, t, open_price):
        """Apply (or drop) the pending order for `asset` at this line's open.
        Mirrors the harness: an order fills only at the very next step."""
        v = self.views[asset]
        p = v.pending
        if p is None:
            return
        side, pt, amount = p
        v.pending = None
        if t != pt + STEP_MS:
            return  # no candle at the next step (or later): rejected
        if side == "buy":
            qty = (amount * FEE_NUM // 10000) * QTY // open_price
            if qty <= 0:
                return
            self.balance -= amount
            self.pos[asset] += qty
            v.held = True
            v.peak_since_entry = self.latest.get(asset, open_price)
        else:
            qty = min(amount, self.pos[asset])
            if qty <= 0:
                return
            proceeds = value(qty, open_price) * FEE_NUM // 10000
            self.pos[asset] -= qty
            self.balance += proceeds
            v.held = False

    def decide(self, line):
        try:
            c = json.loads(line)
        except ValueError:
            return {"action": "hold"}
        if not isinstance(c, dict):
            return {"action": "hold"}
        asset = c.get("asset")
        t = c.get("t")
        open_s, close_s = c.get("open"), c.get("close")
        if asset not in self.views or type(t) is not int:
            return {"action": "hold"}
        if not (isinstance(open_s, str) and open_s.isdigit()
                and isinstance(close_s, str) and close_s.isdigit()):
            return {"action": "hold"}
        open_price, close = int(open_s), int(close_s)
        if self.last_t is None or t != self.last_t:
            self.step += 1
            self.last_t = t
        v = self.views[asset]
        # 1) Settle any pending order for this asset at this candle's open.
        self.settle_pending(asset, t, open_price)
        self.latest[asset] = close
        # 2) Update trend indicators.
        af = 2.0 / (FAST_N + 1)
        asl = 2.0 / (SLOW_N + 1)
        v.ema_fast = close if v.ema_fast is None else af * close + (1 - af) * v.ema_fast
        v.ema_slow = close if v.ema_slow is None else asl * close + (1 - asl) * v.ema_slow
        v.closes.append(close)
        # 3) Portfolio equity / drawdown guard. A breach exits everything
        # and stands down for PANIC_COOLDOWN steps; the peak is then
        # re-armed at the post-exit equity, so the guard cannot latch
        # forever while the book sits flat in BTC.
        equity = self.total_holdings()
        if self.step >= self.panic_until and equity > self.peak_equity:
            self.peak_equity = equity
        if (self.step >= self.panic_until
                and equity < self.peak_equity * (1.0 - DD_GUARD / 100.0)):
            self.panic_until = self.step + PANIC_COOLDOWN
            self.peak_equity = equity
        panic = self.step < self.panic_until
        # 4) Exit logic for a held position.
        if v.held:
            if close > v.peak_since_entry:
                v.peak_since_entry = close
            stop = v.peak_since_entry * (1.0 - STOP_PCT / 100.0)
            if EXIT_MODE == "slow":
                trend_broken = close < v.ema_slow
            elif EXIT_MODE == "reversal":
                trend_broken = v.ema_fast < v.ema_slow
            else:  # "fast"
                trend_broken = close < v.ema_fast
            if panic or self.step >= EXIT_STEP or trend_broken or close < stop:
                v.pending = ("sell", t, self.pos[asset])
                v.cooldown_until = self.step + COOLDOWN
                return {"action": "sell", "pct": 100}
            return {"action": "hold"}
        # 5) Entry logic: slow uptrend confirmed by a real 8h gain, so flat
        # chop (where EMAs cross back and forth) does not trigger entries.
        ret = 0.0
        if len(v.closes) > RET_LOOKBACK:
            old = v.closes[-1 - RET_LOOKBACK]
            ret = (close / old - 1.0) * 100.0
        if (self.step >= WARMUP and self.step <= LAST_BUY_STEP
                and self.step >= v.cooldown_until and not panic
                and v.ema_fast > v.ema_slow and close > v.ema_slow
                and ret >= ENTRY_MIN_RET):
            spend = equity * BUY_PCT // 100
            if spend > self.balance - self.pending_buy_spend():
                return {"action": "hold"}
            v.pending = ("buy", t, spend)
            return {"action": "buy", "pct": BUY_PCT}
        return {"action": "hold"}


def main():
    bot = Bot()
    src = sys.stdin.buffer
    out = sys.stdout
    while True:
        raw = src.readline()
        if not raw:
            return
        line = raw.decode("utf-8", errors="replace").rstrip("\r\n")
        out.write(json.dumps(bot.decide(line), separators=(",", ":")) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
