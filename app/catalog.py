import csv
import io
import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
from openpyxl import load_workbook

from app.config import get_settings


HEADER_ALIASES = {
    "brand": {"brand", "бренд", "vendor", "maker"},
    "category": {"category", "категория", "group", "тип"},
    "model": {"model", "модель", "sku", "article", "артикул", "код"},
    "name": {"name", "product", "title", "товар", "наименование"},
    "price": {"price", "цена", "стоимость"},
    "currency": {"currency", "валюта"},
    "description": {"description", "описание", "comment"},
    "stock": {"stock", "остаток", "availability", "наличие"},
}


@dataclass(slots=True)
class CatalogItem:
    source_id: str
    brand: str
    category: str | None
    model: str
    name: str
    price: float
    currency: str
    description: str | None = None
    stock: str | None = None


class PriceCatalog:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._items: list[CatalogItem] = []
        self._loaded_at: datetime | None = None
        self._last_mtime: float | None = None

    async def ensure_loaded(self, force: bool = False) -> None:
        if force or self._needs_refresh():
            self._items = await self._load_items()
            self._loaded_at = datetime.utcnow()

    def _needs_refresh(self) -> bool:
        if not self._items or self._loaded_at is None:
            return True

        if self.settings.price_source in {"local_excel", "local_csv"}:
            path = self.settings.price_file_path
            if path.exists():
                current_mtime = path.stat().st_mtime
                if self._last_mtime != current_mtime:
                    return True

        return datetime.utcnow() - self._loaded_at > timedelta(seconds=self.settings.price_cache_ttl)

    async def _load_items(self) -> list[CatalogItem]:
        source = self.settings.price_source.lower().strip()
        if source == "local_excel":
            return self._load_from_excel(self.settings.price_file_path)
        if source == "local_csv":
            return self._load_from_local_csv(self.settings.price_file_path)
        if source == "google_sheets":
            return self._rows_to_items(await self._download_csv(self.settings.google_sheets_csv_url))
        if source == "remote_csv":
            return self._rows_to_items(await self._download_csv(self.settings.price_source_url))
        if source == "remote_json":
            return self._rows_to_items(await self._download_json(self.settings.price_source_url))
        raise ValueError(f"Unsupported PRICE_SOURCE: {self.settings.price_source}")

    def _load_from_excel(self, path: Path) -> list[CatalogItem]:
        workbook = load_workbook(filename=path, read_only=True, data_only=True)
        sheet = workbook.active
        rows = list(sheet.iter_rows(values_only=True))
        workbook.close()

        if not rows:
            return []

        self._last_mtime = path.stat().st_mtime if path.exists() else None
        headers = [self._normalize_header(cell) for cell in rows[0]]
        raw_rows = [dict(zip(headers, row, strict=False)) for row in rows[1:]]
        return self._rows_to_items(raw_rows)

    def _load_from_local_csv(self, path: Path) -> list[CatalogItem]:
        self._last_mtime = path.stat().st_mtime if path.exists() else None
        with path.open("r", encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            return self._rows_to_items(list(reader))

    async def _download_csv(self, url: str) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(url)
            response.raise_for_status()

        reader = csv.DictReader(io.StringIO(response.text))
        return list(reader)

    async def _download_json(self, url: str) -> list[dict[str, Any]]:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.get(url)
            response.raise_for_status()

        payload = json.loads(response.text)
        if not isinstance(payload, list):
            raise ValueError("Remote JSON must be an array of objects")
        return [row for row in payload if isinstance(row, dict)]

    def _rows_to_items(self, rows: list[dict[str, Any]]) -> list[CatalogItem]:
        items: list[CatalogItem] = []
        for index, row in enumerate(rows, start=1):
            normalized = self._normalize_row(row)
            brand = self._string_value(normalized, "brand")
            model = self._string_value(normalized, "model")
            name = self._string_value(normalized, "name")
            price_raw = normalized.get("price")

            if not brand or not model or not name or price_raw in (None, ""):
                continue

            item = CatalogItem(
                source_id=f"item-{index}",
                brand=brand,
                category=self._string_value(normalized, "category") or None,
                model=model,
                name=name,
                price=self._parse_price(price_raw),
                currency=self._string_value(normalized, "currency") or "RUB",
                description=self._string_value(normalized, "description") or None,
                stock=self._string_value(normalized, "stock") or None,
            )
            items.append(item)

        items.sort(key=lambda item: (item.brand.lower(), (item.category or "").lower(), item.model.lower(), item.name.lower()))
        return items

    def _normalize_row(self, row: dict[str, Any]) -> dict[str, Any]:
        normalized: dict[str, Any] = {}
        for key, value in row.items():
            alias = self._match_alias(self._normalize_header(key))
            if alias:
                normalized[alias] = value
        return normalized

    def _match_alias(self, header: str) -> str | None:
        for canonical, aliases in HEADER_ALIASES.items():
            if header in aliases:
                return canonical
        return None

    def _normalize_header(self, value: Any) -> str:
        return str(value or "").strip().lower().replace("\n", " ")

    def _string_value(self, row: dict[str, Any], key: str) -> str:
        return str(row.get(key) or "").strip()

    def _parse_price(self, value: Any) -> float:
        prepared = str(value).strip().replace(" ", "").replace(",", ".")
        return round(float(prepared), 2)

    def brands(self) -> list[str]:
        return sorted({item.brand for item in self._items}, key=str.lower)

    def categories_for_brand(self, brand: str) -> list[str]:
        return sorted({item.category for item in self._items if item.brand == brand and item.category}, key=str.lower)

    def models(self, brand: str, category: str | None = None) -> list[str]:
        return sorted(
            {
                item.model
                for item in self._items
                if item.brand == brand and (category is None or item.category == category)
            },
            key=str.lower,
        )

    def items_for_model(self, brand: str, model: str, category: str | None = None) -> list[CatalogItem]:
        return [
            item
            for item in self._items
            if item.brand == brand and item.model == model and (category is None or item.category == category)
        ]

    def get_item(self, source_id: str) -> CatalogItem | None:
        for item in self._items:
            if item.source_id == source_id:
                return item
        return None


catalog = PriceCatalog()
