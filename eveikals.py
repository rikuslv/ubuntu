#!/usr/bin/env python3
"""Demo e-veikals mācībām.
Raksta JSON logus uz stdout -> systemd journal (journalctl -u eveikals -f).
Pēc katras darbības lapa parāda, kādu rindu tā ierakstīja.
Visi dati izdomāti, IP no dokumentācijas diapazoniem. Tikai laboratorijai."""
import html, json, os, random, sys, threading, time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PORT = int(os.environ.get("EVEIKALS_PORT", "8080"))
BACKGROUND = os.environ.get("EVEIKALS_BACKGROUND", "1") == "1"
USERS = {"anna": "demo", "janis": "demo", "liga": "demo"}
ITEMS = {"kafija": 4.90, "kruze": 9.50, "tastatura": 49.90, "pele": 19.90}
# dažādas līmeņu rakstības ar nolūku: normalizēšanas praksei
LEVELS = {"debug": ["debug"], "info": ["info", "INFO"], "warning": ["warn", "WARNING"], "error": ["error", "ERROR", "err"]}
lock = threading.Lock()


def log(level, event, **fields):
    rec = {"ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
           "level": random.choice(LEVELS[level]), "service": "eveikals", "event": event}
    rec.update(fields)
    line = json.dumps(rec, ensure_ascii=False)
    with lock:
        sys.stdout.write(line + "\n")
        sys.stdout.flush()
    return line


def order_id():
    return "A-%04d" % random.randint(1000, 9999)


def background():
    """Fona trafiks: izdomāti lietotāji, reizēm uzbrukums."""
    while True:
        r = random.random()
        uid = "u-%d" % random.randint(1001, 1050)
        ip = "198.51.100.%d" % random.randint(2, 250)
        if r < 0.35:
            log("debug", "cache.hit", key="product_list")
        elif r < 0.45:
            log("debug", "static.served", path="/static/logo.png", ip=ip)
        elif r < 0.65:
            log("info", "user.login", user_id=uid, ip=ip, result="success")
        elif r < 0.80:
            log("info", "order.created", order_id=order_id(), user_id=uid, total=random.choice(list(ITEMS.values())))
        elif r < 0.88:
            log("info", "shipment.sent", order_id=order_id(), carrier="kurjers")
        elif r < 0.94:
            log("error", "payment.failed", order_id=order_id(), reason="card_declined")
        elif r < 0.97:
            log("warning", "user.password_reset", user_id=uid, ip=ip)
        else:
            bad = "203.0.113.%d" % random.randint(2, 250)
            for _ in range(random.randint(5, 15)):
                log("warning", "user.login", user_id="u-%d" % random.randint(1001, 1050), ip=bad, result="failed")
                time.sleep(0.2)
        time.sleep(random.uniform(3.0, 6.0))


CSS = """
*{box-sizing:border-box}body{margin:0;background:#0b1120;color:#e5e7eb;font-family:system-ui,Segoe UI,Arial,sans-serif}
header{background:#000;border-bottom:2px solid #1d4ed8;padding:14px 24px;display:flex;justify-content:space-between;align-items:center}
header b{font-size:20px;color:#fff}header span{color:#60a5fa;font-size:13px}
main{max-width:920px;margin:24px auto;padding:0 16px}
.grid{display:grid;grid-template-columns:1fr 1fr;gap:16px}
.card{background:#111827;border:1px solid #1f2937;border-radius:8px;padding:16px}
h2{font-size:16px;margin:0 0 12px;color:#93c5fd}
input{background:#0b1120;border:1px solid #374151;color:#e5e7eb;padding:8px;border-radius:6px;width:100%;margin-bottom:8px}
button,.btn{background:#1d4ed8;color:#fff;border:0;padding:8px 14px;border-radius:6px;cursor:pointer;text-decoration:none;display:inline-block;font-size:14px}
.btn.gray{background:#374151}.btn.red{background:#b91c1c}
.item{display:flex;justify-content:space-between;align-items:center;padding:8px 0;border-bottom:1px solid #1f2937}
.item:last-child{border:0}
.hint{color:#9ca3af;font-size:13px}
pre{background:#000;color:#a7f3d0;padding:12px;border-radius:6px;white-space:pre-wrap;word-break:break-all;font-size:13px}
code{background:#000;color:#93c5fd;padding:2px 6px;border-radius:4px}
.res{font-size:18px;margin-bottom:12px}
"""


