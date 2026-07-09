#!/usr/bin/env python3
"""
每日资金流日报 — Daily Cashflow Report
Outputs markdown to stdout. Pipe to Feishu webhook or save to file.
Usage:  python3 cashflow_daily.py
        python3 cashflow_daily.py --json    (raw JSON output)
"""

import sys
import requests
import json
from datetime import datetime, timezone

# ─── Chain Name Mapping ───────────────────────────────
# DeFiLlama API names may differ from display names
CHAIN_MAP = {
    "Ethereum": "Ethereum",
    "Solana": "Solana",
    "BNB Chain": "Binance",
    "Tron": "Tron",
    "Arbitrum": "Arbitrum",
    "Base": "Base",
    "Optimism": "Optimism",
    "zkSync Era": "ZKsync Era",
    "Scroll": "Scroll",
    "Linea": "Linea",
    "Blast": "Blast",
    "Mantle": "Mantle",
    "Polygon": "Polygon",
    "Sui": "Sui",
    "Avalanche": "Avalanche",
    "Fantom": "Fantom",
    "Celo": "Celo",
    "Bitcoin": "Bitcoin",
    "Hyperliquid": "Hyperliquid L1",
    "Robinhood Chain": "Robinhood Chain",
    "Polygon zkEVM": "Polygon zkEVM",
}

CHAINS = list(CHAIN_MAP.keys())

# ─── Stablecoin Data ──────────────────────────────────
def get_stablecoins():
    url = "https://stablecoins.llama.fi/stablecoins?includePrices=true"
    resp = requests.get(url, timeout=30)
    data = resp.json()
    chain_data = data.get("chains", [])
    result = {}
    for item in chain_data:
        name = item.get("name", "")
        total = item.get("totalCirculatingUSD", {})
        if isinstance(total, dict):
            total = total.get("peggedUSD", 0)
        result[name] = round(float(total or 0), 0)
    return result

# ─── Chain TVL ────────────────────────────────────────
def get_tvl():
    url = "https://api.llama.fi/v2/chains"
    resp = requests.get(url, timeout=30)
    data = resp.json()
    result = {}
    for chain in data:
        name = chain.get("name", "")
        tvl_val = chain.get("tvl", 0)
        if isinstance(tvl_val, list) and tvl_val:
            tvl_val = tvl_val[-1]
            if isinstance(tvl_val, dict):
                tvl_val = tvl_val.get("totalLiquidityUSD", 0)
        result[name] = round(float(tvl_val or 0), 0)
    return result

# ─── Price Data ───────────────────────────────────────
def get_prices():
    pairs = {
        "BTC": "BTCUSDT", "ETH": "ETHUSDT", "SOL": "SOLUSDT",
        "BNB": "BNBUSDT", "TRX": "TRXUSDT",
    }
    result = {}
    for name, pair in pairs.items():
        try:
            url = f"https://api.binance.com/api/v3/ticker/24hr?symbol={pair}"
            resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if resp.status_code == 200:
                d = resp.json()
                result[name] = {
                    "price": float(d.get("lastPrice", 0)),
                    "chg_24h": float(d.get("priceChangePercent", 0)),
                }
        except Exception:
            pass
    return result

# ─── CEX Volume Data ─────────────────────────────────
def get_cex_stats():
    """Get 24h volume for major CEXes from CoinGecko."""
    import time
    exchanges = {"Binance": "binance", "Coinbase": "coinbase", "OKX": "okx"}
    result = {}
    for name, eid in exchanges.items():
        try:
            url = f"https://api.coingecko.com/api/v3/exchanges/{eid}"
            resp = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code == 429:
                time.sleep(3)
                resp = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
            if resp.status_code == 200:
                d = resp.json()
                vol = d.get("trade_volume_24h_btc")
                if vol:
                    result[name] = vol
        except Exception:
            pass
    return result



# ─── Formatting ───────────────────────────────────────
def fmt_usd(n):
    if n is None:
        return "N/A"
    if abs(n) >= 1e9:
        return f"${n/1e9:.2f}B"
    if abs(n) >= 1e6:
        return f"${n/1e6:.2f}M"
    if abs(n) >= 1e3:
        return f"${n/1e3:.2f}K"
    return f"${n:.0f}"

