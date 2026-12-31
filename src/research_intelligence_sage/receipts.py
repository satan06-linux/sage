"""Local SQLite storage for reproducible research receipts."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ReceiptStore:
    def __init__(self, database_path: str | Path) -> None:
        self.path = Path(database_path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        try:
            self.path.parent.chmod(0o700)
        except OSError:
            pass
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS receipts ("
                "id TEXT PRIMARY KEY, created_at TEXT NOT NULL, payload_json TEXT NOT NULL)"
            )
        if self.path.exists():
            try:
                self.path.chmod(0o600)
            except OSError:
                pass

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def save(self, payload: dict[str, Any]) -> str:
        receipt_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        complete = dict(payload)
        complete["receipt_id"] = receipt_id
        complete["created_at"] = created_at
        encoded = json.dumps(complete, ensure_ascii=False, sort_keys=True)
        with self._connect() as connection:
            connection.execute(
                "INSERT INTO receipts (id, created_at, payload_json) VALUES (?, ?, ?)",
                (receipt_id, created_at, encoded),
            )
        if os.name != "nt":
            try:
                self.path.chmod(0o600)
            except OSError:
                pass
        return receipt_id

    def get(self, receipt_id: str) -> dict[str, Any] | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload_json FROM receipts WHERE id = ?", (receipt_id,)
            ).fetchone()
        return json.loads(row["payload_json"]) if row else None
