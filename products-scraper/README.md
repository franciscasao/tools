# Product Image Scraper

A Python tool to scrape product images from Google Images based on product data stored in a Supabase database.

## Features

- Fetches product data (SKU, name) from Supabase
- Searches Google Images using SKU code first, falls back to product name
- Downloads and validates images (minimum 200x200 pixels)
- Resume capability for interrupted scrapes
- Graceful shutdown with Ctrl+C
- Dry run mode for testing

## Installation

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Install Playwright browser:
   ```bash
   playwright install chromium
   ```

3. Configure environment variables:
   ```bash
   cp .env.example .env
   # Edit .env with your Supabase credentials
   ```

## Configuration

Create a `.env` file with the following variables:

```
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
PRODUCTS_TABLE=products
```

Your Supabase table should have at minimum these columns:
- `product_id` - Unique identifier
- `sku_code` - Product SKU (optional, used for primary search)
- `name` - Product name (used as fallback search)

## Usage

### Basic usage
```bash
python scraper.py --output ./images/
```

### With options
```bash
python scraper.py -o ./images/ -n 5 --limit 100 --resume --verbose
```

### Dry run (preview without downloading)
```bash
python scraper.py -o ./images/ --dry-run
```

### All options
```
-o, --output      Output directory for images (required)
-n, --num-images  Number of images per product (default: 5)
--limit           Maximum number of products to process
--resume          Resume from previous progress
--dry-run         Preview without downloading
-v, --verbose     Enable verbose output
--no-headless     Show browser window (for debugging)
```

## Output Structure

Images are saved to:
```
output_dir/
├── {product_id_1}/
│   ├── image_01.jpg
│   ├── image_02.jpg
│   └── ...
├── {product_id_2}/
│   └── ...
└── .scraper_progress.json
```

## Resume Capability

The scraper automatically saves progress to `.scraper_progress.json` in the output directory. Use `--resume` to continue from where you left off.

Progress is saved after each product, so you can safely interrupt with Ctrl+C.

## Verification Steps

1. Set up `.env` with Supabase credentials
2. Run `playwright install chromium` to install browser
3. Test with `--dry-run --limit 5` to verify database connection and search
4. Run actual scrape with `--limit 10 --verbose` to test full flow
5. Verify images saved to output directory with correct structure
