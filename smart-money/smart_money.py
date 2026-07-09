#!/usr/bin/env python3
"""
Smart Money Tracker — whale accumulation/distribution + alpha hunter monitoring.

Tracks labeled smart money addresses via Alchemy's asset transfer API
(free tier works). BSC uses BSCscan API (register free key at bscscan.com).

Usage:
  python3 smart_money.py                          # full report
  python3 smart_money.py --watch bsc               # single chain
  python3 smart_money.py --token <contract>        # whale flow for a token
  python3 smart_money.py --scan <contract>         # find early buyers
  python3 smart_money.py --json                    # raw JSON output
"""

import sys, json, requests, time, os
from datetime import datetime, timezone

# ─── Load Keys ────────────────────────────
# Set these in your environment or .env file.
# Alchemy: https://alchemy.com  (free tier works)
# BSCscan: https://bscscan.com (free API key)
ALCHEMY_KEY = os.environ.get("ALCHEMY_KEY", "")
BSCSCAN_KEY = os.environ.get("BSCSCAN_KEY", "")

# ─── Chain Config ─────────────────────────
CHAINS = {
    "ethereum": {
        "rpc": f"https://eth-mainnet.g.alchemy.com/v2/{ALCHEMY_KEY}" if ALCHEMY_KEY else None,
        "scan": "https://api.etherscan.io/api",
        "scan_key": os.environ.get("ETHERSCAN_KEY", ""),
        "cex": [
            "0xBE0eB53F46cd790Cd13851d5EFf43D12404d33E8",
            "0x47ac0Fb4F2D84898e4D9E7b4DaB3C24507a6D503",
            "0xf977814e90da44bfa03b6295a0616a897441acec",
        ],
        "wallets": [
            ("0x47ac0Fb4F2D84898e4D9E7b4DaB3C24507a6D503", "Binance Cold"),
            ("0xBE0eB53F46cd790Cd13851d5EFf43D12404d33E8", "Binance Hot"),
            ("0xf977814e90da44bfa03b6295a0616a897441acec", "Binance 7"),
            ("0xe774e84167c568381ab437486d15401c3c125a6c", "Dune Smart #1"),
            ("0x32c8ee141a8d607b444176115e1cb866c4565320", "Dune Smart #2"),
            ("0xead57b86f16bd573b0b37d2b5524812bfbfd10a5", "Dune Smart #3"),
            ("0xeee29d1a6fa5873065ad8789c6e15231b48318a0", "CASHCAT Insider"),
            ("0x6f5b2e54d44a1e5629f62be01949c04f78bcD3F5", "Ansem-2"),
            ("0xDe4C1Cc3DA390B1C324B0a3466137B3Ca8180500", "0xDE4C"),
        ],
    },
    "bsc": {
        "rpc": "https://bsc-dataseed.binance.org",
        "scan": "https://api.bscscan.com/api",
        "scan_key": BSCSCAN_KEY,
        "cex": ["0x8894E0a0c962CB723c1976a4421c95949bE2D4E3"],
        "wallets": [
            ("0x8894E0a0c962CB723c1976a4421c95949bE2D4E3", "Binance BSC Hot"),
            ("0x73f5ebe90f27b46ea12e5795d16c4b408b19cc6f", "Binance 3"),
        ],
    },
}

TOKENS = {
    "0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48": ("USDC", 6),
    "0xdAC17F958D2ee523a2206206994597C13D831ec7": ("USDT", 6),
    "0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2": ("WETH", 18),
    "0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599": ("WBTC", 8),
    "0x6B175474E89094C44Da98b954EedeAC495271d0F": ("DAI", 18),
}
def sym(addr):
    t = TOKENS.get(addr)
    return t[0] if t else addr[:6]+".."+addr[-4:]

# ─── Alchemy Asset Transfers ──────────────
def get_transfers(cfg, address):
    """Get recent ERC20 transfers via Alchemy API."""
    rpc = cfg.get("rpc")
    if not rpc or "alchemy" not in rpc:
        return None
    try:
        r = requests.post(rpc, json={
            "jsonrpc": "2.0", "method": "alchemy_getAssetTransfers",
            "params": [{
                "fromAddress": address,
                "category": ["erc20"],
                "maxCount": "15",
                "order": "desc",
            }], "id": 1
        }, timeout=15)
        from_tx = r.json().get("result", {}).get("transfers", [])

        r2 = requests.post(rpc, json={
            "jsonrpc": "2.0", "method": "alchemy_getAssetTransfers",
            "params": [{
                "toAddress": address,
                "category": ["erc20"],
                "maxCount": "15",
                "order": "desc",
            }], "id": 1
        }, timeout=15)
        to_tx = r2.json().get("result", {}).get("transfers", [])

        all_tx = (from_tx or []) + (to_tx or [])
        all_tx.sort(key=lambda x: x.get("metadata", {}).get("blockTimestamp", ""), reverse=True)
        return all_tx[:20]
    except:
        return None

