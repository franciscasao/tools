"""Configuration management for the LimitlessTCG sellability scraper."""

import os
from dataclasses import dataclass
from dotenv import load_dotenv


@dataclass
class Config:
    """Application configuration loaded from environment variables."""

    base_url: str = "https://limitlesstcg.com"
    decks_path: str = "/decks"

    db_path: str = "limitlesstcg.db"
    progress_file: str = ".scraper_progress.json"
    csv_output: str = "cards_by_set.csv"

    # Scraping settings
    rate_limit_delay: float = 1.5
    rate_limit_jitter: float = 1.0
    request_timeout: int = 30
    max_retries: int = 3

    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )

    scrape_sets: bool = False

    @classmethod
    def from_env(cls) -> "Config":
        """Load configuration from environment variables, falling back to defaults."""
        load_dotenv()

        defaults = cls()
        return cls(
            base_url=os.getenv("LIMITLESS_BASE_URL", defaults.base_url),
            decks_path=os.getenv("DECKS_PATH", defaults.decks_path),
            db_path=os.getenv("DB_PATH", defaults.db_path),
            progress_file=os.getenv("PROGRESS_FILE", defaults.progress_file),
            csv_output=os.getenv("CSV_OUTPUT", defaults.csv_output),
            rate_limit_delay=float(
                os.getenv("RATE_LIMIT_DELAY", defaults.rate_limit_delay)
            ),
            rate_limit_jitter=float(
                os.getenv("RATE_LIMIT_JITTER", defaults.rate_limit_jitter)
            ),
            request_timeout=int(
                os.getenv("REQUEST_TIMEOUT", defaults.request_timeout)
            ),
            max_retries=int(os.getenv("MAX_RETRIES", defaults.max_retries)),
            user_agent=os.getenv("USER_AGENT", defaults.user_agent),
            scrape_sets=os.getenv("SCRAPE_SETS", "false").lower()
            in ("1", "true", "yes"),
        )
