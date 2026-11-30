# BTC Trend Race Bot — cbBTC/USDC on 1-minute bars

[![make.fun · btc-race-24h-20261130-0200](https://make.fun/badge/btc-race-24h-20261130-0200.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![rank](https://make.fun/badge/btc-race-24h-20261130-0200/Kopler12/kopler-btc-race-24h/rank.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
[![reward](https://make.fun/badge/btc-race-24h-20261130-0200/Kopler12/kopler-btc-race-24h/reward.svg)](https://make.fun/bounty/btc-race-24h-20261130-0200?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)

A trading bot for the [make.fun competition "Race a BTC trading bot live for 24 hours"](https://make.fun/bounty/btc-race-24h-20261130-0200): it trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by minute, on 1-minute on-chain bars from an Orca Whirlpool pool, starting with $1,000 of paper money. Orders decided on one bar fill at the next bar's open, so the bot works with a 60-second reaction lag, not as a high-frequency trader.

## Strategy

The dev window (1,440 one-minute bars, 28 Nov 21:48 UTC to 29 Nov 21:48 UTC) is a near random walk with almost no drift (+15 bps over 24 hours) but three big swings: a −190 bps slide, a +290 bps rally, and a −149 bps drop in the final hour. A round trip costs ~15 bps even at the minimum $100 size (4 bps fee + 2 bps slippage each way, plus constant-product impact against a ~$615k pool), so frequent trading and full-size trades both lose money — buy-and-hold loses $2.77 on this window. What pays is riding the sustained moves and sitting in cash through the slides.

- **Trend switch:** a hysteresis switch on the trailing 120-bar (2-hour) return. Above +50 bps the bot wants full exposure ($1,000); below −50 bps it wants cash ($0). The wide ±50 bps dead band is the whole point: 1-minute noise is ~7 bps and 120-bar returns wander tens of bps on flat days, so a narrow band whipsaws in and out and pays the round-trip cost over and over. The switch only moves on a sustained trend.
- **Slow steps:** the bot moves one $100 step per bar toward its desired exposure, so a full entry or exit takes 10 bars and a full-size order's ~16 bps of price impact is never paid at once. Sells are sized at about $110 of value so integer truncation can never drop a sell below the $1 minimum notional.
- **Default stance:** the bot starts wanting full exposure and scales in over its first 10 bars. Cash earns nothing, so waiting for a first signal would leave money on the table; the trend switch exits on its own if a sustained slide starts.

Grid search on the dev window: the whole neighbourhood of this rule is profitable — lookbacks 90 to 150 bars and dead bands ±40 to ±60 bps all score between +$0.62 and +$18.10 — so the result does not hang on one knife-edge parameter. The chosen parameters (120 bars, ±50 bps) score **+$16.86 net PnL, 36 trades, 1.18% maximum drawdown** on the dev window (verified with the kit's local grader).

## How it runs

`main.py` (Python 3.13, standard library only) speaks the `agent-fun/bars-replay/v1` protocol: it reads one JSON line per minute (hello, then one batch per bar, then done) and answers each batch with exactly one reply echoing the batch's `seq`. `vendor/makefun_bars.py` is the kit's SDK shim, vendored unchanged. The bot is fully deterministic — a pure function of the bars it has been sent plus the account the harness reports. It reads no clock, no environment and no files, and it uses no randomness.

Grade it locally with the kit:

```sh
node cli/makefun.mjs grade-local --kit <kit dir> --bot <this repo> --driver process
```

Entered on [make.fun](https://make.fun/?ref=3t08f211&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261130-0200)
