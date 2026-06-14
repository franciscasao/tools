"""Configuration management for the product image scraper."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv


@dataclass
class Config:
    """Application configuration loaded from environment variables."""

    supabase_url: str
    supabase_key: str
    products_table: str

    # Scraping settings
    rate_limit_delay: float = 2.0
    rate_limit_jitter: float = 1.0
    min_image_width: int = 200
    min_image_height: int = 200
    download_timeout: int = 30
    max_retries: int = 3

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables."""
        load_dotenv()

        supabase_url = os.getenv("SUPABASE_URL")
        supabase_key = os.getenv("SUPABASE_KEY")
        products_table = os.getenv("PRODUCTS_TABLE", "products")

        if not supabase_url:
            raise ValueError("SUPABASE_URL environment variable is required")
        if not supabase_key:
            raise ValueError("SUPABASE_KEY environment variable is required")

        return cls(
            supabase_url=supabase_url,
            supabase_key=supabase_key,
            products_table=products_table,
        )
