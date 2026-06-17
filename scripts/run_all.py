#!/usr/bin/env python3
"""Run the full Hyperliquid smart-money workflow end to end.

One command that:
  1. Fetches the leaderboard and ranks wallets by PnL (or ROI).
  2. Pulls open positions for the top wallets (entry price, leverage, uPnL).
  3. Aggregates net long/short exposure per coin -> overall sentiment.
  4. Cross-references the top winners vs. top losers and reports every coin
     where the two groups sit on opposite sides.

A shared position cache means each wallet is queried at most once, and a
configurable delay keeps us under Hyperliquid's rate limit.

Outputs (written to --outdir, default current directory):
  top_wallets.txt          ranked addresses
  positions.json           open positions per wallet
  sentiment.json           per-coin net exposure + one-line summary
  winners_vs_losers.json   coins where winners and losers oppose each other
"""

from __future__ import annotations

import argparse
import json
import os
import time

from hyperliquid_leaderboard import fetch_leaderboard, window_metric, top_wallets
from hyperliquid_positions import fetch_state, parse_positions
from hyperliquid_sentiment import aggregate, fmt_usd
from hyperliquid_winners_vs_losers import select_groups, side_of, describe


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("-m", "--metric", choices=("pnl", "roi"), default="pnl",
                        help="Rank by raw profit (pnl) or %% return (roi). Default: pnl")
    parser.add_argument("-w", "--window", default="allTime",
                        choices=("day", "week", "month", "allTime"),
                        help="PnL/ROI time window. Default: allTime")
    parser.add_argument("-t", "--top", type=int, default=100,
                        help="Leaderboard size for the sentiment scan. Default: 100")
    parser.add_argument("-g", "--groups", type=int, default=20,
                        help="Wallets per winners/losers group. Default: 20")
    parser.add_argument("-d", "--delay", type=float, default=0.5,
                        help="Delay between API requests in seconds. Default: 0.5")
    parser.add_argument("-o", "--outdir", default=".",
                        help="Directory for output files. Default: current dir")
    args = parser.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    out = lambda name: os.path.join(args.outdir, name)

    # One position fetch per wallet, ever.
    cache: dict[str, list] = {}

    def positions_for(address: str) -> list:
        if address not in cache:
            state = fetch_state(address)
            cache[address] = parse_positions(state) if state else []
            time.sleep(args.delay)
        return cache[address]

    print(f"[1/4] Fetching leaderboard ...")
    rows = fetch_leaderboard()
    print(f"      {len(rows)} accounts. Ranking by '{args.window}' {args.metric.upper()}.")

    # ---- Step 2 & 3: top wallets -> positions -> sentiment ----
    leaders = top_wallets(rows, args.window, args.metric, args.top)
    with open(out("top_wallets.txt"), "w") as f:
        for r in leaders:
            f.write(f"{r.get('ethAddress')}\n")

    print(f"[2/4] Pulling positions for top {len(leaders)} wallets ...")
    leader_wallets = []
    for i, r in enumerate(leaders, 1):
        addr = r.get("ethAddress")
        pos = positions_for(addr)
        leader_wallets.append({"address": addr, "positions": pos})
        if i % 10 == 0 or i == len(leaders):
            print(f"      {i}/{len(leaders)} wallets ...")
    with open(out("positions.json"), "w") as f:
        json.dump(leader_wallets, f, indent=2)

    print(f"[3/4] Aggregating net exposure per coin ...")
    coins = aggregate(leader_wallets)
    total_long = sum(a["long_notional"] for a in coins.values())
    total_short = sum(a["short_notional"] for a in coins.values())
    gross = total_long + total_short
    net = total_long - total_short
    bias = (net / gross) if gross else 0.0
    by_net = sorted(coins.items(), key=lambda kv: kv[1]["net_notional"])
    biggest_long = by_net[-1] if by_net else ("n/a", {"net_notional": 0})
    biggest_short = by_net[0] if by_net else ("n/a", {"net_notional": 0})
    stance = ("net LONG / risk-on" if bias > 0.05
              else "net SHORT / risk-off" if bias < -0.05
              else "roughly balanced / hedged")
    summary = (f"Smart money is {stance}: {fmt_usd(total_long)} long vs "
               f"{fmt_usd(total_short)} short ({bias:+.0%}), biggest long "
               f"{biggest_long[0]} ({fmt_usd(biggest_long[1]['net_notional'])}), "
               f"biggest short {biggest_short[0]} ({fmt_usd(biggest_short[1]['net_notional'])}).")

    ranked = sorted(coins.items(), key=lambda kv: kv[1]["gross_notional"], reverse=True)
    with open(out("sentiment.json"), "w") as f:
        json.dump({"summary": summary,
                   "totals": {"long_notional": total_long, "short_notional": total_short,
                              "net_notional": net, "net_bias": bias},
                   "coins": dict(ranked)}, f, indent=2)

    # ---- Step 4: winners vs. losers ----
    print(f"[4/4] Cross-referencing top {args.groups} winners vs. losers ...")
    winners, losers = select_groups(rows, args.window, args.groups)
    win_wallets = [{"address": r.get("ethAddress"),
                    "positions": positions_for(r.get("ethAddress"))} for r in winners]
    los_wallets = [{"address": r.get("ethAddress"),
                    "positions": positions_for(r.get("ethAddress"))} for r in losers]
    win_agg, los_agg = aggregate(win_wallets), aggregate(los_wallets)

    opposed = []
    for coin in sorted(set(win_agg) | set(los_agg)):
        w, l = win_agg.get(coin), los_agg.get(coin)
        ws, ls = side_of(w), side_of(l)
        if ws in ("long", "short") and ls in ("long", "short") and ws != ls:
            opposed.append((coin, w, l, ws, ls))
    opposed.sort(key=lambda x: x[1]["gross_notional"] + x[2]["gross_notional"], reverse=True)

    with open(out("winners_vs_losers.json"), "w") as f:
        json.dump({"window": args.window, "group_size": args.groups,
                   "opposed_coins": [{"coin": c, "winners_side": ws, "losers_side": ls,
                                      "winners_net_notional": w["net_notional"],
                                      "losers_net_notional": l["net_notional"]}
                                     for c, w, l, ws, ls in opposed]}, f, indent=2)

    # ---- Report ----
    print("\n" + "=" * 72)
    print("SMART-MONEY SENTIMENT")
    print("=" * 72)
    print(f">>> {summary}\n")
    print(f"{'COIN':<8}{'LONG':>10}{'SHORT':>10}{'NET':>11}  LEAN")
    for coin, a in ranked[:10]:
        b = a["net_bias"]
        lean = "LONG" if b > 0.05 else "SHORT" if b < -0.05 else "NEUTRAL"
        arrow = "+" if a["net_notional"] >= 0 else ""
        print(f"{coin:<8}{fmt_usd(a['long_notional']):>10}{fmt_usd(a['short_notional']):>10}"
              f"{arrow + fmt_usd(a['net_notional']):>11}  {lean}")

    print("\n" + "=" * 72)
    print(f"WINNERS vs. LOSERS — opposite sides ({len(opposed)} coins)")
    print("=" * 72)
    print(f"{'COIN':<8}{'WINNERS (smart money)':<28}{'LOSERS':<28}")
    for coin, w, l, ws, ls in opposed[:15]:
        print(f"{coin:<8}{describe(w):<28}{describe(l):<28}")

    print(f"\nDone. Outputs written to: {os.path.abspath(args.outdir)}")


if __name__ == "__main__":
    main()
