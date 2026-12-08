from src.main import it_checksum_ok, parse, pre_check, split_vat


def test_split_and_precheck():
    assert split_vat("it 007.431.101-57", None) == ("IT", "00743110157")
    assert split_vat("GR094014201", None) == ("EL", "094014201")
    assert split_vat("00743110157", "IT") == ("IT", "00743110157")
    assert pre_check("IT", "00743110157") is None and it_checksum_ok("00743110157")
    assert "check digit" in pre_check("IT", "00743110158")
    assert "format" in pre_check("DE", "12345")
    assert "not an EU" in pre_check("US", "123")
    assert pre_check(None, "123").startswith("Missing")


def test_parse_variants():
    v, e, f = parse({"valid": True, "name": "ACME SRL", "address": "VIA ROMA 1\n00100 ROMA", "requestDate": "2026-12-08",
                     "requestIdentifier": "WAPIAAAAX"})
    assert v is True and e is None and f["address"] == "VIA ROMA 1, 00100 ROMA" and f["consultationNumber"] == "WAPIAAAAX"
    assert parse({"valid": False, "name": "---"})[:2] == (False, None)
    assert parse({"isValid": True, "userError": "VALID"})[:2] == (True, None)
    assert parse({"actionSucceed": False, "errorWrappers": [{"error": "MS_UNAVAILABLE"}]})[:2] == (None, "MS_UNAVAILABLE")


def test_real_vies_address_spacing():
    _, _, f = parse({"valid": True, "address": "LARGO FRANCESCO RICHINI 6 , 20122 MILANO MI"})
    assert f["address"] == "LARGO FRANCESCO RICHINI 6, 20122 MILANO MI"
