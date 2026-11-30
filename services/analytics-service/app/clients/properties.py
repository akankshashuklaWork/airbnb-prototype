from __future__ import annotations

import asyncio
from typing import Any

import httpx

from ..config import Settings

PARALLEL_LOOKUPS = 10


class PropertyDirectory:
    def __init__(self, settings: Settings, *, transport: httpx.AsyncBaseTransport | None = None):
        self.settings, self.transport = settings, transport

    async def listings(self, property_ids: list[str], trace_id: str) -> dict[str, dict[str, Any] | None]:
        unique = sorted(set(property_ids))
        if not unique:
            return {}
        gate = asyncio.Semaphore(PARALLEL_LOOKUPS)
        async with asyncio.timeout(3), httpx.AsyncClient(
            base_url=self.settings.property_base_url,
            transport=self.transport,
            timeout=3,
            headers={"X-Trace-Id": trace_id},
        ) as client:

            async def one(property_id: str) -> tuple[str, dict[str, Any] | None]:
                async with gate:
                    response = await client.post("/properties/get", json={"property_id": property_id})
                if response.status_code in {404, 422}:
                    return property_id, None
                response.raise_for_status()
                data = response.json().get("data")
                if not isinstance(data, dict) or data.get("property_id") != property_id:
                    raise ValueError("property-service returned a different property")
                return property_id, data

            pairs = await asyncio.gather(*(one(property_id) for property_id in unique))
        return dict(pairs)
