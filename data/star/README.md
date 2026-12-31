# The star schema, exported from the database

Written by `scripts/export_star.py`, which reads the same Postgres tables the dashboard reads:

    DATABASE_URL=... python scripts/export_star.py            # writes data/star/
    DATABASE_URL=... python scripts/export_star.py /tmp/star  # somewhere else

| file | grain | keys |
| --- | --- | --- |
| `fact_order.csv` | one month, one state | `date_key` → `dim_date`, `state` → `dim_state` |
| `fact_item.csv` | one month, one state, one category | `date_key`, `state`, `category` → `dim_category` |
| `fact_payment.csv` | one month, one state, one payment type | `date_key`, `state` |
| `dim_date.csv` | one month (`YYYY-MM`) | `date_key`, with its year and month number |
| `dim_state.csv` | one Brazilian state code | `state` |
| `dim_category.csv` | one product category | `category` |

In Power BI: relate each fact on `date_key` → `dim_date`, `state` → `dim_state`, and
`fact_item[category]` → `dim_category`. Order volume, revenue, lateness and payment mix then filter
against the same two slicers, which is what the dashboard does with WHERE clauses.

The counts come from the published Olist cube (99k orders), not from a sample: 533 order facts,
11,657 item facts, 1,612 payment facts, over 20 months, 27 states and 74 categories.
