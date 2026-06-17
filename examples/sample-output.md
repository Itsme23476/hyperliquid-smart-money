# Sample Run

Command:

```bash
python3 scripts/run_all.py
```

## Console output (abridged)

```
[1/4] Fetching leaderboard ...
      39371 accounts. Ranking by 'allTime' PNL.
[2/4] Pulling positions for top 100 wallets ...
[3/4] Aggregating net exposure per coin ...
[4/4] Cross-referencing top 20 winners vs. losers ...

========================================================================
SMART-MONEY SENTIMENT
========================================================================
>>> Smart money is net SHORT / risk-off: $220.2M long vs $809.3M short (-57%),
    biggest long XRP ($3.8M), biggest short ETH (-$244.0M).

COIN          LONG     SHORT        NET  LEAN
HYPE       $127.1M   $260.4M   -$133.3M  SHORT
ETH         $12.0M   $256.1M   -$244.0M  SHORT
BTC         $24.6M   $118.5M    -$93.8M  SHORT
SOL          $3.9M    $27.0M    -$23.0M  SHORT
ZEC          $7.8M    $22.4M    -$14.7M  SHORT
XRP          $9.5M     $5.7M     +$3.8M  LONG

========================================================================
WINNERS vs. LOSERS — opposite sides (31 coins)
========================================================================
COIN    WINNERS (smart money)       LOSERS
ETH     short $117.5M (1L/3S)       long $32.1M (3L/1S)
HYPE    short $96.1M (1L/4S)        long $19.9M (4L/0S)
BTC     short $60.2M (2L/2S)        long $31.7M (3L/2S)
SOL     short $7.7M (1L/3S)        long $6.5M (3L/0S)
...
```

## How to read it

- **Sentiment line** — the headline market-wide lean. Here, the best traders are
  collectively net short by 57% of gross notional.
- **Per-coin table** — `LONG`/`SHORT` are the summed notional on each side; `NET`
  is long minus short; `LEAN` is the dominant side.
- **Winners vs. losers** — every coin where the profitable group and the losing
  group hold opposite net sides. The `WINNERS` column is the smart-money side; the
  `(xL/yS)` counts show how many wallets back each side — small counts mean a
  whale is driving the number, not a crowd.

## Output files

| File | Contents |
|------|----------|
| `top_wallets.txt` | Ranked wallet addresses, one per line |
| `positions.json` | Open positions per wallet (coin, side, size, entry, leverage, uPnL) |
| `sentiment.json` | Per-coin net exposure + one-line summary |
| `winners_vs_losers.json` | Coins where winners and losers oppose each other |
