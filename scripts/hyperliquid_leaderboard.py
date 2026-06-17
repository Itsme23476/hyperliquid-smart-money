#!/usr/bin/env python3
"""Fetch the Hyperliquid leaderboard and save the top N most profitable wallets.

The leaderboard data comes from Hyperliquid's public stats endpoint, which
returns every tracked account along with its PnL/ROI/volume over several time
windows (day, week, month, allTime). We sort by PnL for the chosen window and
write the top addresses to a file.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

LEADERBOARD_URL = "https://stats-data.hyperliquid.xyz/Mainnet/leaderboard"
WINDOWS = ("day", "week", "month", "allTime")
METRICS = ("pnl", "roi")


def fetch_leaderboard(url: str = LEADERBOARD_URL, timeout: int = 60) -> list[dict]:
    """Download the leaderboard JSON and return its list of account rows."""
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.load(resp)
    except urllib.error.URLError as exc:
        sys.exit(f"Failed to fetch leaderboard: {exc}")

    rows = payload.get("leaderboardRows")
    if not rows:
        sys.exit("Unexpected response: no 'leaderboardRows' found.")
    return rows


def window_metric(row: dict, window: str, metric: str) -> float:
    """Extract a metric (pnl or roi) for a given window from a leaderboard row.

    Each row has a list of [window_name, {pnl, roi, vlm}] pairs. ROI is
    returned as a fraction (e.g. 1.5 == 150%).
    """
    for name, perf in row.get("windowPerformances", []):
        if name == window:
            try:
                return float(perf[metric])
            except (KeyError, TypeError, ValueError):
                return float("-inf")
    return float("-inf")


def top_wallets(rows: list[dict], window: str, metric: str, limit: int) -> list[dict]:
    """Return the `limit` rows with the highest `metric` for `window`, desc."""
    ranked = sorted(rows, key=lambda r: window_metric(r, window, metric), reverse=True)
    return ranked[:limit]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-w", "--window", choices=WINDOWS, default="allTime",
        help="Time window to rank by (default: allTime).",
    )
    parser.add_argument(
        "-m", "--metric", choices=METRICS, default="pnl",
        help="Rank by raw profit (pnl) or percentage return (roi) "
             "(default: pnl).",
    )
    parser.add_argument(
        "-n", "--limit", type=int, default=100,
        help="Number of wallets to save (default: 100).",
    )
    parser.add_argument(
        "-o", "--output", default="top_wallets.txt",
        help="Output file path (default: top_wallets.txt).",
    )
    parser.add_argument(
        "--json", action="store_true",
        help="Write full records (address, pnl, roi, account value) as JSON "
             "instead of a plain address-per-line text file.",
    )
    args = parser.parse_args()

    print(f"Fetching Hyperliquid leaderboard from {LEADERBOARD_URL} ...")
    rows = fetch_leaderboard()
    print(f"Got {len(rows)} accounts. Ranking top {args.limit} by "
          f"'{args.window}' {args.metric.upper()} ...")

    top = top_wallets(rows, args.window, args.metric, args.limit)

    if args.json:
        records = []
        for row in top:
            perf = {name: p for name, p in row.get("windowPerformances", [])}
            w = perf.get(args.window, {})
            records.append({
                "address": row.get("ethAddress"),
                "displayName": row.get("displayName"),
                "accountValue": row.get("accountValue"),
                "window": args.window,
                "pnl": w.get("pnl"),
                "roi": w.get("roi"),
                "volume": w.get("vlm"),
            })
        with open(args.output, "w") as f:
            json.dump(records, f, indent=2)
    else:
        with open(args.output, "w") as f:
            for row in top:
                f.write(f"{row.get('ethAddress')}\n")

    print(f"Saved {len(top)} wallet addresses to {args.output}")
    # Quick preview of the leaders.
    for i, row in enumerate(top[:5], 1):
        value = window_metric(row, args.window, args.metric)
        if args.metric == "roi":
            print(f"  {i}. {row.get('ethAddress')}  ROI={value * 100:,.2f}%")
        else:
            print(f"  {i}. {row.get('ethAddress')}  PnL={value:,.2f}")


if __name__ == "__main__":
    main()