def fmt_chg(v):
    if v is None:
        return ""
    if v > 0:
        return f" (+{v:.1f}%)"
    elif v < 0:
        return f" ({v:.1f}%)"
    return ""

def fmt_price(p):
    if p is None:
        return "N/A"
    if p >= 1000:
        return f"${p:,.0f}"
    if p >= 1:
        return f"${p:.2f}"
    return f"${p:.4f}"

def fmt_vol(v):
    if v is None:
        return "N/A"
    if v >= 1000:
        return f"{v/1000:.1f}K BTC"
    return f"{v:.2f} BTC"

# ─── Render ───────────────────────────────────────────
def render_markdown(stables, tvl, prices, cex_stats):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = []

    # Cache previous runs for diff
    try:
        with open("/tmp/cashflow_daily_cache.json") as f:
            prev = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        prev = {}

    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append(f"  💰 资金流日报 | {now}")
    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append("")

    # ─── Prices ───
    lines.append("**【价格】**")
    for sym in ["BTC", "ETH", "SOL", "BNB", "TRX"]:
        if sym in prices:
            p = prices[sym]
            chg = fmt_chg(p["chg_24h"])
            lines.append(f"  • {sym}: {fmt_price(p['price'])}{chg}")
    lines.append("")

    def stables_for(chain):
        return stables.get(CHAIN_MAP.get(chain, chain), 0)

    def tvl_for(chain):
        return tvl.get(CHAIN_MAP.get(chain, chain), 0)

    # ─── Stablecoins ───
    lines.append("**【链上稳定币总量】**")
    stables_sorted = sorted(
        [(c, stables_for(c)) for c in CHAINS if stables_for(c) > 0],
        key=lambda x: x[1], reverse=True,
    )
    for chain, total in stables_sorted:
        prev_total = prev.get("stables", {}).get(chain, total)
        diff = total - prev_total
        diff_str = f" ({fmt_usd(diff)})" if diff != 0 and prev.get("stables") else ""
        lines.append(f"  • {chain}: {fmt_usd(total)}{diff_str}")

    lines.append("")

    # ─── TVL ───
    lines.append("**【链上 TVL】**")
    tvl_sorted = sorted(
        [(c, tvl_for(c)) for c in CHAINS if tvl_for(c) > 0],
        key=lambda x: x[1], reverse=True,
    )
    for chain, total in tvl_sorted[:12]:
        prev_total = prev.get("tvl", {}).get(chain, total)
        diff = total - prev_total
        diff_str = f" ({fmt_usd(diff)})" if diff != 0 and prev.get("tvl") else ""
        lines.append(f"  • {chain}: {fmt_usd(total)}{diff_str}")

    lines.append("")

    # ─── CEX ───
    if cex_stats:
        lines.append("**【CEX 24h 交易量】**")
        for name, vol in sorted(cex_stats.items(), key=lambda x: x[1], reverse=True):
            lines.append(f"  • {name}: {fmt_vol(vol)}")
        lines.append("")
    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append("  ⚠️ 数据延迟 ~1h | 来源: DeFiLlama / CoinGecko")
    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    # Cache current data
    with open("/tmp/cashflow_daily_cache.json", "w") as f:
        json.dump({"stables": stables, "tvl": tvl, "ts": now}, f)

    return "\n".join(lines)

# ─── Main ─────────────────────────────────────────────
def main():
    print("⏳ 正在获取数据...", file=sys.stderr)

    stables = get_stablecoins()
    tvl = get_tvl()
    prices = get_prices()
    cex_stats = get_cex_stats()

    if "--json" in sys.argv:
        print(json.dumps({
            "stables": stables,
            "tvl": tvl,
            "prices": prices,
            "cex": cex_stats,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }, indent=2))
        return

    print(render_markdown(stables, tvl, prices, cex_stats))

if __name__ == "__main__":
    main()
