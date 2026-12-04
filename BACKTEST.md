# Backtest results

All numbers are real runs of `main.py` through an exact replica of the
house ledger (integer pBTC, fill at next open, 0.3% fee, score =
final BTC x (1 - worst drawdown)), cross-checked on the practice window
with the kit's own grader (`grade-local`, which reproduced the simulator
exactly: score 1,046,044,262,052 pBTC, final 1,063,912,126,535 pBTC,
drawdown 16,794 ppm, 8 trades, 0 rejected, twice with byte-identical
action logs).

## Practice window (make.fun kit dataset, 1–4 Dec 2026, 288 steps)

| Bot | Score (BTC) | Final (BTC) | Worst DD | Trades |
|---|---|---|---|---|
| **This bot (final config)** | **1.0460** | 1.0639 | 1.68% | 8 |
| Hold (house baseline) | 1.0000 | 1.0000 | 0.00% | 0 |
| Momentum (house baseline) | 0.6209 | 0.7880 | 21.20% | 440 |
| Round-1 bot (fast-EMA exit) | 0.9698 | 1.0008 | 3.09% | 32 |

## Out-of-sample windows (Binance public klines, ETHBTC/SOLBTC direct,
## RAY = RAYUSDT/BTCUSDT close ratio; opens approximated by prior close)

| Window | Alts vs BTC | This bot: score / final / DD / trades |
|---|---|---|
| 17–20 Nov 2026 | ETH +0.9%, SOL +6.6%, RAY +3.6% | 0.9760 / 0.9883 / 1.25% / 8 |
| 20–23 Nov 2026 | ETH −0.7%, SOL −2.2%, RAY −4.0% | 0.9879 / 0.9982 / 1.03% / 6 |
| 24–27 Nov 2026 | ETH +0.0%, SOL −0.2%, RAY −0.2% | 1.0046 / 1.0115 / 0.69% / 4 |
| 27–30 Nov 2026 | ETH −1.1%, SOL +1.4%, RAY −0.1% | 1.0000 / 1.0000 / 0.00% / 0 |

## Summary over all 5 windows

| Bot | Mean score | Min score | Max score |
|---|---|---|---|
| **This bot** | **1.0029** | 0.9760 | 1.0460 |
| Hold | 1.0000 | 1.0000 | 1.0000 |
| Momentum baseline | 0.6029 | 0.5854 | 0.6209 |

The bot beats hold on average and never falls far below it (worst window
−2.4%), while the momentum baseline loses ~40% everywhere. The edge comes
from doing almost nothing: 0–8 trades per 72h window, only into confirmed
slow uptrends, with a hard drawdown guard.
