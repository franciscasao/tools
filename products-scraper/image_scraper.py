"""Google Images scraping using Playwright."""

import random
import time
from urllib.parse import quote_plus
from playwright.sync_api import sync_playwright, Browser, Page, Playwright

from config import Config


class ImageScraper:
    """Scrapes image URLs from Google Images using Playwright."""

    GOOGLE_IMAGES_URL = "https://www.google.com/search?tbm=isch&q="

    def __init__(self, config: Config, headless: bool = True):
        self.config = config
        self.headless = headless
        self._playwright: Playwright | None = None
        self._browser: Browser | None = None

    def __enter__(self) -> "ImageScraper":
        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=self.headless)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        if self._browser:
            self._browser.close()
        if self._playwright:
            self._playwright.stop()

    def _apply_rate_limit(self) -> None:
        """Apply rate limiting with jitter to avoid detection."""
        delay = self.config.rate_limit_delay + random.uniform(
            0, self.config.rate_limit_jitter
        )
        time.sleep(delay)

    def _extract_image_urls(self, page: Page, max_images: int) -> list[str]:
        """Extract image URLs from Google Images search results page."""
        urls = []

        # Wait for images to load
        page.wait_for_selector("img", timeout=10000)

        # Get all image elements from search results
        # Google Images uses different selectors, we look for actual image thumbnails
        images = page.query_selector_all("img[src^='http']")

        for img in images:
            if len(urls) >= max_images:
                break

            src = img.get_attribute("src")
            if not src:
                continue

            # Skip Google's UI images and icons
            if "google" in src.lower() and "ggpht" not in src:
                continue
            if "gstatic.com/images" in src:
                continue

            # Try to get the data-src or higher quality source
            data_src = img.get_attribute("data-src")
            if data_src and data_src.startswith("http"):
                src = data_src

            urls.append(src)

        # Also try to get full-size image URLs by clicking on thumbnails
        if len(urls) < max_images:
            thumbnails = page.query_selector_all("[data-id] img")
            for thumb in thumbnails[:max_images]:
                if len(urls) >= max_images:
                    break
                try:
                    thumb.click()
                    time.sleep(0.5)

                    # Look for the large image panel
                    large_img = page.query_selector(
                        "img[src^='http'][style*='max-width']"
                    )
                    if large_img:
                        large_src = large_img.get_attribute("src")
                        if large_src and large_src not in urls:
                            urls.append(large_src)
                except Exception:
                    continue

        return urls[:max_images]

    def search_images(
        self, query: str, max_images: int = 5, verbose: bool = False
    ) -> list[str]:
        """Search Google Images and return image URLs.

        Args:
            query: Search query string
            max_images: Maximum number of image URLs to return
            verbose: Print verbose output

        Returns:
            List of image URLs
        """
        if not self._browser:
            raise RuntimeError("Scraper not initialized. Use with context manager.")

        if verbose:
            print(f"  Searching Google Images for: {query}")

        page = self._browser.new_page()
        try:
            url = f"{self.GOOGLE_IMAGES_URL}{quote_plus(query)}"
            page.goto(url, wait_until="domcontentloaded")

            # Handle consent dialog if present (EU/UK)
            try:
                consent_button = page.query_selector(
                    "button:has-text('Accept all'), button:has-text('Reject all')"
                )
                if consent_button:
                    consent_button.click()
                    time.sleep(1)
            except Exception:
                pass

            urls = self._extract_image_urls(page, max_images)

            if verbose:
                print(f"  Found {len(urls)} image URLs")

            return urls
        finally:
            page.close()
            self._apply_rate_limit()

    def search_product_images(
        self,
        sku_code: str | None,
        product_name: str,
        max_images: int = 5,
        verbose: bool = False,
    ) -> list[str]:
        """Search for product images, trying SKU first then falling back to name.

        Args:
            sku_code: Product SKU code (tried first if provided)
            product_name: Product name (fallback)
            max_images: Maximum number of images to find
            verbose: Print verbose output

        Returns:
            List of image URLs
        """
        urls = []

        # Try SKU code first if available
        if sku_code:
            urls = self.search_images(sku_code, max_images, verbose)

        # Fall back to product name if no results
        if len(urls) < max_images:
            remaining = max_images - len(urls)
            if verbose and sku_code:
                print(f"  SKU search found {len(urls)} images, trying product name...")
            name_urls = self.search_images(product_name, remaining, verbose)
            # Add unique URLs
            for url in name_urls:
                if url not in urls:
                    urls.append(url)

        return urls[:max_images]
