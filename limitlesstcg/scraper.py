"""Orchestration glue between the HTTP client and the HTML parsers."""

from http_client import HttpClient
from config import Config
from parsers import (
    Archetype,
    CardEntry,
    SetInfo,
    parse_archetypes,
    parse_deck_cards,
    parse_sets,
)


class LimitlessScraper:
    """Fetches and parses pages from limitlesstcg.com."""

    def __init__(self, config: Config, client: HttpClient):
        self.config = config
        self.client = client

    def fetch_archetypes(self, verbose: bool = False) -> list[Archetype]:
        """Fetch the current metagame archetype list from /decks."""
        url = f"{self.config.base_url}{self.config.decks_path}"
        html = self.client.get_html(url, verbose=verbose)
        return parse_archetypes(html)

    def fetch_deck_cards(self, deck_id: str, verbose: bool = False) -> list[CardEntry]:
        """Fetch the detailed card breakdown for a single archetype."""
        url = f"{self.config.base_url}/decks/{deck_id}/cards"
        html = self.client.get_html(url, verbose=verbose)
        return parse_deck_cards(html)

    def fetch_sets(self, verbose: bool = False) -> list[SetInfo]:
        """Fetch the list of all sets/expansions from /cards."""
        url = f"{self.config.base_url}/cards"
        html = self.client.get_html(url, verbose=verbose)
        return parse_sets(html)
