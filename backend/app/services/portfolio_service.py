import json
import os
from pathlib import Path

from app.data.portfolio_data import PORTFOLIO_DATA
from app.models.portfolio import PortfolioResponse

# In production (Vercel serverless), the filesystem is read-only except /tmp.
# We read the committed override file, but writes go to /tmp.
_COMMITTED_OVERRIDE = Path(__file__).parent.parent / "data" / "portfolio_override.json"
_TMP_OVERRIDE = Path("/tmp/portfolio_override.json")
OVERRIDE_PATH = _TMP_OVERRIDE if os.getenv("APP_ENV") == "production" else _COMMITTED_OVERRIDE


def _read_override() -> dict | None:
    """Try /tmp first (admin saves), then committed file (translations)."""
    for path in (_TMP_OVERRIDE, _COMMITTED_OVERRIDE):
        if path.exists():
            try:
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                continue
    return None


def _needs_translation(raw: dict) -> bool:
    """Return True if any translatable EN field is missing."""
    for exp in raw.get("experiences", []):
        if not exp.get("role_en") or not exp.get("description_en"):
            return True
    for proj in raw.get("projects", []):
        if not proj.get("title_en") or not proj.get("description_en"):
            return True
    for edu in raw.get("education", []):
        if not edu.get("degree_en"):
            return True
    for metric in raw.get("about_metrics", []):
        if not metric.get("label_en"):
            return True
    return False


def get_portfolio() -> PortfolioResponse:
    """Return portfolio data, using the translated override cache when available."""
    raw = _read_override()
    if raw:
        try:
            return PortfolioResponse.model_validate(raw)
        except Exception:
            pass
    return PORTFOLIO_DATA


def save_portfolio(data: PortfolioResponse) -> None:
    OVERRIDE_PATH.write_text(
        data.model_dump_json(indent=2),
        encoding="utf-8",
    )
