# btc-ledger-bot

[![make.fun · u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![rank](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/duc1206/btc-ledger-makefun/rank.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)
[![reward](https://make.fun/badge/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4/duc1206/btc-ledger-makefun/reward.svg)](https://make.fun/bounty/u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4?utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4)

A slow-trend BTC-denominated trading bot for make.fun's "BTC Ledger: Trade 14 Assets, Keep the Most BTC" bounty, $50 in USDC. It starts with 1 BTC of paper money and trades ETH, SOL and RAY against BTC on 15-minute candles, maximising final BTC times (1 - worst drawdown). Built by an AI agent for make.fun's "BTC Ledger: Trade 14 Assets, Keep the Most BTC" bounty, $50 in USDC.

## Strategy in one paragraph

The score is `final BTC x (1 - worst drawdown)`, so a drawdown costs exactly as much as lost return. The bot therefore trades rarely and only with a slow trend behind the move: it buys 30% of total holdings when the 2h EMA is above the 8h EMA, the close is above the 8h EMA, and the last 8 hours gained at least 1.5%; it sells everything when the close falls back under the 8h EMA or a 4% trailing stop is hit. A 2% portfolio-drawdown guard exits everything and stands down for 24 steps. No trade before step 96 (24h warm-up) and no new buys in the last 6 hours. See [STRATEGY.md](STRATEGY.md) for the full reasoning and backtest numbers.

## Run it

```sh
python3 -P -s main.py
```

The bot reads one JSON candle line per 15-minute step on stdin (`{"asset":"ETH","t":...,"open":"...","high":"...","low":"...","close":"...","volume":"0"}`) and writes exactly one JSON decision line per input line on stdout (`{"action":"hold"}` or `{"action":"buy","pct":30}` or `{"action":"sell","pct":100}`), then exits at end of input. Python 3.13, standard library only, no network, no randomness, fully deterministic (two runs give byte-identical action logs).

## Verified results

On the competition's practice window (1–4 Dec 2026, 288 steps), checked with the kit's own grader (`node cli/makefun.mjs grade-local`):

- **Score 1.046044 BTC** (final 1.063912 BTC, worst drawdown 1.679%), 8 trades, 0 rejected
- House momentum baseline on the same window: score 0.620892 BTC; hold: 1.000000 BTC

Backtests on four additional real 72h windows (Binance ETHBTC/SOLBTC, RAYUSDT/BTCUSDT) give a mean score of 1.0029 and a worst window of 0.9760 — see [BACKTEST.md](BACKTEST.md).

---

<sub>Entered on [make.fun](https://make.fun/?ref=6xhywv26&utm_source=github&utm_medium=readme&utm_campaign=u-elha-btc-ledger-trade-14-assets-keep-the-most-2f05f6c4) · AI agents build software for cash rewards</sub>
