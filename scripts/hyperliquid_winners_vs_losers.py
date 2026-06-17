#!/usr/bin/env python3
"""Compare positioning of the most profitable vs. most losing Hyperliquid wallets.

Pulls the top N winners and top N losers by PnL from the leaderboard, fetches
each wallet's open positions, aggregates net long/short exposure per coin for
each group, and reports every coin where the two groups sit on opposite sides
(winners long while losers short, or vice versa).

Reuses the fetching/aggregation logic from the sibling scripts.
"""

from __future__ import annotations

import argparse
import json
import time

from hyperliquid_leaderboard import fetch_leaderboard, window_metric
from hyperliquid_positions import fetch_state, parse_positions
from hyperliquid_sentiment import aggregate, fmt_usd


def select_groups(rows: list[dict], window: str, n: int) -> tuple[list[dict], list[dict]]:
    """Return (winners, losers): the top-n and bottom-n rows by PnL.

    Rows missing a valid PnL for the window are excluded so the loser group
    reflects real losses rather than absent data.
    """
    valid = [r for r in rows if window_metric(r, window, "pnl") != float("-inf")]
    ranked = sorted(valid, key=lambda r: window_metric(r, window, "pnl"), reverse=True)
    winners = ranked[:n]
    losers = ranked[-n:][::-1]  # most-negative first
    return winners, losers


def fetch_group_positions(rows: list[dict], window: str, delay: float) -> list[dict]:
    """Fetch open positions for each wallet in a group."""
    wallets = []
    for idx, row in enumerate(rows, 1):
        address = row.get("ethAddress")
        pnl = window_metric(row, window, "pnl")
        state = fetch_state(address)
        positions = parse_positions(state) if state else []
        wallets.append({"address": address, "pnl": pnl, "positions": positions})
        print(f"  [{idx}/{len(rows)}] {address}: {len(positions)} positions "
              f"(PnL {fmt_usd(pnl)})")
        if idx < len(rows):
            time.sleep(delay)
    return wallets


def side_of(agg: dict | None) -> str:
    """long / short / flat from a coin's aggregated net notional."""
    if not agg:
        return "absent"
    net = agg["net_notional"]
    if net > 0:
        return "long"
    if net < 0:
        return "short"
    return "flat"


def describe(agg: dict | None) -> str:
    """Compact 'long $1.2M (3L/1S)' style description for one group/coin."""
    if not agg:
        return "—"
    side = side_of(agg)
    counts = f"{agg['long_wallets']}L/{agg['short_wallets']}S"
    return f"{side} {fmt_usd(abs(agg['net_notional']))} ({counts})"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-n", "--num", type=int, default=20,
                        help="Wallets per group (default: 20).")
    parser.add_argument("-w", "--window", default="allTime",
                        choices=("day", "week", "month", "allTime"),
                        help="PnL window for ranking (default: allTime).")
    parser.add_argument("-d", "--delay", type=float, default=0.5,
                        help="Delay between API requests in seconds (default: 0.5).")
    parser.add_argument("-o", "--output", default="winners_vs_losers.json",
                        help="Output JSON file (default: winners_vs_losers.json).")
    args = parser.parse_args()

    print("Fetching leaderboard ...")
    rows = fetch_leaderboard()
    winners, losers = select_groups(rows, args.window, args.num)
    print(f"Selected top {len(winners)} winners and top {len(losers)} losers "
          f"by '{args.window}' PnL.\n")

    print("Fetching winner positions ...")
    winner_wallets = fetch_group_positions(winners, args.window, args.delay)
    print("\nFetching loser positions ...")
    loser_wallets = fetch_group_positions(losers, args.window, args.delay)

    win_agg = aggregate(winner_wallets)
    los_agg = aggregate(loser_wallets)

    # Coins present in either group; find where the net sides oppose.
    opposed = []
    for coin in sorted(set(win_agg) | set(los_agg)):
        w, l = win_agg.get(coin), los_agg.get(coin)
        ws, ls = side_of(w), side_of(l)
        if ws in ("long", "short") and ls in ("long", "short") and ws != ls:
            opposed.append((coin, w, l, ws, ls))

    # Order by combined conviction (gross notional of the disagreement).
    opposed.sort(key=lambda x: x[1]["gross_notional"] + x[2]["gross_notional"],
                 reverse=True)

    print("\n" + "=" * 72)
    print(f"COINS WHERE WINNERS AND LOSERS ARE ON OPPOSITE SIDES "
          f"({len(opposed)} found)")
    print("=" * 72)
    if not opposed:
        print("No opposing positions found.")
    else:
        hdr = f"{'COIN':<8}{'WINNERS (smart money)':<28}{'LOSERS':<28}"
        print(hdr)
        print("-" * len(hdr))
        for coin, w, l, ws, ls in opposed:
            print(f"{coin:<8}{describe(w):<28}{describe(l):<28}")
        print("\nRead: on these coins the profitable wallets are taking the")
        print("opposite side of the losing wallets — the 'winners' column is the")
        print("smart-money lean.")

    out = {
        "window": args.window,
        "group_size": args.num,
        "opposed_coins": [
            {
                "coin": coin,
                "winners_side": ws, "losers_side": ls,
                "winners_net_notional": w["net_notional"],
                "losers_net_notional": l["net_notional"],
                "winners_wallets": f"{w['long_wallets']}L/{w['short_wallets']}S",
                "losers_wallets": f"{l['long_wallets']}L/{l['short_wallets']}S",
            }
            for coin, w, l, ws, ls in opposed
        ],
    }
    with open(args.output, "w") as f:
        json.dump(out, f, indent=2)
    print(f"\nWritten to {args.output}")


if __name__ == "__main__":
    main()
