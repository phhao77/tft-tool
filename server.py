"""TFT Coach - server local (chỉ dùng thư viện chuẩn).  Chạy: python server.py  -> http://localhost:8019"""
import json, os, http.server, socketserver
from datetime import datetime, timezone, timedelta
import sources

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
STATIC = ROOT
SET_NO = 19
VN_TZ = timezone(timedelta(hours=7))
os.makedirs(DATA, exist_ok=True)


def p(n):
    return os.path.join(DATA, n)


def load(name, default):
    if os.path.exists(p(name)):
        with open(p(name), encoding="utf8") as f:
            return json.load(f)
    return default


def dump(name, obj):
    with open(p(name), "w", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False)


def update_set():
    s = sources.setdata_doihinhtft(SET_NO)
    if not s["champions"]:
        raise RuntimeError("Không đọc được tướng (trang đổi cấu trúc?)")
    dump("set.json", s)
    return {"tuong": len(s["champions"]), "toc_he": len(s["traits"]), "loi": len(s["augments"])}


def update_comps():
    comps, report = sources.update_all(SET_NO)
    if not comps:
        return {"error": "Không lấy được comps: " + json.dumps(report, ensure_ascii=False)}
    s = load("set.json", {})
    champs = s.get("champions", [])
    if champs:
        comps = sources.canon_units(comps, champs)
        sources.fill_planner_codes(comps, champs, SET_NO)
        dump("set.json", s)
    dump("comps.json", comps)
    meta = load("meta.json", {})
    meta["updated"] = datetime.now(VN_TZ).strftime("%d/%m %H:%M")
    meta["sources"] = report
    dump("meta.json", meta)
    return {"comps": len(comps), "nguon": report}


def update_all():
    out = {}
    try:
        out["set"] = update_set()
    except Exception as e:
        out["set"] = {"error": str(e)}
    out["comps"] = update_comps()
    return out


class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=STATIC, **k)

    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        routes = {"/api/update-set": update_set, "/api/update-comps": update_comps, "/api/update-all": update_all}
        if self.path == "/api/data":
            return self.send_json({"set": load("set.json", {"champions": [], "traits": [], "augments": []}),
                                   "comps": load("comps.json", []), "custom": load("custom.json", []),
                                   "meta": load("meta.json", {})})
        if self.path in routes:
            try:
                return self.send_json(routes[self.path]())
            except Exception as e:
                return self.send_json({"error": str(e)}, 500)
        super().do_GET()

    def do_POST(self):
        if self.path == "/api/custom":
            try:
                n = int(self.headers.get("Content-Length", 0))
                items = json.loads(self.rfile.read(n))
                champs = load("set.json", {}).get("champions", [])
                if champs:
                    items = sources.canon_units(items, champs)
                dump("custom.json", items)
                return self.send_json({"ok": True, "count": len(items)})
            except Exception as e:
                return self.send_json({"error": str(e)}, 400)
        self.send_json({"error": "not found"}, 404)


if __name__ == "__main__":
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", 8019), H) as srv:
        print("TFT Coach: http://localhost:8019")
        srv.serve_forever()
