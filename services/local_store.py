import json
import os
from pathlib import Path
from typing import Any


class LocalCatalogueService:
    """Local JSON + filesystem catalogue store for offline demo and testing."""

    def __init__(self, base_dir: str | None = None):
        project_root = Path(__file__).resolve().parent.parent
        self.base_dir = Path(base_dir) if base_dir else project_root / "data" / "local_catalogue"
        self.images_dir = self.base_dir / "images"
        self.db_file = self.base_dir / "products.json"
        self.images_dir.mkdir(parents=True, exist_ok=True)
        if not self.db_file.exists():
            self.db_file.write_text("[]", encoding="utf-8")

    def _read_all(self) -> list[dict[str, Any]]:
        try:
            raw = self.db_file.read_text(encoding="utf-8")
            data = json.loads(raw)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _write_all(self, records: list[dict[str, Any]]) -> None:
        self.db_file.write_text(json.dumps(records, indent=2), encoding="utf-8")

    def save_image(self, product_id: str, image_bytes: bytes) -> str:
        image_path = self.images_dir / f"{product_id}.png"
        image_path.write_bytes(image_bytes)
        return str(image_path)

    def save_product(self, product: dict[str, Any]) -> None:
        records = [r for r in self._read_all() if r.get("id") != product.get("id")]
        records.insert(0, product)
        self._write_all(records)

    def get_products(self) -> list[dict[str, Any]]:
        records = self._read_all()
        return sorted(records, key=lambda r: r.get("created_at", ""), reverse=True)

    def delete_product(self, product_id: str) -> None:
        records = self._read_all()
        remaining = [r for r in records if r.get("id") != product_id]
        self._write_all(remaining)
        image_path = self.images_dir / f"{product_id}.png"
        if image_path.exists():
            os.remove(image_path)
