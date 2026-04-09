"""Standard API response utilities."""

from datetime import datetime, timezone
from typing import Any


def api_response(data: Any, **meta: Any) -> dict[str, Any]:
    return {
        "data": data,
        "meta": {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            **meta,
        },
    }
