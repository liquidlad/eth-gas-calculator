"""
Ethereum Wallet Gas Calculator
==============================
Calculate total gas spent by multiple Ethereum wallets.

Two modes:
1. API Mode: Automatically fetches data via Etherscan API (requires free API key)
2. CSV Mode: Processes manually downloaded CSV files from Etherscan

Usage:
    python gas_calculator.py --help
    python gas_calculator.py --api --key YOUR_API_KEY --wallets wallet1 wallet2 ...
    python gas_calculator.py --api --key YOUR_API_KEY --file wallets.txt
    python gas_calculator.py --csv --folder ./csv_exports
"""

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

try:
    import requests
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


# January 1, 2020 timestamp
START_2020_TIMESTAMP = 1577836800


def load_wallets_from_file(filepath):
    """Load wallet addresses from a text file (one per line)"""
    wallets = []
    with open(filepath, 'r') as f:
        for line in f:
            line = line.strip()
            if line and line.startswith('0x'):
                wallets.append(line)
    return wallets


def fetch_transactions_api(address, api_key, start_block=0):
    """Fetch all transactions for an address using Etherscan API"""
    if not HAS_REQUESTS:
        print("Error: 'requests' library required. Install with: pip install requests")
        return []

    all_txs = []
    page = 1

    while True:
        # Using Etherscan API V2 (chainid=1 for Ethereum mainnet)
        url = (
            f"https://api.etherscan.io/v2/api"
            f"?chainid=1"
            f"&module=account"
            f"&action=txlist"
            f"&address={address}"
            f"&startblock={start_block}"
            f"&endblock=99999999"
            f"&page={page}"
            f"&offset=10000"
            f"&sort=asc"
            f"&apikey={api_key}"
        )

        try:
            resp = requests.get(url, timeout=30)
            data = resp.json()

            if data.get('status') != '1':
                message = data.get('message', '')
                if 'No transactions found' in message:
                    break
                if 'rate limit' in message.lower():
                    print(f"    Rate limited, waiting 5 seconds...")
                    time.sleep(5)
                    continue
                print(f"    API Error: {message}")
                break

            txs = data.get('result', [])
            if not txs:
                break

            # Filter for transactions from 2020 onwards
            filtered = [tx for tx in txs if int(tx.get('timeStamp', 0)) >= START_2020_TIMESTAMP]
            all_txs.extend(filtered)

            print(f"    Fetched page {page}: {len(txs)} txs ({len(all_txs)} total from 2020+)")

            if len(txs) < 10000:
                break

            page += 1
            time.sleep(0.25)  # Rate limiting (5 calls/sec for free tier)

        except Exception as e:
            print(f"    Error: {e}")
            break

    return all_txs


def calculate_gas_from_api_data(transactions, address):
    """Calculate gas spent from API transaction data"""
    total_gas_wei = 0
    outgoing_count = 0

    for tx in transactions:
        # Only count transactions FROM this address (we paid the gas)
        if tx.get('from', '').lower() == address.lower():
            gas_used = int(tx.get('gasUsed', 0))
            gas_price = int(tx.get('gasPrice', 0))
            total_gas_wei += gas_used * gas_price
            outgoing_count += 1

    return total_gas_wei / 1e18, outgoing_count


