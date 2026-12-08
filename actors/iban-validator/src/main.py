"""Bulk IBAN validator with bank name and BIC lookup. Runs offline: no data leaves the Actor."""
from __future__ import annotations

import re

from apify import Actor
from schwifty import IBAN
from schwifty.exceptions import SchwiftyException

ERRORS = {
    "InvalidChecksumDigits": "Wrong check digits (typo or invented IBAN)",
    "InvalidLength": "Wrong length for this country",
    "InvalidStructure": "Wrong structure or characters for this country",
    "InvalidCountryCode": "Unknown country code",
    "InvalidBankCode": "Bank code does not exist",
    "InvalidAccountCode": "Invalid account number",
    "InvalidBBANChecksum": "Wrong national check digits (typo)",
    "InvalidBranchCode": "Invalid branch code",
}


def clean(raw: str) -> str:
    s = re.sub(r"^\s*IBAN[:\s]*", "", raw or "", flags=re.I)
    return re.sub(r"[\s\-.]", "", s).upper()


def check(raw: str) -> dict:
    compact = clean(raw)
    out = dict(input=raw, iban=compact or None, valid=False, error=None, countryCode=compact[:2] or None,
               checkDigits=None, bankCode=None, branchCode=None, accountCode=None, bic=None, bankName=None,
               bankStatus=None, successorBankCode=None, inSepaZone=None, currency=None, formatted=None)
    if not compact:
        out["error"] = "Empty value"
        return out
    try:
        iban = IBAN(compact)
    except SchwiftyException as exc:
        out["error"] = ERRORS.get(type(exc).__name__, str(exc) or type(exc).__name__)
        return out
    out.update(valid=True, iban=iban.compact, countryCode=iban.country_code, checkDigits=iban.checksum_digits,
               bankCode=iban.bank_code or None, branchCode=iban.branch_code or None,
               accountCode=iban.account_code or None, formatted=iban.formatted)
    try:
        out["inSepaZone"] = bool(iban.in_sepa_zone)
    except Exception:  # noqa: BLE001
        pass
    try:
        out["currency"] = iban.currency_code or None
    except Exception:  # noqa: BLE001
        pass
    bank = None
    try:
        bank = iban.bank
    except Exception:  # noqa: BLE001
        bank = None
    if bank is not None:
        out["bankName"] = getattr(bank, "name", None)
        status = getattr(bank, "status", None)
        out["bankStatus"] = getattr(status, "value", None) if status is not None else None
        out["successorBankCode"] = getattr(bank, "successor_bank_code", None)
    try:
        out["bic"] = str(iban.bic) if iban.bic else None
    except Exception:  # noqa: BLE001
        pass
    return out


async def main() -> None:
    async with Actor:
        inp = await Actor.get_input() or {}
        raw = inp.get("ibans") or []
        if isinstance(raw, str):
            raw = raw.splitlines()
        seen, items = set(), []
        for value in raw:
            value = str(value).strip()
            key = clean(value)
            if value and key not in seen:
                seen.add(key)
                items.append(value)
        if not items:
            await Actor.fail(status_message="Add at least one IBAN in the 'ibans' input.")
            return
        only_valid = bool(inp.get("onlyValid", False))
        counts = dict(checked=0, valid=0, invalid=0)
        limit_hit = False
        for value in items:
            row = check(value)
            counts["checked"] += 1
            counts["valid" if row["valid"] else "invalid"] += 1
            if only_valid and not row["valid"]:
                continue
            result = await Actor.push_data(row, charged_event_name="iban")
            if result is not None and result.event_charge_limit_reached:
                limit_hit = True
                break
        await Actor.set_value("OUTPUT", dict(counts, spendingLimitReached=limit_hit))
        msg = f"Checked {counts['checked']} IBANs: {counts['valid']} valid, {counts['invalid']} invalid."
        if limit_hit:
            msg += " Stopped early: the run's spending limit was reached."
        await Actor.set_status_message(msg, is_terminal=True)
