"""BTC trend bot for make.fun: trades cbBTC/USDC on 1-minute on-chain bars.

Strategy (designed and grid-searched on the kit's dev window: 1440 one-minute
bars of CBBTC, 28 Nov 21:48 UTC to 29 Nov 21:48 UTC).

The dev window is a near random walk with almost no drift (+15 bps over 24h)
but three big swings: a -190 bps slide, a +290 bps rally, and a -149 bps drop
in the final hour. A round trip costs ~15 bps even at the minimum $100 size
(4 bps fee + 2 bps slippage each way, plus constant-product impact against a
~$615k pool), so frequent trading and full-size trades both lose money, and
buy-and-hold loses $2.77 on this window. What pays is riding the sustained
moves and sitting in cash through the slides.

  * Trend switch: a hysteresis switch on the trailing 120-bar (2-hour) return.
    Above +50 bps the bot wants full exposure ($1,000); below -50 bps it wants
    cash ($0). The wide +/-50 bps dead band is the whole point: 1-minute noise
    is ~7 bps and 120-bar returns wander tens of bps on flat days, so a narrow
    band whipsaws in and out and pays the round-trip cost over and over. The
    switch only moves on a sustained trend.
  * Slow steps: the bot moves one $100 step per bar toward its desired
    exposure, so a full entry or exit takes 10 bars and a full-size order's
    ~16 bps of price impact is never paid at once. Sells are sized at about
    $110 of value so integer truncation can never drop a sell below the $1
    minimum notional.
  * Default stance: the bot starts wanting full exposure and scales in over
    its first 10 bars. Cash earns nothing and the window's drift is positive
    on balance, so waiting for a first signal would leave money on the table;
    the trend switch exits on its own if a sustained slide starts.

Grid search on the dev window (verified against the official local grader):
the whole neighbourhood of this rule is profitable -- lookbacks 90 to 150
bars and dead bands +/-40 to +/-60 bps all score between +$0.62 and +$18.10
-- so the result does not hang on one knife-edge parameter. The chosen
parameters (120 bars, +/-50 bps) score +$16.86 net PnL, 36 trades, 1.18%
maximum drawdown on the dev window.

The bot is fully deterministic: it is a pure function of the bars it has been
sent plus the account the harness reports. It reads no clock, no environment
and no files, and it uses no randomness. It answers every batch with exactly
one reply echoing the batch's seq, sends no orders on warm-up batches, and
copes with a missing bar by simply not appending to its history that batch.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# --- strategy parameters (chosen by grid search on the dev window) ---
STEP_USDC = 100            # one position step, in USDC
LO_USDC = 0                # desired exposure in a downtrend: all cash
HI_USDC = 1000             # desired exposure in an uptrend: fully invested
LOOKBACK_BARS = 120        # bars for the trend signal (2 hours)
BUY_THRESHOLD_BPS = -50    # 120-bar return at or below this -> want cash
SELL_THRESHOLD_BPS = 50    # 120-bar return at or above this -> want full
MAX_SLIPPAGE_BPS = 200     # per-order slippage cap vs the latest close
SELL_TARGET_USDC = 110     # size sells for ~$110 of value (never under $1)

BPS = 10_000


def _return_bps(closes, lookback):
    """Trailing return over `lookback` bars in bps, or None if not enough bars."""
    if len(closes) <= lookback:
        return None
    return closes[-1] * BPS // closes[-1 - lookback] - BPS


class TrendBot:
    """Holds the bar history and the hysteresis state."""

    def __init__(self):
        self.closes = []          # CBBTC closes, in price units, in order
        self.want_high = True     # hysteresis state: True -> HI, False -> LO

    def on_batch(self, state, batch):
        # Record this batch's bar, if the symbol is present at all.
        for bar in batch["bars"]:
            if bar["symbol"] == SYMBOL:
                self.closes.append(int(bar["c"]))
        if state.warming_up:
            return []
        close = state.close(SYMBOL)
        if close is None or not self.closes:
            return []

        # --- hysteresis on the 120-bar return ---
        trend = _return_bps(self.closes, LOOKBACK_BARS)
        if trend is not None:
            if trend >= SELL_THRESHOLD_BPS:
                self.want_high = True
            elif trend <= BUY_THRESHOLD_BPS:
                self.want_high = False
        desired = HI_USDC if self.want_high else LO_USDC

        # --- move one $100 step toward the desired exposure ---
        held = state.positions.get(SYMBOL)
        held_value = state.value(SYMBOL, held.qty) if held else 0
        desired_units = desired * 1_000_000
        diff = desired_units - held_value
        if diff >= STEP_USDC * 1_000_000 and state.cash >= STEP_USDC * 1_000_000:
            return [{
                "side": "buy",
                "symbol": SYMBOL,
                "notional_quote_units": STEP_USDC * 1_000_000,
                "max_slippage_bps": MAX_SLIPPAGE_BPS,
            }]
        if diff <= -STEP_USDC * 1_000_000 and held is not None and held.qty > 0:
            # Sell about $110 of value at the latest close; the headroom
            # over the $1 minimum keeps integer truncation from ever
            # breaching the minimum notional, and selling the whole
            # position is exempt.
            quote_scale = state.hello["capital"]["quote_scale"]
            spec = state.symbols[SYMBOL]
            qty = (
                SELL_TARGET_USDC * 1_000_000
                * 10 ** (spec["qty_scale"] + spec["price_scale"])
                // (close * 10 ** quote_scale)
            )
            if qty > held.qty:
                qty = held.qty
            if qty > 0:
                return [{
                    "side": "sell",
                    "symbol": SYMBOL,
                    "qty": qty,
                    "max_slippage_bps": MAX_SLIPPAGE_BPS,
                }]
        return []


def main():
    bot = TrendBot()
    makefun_bars.run(bot.on_batch)


if __name__ == "__main__":
    main()
