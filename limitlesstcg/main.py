#!/usr/bin/env python3
"""CLI entry point for the LimitlessTCG sellability scraper.

Scrapes the current Standard metagame on limitlesstcg.com, collects every
card used across the top archetypes, and ranks each card by a sellability
score (demand weighted by archetype popularity, multiplied by resale
price), grouped by set/expansion ("booster pack").
"""

import argparse
import signal
import sys
from pathlib import Path

from tqdm import tqdm

from config import Config
from database import Database
from export import export_csv, print_top_summary
from http_client import HttpClient
from progress_tracker import ProgressTracker
from scraper import LimitlessScraper


class GracefulShutdown:
    """Handle graceful shutdown on Ctrl+C."""

    def __init__(self, tracker: ProgressTracker):
        self.tracker = tracker
        self.shutdown_requested = False
        signal.signal(signal.SIGINT, self._handler)
        signal.signal(signal.SIGTERM, self._handler)

    def _handler(self, signum, frame):
        if self.shutdown_requested:
            print("\nForce quit. Progress saved.")
            sys.exit(1)
        print("\nShutdown requested. Finishing current deck...")
        self.shutdown_requested = True


def main():
    parser = argparse.ArgumentParser(
        description="Scrape limitlesstcg.com metagame decks and rank cards by sellability, grouped by set",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py
  python main.py --dry-run --limit 2 --verbose
  python main.py --scrape-sets --verbose
  python main.py --reset
  python main.py --export-only
        """,
    )

    parser.add_argument("--db", default=None, help="Path to SQLite database file")
    parser.add_argument("--csv", default=None, help="Path to CSV output file")
    parser.add_argument(
        "--limit", type=int, help="Maximum number of archetypes to process"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Fetch and parse without writing to the database or CSV",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable verbose output"
    )
    parser.add_argument(
        "--reset", action="store_true", help="Discard saved progress and re-scrape everything"
    )
    parser.add_argument(
        "--scrape-sets",
        action="store_true",
        help="Also scrape /cards for full set names",
    )
    parser.add_argument(
        "--export-only",
        action="store_true",
        help="Skip scraping; regenerate the CSV from the existing database",
    )

    args = parser.parse_args()

    config = Config.from_env()
    if args.db:
        config.db_path = args.db
    if args.csv:
        config.csv_output = args.csv
    if args.scrape_sets:
        config.scrape_sets = True

    db = Database(config.db_path)
    db.init_schema()

    if args.export_only:
        rows = db.fetch_aggregation()
        export_csv(rows, config.csv_output, verbose=True)
        print_top_summary(rows)
        db.close()
        return

    progress_file = Path(config.progress_file)
    tracker = ProgressTracker(progress_file)
    if args.reset:
        tracker.reset()
        print("Progress reset.")

    shutdown = GracefulShutdown(tracker)

    client = HttpClient(config)
    scraper = LimitlessScraper(config, client)

    print("Fetching metagame archetypes...")
    archetypes = scraper.fetch_archetypes(verbose=args.verbose)
    if args.limit:
        archetypes = archetypes[: args.limit]
    print(f"Found {len(archetypes)} archetypes")

    if not args.dry_run:
        db.upsert_archetypes(archetypes)

    tracker.set_total(len(archetypes))

    # Filter out already-processed decks (resume support)
    original_count = len(archetypes)
    pending = [a for a in archetypes if not tracker.is_completed(a.deck_id)]
    skipped = original_count - len(pending)
    if skipped > 0:
        print(f"Skipping {skipped} already processed archetypes")

    progress_bar = tqdm(pending, desc="Archetypes", disable=args.verbose)
    for archetype in progress_bar:
        if shutdown.shutdown_requested:
            break

        progress_bar.set_postfix_str(archetype.name[:20])

        if args.verbose:
            print(f"\nProcessing: {archetype.name} (deck {archetype.deck_id})")

        try:
            cards = scraper.fetch_deck_cards(archetype.deck_id, verbose=args.verbose)

            if args.dry_run:
                if args.verbose:
                    print(f"  [DRY RUN] Found {len(cards)} cards")
                tracker.mark_completed(archetype.deck_id, len(cards))
                continue

            db.upsert_deck_cards(archetype.deck_id, cards)
            tracker.mark_completed(archetype.deck_id, len(cards))

            if args.verbose:
                print(f"  Saved {len(cards)} cards")

        except Exception as e:
            if args.verbose:
                print(f"  Error: {e}")
            tracker.mark_failed(archetype.deck_id, str(e))

    if config.scrape_sets and not args.dry_run:
        print("\nFetching set list...")
        sets = scraper.fetch_sets(verbose=args.verbose)
        db.upsert_sets(sets)
        print(f"Saved {len(sets)} sets")

    # Print summary
    summary = tracker.get_summary()
    print(f"\n{'='*50}")
    print("Summary:")
    print(f"  Total archetypes: {summary['total']}")
    print(f"  Processed: {summary['processed']}")
    print(f"  Cards collected: {summary['cards_collected']}")
    print(f"  Failed: {summary['failed']}")
    print(f"  Remaining: {summary['remaining']}")
    print(f"\nProgress saved to: {progress_file}")

    if not args.dry_run:
        rows = db.fetch_aggregation()
        export_csv(rows, config.csv_output, verbose=True)
        print_top_summary(rows)
        print(f"\nDatabase: {config.db_path}")
        print(f"CSV report: {config.csv_output}")

    db.close()


if __name__ == "__main__":
    main()
