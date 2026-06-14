"""CSV export and console summaries for the sellability report."""

import csv

from aggregate import CardScore


CSV_FIELDS = [
    "set_code",
    "set_name",
    "card_name",
    "number",
    "category",
    "archetype_count",
    "weighted_demand",
    "price_usd",
    "sellability_score",
]


def export_csv(rows: list[CardScore], path: str, verbose: bool = False) -> None:
    """Write the sellability report to CSV, grouped by set.

    Rows are expected to already be ordered by set code, then sellability
    score descending (as returned by ``Database.fetch_aggregation``).
    """
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "set_code": row.setcode,
                    "set_name": row.set_name or "",
                    "card_name": row.card_name,
                    "number": row.number,
                    "category": row.category,
                    "archetype_count": row.archetype_count,
                    "weighted_demand": round(row.weighted_demand, 2),
                    "price_usd": round(row.price_usd, 2) if row.price_usd else "",
                    "sellability_score": round(row.sellability_score, 2),
                }
            )

    if verbose:
        print(f"  Wrote {len(rows)} rows to {path}")


def print_top_summary(rows: list[CardScore], n: int = 20) -> None:
    """Print the top-N cards overall, ranked by sellability score."""
    top = sorted(rows, key=lambda r: r.sellability_score, reverse=True)[:n]

    print(f"\nTop {len(top)} cards by sellability score:")
    print(f"{'Set':<6} {'#':<6} {'Card':<28} {'Price':>8} {'Score':>10}")
    print("-" * 62)
    for row in top:
        price = f"${row.price_usd:.2f}" if row.price_usd else "-"
        print(
            f"{row.setcode:<6} {row.number:<6} {row.card_name[:28]:<28} "
            f"{price:>8} {row.sellability_score:>10.2f}"
        )
