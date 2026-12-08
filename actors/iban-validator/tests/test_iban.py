from src.main import check, clean


def test_valid_italian_iban_with_bank():
    r = check("IBAN: IT60 X054 2811 1010 0000 0123 456")
    assert r["valid"] and r["iban"] == "IT60X0542811101000000123456"
    assert r["bic"] == "BCITITMM" and r["bankName"] and r["inSepaZone"] is True
    assert r["bankCode"] == "05428" and r["formatted"].startswith("IT60 X054")


def test_invalid_reasons():
    assert check("IT60X0542811101000000123457")["error"].startswith("Wrong check digits")
    assert not check("DE8937040044053201300")["valid"]
    assert check("")["error"] == "Empty value"
    assert clean("de89-3704.0044 0532 0130 00") == "DE89370400440532013000"
