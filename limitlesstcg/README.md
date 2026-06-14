# LimitlessTCG Sellability Scraper

A Python CLI that scrapes the current Standard metagame from
[limitlesstcg.com](https://limitlesstcg.com/decks), collects every card
used across the top archetypes, and ranks each card by a **sellability
score** -- how in-demand it is among competitive players, multiplied by
its resale price. Results are grouped by set/expansion (the "booster
pack" the card comes from), so you can scan your physical collection
against it and spot cards worth selling.

## Features

- Scrapes the top metagame archetypes from `/decks`
- For each archetype, scrapes the detailed card breakdown (`/decks/{id}/cards`)
  -- every card, its average copies per deck, and its TCGplayer USD price
- Optionally scrapes `/cards` for full set names
- Stores raw data in SQLite (resumable, idempotent re-runs)
- Exports a CSV grouped by set, sorted by sellability within each set
- Prints a top-20 "most sellable cards" summary at the end of each run

## Install

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Configuration

Copy `.env.example` to `.env` and adjust if needed. All settings have
sensible defaults -- no credentials are required.

| Variable | Default | Description |
|---|---|---|
| `LIMITLESS_BASE_URL` | `https://limitlesstcg.com` | Site base URL |
| `DB_PATH` | `limitlesstcg.db` | SQLite database file |
| `CSV_OUTPUT` | `cards_by_set.csv` | CSV report path |
| `PROGRESS_FILE` | `.scraper_progress.json` | Resume progress file |
| `RATE_LIMIT_DELAY` / `RATE_LIMIT_JITTER` | `1.5` / `1.0` | Delay (seconds) between requests, plus random jitter |
| `REQUEST_TIMEOUT` | `30` | HTTP timeout (seconds) |
| `MAX_RETRIES` | `3` | Retries on transient HTTP failures |
| `SCRAPE_SETS` | `false` | Also scrape `/cards` for full set names |

## Usage

```bash
# Full run: scrape the metagame, write SQLite + CSV
python main.py

# Also fetch full set names (Twilight Masquerade, Chaos Rising, etc.)
python main.py --scrape-sets

# Test without writing to the database/CSV
python main.py --dry-run --limit 2 --verbose

# Re-scrape everything from scratch
python main.py --reset

# Regenerate the CSV from the existing database without scraping
python main.py --export-only
```

## Output

### `cards_by_set.csv`

One row per unique card (`set_code` + `number`), grouped by set and
sorted by `sellability_score` (descending) within each set:

| Column | Meaning |
|---|---|
| `set_code` / `set_name` | The booster pack the card belongs to |
| `card_name` / `number` / `category` | Card identity (Pokemon/Trainer/Energy) |
| `archetype_count` | How many top archetypes play this card |
| `weighted_demand` | Sum of (avg copies per deck × archetype meta share%) -- how widely and heavily it's played |
| `price_usd` | Highest observed TCGplayer USD price |
| `sellability_score` | `weighted_demand × price_usd` -- the combined "people want this and it's worth something" ranking |

### `limitlesstcg.db`

Raw scraped data: `archetypes`, `deck_cards`, and (if `--scrape-sets`) `sets`.
Query it directly for custom analysis, e.g.:

```bash
sqlite3 limitlesstcg.db "SELECT * FROM deck_cards WHERE setcode='TWM' ORDER BY price_usd DESC LIMIT 10;"
```

## Resume

Progress is tracked per-archetype in `.scraper_progress.json`. If
interrupted (Ctrl+C), re-running `python main.py` skips archetypes
already marked complete. Use `--reset` to start over.

## Verification Steps

1. `python main.py --dry-run --limit 2 --verbose` -- confirms `/decks`
   parses ~25 archetypes and two `/cards` pages parse cards correctly.
2. `python main.py --scrape-sets --verbose` -- full run.
3. `sqlite3 limitlesstcg.db "SELECT COUNT(*) FROM deck_cards;"` -- sanity
   check row counts.
4. Open `cards_by_set.csv` and confirm rows are grouped by set and sorted
   by `sellability_score` within each set.
5. `python main.py --export-only` -- regenerates the CSV from the
   existing database with no network calls.