def calculate_gas_from_csv(csv_path):
    """Calculate gas spent from an Etherscan CSV export"""
    total_eth = 0
    total_usd = 0
    count = 0

    with open(csv_path, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            try:
                # Filter for 2020 onwards
                timestamp = int(row.get('UnixTimestamp', 0))
                if timestamp < START_2020_TIMESTAMP:
                    continue

                fee_eth = float(row.get('TxnFee(ETH)', 0) or 0)
                fee_usd = float(row.get('TxnFee(USD)', 0) or 0)
                total_eth += fee_eth
                total_usd += fee_usd
                count += 1
            except (ValueError, TypeError):
                pass

    return total_eth, total_usd, count


def process_api_mode(wallets, api_key):
    """Process wallets using Etherscan API"""
    results = []

    print(f"\nProcessing {len(wallets)} wallets via API...\n")
    print("=" * 70)

    for i, wallet in enumerate(wallets, 1):
        print(f"\n[{i}/{len(wallets)}] {wallet}")

        txs = fetch_transactions_api(wallet, api_key)

        if txs:
            gas_eth, outgoing = calculate_gas_from_api_data(txs, wallet)
            results.append({
                'wallet': wallet,
                'transactions': outgoing,
                'gas_eth': gas_eth,
            })
            print(f"    -> {outgoing} outgoing txs, {gas_eth:.6f} ETH gas spent")
        else:
            results.append({
                'wallet': wallet,
                'transactions': 0,
                'gas_eth': 0,
            })
            print(f"    -> No transactions found")

        # Rate limiting between wallets
        if i < len(wallets):
            time.sleep(1)

    return results


def process_csv_mode(folder_path):
    """Process CSV files from a folder"""
    results = []
    folder = Path(folder_path)

    csv_files = list(folder.glob('*.csv'))

    if not csv_files:
        print(f"No CSV files found in {folder_path}")
        return results

    print(f"\nProcessing {len(csv_files)} CSV files...\n")
    print("=" * 70)

    for i, csv_path in enumerate(csv_files, 1):
        # Try to extract wallet address from filename
        filename = csv_path.stem
        wallet = "Unknown"

        # Etherscan exports are typically named: export-0x...
        if 'export-' in filename:
            wallet = filename.split('export-')[-1]
        elif filename.startswith('0x'):
            wallet = filename

        print(f"\n[{i}/{len(csv_files)}] {csv_path.name}")

        gas_eth, gas_usd, count = calculate_gas_from_csv(csv_path)

        results.append({
            'wallet': wallet,
            'file': csv_path.name,
            'transactions': count,
            'gas_eth': gas_eth,
            'gas_usd_historical': gas_usd,
        })

        print(f"    -> {count} txs, {gas_eth:.6f} ETH (${gas_usd:,.2f} historical)")

    return results


def print_summary(results, eth_price=3300):
    """Print summary of all results"""
    print("\n")
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)

    total_gas = 0
    total_txs = 0

    # Print individual results
    print(f"\n{'Wallet':<44} {'Txs':>8} {'Gas (ETH)':>14} {'USD Value':>14}")
    print("-" * 80)

    for r in results:
        wallet_short = r['wallet'][:42] + '..' if len(r['wallet']) > 44 else r['wallet']
        usd_val = r['gas_eth'] * eth_price
        print(f"{wallet_short:<44} {r['transactions']:>8} {r['gas_eth']:>14.6f} ${usd_val:>13,.2f}")
        total_gas += r['gas_eth']
        total_txs += r['transactions']

    print("-" * 80)
    print(f"{'TOTAL':<44} {total_txs:>8} {total_gas:>14.6f} ${total_gas * eth_price:>13,.2f}")
    print(f"\n(USD calculated at ${eth_price:,.2f}/ETH)")

    return total_gas, total_txs


def save_results(results, output_path):
    """Save results to JSON file"""
    with open(output_path, 'w') as f:
        json.dump({
            'timestamp': datetime.now().isoformat(),
            'results': results,
            'total_gas_eth': sum(r['gas_eth'] for r in results),
            'total_transactions': sum(r['transactions'] for r in results),
        }, f, indent=2)
    print(f"\nResults saved to: {output_path}")


def main():
    parser = argparse.ArgumentParser(
        description='Calculate total gas spent by Ethereum wallets',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # API mode with wallet addresses
  python gas_calculator.py --api --key YOUR_KEY --wallets 0x123... 0x456...

  # API mode with wallets from file
  python gas_calculator.py --api --key YOUR_KEY --file wallets.txt

  # CSV mode (process downloaded Etherscan exports)
  python gas_calculator.py --csv --folder ./csv_exports

Get a free API key at: https://etherscan.io/apis
        """
    )

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--api', action='store_true', help='Use Etherscan API mode')
    mode.add_argument('--csv', action='store_true', help='Use CSV file mode')

    parser.add_argument('--key', type=str, help='Etherscan API key (required for --api)')
    parser.add_argument('--wallets', nargs='+', help='Wallet addresses (for --api)')
    parser.add_argument('--file', type=str, help='File with wallet addresses, one per line')
    parser.add_argument('--folder', type=str, help='Folder containing CSV exports (for --csv)')
    parser.add_argument('--output', type=str, help='Output JSON file path')
    parser.add_argument('--eth-price', type=float, default=3300, help='ETH price for USD calculation')

    args = parser.parse_args()

    results = []

    if args.api:
        if not args.key:
            print("Error: --key is required for API mode")
            print("Get a free API key at: https://etherscan.io/apis")
            sys.exit(1)

        wallets = []
        if args.wallets:
            wallets = args.wallets
        elif args.file:
            wallets = load_wallets_from_file(args.file)
        else:
            print("Error: Provide wallets via --wallets or --file")
            sys.exit(1)

        if not wallets:
            print("Error: No valid wallet addresses found")
            sys.exit(1)

        results = process_api_mode(wallets, args.key)

    elif args.csv:
        if not args.folder:
            print("Error: --folder is required for CSV mode")
            sys.exit(1)

        if not os.path.isdir(args.folder):
            print(f"Error: Folder not found: {args.folder}")
            sys.exit(1)

        results = process_csv_mode(args.folder)

    if results:
        print_summary(results, args.eth_price)

        if args.output:
            save_results(results, args.output)
    else:
        print("\nNo results to display.")


if __name__ == '__main__':
    main()
