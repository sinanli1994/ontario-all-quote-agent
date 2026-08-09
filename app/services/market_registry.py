import json
from pathlib import Path

from pydantic import TypeAdapter

from app.models.market import MarketRegistryRecord


class MarketRegistryService:
    def __init__(self, path: Path):
        self.path = path
        self._records: list[MarketRegistryRecord] = []

    def load(self) -> list[MarketRegistryRecord]:
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        records = TypeAdapter(list[MarketRegistryRecord]).validate_python(raw)
        registry_ids = [record.registry_id for record in records]
        if len(registry_ids) != len(set(registry_ids)):
            raise ValueError("market registry IDs must be unique")
        self._records = records
        return list(records)

    def all(self) -> list[MarketRegistryRecord]:
        return list(self._records)

    def get(self, registry_id: str) -> MarketRegistryRecord:
        for record in self._records:
            if record.registry_id == registry_id:
                return record
        raise KeyError("market registry record not found")

