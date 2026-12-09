"""Dev19 public transfer gate: synthetic fixture and loopback transport only."""
import json
import unittest
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
from runner.core import generate, parse_anchor, check_series
from adapters.http_service import Feed, serve
from adapters.xdrip import serialize_window

BASE = Path(__file__).resolve().parents[1]
S = json.loads((BASE / "scenarios/S02.json").read_text(encoding="utf-8"))
A = parse_anchor("2026-01-01T00:00:00Z")
def reference(name):
    return json.loads((BASE / "reference" / (name + ".json")).read_text(encoding="utf-8"))

class TransferGate(unittest.TestCase):
    def setUp(self):
        self.fixture = generate(S, A)
        self.feed = Feed(self.fixture)

    def test_normal(self):
        self.assertEqual(len(self.fixture["points"]), 288)
        self.assertTrue(all(x["status"] == "PASS" for x in check_series(self.fixture, reference("normal24"))))

    def test_negative_control(self):
        checks = check_series(self.fixture, reference("negative"))
        self.assertEqual([x["id"] for x in checks if x["status"] == "FAIL"], ["count"])

    def test_deterministic(self):
        self.assertEqual(self.fixture, generate(S, A))
        self.assertNotEqual(self.fixture, generate(dict(S, seed=43), A))

    def test_intervals(self):
        for hours, count in ((6,72),(24,288),(72,864)):
            with self.subTest(hours=hours):
                self.assertEqual(len(generate(dict(S,cgm=dict(S["cgm"],hours=hours)),A)["points"]),count)

    def test_faults(self):
        for fault,count,unique in (("missing",287,287),("duplicate",289,288),("conflict",289,288)):
            with self.subTest(fault=fault):
                points=generate(dict(S,cgm=dict(S["cgm"],fault=fault)),A)["points"]
                self.assertEqual((len(points),len({p["timestamp"] for p in points})),(count,unique))

    def test_reject_real_data(self):
        with self.assertRaises(ValueError):
            generate(dict(S,synthetic=False),A)
        with self.assertRaises(ValueError):
            Feed(dict(self.fixture,synthetic=False))

    def get(self,port,path):
        try:
            with urlopen("http://127.0.0.1:%d%s"%(port,path),timeout=3) as r:
                return r.status,r.read()
        except HTTPError as e:
            with e:
                return e.code,e.read()

    def test_http_normal(self):
        with serve(self.feed,0) as port:
            for n in (1,288):
                with self.subTest(n=n):
                    code,raw=self.get(port,"/sgv.json?count=%d"%n)
                    rows=json.loads(raw)
                    self.assertEqual(code,200)
                    self.assertEqual(rows,serialize_window(self.fixture,n))
                    self.assertEqual(len(rows),n)
                    self.assertEqual(rows[0]["date"],A-300000)

    def test_http_reject_routes(self):
        with serve(self.feed,0) as port:
            for path in ("/","/sgv.json","/sgv.json?count=0","/sgv.json?count=289","/sgv.json?count=1&x=1"):
                with self.subTest(path=path):
                    self.assertEqual(self.get(port,path)[0],404)

    def test_http_faults(self):
        with serve(self.feed,0) as port:
            for mode in self.feed.MODES[1:]:
                with self.subTest(mode=mode):
                    self.feed.set_mode(mode)
                    code,raw=self.get(port,"/sgv.json?count=1")
                    if mode=="unavailable":
                        self.assertEqual(code,503)
                        continue
                    self.assertEqual(code,200)
                    if mode=="invalid_json":
                        with self.assertRaises(json.JSONDecodeError):
                            json.loads(raw)
                        continue
                    rows=json.loads(raw)
                    if mode=="empty": self.assertEqual(rows,[])
                    elif mode=="stale": self.assertEqual(rows[0]["date"],A-3900000)
                    elif mode=="wrong_unit": self.assertEqual(rows[0]["units_hint"],"mmol/L")
                    else:
                        self.assertEqual(len(rows),2)
                        self.assertEqual(rows[0]["date"],rows[1]["date"])
                        self.assertEqual(rows[1]["sgv"]-rows[0]["sgv"],int(mode=="conflict"))

if __name__ == "__main__":
    unittest.main()
