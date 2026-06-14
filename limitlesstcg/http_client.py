"""HTTP client with rate limiting and retry logic for LimitlessTCG."""

import random
import time

import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from config import Config


class HttpClient:
    """Wraps a requests.Session with rate limiting and retries."""

    def __init__(self, config: Config):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": config.user_agent})

    def _apply_rate_limit(self) -> None:
        """Sleep for the configured base delay plus jitter."""
        delay = self.config.rate_limit_delay + random.uniform(
            0, self.config.rate_limit_jitter
        )
        time.sleep(delay)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((requests.RequestException, IOError)),
        reraise=True,
    )
    def _get(self, url: str) -> requests.Response:
        """Issue a GET request with retry on transient failures."""
        response = self.session.get(url, timeout=self.config.request_timeout)
        response.raise_for_status()
        return response

    def get_html(self, url: str, verbose: bool = False) -> str:
        """Fetch a URL and return its HTML body, applying rate limiting.

        Args:
            url: Full URL to fetch.
            verbose: Print verbose output.

        Returns:
            Response body as text.
        """
        try:
            if verbose:
                print(f"  GET {url}")
            response = self._get(url)
            return response.text
        finally:
            self._apply_rate_limit()
