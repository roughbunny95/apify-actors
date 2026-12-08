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
    items, out = run(tmp_path, {"leis": ["315700DHB47UOCE2LE29", "315700DHB47UOCE2LE28", "529900T8BM49AURSDO55"],
                                "companyNames": ["Apify", "Nonexistent Ltd"]})
    found = [i for i in items if i["found"]]
    assert len(found) == 2 and found[0]["legalName"] == "Apify Technologies s.r.o."
    assert out == {"found": 2, "notFound": 3, "spendingLimitReached": False}
