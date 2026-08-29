# ORB Backtest Dashboard

Last run: 2026-08-29 — symbol US100, sessions covered 2026-08-27 & 2026-08-28 (Thu/Fri only, see Data limitation).

## Method note

VP-filtered `orb-backtest`/`auction-orb-scalp` logic could not be historically reconstructed (see Data limitation below). This run instead applies the sibling `orb-strategy` logic: 5m/15m/30m OR, 30m bias filter, fixed 2R stop/target, **no** Volume Profile acceptance filter, **no** grading, **no** position sizing (orb-strategy defines neither).

## Summary

Total signals logged: 1
Win rate: n/a (0 closed trades yet — 1 still open)
By grade: n/a (orb-strategy has no grading system)
Total realized $ P/L: $0.00
Total R (realized): 0

## Open positions

| id | logged_at_et | dir | entry | stop | target | R:R | status | note |
|----|---|---|---|---|---|---|---|---|
| 1 | 2026-08-27 10:25 | long | 29541.5 | 29380.2 | 29864.1 | 2.00 | open | 15m OR bullish break, valid under 30m bullish bias (set 10:25 ET same bar). Checked through all available bars (to Fri 2026-08-28 16:50 ET) — neither stop nor target hit. Last price 29460.1. |

## Last 10 closed trades

None.

## Sessions with no signal

- **2026-08-28 (Fri)**: 5m break bullish @ 09:35 and 15m break bearish @ 10:10 both occurred *before* 30m bias was set (bias turned bullish at 10:55) → both watch-only, no valid signal under the bias filter. No later break occurred post-bias.

## Data limitation (carried over from prior run)

`data_get_ohlcv` caps at 500 bars regardless of requested count, reaching back only to 2026-08-26 21:45 ET at 5m resolution. Mon 08-24–Wed 08-26 sessions have zero bar data — excluded from this backtest entirely. Volume Profile historical reconstruction remains infeasible (see prior finding: `chart_set_visible_range` ignored by profile indicator, `chart_scroll_to_date` errors, `replay_start` fails) — this is why VP-filtered logic couldn't be used and orb-strategy's fixed-2R method was substituted instead, per user instruction.
