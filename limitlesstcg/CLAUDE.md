# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Python CLI tool that scrapes the current Standard metagame from
limitlesstcg.com, aggregates card demand across the top archetypes, and
ranks every card by a sellability score (demand × resale price), grouped
by set/expansion. Goal: help the user identify which cards in their
physical collection are worth selling to competitive players.

## Development Commands

```bash
# Install dependencies (uses venv)
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Full run
python main.py

# Also scrape full set names from /cards
python main.py --scrape-sets

# Test without writing to DB/CSV
python main.py --dry-run --limit 2 --verbose

# Re-scrape everything
python main.py --reset

# Regenerate CSV from existing DB only
python main.py --export-only
```

## Architecture

- **main.py** - CLI entry point: argument parsing, main loop, graceful
  shutdown (SIGINT/SIGTERM), end-of-run summary + CSV export
- **config.py** - `Config` dataclass loaded from `.env` (all values
  defaulted -- no required secrets)
- **http_client.py** - `requests.Session` wrapper with jittered rate
  limiting and tenacity retry on transient failures
- **parsers.py** - Pure HTML → dataclass parsing (BeautifulSoup), no
  network/IO. This is where all CSS selectors live -- the most fragile
  dependency since it depends on limitlesstcg's HTML structure
- **scraper.py** - `LimitlessScraper`: orchestrates `http_client` +
  `parsers` into `fetch_archetypes()`, `fetch_deck_cards(deck_id)`,
  `fetch_sets()`
- **database.py** - SQLite persistence (`archetypes`, `deck_cards`,
  `sets` tables), idempotent upserts
- **aggregate.py** - The sellability scoring SQL + `CardScore` dataclass
- **export.py** - CSV export + console top-20 summary
- **progress_tracker.py** - JSON-based progress persistence for resume,
  keyed by archetype deck ID

## Data Flow

1. `GET /decks` → parse ~25 metagame archetypes (deck_id, name, points,
   meta share %)
2. For each archetype, `GET /decks/{id}/cards` → parse every card used
   (set code, number, name, avg copies per deck, USD price, category)
3. Optionally `GET /cards` → parse full set names/release dates
4. All of the above upserted into SQLite (`limitlesstcg.db`)
5. `aggregate.AGGREGATION_SQL` groups by `(setcode, number)` across all
   archetypes and computes:
   - `weighted_demand = SUM(avg_count * archetype_share)`
   - `price_usd = MAX(price_usd)` seen for that card
   - `sellability_score = weighted_demand * price_usd`
6. Results exported to `cards_by_set.csv`, grouped by set, sorted by
   sellability score within each set
7. Progress saved to `.scraper_progress.json` after each archetype

## Key Configuration

Environment variables (`.env`, see `.env.example`) -- all optional with
defaults in `config.py`:
- `DB_PATH`, `CSV_OUTPUT`, `PROGRESS_FILE` -- output locations
- `RATE_LIMIT_DELAY` / `RATE_LIMIT_JITTER` -- 1.5s + 0-1s jitter between requests
- `REQUEST_TIMEOUT` -- 30s
- `MAX_RETRIES` -- 3
- `SCRAPE_SETS` -- whether to also fetch `/cards` for full set names

## Tuning the sellability score

The price used per card is `MAX(price_usd)` across all archetypes that
play it (an optimistic resale estimate). To use a more conservative
average, change `MAX(dc.price_usd)` to `AVG(dc.price_usd)` in
`aggregate.AGGREGATION_SQL`, then re-run `python main.py --export-only`
to regenerate the CSV without re-scraping.

## HTML selectors (parsers.py)

- `/decks`: `table.data-table.striped` rows; deck ID from
  `a[href="/decks/{ID}"]`; "ex" suffix from `span.annotation`; share %
  from the last `<td>`.
- `/decks/{id}/cards`: `.decklist-card` elements carry `data-set` and
  `data-number` attributes directly (no need to parse hrefs). Category
  comes from the enclosing `.decklist-column-heading` text (strip the
  trailing `(N.NN)`). Price comes from `.card-price.usd` -- **must**
  exclude `.card-price.eur.hidden`, which holds the EUR price.
- `/cards`: `table.data-table.sets-table` rows; skip `<th>` sub-heading
  rows (era separators); set code from `span.code` inside the name link.
