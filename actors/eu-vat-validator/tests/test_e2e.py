import json
import os
import subprocess
import sys
from pathlib import Path

import jsonschema

ROOT = Path(__file__).parent.parent


def run(tmp_path, actor_input):
    storage = tmp_path / "storage"
    (storage / "key_value_stores" / "default").mkdir(parents=True)
    (storage / "key_value_stores" / "default" / "INPUT.json").write_text(json.dumps(actor_input))
    env = dict(os.environ, APIFY_LOCAL_STORAGE_DIR=str(storage), CRAWLEE_STORAGE_DIR=str(storage))
    proc = subprocess.run([sys.executable, "-m", "tests.mocked_run"], cwd=ROOT, env=env, capture_output=True,
                          text=True, timeout=120)
    assert proc.returncode == 0, proc.stderr[-3000:]
    items = [json.loads(f.read_text()) for f in sorted((storage / "datasets" / "default").glob("0*.json"))]
    output = json.loads((storage / "key_value_stores" / "default" / "OUTPUT").read_text())
    schema = json.loads((ROOT / ".actor" / "dataset_schema.json").read_text())["fields"]
    for item in items:
        jsonschema.validate(item, schema)
    return items, output


def test_run(tmp_path):
    items, out = run(tmp_path, {"vatNumbers": ["IT00743110157", "IE6388047V", "IT00743110158", "DE12"]})
    by = {i["input"]: i for i in items}
    assert by["IT00743110157"]["status"] == "valid" and by["IT00743110157"]["name"] == "ACME SRL"
    assert by["IE6388047V"]["status"] == "unavailable" and by["IE6388047V"]["valid"] is None
    assert by["IT00743110158"]["status"] == "invalid_format"
    assert out["valid"] == 1 and out["unavailable"] == 1 and out["invalidFormat"] == 2
    assert out["byCountry"]["IE"] == {"valid": 0, "invalid": 0, "unavailable": 1, "errors": {"MS_UNAVAILABLE": 1}}
    assert by["IE6388047V"]["viesError"] == "MS_UNAVAILABLE"
