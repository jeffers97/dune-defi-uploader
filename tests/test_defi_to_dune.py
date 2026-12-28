import csv
import io
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

import defi_to_dune as app


def pool(project, chain="Ethereum", tvl=1, **extra):
    return {"pool": "id", "project": project, "chain": chain, "symbol": "A-B", "tvlUsd": tvl, **extra}


POOLS = [
    pool("uniswap-v3", tvl=5),
    pool("uniswap-v2", "Base", tvl=9),
    pool("uniswap-clone", tvl=99),
    pool("aave-v3", tvl=50),
    pool("uniswap-v4", tvl=None),
]


def test_select_matches_versions_and_sorts_by_tvl():
    result = app.select_pools(POOLS, "Uniswap")
    assert [p["project"] for p in result] == ["uniswap-v2", "uniswap-v3", "uniswap-v4"]


def test_select_filters_chain_and_limits():
    assert len(app.select_pools(POOLS, "uniswap", limit=1)) == 1
    assert app.select_pools(POOLS, "uniswap", "base")[0]["chain"] == "Base"


def test_csv_handles_missing_values_and_commas():
    text = app.to_csv([pool("x", poolMeta="a, b")], datetime(2026, 1, 2, tzinfo=timezone.utc))
    row = next(csv.DictReader(io.StringIO(text)))
    assert row["pool_meta"] == "a, b"
    assert row["volume_usd_1d"] == ""
    assert row["fetched_at"] == "2026-01-02 00:00:00"


@pytest.mark.parametrize("args", [["--table", "1bad"], ["--table", "a-b"], ["--limit", "0"]])
def test_invalid_arguments_are_rejected(args):
    with pytest.raises(SystemExit):
        app.parse_args(args)


def test_missing_key_stops_before_fetching(monkeypatch):
    monkeypatch.delenv("DUNE_API_KEY", raising=False)
    monkeypatch.setattr(app, "fetch_pools", lambda: pytest.fail("should not fetch"))
    assert app.main([]) == 1


def test_upload_sends_csv_to_dune(monkeypatch):
    sent = {}

    class FakeClient:
        def __init__(self, key, request_timeout):
            sent["key"] = key

        def upload_csv(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(table_name=kwargs["table_name"])

    monkeypatch.setenv("DUNE_API_KEY", "test-key")
    monkeypatch.setattr(app, "DuneClient", FakeClient)
    monkeypatch.setattr(app, "fetch_pools", lambda: POOLS)
    assert app.main(["--table", "my_pools", "--private"]) == 0
    assert sent["key"] == "test-key"
    assert sent["table_name"] == "my_pools"
    assert sent["is_private"] is True
    assert sent["data"].count("\n") == 4
