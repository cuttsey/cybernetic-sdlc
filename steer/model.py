"""Loading repository data: intents, measure cards, stage cards, policy, evidence."""

from __future__ import annotations

import datetime
from pathlib import Path

from .behaviour import read_rows
from .util import load_json, load_toml, read_series


class Repo:
    """A view of the repository.

    ``overlay`` is an optional directory whose files take precedence over the
    repository's own. It is how the demo scenarios swap in different evidence
    or readings without touching the committed files.
    """

    def __init__(self, root=None, overlay=None, as_of=None):
        self.root = Path(root) if root else Path(__file__).resolve().parent.parent
        self.overlay = Path(overlay) if overlay else None
        self.as_of = as_of or datetime.date.today().isoformat()

    # paths ----------------------------------------------------------------
    def path(self, rel) -> Path:
        rel = Path(rel)
        if self.overlay is not None and (self.overlay / rel).exists():
            return self.overlay / rel
        return self.root / rel

    def exists(self, rel) -> bool:
        return self.path(rel).exists()

    # intents --------------------------------------------------------------
    def intent_files(self) -> list[Path]:
        return sorted((self.root / "intents").glob("INT-*.toml"))

    def intent_ids(self) -> list[str]:
        return [load_toml(p)["id"] for p in self.intent_files() if "id" in load_toml(p)]

    def intent(self, intent_id: str) -> dict:
        for path in self.intent_files():
            data = load_toml(path)
            if data.get("id") == intent_id:
                data["_path"] = path.relative_to(self.root).as_posix()
                return data
        raise KeyError(f"No intent with id {intent_id}")

    # behaviour models -----------------------------------------------------
    def model_files(self) -> list[Path]:
        return sorted((self.root / "models").glob("MOD-*.toml"))

    def model(self, model_id: str) -> dict:
        for path in self.model_files():
            data = load_toml(path)
            if data.get("id") == model_id:
                return data
        raise KeyError(f"No behaviour model with id {model_id}")

    def rows(self, rel) -> list[tuple[str, str, float]]:
        """Readings by circumstance: (date, circumstance, value)."""
        path = self.path(rel)
        return read_rows(path) if path.exists() else []

    # measures -------------------------------------------------------------
    def measure_card(self, measure_id: str) -> dict:
        path = self.root / "measures" / f"{measure_id}.toml"
        if not path.exists():
            raise KeyError(f"No measure card for {measure_id}")
        return load_toml(path)

    def series(self, card: dict) -> list[tuple[str, float]]:
        path = self.path(card["source"])
        if not path.exists():
            return []
        return read_series(path)

    # stages and policy ----------------------------------------------------
    def stages(self) -> list[dict]:
        cards = [load_toml(p) for p in sorted((self.root / "stages").glob("*.toml"))]
        return sorted(cards, key=lambda c: c["order"])

    def stage(self, name: str) -> dict:
        for card in self.stages():
            if card["stage"] == name:
                return card
        raise KeyError(f"No stage card for {name}")

    def policy(self) -> dict:
        return load_toml(self.root / "policy" / "autonomy.toml")

    # evidence and specs ---------------------------------------------------
    def evidence(self, intent_id: str, stage: str):
        path = self.path(f"evidence/{intent_id}/{stage}.json")
        return load_json(path) if path.exists() else None

    def spec(self, intent_id: str):
        path = self.path(f"specs/{intent_id}/spec.toml")
        return load_toml(path) if path.exists() else None
