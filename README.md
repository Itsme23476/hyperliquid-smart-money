# Hyperliquid Smart Money

A downloadable [Claude](https://claude.com/claude-code) **Agent Skill** (and standalone Python toolkit) that reveals what Hyperliquid's best and worst traders are doing right now.

It fetches the public Hyperliquid leaderboard, pulls each top wallet's open positions, aggregates net long/short exposure per coin into a smart-money sentiment read, and cross-references the top winners against the top losers to surface every coin where the profitable and losing crowds are positioned on opposite sides.

- 🐍 **Stdlib-only Python** (3.9+) — no `pip install`, no dependencies
- 🔑 **No API key** — uses only Hyperliquid's public endpoints
- 🤖 **Drop-in Claude skill** — or run the scripts directly from your terminal

## Quick start

```bash
git clone https://github.com/<you>/hyperliquid-smart-money.git
cd hyperliquid-smart-money
python3 scripts/run_all.py
```

In ~1–2 minutes you'll get a smart-money sentiment summary plus the coins where winners and losers disagree. See [`examples/sample-output.md`](examples/sample-output.md) for what that looks like.

### Useful variations

```bash
python3 scripts/run_all.py -m roi        # rank by % return instead of $ profit
python3 scripts/run_all.py -w month      # use the 30-day window
python3 scripts/run_all.py -t 50 -g 10   # smaller scan
python3 scripts/run_all.py -o ./output   # write JSON files to ./output
```

## Use it as a Claude skill

Copy the folder into your skills directory and Claude will trigger it automatically when you ask things like *"what is smart money doing on Hyperliquid?"*

```bash
# Personal (all projects)
cp -r hyperliquid-smart-money ~/.claude/skills/

# or project-scoped
mkdir -p .claude/skills && cp -r hyperliquid-smart-money .claude/skills/
```

The skill's behavior and triggers are defined in [`SKILL.md`](SKILL.md).

## How it works

| Step | Endpoint | Output |
|------|----------|--------|
| 1. Leaderboard | `GET stats-data.hyperliquid.xyz/Mainnet/leaderboard` | wallets ranked by PnL/ROI |
| 2. Positions | `POST api.hyperliquid.xyz/info` (`clearinghouseState`) | open positions per wallet |
| 3. Sentiment | — | net long/short exposure per coin |
| 4. Winners vs. losers | — | coins where the groups oppose each other |

Each script is also runnable on its own — see [`SKILL.md`](SKILL.md#running-individual-steps).

## Scripts

| Script | Purpose |
|--------|---------|
| `scripts/run_all.py` | Orchestrates the full workflow (shared position cache, rate-limit aware) |
| `scripts/hyperliquid_leaderboard.py` | Fetch + rank the leaderboard |
| `scripts/hyperliquid_positions.py` | Pull open positions for a wallet list |
| `scripts/hyperliquid_sentiment.py` | Aggregate net exposure per coin |
| `scripts/hyperliquid_winners_vs_losers.py` | Cross-reference winners vs. losers |

## Interpreting results — read this

This tool reports *positioning*, not advice. Keep these caveats in mind:

- **Notional ≠ conviction.** These are large cross-margin books; many shorts are hedges or basis trades, not directional bets.
- **Whale concentration.** A few large accounts dominate the aggregates — check the `L/S` wallet counts before reading a number as "consensus."
- **Zero-position wallets** are common among top-ranked accounts (already cashed out), so live group sizes are smaller than N.
- **ROI ranking favors tiny accounts.** Prefer `pnl` for "skilled trader" rankings.

**Not financial advice.** For research and educational use. Data belongs to Hyperliquid; be respectful of their rate limits (the default 0.5s delay is there for a reason).

## License

[MIT](LICENSE)
