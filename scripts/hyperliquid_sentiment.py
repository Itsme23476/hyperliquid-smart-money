#!/usr/bin/env python3
"""Aggregate collected Hyperliquid positions into net exposure per coin.

Reads positions.json (produced by hyperliquid_positions.py) and, for every
coin, sums the notional position value on the long side and the short side
across all wallets. The net exposure (long - short) tells us which way the
"smart money" is leaning on each asset.
"""

from __future__ import annotations

import argparse
import json
from collections import defaultdict


def _f(value) -> float:
    """Parse a stringy number, treating missing/garbage as 0."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def aggregate(wallets: list[dict]) -> dict[str, dict]:
    """Build per-coin long/short notional and unrealised PnL totals."""
    coins: dict[str, dict] = defaultdict(lambda: {
        "long_notional": 0.0, "short_notional": 0.0,
        "long_wallets": 0, "short_wallets": 0,
        "unrealized_pnl": 0.0,
    })

    for wallet in wallets:
        for pos in wallet.get("positions", []):
            coin = pos.get("coin")
            if not coin:
                continue
            notional = abs(_f(pos.get("positionValue")))
            agg = coins[coin]
            agg["unrealized_pnl"] += _f(pos.get("unrealizedPnl"))
            if pos.get("side") == "long":
                agg["long_notional"] += notional
                agg["long_wallets"] += 1
            elif pos.get("side") == "short":
                agg["short_notional"] += notional
                agg["short_wallets"] += 1

    for agg in coins.values():
        gross = agg["long_notional"] + agg["short_notional"]
        agg["net_notional"] = agg["long_notional"] - agg["short_notional"]
        agg["gross_notional"] = gross
        # Net bias as a fraction of gross: +1 = all long, -1 = all short.
        agg["net_bias"] = (agg["net_notional"] / gross) if gross else 0.0

    return coins


def fmt_usd(value: float) -> str:
    """Compact human-readable dollar formatting."""
    sign = "-" if value < 0 else ""
    v = abs(value)
    for unit, scale in (("B", 1e9), ("M", 1e6), ("K", 1e3)):
        if v >= scale:
            return f"{sign}${v / scale:.1f}{unit}"
    return f"{sign}${v:.0f}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-i", "--input", default="positions.json",
        help="Positions JSON from hyperliquid_positions.py. Default: positions.json",
    )
    parser.add_argument(
        "-o", "--output", default="sentiment.json",
        help="Write the aggregated breakdown as JSON here. Default: sentiment.json",
    )
    parser.add_argument(
        "-t", "--top", type=int, default=15,
        help="How many coins (by gross notional) to show. Default: 15",
    )
    args = parser.parse_args()

    with open(args.input) as f:
        wallets = json.load(f)

    coins = aggregate(wallets)
    if not coins:
        print("No open positions found in the input.")
        return

    # Rank coins by how much capital is deployed in them.
    ranked = sorted(coins.items(), key=lambda kv: kv[1]["gross_notional"], reverse=True)

    print(f"Net exposure per coin across {len(wallets)} wallets "
          f"(top {args.top} by gross notional):\n")
    header = f"{'COIN':<8}{'LONG':>10}{'SHORT':>10}{'NET':>11}  {'BIAS':<8}{'POSNS':>7}"
    print(header)
    print("-" * len(header))
    for coin, a in ranked[:args.top]:
        bias = a["net_bias"]
        label = "LONG" if bias > 0.05 else "SHORT" if bias < -0.05 else "NEUTRAL"
        arrow = "+" if a["net_notional"] >= 0 else ""
        n = a["long_wallets"] + a["short_wallets"]
        print(f"{coin:<8}{fmt_usd(a['long_notional']):>10}{fmt_usd(a['short_notional']):>10}"
              f"{arrow + fmt_usd(a['net_notional']):>11}  "
              f"{label:<8}{f'{a['long_wallets']}L/{a['short_wallets']}S':>7}")

    # ---- Overall, market-wide sentiment ----
    total_long = sum(a["long_notional"] for a in coins.values())
    total_short = sum(a["short_notional"] for a in coins.values())
    total_gross = total_long + total_short
    total_net = total_long - total_short
    overall_bias = (total_net / total_gross) if total_gross else 0.0

    # Biggest directional bets by absolute net notional.
    by_net = sorted(coins.items(), key=lambda kv: kv[1]["net_notional"])
    biggest_short = by_net[0]
    biggest_long = by_net[-1]

    print(f"\nTotals:  long {fmt_usd(total_long)}  |  short {fmt_usd(total_short)}  "
          f"|  net {fmt_usd(total_net)}  ({overall_bias:+.0%} biased)")

    stance = ("net LONG / risk-on" if overall_bias > 0.05
              else "net SHORT / risk-off" if overall_bias < -0.05
              else "roughly balanced / hedged")
    summary = (
        f"Smart money is {stance}: {fmt_usd(total_long)} long vs "
        f"{fmt_usd(total_short)} short ({overall_bias:+.0%}), with the biggest "
        f"conviction long in {biggest_long[0]} ({fmt_usd(biggest_long[1]['net_notional'])}) "
        f"and biggest short in {biggest_short[0]} ({fmt_usd(biggest_short[1]['net_notional'])})."
    )
    print(f"\n>>> {summary}")

    # Persist the full breakdown for downstream use.
    out = {
        "summary": summary,
        "totals": {
            "long_notional": total_long,
            "short_notional": total_short,
            "net_notional": total_net,
            "net_bias": overall_bias,
        },
        "coins": {coin: a for coin, a in ranked},
    }
    with open(args.output, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nFull breakdown written to {args.output}")


if __name__ == "__main__":
    main()
