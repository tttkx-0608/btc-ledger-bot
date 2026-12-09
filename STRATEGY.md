# Strategy — BTC Ledger bot

Score is final BTC x (1 - worst drawdown), so the bot is built drawdown-first:
participate in clear uptrends, in modest size, and get out fast when the trend breaks.

- Assets: ETH, SOL, RAY against BTC, 15-minute candles, each decided independently.
- Entry: buy 25% of total holdings for an asset when EMA(6) > EMA(24) and the
  8-candle momentum is at least +1%. 25% sizing caps combined exposure even if
  all three assets signal at once.
- Exit: sell 100% when EMA(6) < EMA(24) with negative momentum (trend break),
  or when the close falls 6% below the highest close since the position filled
  (trailing stop).
- Anti-whipsaw: after any sell, an 8-candle cooldown before that asset can be
  bought again. No new buys in the last 10 candles, where a 0.3% fee cannot be
  earned back.
- Deterministic: no randomness, no network, standard library only; the same
  input always gives the same decisions (the grader runs every entry twice).

Local practice-window check (own simulator, approximate fills, Dec 1-4 practice
candles): final ~1.053 BTC, worst drawdown ~1.5%, 11 filled trades, score
~1.037 BTC vs 1.000 for holding (holding is ineligible: it makes no trade).
Practice results do not count and do not predict the final window.
