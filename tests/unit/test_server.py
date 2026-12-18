import copy
import http.client
import json
import shutil
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "server"))
import server  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50


class RecognitionError(Exception):
    pass


def make_score(sid):
    notes = [{"id": "p0n%d" % i, "x": 10.0 * i, "y": 5.0, "staff": 0, "pitch": 60 + i,
              "onset": i, "duration": 1, "voice": 1, "confidence": 0.95, "uncertain": False}
             for i in range(3)]
    return {"id": sid, "title": "x", "warnings": [], "pages": [{
        "index": 0, "image": "/api/pages/%s/0.png" % sid, "width": 100, "height": 100, "method": "raster",
        "staves": [{"index": 0, "top": 0, "bottom": 10, "hand": "R"}], "notes": notes}]}


def stub_recognize(path, out_dir, score_id):
    if b"BAD" in Path(path).read_bytes():
        raise RecognitionError("Keine Noten gefunden.")
    (Path(out_dir) / "0.png").write_bytes(PNG)
    return make_score(score_id)


def stub_apply(score, corrections):
    s = copy.deepcopy(score)
    for p in s["pages"]:
        out = []
        for n in p["notes"]:
            c = corrections.get(n["id"], {})
            if c.get("deleted"):
                continue
            if "pitch" in c:
                n["pitch"] = c["pitch"]
            out.append(n)
        p["notes"] = out
    return s


def stub_fingering(score, profile, mode):
    return {n["id"]: {"finger": 1, "issue": None, "reason": None}
            for p in score["pages"] for n in p["notes"]}


class ServerTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        server._pipeline = types.SimpleNamespace(
            recognize=stub_recognize, apply_corrections=stub_apply,
            fingering=stub_fingering, RecognitionError=RecognitionError)
        cls.srv = server.make_server("127.0.0.1", 0, cls.tmp)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        server._pipeline = None
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def req(self, method, path, body=None, headers=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        c.request(method, path, body=body, headers=headers or {})
        r = c.getresponse()
        data = r.read()
        c.close()
        return r.status, r.getheader("Content-Type"), data

    def jreq(self, method, path, body=None, headers=None):
        s, _, d = self.req(method, path, body, headers)
        return s, json.loads(d)

    def upload(self, data=b"%PDF-1.4 test", name="Lied.pdf"):
        return self.jreq("POST", "/api/recognize", data, {"X-Filename": name})

    def test_health(self):
        self.assertEqual(self.jreq("GET", "/api/health"), (200, {"ok": True}))

    def test_static(self):
        web = server.WEB_DIR
        if not (web / "index.html").exists():
            self.skipTest("apps/web fehlt")
        s, ct, _ = self.req("GET", "/")
        self.assertEqual(s, 200)
        self.assertIn("text/html", ct)
        svg = next(web.rglob("*.svg"), None)
        if svg:
            s, ct, _ = self.req("GET", "/" + svg.relative_to(web).as_posix())
            self.assertEqual((s, ct), (200, "image/svg+xml"))

    def test_traversal(self):
        for p in ("/../server.py", "/%2e%2e/%2e%2e/AGENTS.md", "/..%5c..%5cAGENTS.md",
                  "/apps/../../AGENTS.md"):
            s, _, d = self.req("GET", p)
            self.assertEqual(s, 404, p)
            self.assertIn("error", json.loads(d))

    def test_recognize_flow(self):
        s, score = self.upload()
        self.assertEqual(s, 200)
        sid = score["id"]
        self.assertEqual(len(sid), 12)
        self.assertEqual(score["title"], "Lied")
        s, ct, d = self.req("GET", "/api/pages/%s/0.png" % sid)
        self.assertEqual((s, ct, d), (200, "image/png", PNG))
        s, lst = self.jreq("GET", "/api/scores")
        self.assertIn({"id": sid, "title": "Lied", "pages": 1}, lst)
        s, got = self.jreq("GET", "/api/scores/" + sid)
        self.assertEqual(len(got["pages"][0]["notes"]), 3)

    def test_correction(self):
        _, score = self.upload()
        sid = score["id"]
        s, n = self.jreq("PUT", "/api/scores/%s/notes/p0n1" % sid, {"pitch": 70})
        self.assertEqual((s, n["pitch"]), (200, 70))
        s, n = self.jreq("PUT", "/api/scores/%s/notes/p0n2" % sid, {"deleted": True})
        self.assertEqual(s, 200)
        _, got = self.jreq("GET", "/api/scores/" + sid)
        notes = {x["id"]: x for x in got["pages"][0]["notes"]}
        self.assertEqual(set(notes), {"p0n0", "p0n1"})
        self.assertEqual(notes["p0n1"]["pitch"], 70)
        s, _ = self.jreq("PUT", "/api/scores/%s/notes/nope" % sid, {"pitch": 60})
        self.assertEqual(s, 404)
        s, _ = self.jreq("PUT", "/api/scores/%s/notes/p0n0" % sid, {"pitch": "x"})
        self.assertEqual(s, 400)

    def test_fingering(self):
        _, score = self.upload()
        s, out = self.jreq("POST", "/api/fingering", {"id": score["id"], "mode": "all",
                           "profile": {"R": {"max": 12, "comfortable": 9}}})
        self.assertEqual(s, 200)
        self.assertEqual(set(out), {"p0n0", "p0n1", "p0n2"})
        s, _ = self.jreq("POST", "/api/fingering", {"id": score["id"], "mode": "x", "profile": {}})
        self.assertEqual(s, 400)

    def test_delete(self):
        _, score = self.upload()
        sid = score["id"]
        self.assertEqual(self.jreq("DELETE", "/api/scores/" + sid), (200, {"ok": True}))
        self.assertFalse((Path(self.tmp) / sid).exists())
        self.assertEqual(self.jreq("GET", "/api/scores/" + sid)[0], 404)
        self.assertEqual(self.jreq("DELETE", "/api/scores/" + sid)[0], 404)
        self.assertEqual(self.jreq("DELETE", "/api/scores/aaaaaaaaaaaa")[0], 404)
        for bad in ("..", "%2e%2e", "AAAAAAAAAAAA", "aaaaaaaaaaa", "aaaaaaaaaaaaa", "..%2f..%2fx", "zzzzzzzzzzzz"):
            s, e = self.jreq("DELETE", "/api/scores/" + bad)
            self.assertIn(s, (400, 404), bad)
            self.assertIn("error", e)
        self.assertTrue(Path(self.tmp).is_dir())

    def test_rename(self):
        _, score = self.upload()
        sid = score["id"]
        s, e = self.jreq("PATCH", "/api/scores/" + sid, {"title": "  Neuer Titel "})
        self.assertEqual((s, e), (200, {"id": sid, "title": "Neuer Titel", "pages": 1}))
        self.assertEqual(self.jreq("GET", "/api/scores/" + sid)[1]["title"], "Neuer Titel")
        self.assertIn({"id": sid, "title": "Neuer Titel", "pages": 1}, self.jreq("GET", "/api/scores")[1])
        self.assertEqual(self.jreq("PATCH", "/api/scores/" + sid, {"title": "x" * 80})[0], 200)
        for bad in ({"title": ""}, {"title": "   "}, {"title": "x" * 81}, {"title": 5}, {}):
            s, e = self.jreq("PATCH", "/api/scores/" + sid, bad)
            self.assertEqual(s, 400, bad)
            self.assertIn("error", e)
        self.assertEqual(self.jreq("PATCH", "/api/scores/aaaaaaaaaaaa", {"title": "a"})[0], 404)
        self.assertEqual(self.jreq("PATCH", "/api/scores/..", {"title": "a"})[0], 404)

    def test_errors(self):
        s, e = self.upload(b"GIF89a....", "a.gif")
        self.assertEqual(s, 415)
        self.assertIn("JPG oder PDF", e["error"])
        s, e = self.upload(b"\x00\x00\x00\x18ftypheic....", "a.heic")
        self.assertEqual(s, 415)
        self.assertIn("JPG oder PDF", e["error"])
        s, e = self.upload(b"%PDF BAD")
        self.assertEqual(s, 422)
        self.assertEqual(e["error"], "Keine Noten gefunden.")
        s, e = self.upload(b"")
        self.assertEqual(s, 400)
        for p in ("/api/scores/aaaaaaaaaaaa", "/api/scores/..", "/api/pages/aaaaaaaaaaaa/0.png", "/api/nix"):
            s, e = self.jreq("GET", p)
            self.assertEqual(s, 404, p)
            self.assertIn("error", e)
        s, e = self.jreq("POST", "/api/fingering", {"id": "aaaaaaaaaaaa", "profile": {}, "mode": "all"})
        self.assertEqual(s, 404)
        s, e = self.jreq("PUT", "/api/scores/aaaaaaaaaaaa/notes/p0n0", {"pitch": 60})
        self.assertEqual(s, 404)


if __name__ == "__main__":
    unittest.main()
