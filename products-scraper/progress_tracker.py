"""Progress tracking with JSON persistence for resume capability."""

import json
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Optional


@dataclass
class ProductProgress:
    """Progress status for a single product."""

    product_id: str
    status: str  # "pending", "completed", "failed"
    images_downloaded: int = 0
    error: Optional[str] = None
    timestamp: Optional[str] = None


@dataclass
class Progress:
    """Overall scraping progress."""

    started_at: str
    updated_at: str
    total_products: int = 0
    processed: int = 0
    downloaded: int = 0
    failed: int = 0
    products: dict[str, dict] = field(default_factory=dict)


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
        """Set total number of products to process."""
        self.progress.total_products = total
        self.save()

    def is_completed(self, product_id: str) -> bool:
        """Check if a product has already been processed."""
        product = self.progress.products.get(product_id)
        return product is not None and product.get("status") == "completed"

    def mark_completed(self, product_id: str, images_downloaded: int) -> None:
        """Mark a product as successfully processed."""
        self.progress.products[product_id] = {
            "status": "completed",
            "images_downloaded": images_downloaded,
            "timestamp": datetime.now().isoformat(),
        }
        self.progress.processed += 1
        self.progress.downloaded += images_downloaded
        self.save()

    def mark_failed(self, product_id: str, error: str) -> None:
        """Mark a product as failed."""
        self.progress.products[product_id] = {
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
            "total": self.progress.total_products,
            "processed": self.progress.processed,
            "downloaded": self.progress.downloaded,
            "failed": self.progress.failed,
            "remaining": self.progress.total_products - self.progress.processed,
        }

    def reset(self) -> None:
        """Reset progress (start fresh)."""
        now = datetime.now().isoformat()
        self.progress = Progress(started_at=now, updated_at=now)
        self.save()
