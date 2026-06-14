"""Supabase database operations for fetching product data."""

from dataclasses import dataclass
from typing import Optional
from supabase import create_client, Client

from config import Config


@dataclass
class Product:
    """Product data from the database."""

    product_id: str
    sku_code: Optional[str]
    name: str


class Database:
    """Supabase database client for product operations."""

    def __init__(self, config: Config):
        self.config = config
        self.client: Client = create_client(config.supabase_url, config.supabase_key)

    def fetch_products(self, limit: Optional[int] = None) -> list[Product]:
        """Fetch products from the database.

        Args:
            limit: Maximum number of products to fetch. None for all.

        Returns:
            List of Product objects.
        """
        query = self.client.table(self.config.products_table).select(
            "product_id, sku_code, name"
        )

        if limit:
            query = query.limit(limit)

        response = query.execute()

        products = []
        for row in response.data:
            products.append(
                Product(
                    product_id=str(row["product_id"]),
                    sku_code=row.get("sku_code"),
                    name=row["name"],
                )
            )

        return products

    def get_product_count(self) -> int:
        """Get total count of products in the database."""
        response = (
            self.client.table(self.config.products_table)
            .select("product_id", count="exact")
            .execute()
        )
        return response.count or 0
