"""Image download and validation functionality."""

import io
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from PIL import Image
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from config import Config


class ImageDownloader:
    """Downloads and validates images."""

    def __init__(self, config: Config):
        self.config = config
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            }
        )

    def _get_file_extension(self, url: str, content_type: Optional[str]) -> str:
        """Determine file extension from URL or content type."""
        # Try to get from URL
        parsed = urlparse(url)
        path = parsed.path.lower()
        for ext in [".jpg", ".jpeg", ".png", ".gif", ".webp"]:
            if path.endswith(ext):
                return ext

        # Try from content type
        if content_type:
            content_type = content_type.lower()
            if "jpeg" in content_type or "jpg" in content_type:
                return ".jpg"
            if "png" in content_type:
                return ".png"
            if "gif" in content_type:
                return ".gif"
            if "webp" in content_type:
                return ".webp"

        # Default to jpg
        return ".jpg"

    def _validate_image(self, data: bytes) -> bool:
        """Validate image data meets minimum size requirements."""
        try:
            img = Image.open(io.BytesIO(data))
            width, height = img.size
            return (
                width >= self.config.min_image_width
                and height >= self.config.min_image_height
            )
        except Exception:
            return False

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=10),
        retry=retry_if_exception_type((requests.RequestException, IOError)),
        reraise=True,
    )
    def _download_with_retry(self, url: str) -> requests.Response:
        """Download with retry logic."""
        response = self.session.get(url, timeout=self.config.download_timeout)
        response.raise_for_status()
        return response

    def download_image(
        self, url: str, output_dir: Path, index: int, verbose: bool = False
    ) -> Optional[Path]:
        """Download and validate a single image.

        Args:
            url: Image URL to download
            output_dir: Directory to save the image
            index: Image index for filename
            verbose: Print verbose output

        Returns:
            Path to saved image, or None if download/validation failed
        """
        try:
            response = self._download_with_retry(url)
            content_type = response.headers.get("content-type")

            # Validate image
            if not self._validate_image(response.content):
                if verbose:
                    print(f"    Image {index} failed validation (too small)")
                return None

            # Determine extension and save
            ext = self._get_file_extension(url, content_type)
            output_dir.mkdir(parents=True, exist_ok=True)
            output_path = output_dir / f"image_{index:02d}{ext}"

            with open(output_path, "wb") as f:
                f.write(response.content)

            if verbose:
                print(f"    Saved: {output_path.name}")

            return output_path

        except requests.RequestException as e:
            if verbose:
                print(f"    Failed to download image {index}: {e}")
            return None
        except Exception as e:
            if verbose:
                print(f"    Error processing image {index}: {e}")
            return None

    def download_images(
        self, urls: list[str], output_dir: Path, verbose: bool = False
    ) -> list[Path]:
        """Download multiple images.

        Args:
            urls: List of image URLs
            output_dir: Directory to save images
            verbose: Print verbose output

        Returns:
            List of paths to successfully downloaded images
        """
        downloaded = []
        for i, url in enumerate(urls, 1):
            path = self.download_image(url, output_dir, i, verbose)
            if path:
                downloaded.append(path)

        return downloaded
