"""Bulk EU VAT number validator using the European Commission's official VIES service."""
from __future__ import annotations

import asyncio
import random
import re
from datetime import datetime, timezone

import httpx
from apify import Actor

pause = asyncio.sleep  # replaced in tests

VIES = "https://ec.europa.eu/taxation_customs/vies/rest-api/check-vat-number"

# National formats (after the 2-letter prefix), used to reject typos before calling VIES.
FORMATS = {
    "AT": r"U\d{8}", "BE": r"[01]\d{9}", "BG": r"\d{9,10}", "CY": r"\d{8}[A-Z]", "CZ": r"\d{8,10}",
    "DE": r"\d{9}", "DK": r"\d{8}", "EE": r"\d{9}", "EL": r"\d{9}", "ES": r"[A-Z0-9]\d{7}[A-Z0-9]",
    "FI": r"\d{8}", "FR": r"[A-HJ-NP-Z0-9]{2}\d{9}", "HR": r"\d{11}", "HU": r"\d{8}", "IE": r"\d{7}[A-W][A-I]?|\d[A-Z+*]\d{5}[A-W]",
    "IT": r"\d{11}", "LT": r"\d{9}|\d{12}", "LU": r"\d{8}", "LV": r"\d{11}", "MT": r"\d{8}",
    "NL": r"\d{9}B\d{2}", "PL": r"\d{10}", "PT": r"\d{9}", "RO": r"\d{2,10}", "SE": r"\d{12}",
    "SI": r"\d{8}", "SK": r"\d{10}", "XI": r"\d{9}|\d{12}|GD\d{3}|HA\d{3}",
}
RETRYABLE = {"MS_UNAVAILABLE", "MS_MAX_CONCURRENT_REQ", "GLOBAL_MAX_CONCURRENT_REQ", "SERVICE_UNAVAILABLE",
             "TIMEOUT", "GLOBAL_MAX_CONCURRENT_REQ_TIME", "MS_MAX_CONCURRENT_REQ_TIME"}


def it_checksum_ok(n: str) -> bool:
    """Italian Partita IVA check digit (Luhn variant)."""
    total = 0
    for i, ch in enumerate(n[:10]):
        d = int(ch)
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return (10 - total % 10) % 10 == int(n[10])


def split_vat(raw: str, default_country: str | None) -> tuple[str | None, str]:
    s = re.sub(r"[\s.\-/]", "", raw or "").upper()
    m = re.match(r"^([A-Z]{2})(.*)$", s)
    if m and (m.group(1) in FORMATS or m.group(1) == "GR"):
        cc, num = m.group(1), m.group(2)
    else:
        cc, num = default_country, s
    if cc == "GR":
        cc = "EL"
    return cc, num


def pre_check(cc: str | None, num: str) -> str | None:
    if not cc:
        return "Missing country prefix (e.g. IT, DE, FR) and no default country set"
    if cc not in FORMATS:
        return f"{cc} is not an EU VAT country"
    if not re.fullmatch(FORMATS[cc], num):
        return f"Wrong format for {cc} VAT numbers"
    if cc == "IT" and not it_checksum_ok(num):
        return "Wrong Italian check digit (typo)"
    return None


def _clean(v):
    if v is None:
        return None
    v = " ".join(str(v).replace("\n", ", ").split()).strip(" ,")
    v = re.sub(r"\s+,", ",", v)
    return None if v in ("", "---", "N/A") else v


def parse(data: dict) -> tuple[bool | None, str | None, dict]:
    """Return (valid, error_code, fields) from a VIES REST answer."""
    err = data.get("userError")
    if not err and data.get("errorWrappers"):
        err = (data["errorWrappers"][0] or {}).get("error")
    if not err and data.get("actionSucceed") is False:
        err = "SERVICE_UNAVAILABLE"
    valid = data.get("valid", data.get("isValid"))
    if err in ("VALID", "INVALID"):
        valid, err = err == "VALID", None
    fields = dict(name=_clean(data.get("name") or data.get("traderName")),
                  address=_clean(data.get("address") or data.get("traderAddress")),
                  requestDate=data.get("requestDate"),
                  consultationNumber=_clean(data.get("requestIdentifier")))
    return (bool(valid) if valid is not None and not err else None), err, fields


GLOBAL_LIMIT = {"GLOBAL_MAX_CONCURRENT_REQ", "GLOBAL_MAX_CONCURRENT_REQ_TIME", "SERVICE_UNAVAILABLE"}


class Throttle:
    """One request at a time per member state; a VIES-wide limit pauses every new request."""

    def __init__(self, concurrency: int):
        self.sem = asyncio.Semaphore(concurrency)
        self.countries: dict[str, asyncio.Semaphore] = {}
        self.resume_at = 0.0

    def country(self, cc: str) -> asyncio.Semaphore:
        return self.countries.setdefault(cc, asyncio.Semaphore(1))

    async def wait_global(self):
        loop = asyncio.get_running_loop()
        while (delay := self.resume_at - loop.time()) > 0:
            await asyncio.sleep(delay)

    def pause_all(self, seconds: float):
        loop = asyncio.get_running_loop()
        self.resume_at = max(self.resume_at, loop.time() + seconds)


