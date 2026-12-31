"""Independently compare the inherited protected inventory and accepted RS1-RS3 delivery."""
import hashlib,json,sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
OLD=Path.home()/"Documents/Codex/rs1-rs3-pit-strategy-v0.1-20261128T202320164Z"
def digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def run(destination):
    receipt=OLD/"verification_receipt.json"
    anchor="11fbcacf5b6f253533866c0328e3aa96df32572b72665a9541a00534c3149c2c"
    assert digest(receipt)==anchor
    expected={receipt:anchor}
    for n,h in json.loads(receipt.read_bytes())["artifact_sha256"].items():expected[OLD/n]=h
    audit=OLD/"protected_hash_audit.json";assert digest(audit)==expected[audit]
    for row in json.loads(audit.read_bytes())["files"]:
        assert row["match"] and row["actual"]==row["expected"]
        expected[Path(row["path"])]=row["expected"]
    def check(item):
        p,h=item
        if "2024" in str(p):raise ValueError("Holdout boundary")
        actual=digest(p);return dict(path=str(p),expected=h,actual=actual,match=actual==h)
    with ThreadPoolExecutor(6) as ex:rows=list(ex.map(check,expected.items()))
    mismatches=sum(not x["match"] for x in rows)
    destination.write_text(json.dumps(dict(count=len(rows),mismatches=mismatches,files=rows)),encoding="utf8")
    print(len(rows),"protected files;",mismatches,"mismatches")
    if mismatches:raise ValueError("Preservation failure")
if __name__=="__main__":run(Path(sys.argv[1]))

