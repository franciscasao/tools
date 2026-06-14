"""Progress tracking with JSON persistence for resume capability."""

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class DeckProgress:
    """Progress status for a single archetype deck."""

    deck_id: str
    status: str  # "pending", "completed", "failed"
    cards_found: int = 0
    error: Optional[str] = None
    timestamp: Optional[str] = None


@dataclass
class Progress:
    """Overall scraping progress."""

    started_at: str
    updated_at: str
    total_decks: int = 0
    processed: int = 0
    cards_collected: int = 0
    failed: int = 0
    decks: dict[str, dict] = field(default_factory=dict)


class ProgressTracker:
    """Tracks scraping progress with JSON file persistence."""

    def __init__(self, progress_file: Path):
        self.progress_file = progress_file
        self.progress: Progress = self._load_or_create()

    def _load_or_create(self) -> Progress:
        """Load existing progress or create new."""
        if self.progress_file.exists():
            try:
                with open(self.progress_file, "r") as f:
                    data = json.load(f)
                return Progress(**data)
            except (json.JSONDecodeError, TypeError):
                pass

        now = datetime.now().isoformat()
        return Progress(started_at=now, updated_at=now)

    def save(self) -> None:
        """Save progress to file."""
        self.progress.updated_at = datetime.now().isoformat()
        with open(self.progress_file, "w") as f:
            json.dump(asdict(self.progress), f, indent=2)

    def set_total(self, total: int) -> None:
        """Set total number of decks to process."""
        self.progress.total_decks = total
        self.save()

    def is_completed(self, deck_id: str) -> bool:
        """Check if a deck has already been processed."""
        deck = self.progress.decks.get(deck_id)
        return deck is not None and deck.get("status") == "completed"

    def mark_completed(self, deck_id: str, cards_found: int) -> None:
        """Mark a deck as successfully processed."""
        self.progress.decks[deck_id] = {
            "status": "completed",
            "cards_found": cards_found,
            "timestamp": datetime.now().isoformat(),
        }
        self.progress.processed += 1
        self.progress.cards_collected += cards_found
        self.save()

    def mark_failed(self, deck_id: str, error: str) -> None:
        """Mark a deck as failed."""
        self.progress.decks[deck_id] = {
            "status": "failed",
            "error": error,
            "timestamp": datetime.now().isoformat(),
        }
        self.progress.processed += 1
        self.progress.failed += 1
        self.save()

    def get_summary(self) -> dict:
        """Get progress summary."""
        return {
            "total": self.progress.total_decks,
            "processed": self.progress.processed,
            "cards_collected": self.progress.cards_collected,
            "failed": self.progress.failed,
            "remaining": self.progress.total_decks - self.progress.processed,
        }

    def reset(self) -> None:
        """Reset progress (start fresh)."""
        now = datetime.now().isoformat()
        self.progress = Progress(started_at=now, updated_at=now)
        self.save()
