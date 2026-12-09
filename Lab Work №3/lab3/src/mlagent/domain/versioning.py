"""Versioning Service (FR-10): версия конфигурации = отпечаток её содержимого."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict

from .models import ExperimentConfig


class ConfigVersioning:
    def fingerprint(self, config: ExperimentConfig) -> str:
        """Одинаковая конфигурация всегда даёт одну и ту же версию (NFR-05, воспроизводимость)."""
        canonical = json.dumps(asdict(config), sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
