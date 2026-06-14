"""Pure HTML-to-dataclass parsing for limitlesstcg.com pages.

No network or filesystem access happens here -- every function takes raw
HTML and returns dataclasses, so this module can be unit-tested against
saved fixtures independently of the scraper/HTTP layer.
"""

import re
from dataclasses import dataclass
from typing import Optional

from bs4 import BeautifulSoup


@dataclass
class Archetype:
    """A metagame archetype row from /decks."""

    deck_id: str
    name: str
    is_ex: bool
    points: int
    share: float  # percent, e.g. 45.39


@dataclass
class CardEntry:
    """A single card used within an archetype, from /decks/{id}/cards."""

    setcode: str
    number: str
    name: str
    avg_count: float
    price_usd: Optional[float]
    category: str  # "Pokemon", "Trainer", or "Energy"


@dataclass
class SetInfo:
    """A set/expansion ("booster pack") listed on /cards."""

    setcode: str
    full_name: str
    release_date: Optional[str]


def _parse_money(text: str) -> Optional[float]:
    """Parse a price string like '$1.23' or '1,234.56' into a float."""
    if not text:
        return None
    cleaned = re.sub(r"[^0-9.]", "", text)
    if not cleaned:
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_percent(text: str) -> Optional[float]:
    """Parse a percent string like '45.39%' into a float (45.39)."""
    if not text:
        return None
    cleaned = text.strip().rstrip("%")
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_archetypes(html: str) -> list[Archetype]:
    """Parse the metagame archetype table from /decks.

    Returns one Archetype per data row. Header/sub-heading rows and any
    malformed rows are skipped rather than raising.
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("table.data-table.striped")
    if table is None:
        return []

    archetypes = []
    for row in table.select("tr"):
        try:
            cells = row.find_all("td")
            if len(cells) < 5:
                continue

            link = cells[2].find("a")
            if link is None or not link.get("href"):
                continue

            match = re.search(r"/decks/([^/?]+)", link["href"])
            if not match:
                continue
            deck_id = match.group(1)

            annotation = link.find("span", class_="annotation")
            is_ex = annotation is not None and "ex" in annotation.get_text(
                strip=True
            ).lower()

            # Name without the annotation span.
            name = link.get_text(" ", strip=True)
            if annotation is not None:
                name = name.replace(annotation.get_text(strip=True), "").strip()

            points_text = cells[3].get_text(strip=True)
            points = int(points_text) if points_text.isdigit() else 0

            share = _parse_percent(cells[4].get_text(strip=True)) or 0.0

            archetypes.append(
                Archetype(
                    deck_id=deck_id,
                    name=name,
                    is_ex=is_ex,
                    points=points,
                    share=share,
                )
            )
        except Exception:
            continue

    return archetypes


def parse_deck_cards(html: str) -> list[CardEntry]:
    """Parse the detailed card breakdown from /decks/{id}/cards.

    Cards live in `.decklist-card` elements with `data-set`/`data-number`
    attributes, grouped under `.decklist-column-heading` headers
    ("Pokémon (..)", "Trainer (..)", "Energy (..)"). Cards lacking a
    set/number (no resale identity) are skipped.
    """
    soup = BeautifulSoup(html, "html.parser")
    cards = []

    for column in soup.select(".decklist-column"):
        heading = column.find(class_="decklist-column-heading")
        category = "Unknown"
        if heading is not None:
            heading_text = heading.get_text(strip=True)
            category = re.sub(r"\s*\(.*\)$", "", heading_text).strip()

        for card_div in column.select(".decklist-card"):
            try:
                setcode = card_div.get("data-set", "").strip()
                number = card_div.get("data-number", "").strip()
                if not setcode or not number:
                    continue

                name_el = card_div.find(class_="card-name")
                name = name_el.get_text(strip=True) if name_el else ""

                count_el = card_div.find(class_="card-count")
                avg_count = 0.0
                if count_el is not None:
                    try:
                        avg_count = float(count_el.get_text(strip=True))
                    except ValueError:
                        avg_count = 0.0

                price_el = card_div.select_one(".card-price.usd")
                price_usd = (
                    _parse_money(price_el.get_text(strip=True))
                    if price_el is not None
                    else None
                )

                cards.append(
                    CardEntry(
                        setcode=setcode,
                        number=number,
                        name=name,
                        avg_count=avg_count,
                        price_usd=price_usd,
                        category=category,
                    )
                )
            except Exception:
                continue

    return cards


def parse_sets(html: str) -> list[SetInfo]:
    """Parse the set/expansion list from /cards.

    Sub-heading rows (era separators) and malformed rows are skipped.
    """
    soup = BeautifulSoup(html, "html.parser")
    table = soup.select_one("table.data-table.sets-table")
    if table is None:
        return []

    sets = []
    for row in table.select("tr"):
        try:
            if row.find("th") is not None:
                continue  # header / sub-heading row

            cells = row.find_all("td")
            if len(cells) < 2:
                continue

            name_link = cells[0].find("a")
            if name_link is None:
                continue

            code_span = name_link.find("span", class_="code")
            setcode = code_span.get_text(strip=True) if code_span else None
            if not setcode:
                continue

            full_name = name_link.get_text(" ", strip=True)
            if code_span is not None:
                full_name = full_name.replace(
                    code_span.get_text(strip=True), ""
                ).strip()

            release_date = cells[1].get_text(strip=True) or None

            sets.append(
                SetInfo(
                    setcode=setcode, full_name=full_name, release_date=release_date
                )
            )
        except Exception:
            continue

    return sets
