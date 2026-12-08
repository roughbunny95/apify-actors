"""LEI lookup: legal entity data from the official GLEIF register, by LEI code or company name."""
from __future__ import annotations

import asyncio
import re

import httpx
from apify import Actor

pause = asyncio.sleep  # replaced in tests

API = "https://api.gleif.org/api/v1"
LEI_RX = re.compile(r"^[A-Z0-9]{18}[0-9]{2}$")


def lei_checksum_ok(lei: str) -> bool:
    """ISO 17442 check digits (ISO 7064 MOD 97-10)."""
    digits = "".join(str(int(c, 36)) for c in lei)
    return int(digits) % 97 == 1


def _addr(a: dict | None) -> dict | None:
    if not a:
        return None
    return dict(lines=[x for x in a.get("addressLines") or [] if x], city=a.get("city"), region=a.get("region"),
                postalCode=a.get("postalCode"), country=a.get("country"))


def flatten(rec: dict) -> dict:
    at = rec.get("attributes") or {}
    ent = at.get("entity") or {}
    reg = at.get("registration") or {}
    legal_form = ent.get("legalForm") or {}
    return dict(
        lei=at.get("lei") or rec.get("id"),
        legalName=(ent.get("legalName") or {}).get("name"),
        otherNames=[n.get("name") for n in ent.get("otherNames") or [] if n.get("name")],
        entityStatus=ent.get("status"),
        registrationStatus=reg.get("status"),
        jurisdiction=ent.get("jurisdiction"),
        legalFormCode=legal_form.get("id") or legal_form.get("other"),
        category=ent.get("category"),
        registeredAs=ent.get("registeredAs"),
        registrationAuthority=(ent.get("registeredAt") or {}).get("id"),
        legalAddress=_addr(ent.get("legalAddress")),
        headquartersAddress=_addr(ent.get("headquartersAddress")),
        entityCreationDate=ent.get("creationDate"),
        initialRegistrationDate=reg.get("initialRegistrationDate"),
        lastUpdateDate=reg.get("lastUpdateDate"),
        nextRenewalDate=reg.get("nextRenewalDate"),
        corroborationLevel=reg.get("corroborationLevel"),
        bic=at.get("bic") or [],
        successorLei=(ent.get("successorEntity") or {}).get("lei"),
        gleifUrl=f"https://search.gleif.org/#/record/{at.get('lei') or rec.get('id')}",
    )


async def get_json(client: httpx.AsyncClient, url: str, params: dict | None = None) -> dict | None:
    for attempt in range(4):
        try:
            r = await client.get(url, params=params)
        except (httpx.TimeoutException, httpx.TransportError):
            await pause(2 * (attempt + 1))
            continue
        if r.status_code == 404:
            return None
        if r.status_code in (429, 500, 502, 503, 504):
            await pause(2 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError(f"GLEIF did not answer for {url}")


async def parents(client: httpx.AsyncClient, lei: str) -> dict:
    out = {}
    for key, path in (("directParent", "direct-parent"), ("ultimateParent", "ultimate-parent")):
        data = await get_json(client, f"{API}/lei-records/{lei}/{path}")
        rec = (data or {}).get("data")
        if isinstance(rec, dict) and rec.get("type") == "lei-records":
            f = flatten(rec)
            out[key] = dict(lei=f["lei"], legalName=f["legalName"], country=(f["legalAddress"] or {}).get("country"))
        else:
            out[key] = None
    return out


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        leis = [str(x).strip().upper() for x in inp.get("leis") or [] if str(x).strip()]
        names = [str(x).strip() for x in inp.get("companyNames") or [] if str(x).strip()]
        if not leis and not names:
            await Actor.fail(status_message="Add LEI codes in 'leis' or company names in 'companyNames'.")
            return
        per_name = max(1, min(int(inp.get("maxResultsPerName", 3)), 50))
        country = (inp.get("country") or "").strip().upper() or None
        active_only = bool(inp.get("activeOnly", False))
        with_parents = bool(inp.get("includeParents", False))
        stats = dict(found=0, notFound=0)
        stop = False

        async with httpx.AsyncClient(timeout=30, headers={"Accept": "application/vnd.api+json"}) as client:

            async def emit(rec: dict, query: str, match: str):
                nonlocal stop
                row = dict(query=query, matchType=match, found=True, **flatten(rec))
                if active_only and row["entityStatus"] != "ACTIVE":
                    return
                if with_parents:
                    row.update(await parents(client, row["lei"]))
                result = await Actor.push_data(row, charged_event_name="record")
                stats["found"] += 1
                if result is not None and result.event_charge_limit_reached:
                    stop = True

            async def miss(query: str, reason: str):
                stats["notFound"] += 1
                await Actor.push_data(dict(query=query, matchType=None, found=False, error=reason))

            # LEI codes: batch of up to 100 per request
            valid, seen = [], set()
            for lei in leis:
                if lei in seen:
                    continue
                seen.add(lei)
                if not LEI_RX.match(lei) or not lei_checksum_ok(lei):
                    await miss(lei, "Not a valid LEI code (format or check digits)")
                else:
                    valid.append(lei)
            for i in range(0, len(valid), 100):
                if stop:
                    break
                chunk = valid[i:i + 100]
                data = await get_json(client, f"{API}/lei-records",
                                      {"filter[lei]": ",".join(chunk), "page[size]": 100}) or {}
                got = {r.get("id"): r for r in data.get("data") or []}
                for lei in chunk:
                    if stop:
                        break
                    if lei in got:
                        await emit(got[lei], lei, "lei")
                    else:
                        await miss(lei, "LEI not found in the GLEIF register")

            for name in names:
                if stop:
                    break
                params = {"filter[entity.legalName]": name, "page[size]": per_name}
                if country:
                    params["filter[entity.legalAddress.country]"] = country
                if active_only:
                    params["filter[entity.status]"] = "ACTIVE"
                data = await get_json(client, f"{API}/lei-records", params) or {}
                recs = data.get("data") or []
                if not recs:
                    params.pop("filter[entity.legalName]")
                    params["filter[entity.names]"] = name
                    data = await get_json(client, f"{API}/lei-records", params) or {}
                    recs = data.get("data") or []
                if not recs:
                    await miss(name, "No company with this name in the GLEIF register")
                for rec in recs[:per_name]:
                    if stop:
                        break
                    await emit(rec, name, "name")

        await Actor.set_value("OUTPUT", dict(stats, spendingLimitReached=stop))
        msg = f"Found {stats['found']} legal entities; {stats['notFound']} queries without a match (not charged)."
        if stop:
            msg += " Stopped early: the run's spending limit was reached."
        await Actor.set_status_message(msg, is_terminal=True)
