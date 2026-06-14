"""Sellability scoring and aggregation across all scraped archetypes."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class CardScore:
    """A single card's aggregated demand/price/sellability, grouped by set."""

    setcode: str
    number: str
    card_name: str
    category: str
    set_name: Optional[str]
    archetype_count: int
    weighted_demand: float
    price_usd: Optional[float]
    sellability_score: float


# Aggregates each unique card (setcode, number) across every scraped
# archetype:
#   - archetype_count: how many distinct archetypes play this card
#   - weighted_demand: sum of (avg copies per deck * archetype meta share%)
#       -- a higher value means the card is both heavily played AND in
#       popular decks
#   - price_usd: the highest observed USD price for the card (an
#       optimistic resale estimate; change MAX(...) to AVG(...) below for
#       a more conservative figure)
#   - sellability_score: weighted_demand * price_usd -- the combined
#       "people want this and it's worth something" signal
#
# Results are grouped by set (booster pack) and sorted by sellability
# within each set, so cards from the same expansion are easy to scan
# together.
AGGREGATION_SQL = """
SELECT
    dc.setcode                                                   AS setcode,
    dc.number                                                    AS number,
    MAX(dc.name)                                                 AS card_name,
    MAX(dc.category)                                             AS category,
    s.full_name                                                  AS set_name,
    COUNT(DISTINCT dc.deck_id)                                    AS archetype_count,
    SUM(dc.avg_count * a.share)                                   AS weighted_demand,
    MAX(dc.price_usd)                                            AS price_usd,
    SUM(dc.avg_count * a.share) * COALESCE(MAX(dc.price_usd), 0) AS sellability_score
FROM deck_cards dc
JOIN archetypes a ON a.deck_id = dc.deck_id
LEFT JOIN sets s ON s.setcode = dc.setcode
GROUP BY dc.setcode, dc.number
ORDER BY dc.setcode ASC, sellability_score DESC
"""
