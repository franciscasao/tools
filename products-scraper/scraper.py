#!/usr/bin/env python3
"""Main CLI entry point for the product image scraper."""

import argparse
import signal
import sys
from pathlib import Path

from tqdm import tqdm

from config import Config
from database import Database, Product
from image_downloader import ImageDownloader
from image_scraper import ImageScraper
from progress_tracker import ProgressTracker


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
        print("\nShutdown requested. Finishing current product...")
        self.shutdown_requested = True


def process_product(
    product: Product,
    scraper: ImageScraper,
    downloader: ImageDownloader,
    output_dir: Path,
    num_images: int,
    dry_run: bool,
    verbose: bool,
) -> tuple[bool, int]:
    """Process a single product.

    Returns:
        Tuple of (success, images_downloaded)
    """
    product_dir = output_dir / product.product_id

    if verbose:
        print(f"\nProcessing: {product.name} (ID: {product.product_id})")

    try:
        # Search for images
        urls = scraper.search_product_images(
            sku_code=product.sku_code,
            product_name=product.name,
            max_images=num_images,
            verbose=verbose,
        )

        if not urls:
            if verbose:
                print("  No images found")
            return True, 0

        if dry_run:
            if verbose:
                print(f"  [DRY RUN] Would download {len(urls)} images")
            return True, len(urls)

        # Download images
        downloaded = downloader.download_images(urls, product_dir, verbose)

        if verbose:
            print(f"  Downloaded {len(downloaded)}/{len(urls)} images")

        return True, len(downloaded)

    except Exception as e:
        if verbose:
            print(f"  Error: {e}")
        return False, 0


def main():
    parser = argparse.ArgumentParser(
        description="Scrape product images from Google Images based on Supabase database",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python scraper.py --output ./images/
  python scraper.py -o ./images/ -n 5 --limit 100 --resume --verbose
  python scraper.py -o ./images/ --dry-run
        """,
    )

    parser.add_argument(
        "-o", "--output", required=True, type=Path, help="Output directory for images"
    )
    parser.add_argument(
        "-n",
        "--num-images",
        type=int,
        default=5,
        help="Number of images per product (default: 5)",
    )
    parser.add_argument(
        "--limit", type=int, help="Maximum number of products to process"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview without downloading (test search)",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="Enable verbose output"
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        default=True,
        help="Run browser in headless mode (default: True)",
    )
    parser.add_argument(
        "--no-headless",
        action="store_false",
        dest="headless",
        help="Show browser window for debugging",
    )

    args = parser.parse_args()

    # Load configuration
    try:
        config = Config.from_env()
    except ValueError as e:
        print(f"Configuration error: {e}")
        print("Please check your .env file")
        sys.exit(1)

    # Setup output directory and progress tracking
    args.output.mkdir(parents=True, exist_ok=True)
    progress_file = args.output / ".scraper_progress.json"
    tracker = ProgressTracker(progress_file)

    # Setup graceful shutdown
    shutdown = GracefulShutdown(tracker)

    # Connect to database
    print("Connecting to Supabase...")
    try:
        db = Database(config)
        products = db.fetch_products(limit=args.limit)
        print(f"Found {len(products)} products")
    except Exception as e:
        print(f"Database error: {e}")
        sys.exit(1)

    tracker.set_total(len(products))

    # Filter out already processed products
    original_count = len(products)
    products = [p for p in products if not tracker.is_completed(p.product_id)]
    skipped = original_count - len(products)
    if skipped > 0:
        print(f"Skipping {skipped} already processed products")

    if not products:
        print("No products to process")
        summary = tracker.get_summary()
        print(f"\nSummary: {summary['processed']} processed, {summary['downloaded']} images downloaded, {summary['failed']} failed")
        return

    # Initialize scraper and downloader
    downloader = ImageDownloader(config)

    print(f"\nStarting scrape ({'dry run' if args.dry_run else 'downloading'})...")

    with ImageScraper(config, headless=args.headless) as scraper:
        progress_bar = tqdm(products, desc="Products", disable=args.verbose)

        for product in progress_bar:
            if shutdown.shutdown_requested:
                break

            progress_bar.set_postfix_str(product.product_id[:20])

            success, images = process_product(
                product=product,
                scraper=scraper,
                downloader=downloader,
                output_dir=args.output,
                num_images=args.num_images,
                dry_run=args.dry_run,
                verbose=args.verbose,
            )

            if success:
                tracker.mark_completed(product.product_id, images)
            else:
                tracker.mark_failed(product.product_id, "Processing failed")

    # Print summary
    summary = tracker.get_summary()
    print(f"\n{'='*50}")
    print("Summary:")
    print(f"  Total products: {summary['total']}")
    print(f"  Processed: {summary['processed']}")
    print(f"  Images downloaded: {summary['downloaded']}")
    print(f"  Failed: {summary['failed']}")
    print(f"  Remaining: {summary['remaining']}")
    print(f"\nProgress saved to: {progress_file}")


if __name__ == "__main__":
    main()
