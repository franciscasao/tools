# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

A Python CLI tool that scrapes product images from Google Images based on product data stored in a Supabase database. Uses Playwright for browser automation and supports resume capability for interrupted scrapes.

## Development Commands

```bash
# Install dependencies (uses venv)
pip install -r requirements.txt

# Install Playwright browser
playwright install chromium

# Run scraper
python scraper.py --output ./images/

# Test without downloading (dry run)
python scraper.py --output ./images/ --dry-run --limit 5 --verbose

# Resume interrupted scrape
python scraper.py --output ./images/ --resume

# Debug with visible browser
python scraper.py --output ./images/ --no-headless --verbose
```

## Architecture

The codebase follows a modular design with clear separation of concerns:

- **scraper.py** - CLI entry point with argument parsing, main loop, and graceful shutdown handling (SIGINT/SIGTERM)
- **config.py** - Configuration dataclass loaded from `.env` file (Supabase credentials + scraping settings)
- **database.py** - Supabase client wrapper with `Product` dataclass and fetch operations
- **image_scraper.py** - Playwright-based Google Images scraper with rate limiting. Uses context manager pattern for browser lifecycle
- **image_downloader.py** - HTTP image downloader with retry logic (tenacity), image validation (PIL), and automatic file extension detection
- **progress_tracker.py** - JSON-based progress persistence for resume capability. Tracks per-product status (pending/completed/failed)

## Data Flow

1. Products fetched from Supabase (`product_id`, `sku_code`, `name`)
2. For each product, search Google Images using SKU code first, fallback to product name
3. Download images that meet minimum size requirements (200x200)
4. Save to `output_dir/{product_id}/image_XX.{ext}`
5. Progress saved to `.scraper_progress.json` after each product

## Key Configuration

Environment variables (`.env`):
- `SUPABASE_URL` - Required
- `SUPABASE_KEY` - Required
- `PRODUCTS_TABLE` - Defaults to "products"

Hardcoded defaults in `config.py`:
- Rate limit: 2s + 0-1s jitter between requests
- Minimum image size: 200x200 pixels
- Download timeout: 30s
- Max retries: 3
