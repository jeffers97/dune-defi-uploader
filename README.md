# DeFi to Dune

Fetches DeFi pool data (TVL, volume, APY) from [DefiLlama](https://defillama.com) and uploads it to a [Dune](https://dune.com) table you can query with SQL.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

DefiLlama needs no key. For Dune, create an API key with read/write access and set it in your shell. Never put it in the code.

```bash
export DUNE_API_KEY="your_key"
```

## Usage

Preview the data without a Dune key:

```bash
python3 defi_to_dune.py --csv pools.csv
```

Upload the 100 largest Uniswap pools:

```bash
python3 defi_to_dune.py --table uniswap_pools
```

Each upload **replaces** the existing data in that table. Tables are public unless you add `--private`, and uploads use Dune credits.

Pick another protocol or chain:

```bash
python3 defi_to_dune.py --project aave --chain Ethereum --limit 50 --table aave_pools
```

Then query it on Dune, using your Dune username or team name:

```sql
SELECT symbol, chain, tvl_usd, volume_usd_1d
FROM dune.your_name.dataset_uniswap_pools
ORDER BY tvl_usd DESC
```

## Tests

```bash
python3 -m pip install pytest
python3 -m pytest
```
