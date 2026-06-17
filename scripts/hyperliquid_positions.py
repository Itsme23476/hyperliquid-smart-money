#!/usr/bin/env python3
"""Fetch open positions for a list of Hyperliquid wallets.

Reads wallet addresses (a plain text file with one address per line, or a JSON
file — either a list of addresses or the record format produced by
hyperliquid_leaderboard.py --json) and queries Hyperliquid's info endpoint for
each account's current clearinghouse state. For every open position we collect
the coin, direction, size, entry price, leverage and unrealised PnL.

A small delay is inserted between requests so we stay under the API rate limit.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

INFO_URL = "https://api.hyperliquid.xyz/info"


def load_addresses(path: str) -> list[str]:
    """Load wallet addresses from a text (one per line) or JSON file."""
    with open(path) as f:
        text = f.read().strip()

    if not text:
        sys.exit(f"No addresses found in {path}")

    # Try JSON first (list of strings, or list of {"address": ...} records).
    if text[0] in "[{":
        data = json.loads(text)
        if isinstance(data, dict):
            data = data.get("leaderboardRows", data.get("records", []))
        addresses = []
        for item in data:
            if isinstance(item, str):
                addresses.append(item)
            elif isinstance(item, dict):
                addr = item.get("address") or item.get("ethAddress")
                if addr:
                    addresses.append(addr)
        return addresses

    # Plain text: one address per line.
    return [line.strip() for line in text.splitlines() if line.strip()]


def fetch_state(address: str, timeout: int = 30, retries: int = 3) -> dict | None:
    """POST to the info endpoint for one wallet's clearinghouse state.

    Retries with exponential backoff on transient errors (e.g. HTTP 429).
    Returns None if all attempts fail.
    """
    body = json.dumps({"type": "clearinghouseState", "user": address}).encode()
    headers = {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"}

    for attempt in range(retries):
        req = urllib.request.Request(INFO_URL, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            # 429 (rate limit) or 5xx — back off and retry.
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                wait = 2 ** attempt
                print(f"  {address}: HTTP {exc.code}, retrying in {wait}s ...")
                time.sleep(wait)
                continue
            print(f"  {address}: HTTP {exc.code}, giving up.")
            return None
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt < retries - 1:
                wait = 2 ** attempt
                print(f"  {address}: {exc}, retrying in {wait}s ...")
                time.sleep(wait)
                continue
            print(f"  {address}: {exc}, giving up.")
            return None
    return None


def parse_positions(state: dict) -> list[dict]:
    """Pull the fields we care about out of a clearinghouse state response."""
    positions = []
    for asset in state.get("assetPositions", []):
        p = asset.get("position", {})
        lev = p.get("leverage", {}) or {}

        size = p.get("szi")
        try:
            side = "long" if float(size) > 0 else "short"
        except (TypeError, ValueError):
            side = None

        positions.append({
            "coin": p.get("coin"),
            "side": side,
            "size": size,
            "entryPx": p.get("entryPx"),
            "leverage": lev.get("value"),
            "leverageType": lev.get("type"),
            "unrealizedPnl": p.get("unrealizedPnl"),
            "positionValue": p.get("positionValue"),
            "liquidationPx": p.get("liquidationPx"),
            "returnOnEquity": p.get("returnOnEquity"),
        })
    return positions


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "-i", "--input", default="top_wallets.txt",
        help="File with wallet addresses (text or JSON). Default: top_wallets.txt",
    )
    parser.add_argument(
        "-o", "--output", default="positions.json",
        help="Output JSON file. Default: positions.json",
    )
    parser.add_argument(
        "-d", "--delay", type=float, default=0.5,
        help="Seconds to wait between requests. Default: 0.5",
    )
    parser.add_argument(
        "-n", "--limit", type=int, default=None,
        help="Only query the first N wallets (useful for testing).",
    )
    parser.add_argument(
        "--retries", type=int, default=3,
        help="Max attempts per wallet on transient errors. Default: 3",
    )
    args = parser.parse_args()

    addresses = load_addresses(args.input)
    if args.limit:
        addresses = addresses[:args.limit]
    print(f"Loaded {len(addresses)} wallets from {args.input}")

    results = []
    total_positions = 0
    for idx, address in enumerate(addresses, 1):
        state = fetch_state(address, retries=args.retries)
        if state is None:
            results.append({"address": address, "error": "fetch_failed", "positions": []})
        else:
            positions = parse_positions(state)
            total_positions += len(positions)
            margin = state.get("marginSummary", {}) or {}
            results.append({
                "address": address,
                "accountValue": margin.get("accountValue"),
                "totalNtlPos": margin.get("totalNtlPos"),
                "numPositions": len(positions),
                "positions": positions,
            })
            print(f"[{idx}/{len(addresses)}] {address}: {len(positions)} open positions")

        # Be polite to the API — small delay between requests.
        if idx < len(addresses):
            time.sleep(args.delay)

    with open(args.output, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nDone. {total_positions} open positions across {len(results)} "
          f"wallets written to {args.output}")


if __name__ == "__main__":
    main()