def page(body):
    return ("<!doctype html><html lang='lv'><meta charset='utf-8'><title>CyberLab e-veikals</title>"
            "<style>%s</style><header><b>CyberLab e-veikals</b><span>mācību vide · visi dati izdomāti</span></header>"
            "<main>%s</main></html>") % (CSS, body)


def home():
    items = "".join(
        "<div class='item'><span>%s · %.2f EUR</span><a class='btn' href='/buy?item=%s'>Pirkt</a></div>" % (k, v, k)
        for k, v in ITEMS.items())
    return page("""
<p class='hint'>Katra darbība šajā veikalā ieraksta rindu servera žurnālā. Atver termināli klientā un skaties:
<code>journalctl -u eveikals -f</code></p>
<div class='grid'>
 <div class='card'><h2>Pieteikties</h2>
  <form method='post' action='/login'><input name='user' placeholder='lietotājs (anna, janis, liga)'>
  <input name='password' type='password' placeholder='parole'><button>Ieiet</button></form>
  <p class='hint'>Pareizā parole: demo. Pamēģini arī nepareizu.</p></div>
 <div class='card'><h2>Preces</h2>%s</div>
 <div class='card'><h2>Konts</h2>
  <form method='post' action='/reset'><input name='user' placeholder='lietotājs'><button>Aizmirsu paroli</button></form></div>
 <div class='card'><h2>Citas darbības</h2>
  <a class='btn red' href='/admin'>Admin panelis</a> <a class='btn gray' href='/neesosa-lapa'>Neeksistējoša lapa</a>
  <a class='btn gray' href='/buy?item=telefons'>Nepareiza prece</a></div>
</div>""" % items)


def result(msg, line):
    return page("""<div class='card'><div class='res'>%s</div>
<h2>Šī darbība ierakstīja žurnālā:</h2><pre>%s</pre>
<p class='hint'>Atrodi šo pašu rindu terminālī ar <code>journalctl -u eveikals -f</code>, un vēlāk arī Grafana.</p>
<a class='btn' href='/'>Atpakaļ uz veikalu</a></div>""" % (msg, html.escape(line)))


class H(BaseHTTPRequestHandler):
    def ip(self):
        return self.client_address[0]

    def send(self, code, body):
        b = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def form(self):
        n = int(self.headers.get("Content-Length", 0))
        q = parse_qs(self.rfile.read(n).decode())
        return {k: v[0] for k, v in q.items()}

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/":
            log("info", "page.view", path="/", ip=self.ip())
            return self.send(200, home())
        if u.path == "/buy":
            item = parse_qs(u.query).get("item", [""])[0]
            if item not in ITEMS:
                line = log("error", "order.failed", reason="unknown_item", item=item, ip=self.ip())
                return self.send(400, result("❌ Tādas preces nav.", line))
            oid = order_id()
            if random.random() < 0.2:
                line = log("error", "payment.failed", order_id=oid, reason="card_declined", ip=self.ip())
                return self.send(402, result("❌ Maksājums neizdevās (karte atteikta).", line))
            line = log("info", "order.created", order_id=oid, item=item, total=ITEMS[item], ip=self.ip())
            return self.send(200, result("✅ Pasūtījums %s izveidots." % oid, line))
        if u.path == "/admin":
            line = log("warning", "admin.denied", path="/admin", ip=self.ip())
            return self.send(403, result("⛔ Piekļuve liegta.", line))
        if u.path.startswith("/static/"):
            log("debug", "static.served", path=u.path, ip=self.ip())
            return self.send(200, "")
        if u.path == "/favicon.ico":
            return self.send(404, "")
        line = log("warning", "page.not_found", path=u.path, ip=self.ip())
        return self.send(404, result("🔍 Lapa nav atrasta.", line))

    def do_POST(self):
        f = self.form()
        user = f.get("user", "")
        if self.path == "/login":
            ok = USERS.get(user) == f.get("password", "")
            line = log("info" if ok else "warning", "user.login", user=user, ip=self.ip(),
                       result="success" if ok else "failed")
            return self.send(200 if ok else 401, result(
                ("✅ Sveiks, %s!" % html.escape(user)) if ok else "❌ Nepareizs lietotājs vai parole.", line))
        if self.path == "/reset":
            line = log("warning", "user.password_reset", user=user, ip=self.ip())
            return self.send(200, result("📧 Paroles maiņas saite nosūtīta (demo).", line))
        self.send(404, "Nav atrasts")

    def log_message(self, *a):
        pass  # HTTP rindas nerakstām: logos tikai veikala notikumi


if __name__ == "__main__":
    log("info", "service.start", port=PORT)
    if BACKGROUND:
        threading.Thread(target=background, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", PORT), H).serve_forever()
