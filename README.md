# Onchain Monitor

一套链上数据监控工具，覆盖资金流向和聪明钱追踪。纯 Python，API 免费。

```
onchain-monitor/
├── cashflow-daily/          # 资金流日报
│   └── cashflow_daily.py    # 价格 / 稳定币 / TVL / CEX 交易量
├── smart-money/             # 聪明钱追踪
│   └── smart_money.py       # 鲸鱼活动 / CEX 流动 / 早期买家扫描
├── .env.example
├── .gitignore
└── README.md
```

---

## cashflow-daily

每日链上资金流向报告。

**数据：**
- 价格（BTC/ETH/SOL/BNB/TRX）— Binance API
- 链上稳定币总量（20 条链）— DeFiLlama
- 链上 TVL（20 条链）— DeFiLlama
- CEX 24h 交易量 — CoinGecko

**用法：**
```bash
python3 cashflow-daily/cashflow_daily.py
python3 cashflow-daily/cashflow_daily.py --json
```

**依赖：**
```bash
pip3 install requests
```

---

## smart-money

跟踪打标聪明钱地址的链上活动。

**数据：**
- 地址的 ERC20 收发记录（通过 Alchemy API）
- CEX 存款检测（已知交易所地址库）
- 代币大额流动扫描
- 早期买家识别

**用法：**
```bash
# 设置 API Key
export ALCHEMY_KEY=your_key_here

# 查看聪明钱活动
export ALCHEMY_KEY=your_key
python3 smart-money/smart_money.py

# 只看以太坊
python3 smart-money/smart_money.py --watch ethereum

# 扫描某个代币的大额流动
python3 smart-money/smart_money.py --token 0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48

# 扫描早期买家
python3 smart-money/smart_money.py --scan 0x...

# JSON 输出
python3 smart-money/smart_money.py --json
```

**API Keys（全部免费）：**
| Key | 来源 | 用途 |
|-----|------|------|
| `ALCHEMY_KEY` | alchemy.com | ETH / Base 链数据（必需） |
| `BSCSCAN_KEY` | bscscan.com | BSC 链数据（可选） |
| `ETHERSCAN_KEY` | etherscan.io | Etherscan 数据（可选） |

**依赖：**
```bash
pip3 install requests
```

---

## 覆盖链

Ethereum, Solana, BNB Chain, Tron, Arbitrum, Base, Optimism, zkSync Era, Scroll, Linea, Blast, Mantle, Polygon, Polygon zkEVM, Sui, Avalanche, Fantom, Celo, Bitcoin, Hyperliquid, Robinhood Chain

---

## License

MIT
