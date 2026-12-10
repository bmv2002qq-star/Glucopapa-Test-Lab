"""Run fixed synthetic metadata cases against exact pinned V4; no numerical oracle."""
import hashlib,json,pathlib,subprocess,sys
root=pathlib.Path(__file__).resolve().parent
target=pathlib.Path(sys.argv[1]).resolve()
out=pathlib.Path(sys.argv[2]).resolve()
out.mkdir(parents=True,exist_ok=False)
pin="f538673d531ab4c470286b4b509eef38cfbf7aa3"
def git(*args):return subprocess.check_output(["git","-C",str(target),*args],text=True).strip()
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name):return [json.loads(s) for s in (root/name).read_text(encoding="utf-8").splitlines()]
assert git("rev-parse","HEAD")==pin and not git("status","--porcelain","--untracked-files=all")
cases=read("cases.jsonl")
expected=read("expected.jsonl")
assert len(cases)==len(expected)==51
assert len({c["id"] for c in cases})==len(cases)
assert [c["id"] for c in cases]==[e["id"] for e in expected]
assert all(c["synthetic"] is True for c in cases)
assert all(e["numericResult"] is None for e in expected)
manifest={"scope":"SYNTHETIC_METADATA_ONLY","v4Sha":pin,"labSha":subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),"version":"A-partial-3","files":{n:digest(root/n) for n in ("cases.jsonl","expected.jsonl","M06InputCorpus.java","run.py","coverage.md")},"count":len(cases),"numericalEngine":"NOT_VERIFIED","TC_CALC":"NOT_RUN","productAcceptance":"NOT_RUN"}
(out/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
import tempfile
with tempfile.TemporaryDirectory() as temp:
    temp=pathlib.Path(temp)
    inp=temp/"cases.tsv"
    inp.write_text("".join("\t".join(c[k] for k in ("id","operation","role"))+"\n" for c in cases),encoding="utf-8")
    sources=[target/"contracts/src/main/java/org/glukopapa/v4/lite/contract/ResultStamp.java",*(target/"modules/m06/research/java"/(n+".java") for n in ("SyntheticInputGate","SyntheticCalcContract","SyntheticCgmInput")),target/"core/cgm/src/main/java/org/glukopapa/v4/lite/cgm/CgmIntake.java",root/"M06InputCorpus.java"]
    subprocess.run(["javac","--release","17","-d",str(temp),*map(str,sources)],check=True)
    p=subprocess.run(["java","-cp",str(temp),"lab.M06InputCorpus",str(inp)],check=True,text=True,capture_output=True)
    actual=[]
    for line in p.stdout.splitlines():
        ident,status,reason=line.split("\t")
        actual.append(dict(id=ident,status=status,reason=reason,numericResult=None))
    (out/"actual.jsonl").write_text("".join(json.dumps(r)+"\n" for r in actual),encoding="utf-8")
    assert len(actual)==len(expected)
    def matches(e,a):
        if e["status"]!="REJECTED_ANY":return e==a
        return (e["id"]==a["id"] and a["numericResult"] is None
                and a["status"] in ("REFUSED","UNKNOWN","STALE")
                and a["reason"] in ("MISSING","DUPLICATE","UNIT","SNAPSHOT","SCOPE","EVIDENCE","EXPIRED","SHAPE"))
    report=[dict(id=e["id"],expected=e,actual=a,status="PASS" if matches(e,a) else "FAIL") for e,a in zip(expected,actual)]
    (out/"report.json").write_text(json.dumps(report,indent=2)+"\n")
    assert all(r["status"]=="PASS" for r in report),"Status mismatch; see report"
    # Negative comparison control: a wrong status must not match the unchanged observation.
    wrong=dict(expected[0],status="REFUSED")
    assert not matches(wrong,actual[0])
    rejected=next(e for e in expected if e["status"]=="REJECTED_ANY")
    assert not matches(rejected,dict(id=rejected["id"],status="FIXTURE_INPUTS_MATCH",reason="NO_ENGINE",numericResult=None))
assert not git("status","--porcelain","--untracked-files=all")
print(f"PASS {len(cases)} independently specified status comparisons; 2 comparison negative controls; no numerical output")