# ─── BSCScan Fallback ─────────────────────
def get_bsc_txns(cfg, address):
    if cfg.get("scan_key"):
        url = f"{cfg['scan']}?apikey={cfg['scan_key']}&module=account&action=tokentx&address={address}&sort=desc&limit=15"
    else:
        return None
    try:
        r = requests.get(url, timeout=15)
        d = r.json()
        return d.get("result") if d.get("status") == "1" else None
    except:
        return None

# ─── Analyze Activity ─────────────────────
def analyze(txns, address, cex_list):
    addr = address.lower()
    cex_set = [c.lower() for c in cex_list]
    out = {"in": [], "out": [], "cex": []}
    if not txns:
        return out

    if isinstance(txns, list) and len(txns) > 0 and "asset" in txns[0]:
        # Alchemy format
        for t in txns:
            try:
                token = t.get("asset", "")
                amt = float(t.get("value", 0))
                fr = t.get("from", "").lower()
                to = t.get("to", "").lower()
                cex_flag = to in cex_set
                if fr == addr:
                    out["out"].append({"token": sym(token), "amount": round(amt, 4), "to": to, "cex": cex_flag})
                    if cex_flag:
                        out["cex"].append(out["out"][-1])
                elif to == addr:
                    out["in"].append({"token": sym(token), "amount": round(amt, 4), "from": fr})
            except:
                pass
    else:
        # Etherscan/BSCscan format
        for t in (txns or []):
            try:
                token = t.get("contractAddress", "")
                amt = float(t.get("value", 0)) / (10 ** int(t.get("tokenDecimal", 18)))
                fr, to = t.get("from", "").lower(), t.get("to", "").lower()
                cex_flag = to in cex_set
                if fr == addr:
                    out["out"].append({"token": sym(token), "amount": round(amt, 4), "to": to, "cex": cex_flag})
                    if cex_flag:
                        out["cex"].append(out["out"][-1])
                elif to == addr:
                    out["in"].append({"token": sym(token), "amount": round(amt, 4), "from": fr})
            except:
                pass
    return out

# ─── Token Flow ───────────────────────────
def token_flow(cfg, contract, chain_name):
    chain_lower = chain_name.lower()
    if chain_lower in ["bsc"]:
        if cfg.get("scan_key"):
            url = f"{cfg['scan']}?apikey={cfg['scan_key']}&module=account&action=tokentx&contractaddress={contract}&sort=desc&limit=50"
        else:
            return None
        r = requests.get(url, timeout=15)
        txns = r.json().get("result") if r.json().get("status") == "1" else []
        results = []
        cex_set = [c.lower() for c in cfg.get("cex", [])]
        for t in txns:
            try:
                amt = float(t.get("value", 0)) / (10 ** int(t.get("tokenDecimal", 18)))
                fr, to = t.get("from", "").lower(), t.get("to", "").lower()
                if amt > 0.001:
                    results.append({"from": fr, "to": to, "amount": round(amt, 2),
                                    "cex_deposit": to in cex_set, "cex_withdraw": fr in cex_set})
            except:
                pass
        return results
    return None

# ─── Early Buyers ─────────────────────────
def early_buyers(cfg, contract, chain_name):
    chain_lower = chain_name.lower()
    if chain_lower == "ethereum":
        return None  # needs Etherscan key
    if chain_lower == "bsc" and cfg.get("scan_key"):
        url = f"{cfg['scan']}?apikey={cfg['scan_key']}&module=account&action=tokentx&contractaddress={contract}&sort=asc&limit=30"
        r = requests.get(url, timeout=15)
        txns = r.json().get("result") if r.json().get("status") == "1" else []
        buyers = []
        seen = set()
        for t in txns:
            to = t.get("to", "").lower()
            if to not in seen and to != "0x0000000000000000000000000000000000000000":
                seen.add(to)
                amt = float(t.get("value", 0)) / (10 ** int(t.get("tokenDecimal", 18)))
                buyers.append({"address": to, "amount": round(amt, 4)})
        return buyers[:10]
    return None

# ─── Formatting ───────────────────────────
def fa(a):
    return a[:6] + ".." + a[-4:]

