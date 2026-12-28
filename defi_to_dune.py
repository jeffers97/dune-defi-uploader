"""Fetch DeFi pool data from DefiLlama and upload it to a Dune table."""

from __future__ import annotations

import argparse
import csv
import io
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests
from dune_client.client import DuneClient
from dune_client.models import DuneError

POOLS_URL = "https://yields.llama.fi/pools"

# DefiLlama field -> Dune column
COLUMNS = {
    "pool": "pool_id",
    "project": "project",
    "chain": "chain",
    "symbol": "symbol",
    "poolMeta": "pool_meta",
    "tvlUsd": "tvl_usd",
    "volumeUsd1d": "volume_usd_1d",
    "volumeUsd7d": "volume_usd_7d",
    "apy": "apy_pct",
}


def fetch_pools() -> list[dict]:
    """Return every pool DefiLlama tracks."""
    response = requests.get(POOLS_URL, timeout=60)
    response.raise_for_status()
    return response.json()["data"]


def select_pools(
    pools: list[dict], project: str, chain: str | None = None, limit: int = 100
) -> list[dict]:
    """Return the largest pools (by TVL) for a project, optionally on one chain.

    A project matches itself and its versions: "uniswap" includes "uniswap-v3".
    """
    project = project.lower()
    version = re.compile(rf"{re.escape(project)}(-v\d+)?")
    matches = [
        pool
        for pool in pools
        if version.fullmatch(pool["project"].lower())
        and (chain is None or pool["chain"].lower() == chain.lower())
    ]
    matches.sort(key=lambda pool: pool.get("tvlUsd") or 0, reverse=True)
    return matches[:limit]


def to_csv(pools: list[dict], fetched_at: datetime) -> str:
    """Render pools as CSV, stamping each row with the fetch time."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow([*COLUMNS.values(), "fetched_at"])
    timestamp = fetched_at.strftime("%Y-%m-%d %H:%M:%S")
    for pool in pools:
        writer.writerow([*(pool.get(field) for field in COLUMNS), timestamp])
    return buffer.getvalue()


def table_name(value: str) -> str:
    """Validate a Dune table name (argparse type)."""
    if not re.fullmatch(r"[a-z][a-z0-9_]*", value):
        raise argparse.ArgumentTypeError(
            "use lowercase letters, digits and underscores, starting with a letter"
        )
    return value


def positive_int(value: str) -> int:
    """Parse an integer of at least 1 (argparse type)."""
    if not value.isdecimal() or int(value) < 1:
        raise argparse.ArgumentTypeError("must be a whole number of at least 1")
    return int(value)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", default="uniswap", help="DefiLlama project (default: uniswap)")
    parser.add_argument("--chain", help="only include this chain, e.g. Ethereum")
    parser.add_argument("--limit", type=positive_int, default=100, help="maximum pools (default: 100)")
    parser.add_argument("--table", type=table_name, default="defi_pools", help="Dune table name; existing data is replaced")
    parser.add_argument("--private", action="store_true", help="make the Dune table private")
    parser.add_argument("--csv", type=Path, metavar="FILE", help="write a CSV file instead of uploading")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    api_key = os.environ.get("DUNE_API_KEY")
    if not args.csv and not api_key:
        print("Set DUNE_API_KEY, or use --csv FILE to skip the upload.", file=sys.stderr)
        return 1

    try:
        pools = select_pools(fetch_pools(), args.project, args.chain, args.limit)
        if not pools:
            print("No matching pools found.", file=sys.stderr)
            return 1
        data = to_csv(pools, datetime.now(timezone.utc))

        if args.csv:
            args.csv.write_text(data, encoding="utf-8")
            print(f"Wrote {len(pools)} pools to {args.csv}")
        else:
            client = DuneClient(api_key, request_timeout=60)
            result = client.upload_csv(
                table_name=args.table,
                data=data,
                description=f"{args.project} pools from DefiLlama",
                is_private=args.private,
            )
            print(f"Uploaded {len(pools)} pools to Dune table {result.table_name}")
    except (requests.RequestException, DuneError, OSError) as error:
        print(f"Failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
