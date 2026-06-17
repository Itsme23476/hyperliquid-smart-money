---
name: hyperliquid-smart-money
description: Analyzes what the best and worst traders on Hyperliquid are doing right now. Fetches the public leaderboard, pulls each top wallet's open positions (entry price, leverage, unrealized PnL), aggregates net long/short exposure per coin into a smart-money sentiment read, and cross-references top winners against top losers to surface every coin where the profitable and losing crowds are on opposite sides. Use when the user asks to "analyze Hyperliquid", "what is smart money doing", "track top crypto traders", "find what profitable wallets are trading", "Hyperliquid leaderboard", "crypto whale positions", "net long short exposure", or "winners vs losers positioning". Stdlib-only Python, no API key required.
---

# Hyperliquid Smart Money

Reveal what Hyperliquid's most profitable and least profitable traders are positioned in — and where they disagree — using only Hyperliquid's public endpoints. No API key, no dependencies beyond Python 3.9+.

## Quick Start

Run the whole workflow with one command:

```bash
python3 scripts/run_all.py
```

That ranks wallets by all-time PnL, pulls positions, prints a smart-money sentiment summary, and shows the coins where winners and losers are on opposite sides. Common variations:

```bash
python3 scripts/run_all.py -m roi          # rank by % return instead of $ profit
python3 scripts/run_all.py -w month        # use the 30-day window
python3 scripts/run_all.py -t 50 -g 10     # smaller scan: 50 wallets, 10/group
python3 scripts/run_all.py -o ./output     # write JSON files into ./output
```

The run takes ~1–2 minutes (it deliberately delays between API calls). It writes `top_wallets.txt`, `positions.json`, `sentiment.json`, and `winners_vs_losers.json`.

## What It Does

1. **Leaderboard** — `GET https://stats-data.hyperliquid.xyz/Mainnet/leaderboard` returns ~40k accounts with PnL/ROI over day/week/month/allTime windows. Wallets are ranked by the chosen metric and window.
2. **Positions** — for each wallet, `POST https://api.hyperliquid.xyz/info` with `{"type":"clearinghouseState","user":<addr>}` returns open positions. Captures coin, side, size, entry price, leverage, unrealized PnL, liquidation price.
3. **Sentiment** — sums long vs. short notional per coin across the wallets, producing net exposure and a one-line market-wide read.
4. **Winners vs. Losers** — ranks the top N winners and top N losers, then reports every coin where the two groups hold opposite net sides (the winners' side is the smart-money lean).

## Running Individual Steps

Each script is independently usable and they chain together:

```bash
python3 scripts/hyperliquid_leaderboard.py -m roi -o top.txt   # rank -> file
python3 scripts/hyperliquid_positions.py -i top.txt -o pos.json # positions
python3 scripts/hyperliquid_sentiment.py -i pos.json            # per-coin exposure
python3 scripts/hyperliquid_winners_vs_losers.py                # cross-reference
```

All scripts accept `-h` for full flag help. Key flags: `-m/--metric pnl|roi`, `-w/--window day|week|month|allTime`, `-n/--limit`, `-d/--delay` (rate-limit spacing, default 0.5s), `--retries`.

## Interpreting Results — Important Caveats

State these when reporting findings; they materially affect the read:

- **Notional ≠ pure conviction.** These accounts run large cross-margin books; many shorts are hedges or basis trades, not outright directional bets. A net-short tilt reads more "defensive" than "betting on a crash."
- **Concentration.** A handful of whales dominate the aggregates. Always note how many wallets actually back a given lean (the `L/S` counts show this).
- **Zero-position wallets are common.** Many top-ranked wallets have already cashed out and hold nothing live, so active group sizes are smaller than N.
- **ROI ranking favors tiny accounts.** A wallet that turned $5 into $5k shows millions-of-percent ROI. For "skilled traders," prefer `pnl` or filter by account value.

## Reference

See `examples/sample-output.md` for an annotated end-to-end run. Read it when you need to show the user what output looks like before running, or to calibrate how to summarize results.