def fm(v):
    if v >= 1e6:
        return f"{v/1e6:.2f}M"
    if v >= 1e3:
        return f"{v/1e3:.1f}K"
    return f"{v:.4f}"

def render(activities, flows=None, scanning=None):
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = []
    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    lines.append(f"  🐋 聪明钱追踪 | {now}")
    lines.append(f"  {'🔧 Alchemy' if ALCHEMY_KEY else '⚠️ 无 Alchemy Key'}")
    lines.append("━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")

    for chain_name in activities:
        items = activities[chain_name]
        if not items:
            continue
        lines.append(f"\n**【{chain_name.title()} 监控地址】最近 24h**")
        for label, act in items:
            lines.append(f"\n  • {label}")
            if act is None:
                lines.append("    (无数据源 — 需配置 API Key)")
                continue
            if not act["in"] and not act["out"]:
                lines.append("    (无 ERC20 活动)")
                continue
            for tag, dirc, l2 in [("in", "接←", "来自"), ("out", "发→", "去向")]:
                for t in act.get(tag, [])[:3]:
                    other = fa(t.get("from", t.get("to", "")))
                    c = " ⚠️CEX" if t.get("cex") else ""
                    lines.append(f"    {dirc} {t['token']} {fm(t['amount'])} {l2} {other}{c}")
            if act.get("cex"):
                tot = sum(x["amount"] for x in act["cex"])
                lines.append(f"    ⚠️ CEX 存款: {len(act['cex'])} 笔 ≈ {fm(tot)}")

    if flows:
        for chain_n, contract, transfers in flows:
            s = sym(contract)
            lines.append(f"\n**【{chain_n.title()} | {s} 大额流动】**")
            if transfers is None:
                lines.append("    (需配置 BSCscan API Key)")
            else:
                alerts = [t for t in transfers if t.get("cex_deposit") or t.get("cex_withdraw")]
                for t in alerts[:8]:
                    d = "→ CEX ⚠️" if t["cex_deposit"] else "CEX ←"
                    lines.append(f"  {fa(t['from'])} → {d}  {fm(t['amount'])}")
                lines.append(f"  最近 {len(transfers)} 笔, {len(alerts)} 笔 CEX 相关")

    if scanning:
        lines.append(f"\n**【早期买家 (最早交易)】**")
        for b in scanning[:8]:
            lines.append(f"  · {fa(b['address'])} 买入 {fm(b['amount'])}")

    lines.append("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
    return "\n".join(lines)

# ─── Main ───────────────────────────────
def main():
    watch = None
    token = None
    scan_contract = None

    if "--watch" in sys.argv:
        i = sys.argv.index("--watch")
        if i + 1 < len(sys.argv): watch = sys.argv[i + 1].lower()
    if "--token" in sys.argv:
        i = sys.argv.index("--token")
        if i + 1 < len(sys.argv): token = sys.argv[i + 1].lower()
    if "--scan" in sys.argv:
        i = sys.argv.index("--scan")
        if i + 1 < len(sys.argv): scan_contract = sys.argv[i + 1].lower()

    if scan_contract:
        c = watch or "ethereum"
        cfg = CHAINS.get(c)
        if not cfg:
            print(f"未知链: {c}"); return
        print(f"⏳ 扫描 {c} 早期买家...", file=sys.stderr)
        buyers = early_buyers(cfg, scan_contract, c)
        if "--json" in sys.argv:
            print(json.dumps(buyers, indent=2))
        else:
            print(render({}, scanning=buyers))
        return

    if token:
        c = watch or "ethereum"
        cfg = CHAINS.get(c)
        if not cfg:
            print(f"未知链: {c}"); return
        print(f"⏳ 查询 {c} 代币大额流动...", file=sys.stderr)
        transfers = token_flow(cfg, token, c)
        if "--json" in sys.argv:
            print(json.dumps(transfers, indent=2))
        else:
            print(render({}, [(c, token, transfers)]))
        return

    print("⏳ 查询聪明钱地址活动...", file=sys.stderr)
    activities = {}
    for chain_name, cfg in CHAINS.items():
        if watch and chain_name != watch:
            continue
        activities[chain_name] = []
        for addr, label in cfg["wallets"]:
            print(f"  · {chain_name}: {label}", file=sys.stderr)
            txns = get_transfers(cfg, addr)
            if txns is None:
                txns = get_bsc_txns(cfg, addr)
            act = analyze(txns, addr, cfg["cex"]) if txns else None
            activities[chain_name].append((label, act))

    if "--json" in sys.argv:
        print(json.dumps(activities, indent=2, default=str))
    else:
        print(render(activities))

if __name__ == "__main__":
    main()
