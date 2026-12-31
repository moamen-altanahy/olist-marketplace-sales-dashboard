"""The star schema is exported from the database, and its keys hold."""
import csv
import os
from pathlib import Path

import pytest

from app import aggregates
from scripts.export_star import export

needs_db = pytest.mark.skipif(not aggregates.enabled(), reason="DATABASE_URL is not set")


def _read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture()
def exported(tmp_path):
    return export(tmp_path), tmp_path


@needs_db
def test_the_export_writes_one_row_per_row_in_the_database(exported):
    counts, _ = exported
    conn = aggregates._connect()
    for table, name in (("olist_order_fact", "fact_order"), ("olist_item_fact", "fact_item"),
                        ("olist_payment_fact", "fact_payment")):
        n = conn.execute("SELECT COUNT(*) AS n FROM " + table).fetchone()["n"]
        assert counts[name] == n, f"{name} is {counts[name]} rows, the database has {n}"
    assert counts["dim_state"] == conn.execute(
        "SELECT COUNT(DISTINCT state) AS n FROM (SELECT state FROM olist_order_fact"
        " UNION SELECT state FROM olist_item_fact UNION SELECT state FROM olist_payment_fact) s"
    ).fetchone()["n"]


@needs_db
def test_every_fact_key_has_its_dimension_row(exported):
    _, path = exported
    dates = {r["date_key"] for r in _read(path / "dim_date.csv")}
    states = {r["state"] for r in _read(path / "dim_state.csv")}
    categories = {r["category"] for r in _read(path / "dim_category.csv")}

    orders = _read(path / "fact_order.csv")
    assert orders, "the order fact is empty"
    assert {r["date_key"] for r in orders} <= dates
    assert {r["state"] for r in orders} <= states

    items = _read(path / "fact_item.csv")
    assert items, "the item fact is empty"
    assert {r["category"] for r in items} <= categories
    assert {r["date_key"] for r in items} <= dates


@needs_db
def test_no_value_came_back_as_a_python_bytes_literal(exported):
    """A database whose encoding the driver cannot read hands back bytes; the CSV must still be text."""
    counts, path = exported
    for name in counts:
        for row in _read(path / f"{name}.csv"):
            for value in row.values():
                assert not value.startswith("b'") and not value.startswith('b"'), f"{name}.csv carries {value!r}"


@needs_db
def test_the_committed_files_are_that_export(exported):
    counts, path = exported
    committed = Path(__file__).resolve().parents[1] / "data" / "star"
    for name, n in counts.items():
        shipped = _read(committed / f"{name}.csv")
        assert list(shipped[0].keys()) == list(_read(path / f"{name}.csv")[0].keys())
        assert len(shipped) == n, f"data/star/{name}.csv is stale: {n} rows in the database"
