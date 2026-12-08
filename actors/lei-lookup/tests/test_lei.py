import json
from pathlib import Path

from src.main import flatten, lei_checksum_ok

FIX = Path(__file__).parent / "fixtures"


def test_checksum():
    assert lei_checksum_ok("315700DHB47UOCE2LE29")
    assert not lei_checksum_ok("315700DHB47UOCE2LE28")


def test_flatten_real_record():
    rec = json.loads((FIX / "gleif_search.json").read_text())["data"][0]
    f = flatten(rec)
    assert f["legalName"] == "Apify Technologies s.r.o." and f["entityStatus"] == "ACTIVE"
    assert f["registeredAs"] == "04788290" and f["legalAddress"]["city"] == "Praha"
    assert f["nextRenewalDate"].startswith("2027-11-30") and f["bic"] == []
