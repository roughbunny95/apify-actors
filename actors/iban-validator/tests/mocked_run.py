"""Runs the Actor with HTTP answered by tests/fixtures (used by test_e2e)."""
import asyncio
import json
from pathlib import Path

import httpx

FIX = Path(__file__).parent / "fixtures"


def handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if "gleif.org" in url:
        data = json.loads((FIX / "gleif_search.json").read_text())
        q = request.url.params
        if "315700DHB47UOCE2LE29" in q.get("filter[lei]", "") or q.get("filter[entity.legalName]") == "Apify":
            return httpx.Response(200, json=data)
        return httpx.Response(200, json={"data": []})
    if "vies" in url:
        body = json.loads(request.content)
        if body["countryCode"] == "IT":
            return httpx.Response(200, json={"countryCode": "IT", "vatNumber": body["vatNumber"], "valid": True,
                                             "requestDate": "2026-12-08", "name": "ACME SRL", "address": "VIA ROMA 1"})
        return httpx.Response(200, json={"actionSucceed": False, "errorWrappers": [{"error": "MS_UNAVAILABLE"}]})
    return httpx.Response(404)


real = httpx.AsyncClient


def fake(*a, **k):
    k["transport"] = httpx.MockTransport(handler)
    return real(*a, **k)


if __name__ == "__main__":
    from src import main as m

    if hasattr(m, "httpx"):
        m.httpx.AsyncClient = fake
    if hasattr(m, "pause"):
        async def nosleep(*_a, **_k):
            return None
        m.pause = nosleep
    asyncio.run(m.main())
