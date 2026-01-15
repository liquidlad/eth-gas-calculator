# ETH Gas Calculator

Calculate total gas spent by multiple Ethereum wallets since 2020.

## Features

- **API Mode**: Automatically fetches transaction data via Etherscan API
- **CSV Mode**: Process manually downloaded CSV exports from Etherscan
- Supports multiple wallets at once
- Outputs per-wallet breakdown and total summary
- Saves results to JSON

## Setup

```bash
pip install requests
```

## Usage

### API Mode (Recommended)

Get a free API key at https://etherscan.io/apis

```bash
# With wallet addresses directly
python gas_calculator.py --api --key YOUR_API_KEY --wallets 0x123... 0x456...

# With wallets from file (one address per line)
python gas_calculator.py --api --key YOUR_API_KEY --file wallets.txt
```

### CSV Mode

1. Download CSV exports from Etherscan for each wallet
2. Put all CSV files in a folder
3. Run:

```bash
python gas_calculator.py --csv --folder ./csv_exports
```

## Options

| Flag | Description |
|------|-------------|
| `--api` | Use Etherscan API mode |
| `--csv` | Use CSV file mode |
| `--key` | Etherscan API key (required for API mode) |
| `--wallets` | Space-separated wallet addresses |
| `--file` | File with wallet addresses (one per line) |
| `--folder` | Folder containing CSV exports |
| `--output` | Save results to JSON file |
| `--eth-price` | Custom ETH price for USD calculation (default: 3300) |

## Example Output

```
Wallet                                            Txs      Gas (ETH)      USD Value
--------------------------------------------------------------------------------
0x5111987E39FeB63f113E6d961d01D4a510908a7a       3379      34.273125 $   113,101.31
0x3f74ab08DE9547E412252aC05eB56c5dE8eedB04        288       1.585590 $     5,232.45
--------------------------------------------------------------------------------
TOTAL                                            3667      35.858715 $   118,333.76
```

## License

MIT