def backoff(attempt: int, base: float) -> float:
    """Exponential backoff with jitter so parallel retries do not fire in lockstep."""
    return min(30.0, base * 2 ** attempt) * random.uniform(0.5, 1.5)


async def ask_vies(client: httpx.AsyncClient, cc: str, num: str, requester: tuple | None, tries: int,
                   throttle: Throttle):
    body = {"countryCode": cc, "vatNumber": num}
    if requester:
        body.update(requesterMemberStateCode=requester[0], requesterNumber=requester[1])
    err = "SERVICE_UNAVAILABLE"
    for attempt in range(tries):
        await throttle.wait_global()
        async with throttle.sem, throttle.country(cc):
            try:
                r = await client.post(VIES, json=body)
                data = r.json() if r.content else {}
            except (httpx.TimeoutException, httpx.TransportError, ValueError):
                data, err = {}, "TIMEOUT"
            else:
                valid, err, fields = parse(data)
                if err is None and valid is not None:
                    return valid, None, fields
                if err not in RETRYABLE and err is not None:
                    return None, err, fields
            if err in GLOBAL_LIMIT:
                throttle.pause_all(backoff(attempt, 2.0))
        await pause(backoff(attempt, 1.0 if err in GLOBAL_LIMIT else 3.0))
    return None, err, {}


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        raw = inp.get("vatNumbers") or []
        if isinstance(raw, str):
            raw = raw.splitlines()
        default_cc = (inp.get("defaultCountry") or "").strip().upper() or None
        requester = None
        if inp.get("requesterVatNumber"):
            rc, rn = split_vat(inp["requesterVatNumber"], None)
            if rc and not pre_check(rc, rn):
                requester = (rc, rn)
            else:
                Actor.log.warning("requesterVatNumber is not a valid EU VAT number; consultation numbers disabled.")
        tries = max(1, min(int(inp.get("maxRetries", 4)), 8))
        throttle = Throttle(max(1, min(int(inp.get("maxConcurrency", 3)), 10)))
        seen, jobs = set(), []
        for value in raw:
            value = str(value).strip()
            if not value:
                continue
            cc, num = split_vat(value, default_cc)
            key = f"{cc}{num}"
            if key not in seen:
                seen.add(key)
                jobs.append((value, cc, num))
        if not jobs:
            await Actor.fail(status_message="Add at least one VAT number in 'vatNumbers' (e.g. IT00743110157).")
            return
        by_country: dict[str, dict] = {}
        stats = dict(valid=0, invalid=0, invalidFormat=0, unavailable=0)
        lock, stop = asyncio.Lock(), asyncio.Event()

        async with httpx.AsyncClient(timeout=httpx.Timeout(40, connect=15),
                                     headers={"Accept": "application/json", "Content-Type": "application/json"}) as client:

            async def one(value, cc, num):
                if stop.is_set():
                    return
                row = dict(input=value, countryCode=cc, vatNumber=num, fullVatNumber=f"{cc}{num}" if cc else num,
                           valid=None, status=None, error=None, name=None, address=None, requestDate=None,
                           consultationNumber=None, viesError=None,
                           checkedAt=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
                problem = pre_check(cc, num)
                charge = False
                if problem:
                    row.update(valid=False, status="invalid_format", error=problem)
                    stats["invalidFormat"] += 1
                else:
                    valid, err, fields = await ask_vies(client, cc, num, requester, tries, throttle)
                    row.update(fields)
                    country = by_country.setdefault(cc, dict(valid=0, invalid=0, unavailable=0, errors={}))
                    if valid is None:
                        row.update(status="unavailable", viesError=err,
                                   error=f"VIES could not answer ({err}); try again later")
                        stats["unavailable"] += 1
                        country["unavailable"] += 1
                        country["errors"][err] = country["errors"].get(err, 0) + 1
                    else:
                        row.update(valid=valid, status="valid" if valid else "invalid")
                        stats["valid" if valid else "invalid"] += 1
                        country["valid" if valid else "invalid"] += 1
                        charge = True
                async with lock:
                    if stop.is_set():
                        return
                    if charge:
                        res = await Actor.push_data(row, charged_event_name="vat-check")
                        if res is not None and res.event_charge_limit_reached:
                            stop.set()
                    else:
                        await Actor.push_data(row)

            await asyncio.gather(*(one(*j) for j in jobs))

        await Actor.set_value("OUTPUT", dict(stats, requested=len(jobs), byCountry=dict(sorted(by_country.items())),
                                             spendingLimitReached=stop.is_set()))
        msg = (f"{stats['valid']} valid, {stats['invalid']} invalid, {stats['invalidFormat']} wrong format, "
               f"{stats['unavailable']} not answered by VIES (not charged).")
        if stop.is_set():
            msg += " Stopped early: the run's spending limit was reached."
        await Actor.set_status_message(msg, is_terminal=True)
