# Strategy: BTC Ledger bot

## The game, as actually scored

The bounty title says "14 assets", but the house harness (`btc-ledger/v1`)
only records three: **ETH, SOL, RAY quoted in BTC** (from make.fun's own
Solana DEX pool recordings). The final replays 288 fifteen-minute candles
(2026-12-11T12:15Z → 2026-12-14T12:00Z). The bot starts with 1 BTC, each
decision is `hold` / `buy pct` / `sell pct` with pct 20–100% of total
holdings, fills happen at the next candle's open with a 0.3% fee, and the
score is:

```
score = final_BTC x (1 - worst_drawdown)
```

A 10% drawdown costs exactly as much as 10% less final BTC — even if the
equity later recovers. So the whole strategy is built around **shallow
drawdowns first, return second**. The entry is also run twice and the two
action logs must match byte for byte, so the bot is fully deterministic:
no randomness, no clock, no network, integer ledger, float EMAs only.

## What the practice data showed (1–4 Dec 2026, BTC-quoted)

- All three alts rose against BTC (ETH +9.5%, SOL +7.1%, RAY +9.9%),
  but 15-minute candles **mean-revert**: lag-1 return autocorrelation is
  −0.13 (ETH) / −0.16 (SOL), and a candle's direction continues to the next
  candle only 43% (ETH) / 48% (SOL) of the time.
- The house momentum baseline (buy 20% on an up candle, sell 100% on a
  down candle) churned 440 trades and scored **0.6209** — it lost 21% of
  its BTC, mostly to the 0.3% fee on every round trip (0.6% per round trip
  vs ~0.3–0.5% of 15-minute noise).
- The three assets correlate 0.49–0.78 at 15 minutes: they are mostly one
  factor (alt-vs-BTC). Rotation between them adds little; the decision
  that matters is **alt exposure vs BTC**.
- The durable signal is the **slow trend**: an 8-hour trend continuing
  into the next hour held 82% of the time for ETH on the practice window.

## Rules

Per asset, on every 15-minute close:

1. **Warm-up (24h).** No trade before step 96: the EMAs need a full day
   to settle, and early chop is where most losses come from.
2. **Entry.** Buy 30% of total holdings when all of these hold:
   - 2h EMA above the 8h EMA, and the close above the 8h EMA;
   - the last 8 hours gained at least **+1.5%** (a real trend, not flat chop).
3. **Exit.** Sell 100% when the close falls back under the 8h EMA, or a
   **4% trailing stop** under the peak since entry is hit. Exits are slow
   on purpose: the fast-EMA exit used in round 1 whipsawed (buy step 139,
   sell step 140) and bled 0.6% per round trip.
4. **Drawdown guard.** If total equity falls 2% under its peak, sell
   everything and stand down 24 steps; the peak is then re-armed at the
   post-exit equity so the guard cannot latch forever while flat in BTC.
5. **Endgame.** No new buys after step 264 (last 6h); force-exit any
   holding from step 276, so no position is left to the forced closing
   sale at an arbitrary last close.
6. **Ledger.** The bot mirrors the harness exactly (integer pBTC,
   fills assumed at the next candle's open, 0.3% fee, pending-buy spend
   reserved), so it never sends a buy the replay would reject for
   insufficient BTC, and never sells a position it does not hold.

## Parameters (tuned, then frozen)

| Parameter | Value | Why |
|---|---|---|
| FAST_N / SLOW_N | 8 / 32 (2h / 8h EMAs) | Slow enough to ignore 15m noise |
| WARMUP | 96 steps (24h) | Best on all 5 test windows |
| BUY_PCT | 30% of holdings | 20% too timid, 35% adds DD without return |
| ENTRY_MIN_RET (8h) | +1.5% | 1.0% lets chop in; 2.0%+ misses trends |
| Trailing stop | 4% | 2.5% exits good trends early; 6% ≈ never binds |
| Exit | close < 8h EMA | "slow" beat "fast EMA" and "EMA reversal" |
| Drawdown guard | 2% / 24 steps | Insurance; never bound in backtests at ≥1.5% |
| LAST_BUY_STEP / EXIT_STEP | 264 / 276 | Avoids end-of-window forced-sale risk |

## Tuning history (all numbers are real backtest runs)

- **Round 0 — baselines:** hold 1.0000; house momentum 0.6209 (practice).
- **Round 1 — v1 (fast-EMA exit, buy 30%, stop 1.5%, no return filter):**
  practice 0.9698, mean over 4 windows 0.957 — too much churn (32 trades).
- **Round 2 — v2 (slow-EMA exit + 8h-return filter):** practice 1.0406,
  mean 0.9976 over 4 windows, 12 trades.
- **Round 3 — refinement:** ENTRY_MIN_RET 1.5% and WARMUP 96 clearly best;
  buy 30% / stop 4% / EMA 8-32 chosen. Final: practice **1.0460**,
  mean **1.0029** over 5 windows (min 0.9760, max 1.0460).

Full tables in BACKTEST.md. The tuning used the practice window plus four
independent Binance 72h windows (17–20, 20–23, 24–27, 27–30 Nov 2026);
parameters were chosen on mean score with worst-window as tie-break, not
on the practice window alone.

## Risks (honest)

- The final window (11–14 Dec) is unseen. If alts crash hard in the first
  24h, the bot sits out the warm-up and then only enters on a genuine
  +1.5% / 8h recovery — it should finish near 1.0, not win big.
- If the whole 72h is one smooth alt melt-up with no pullback, the bot
  captures it (buys at step 96, holds to step 276) but gives up the first
  day's move.
- RAY is the noisiest asset (15m sd 0.46% vs 0.31% ETH); its entries are
  the most likely to stop out. That is priced into the 30% sizing.
