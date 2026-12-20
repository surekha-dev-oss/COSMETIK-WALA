"""
Cosmetik Wala - backend (pure Python, standard library only).

Run:  python3 app.py        then open  http://localhost:8000
"""
import hashlib
import hmac
import json
import mimetypes
import os
import secrets
import sqlite3
import time
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
STATIC = os.path.join(BASE, "static")
DB_PATH = os.path.join(BASE, "cosmetik.db")
PORT = int(os.environ.get("PORT", 8000))
SESSION_DAYS = 14
FREE_SHIPPING_ABOVE = 499
SHIPPING_FEE = 49

# ----------------------------------------------------------------- database
SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
  salt TEXT NOT NULL, pw_hash TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(
  token TEXT PRIMARY KEY, user_id INTEGER NOT NULL, expires INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL, brand TEXT NOT NULL, category TEXT NOT NULL,
  price INTEGER NOT NULL, mrp INTEGER NOT NULL, description TEXT,
  color TEXT, emoji TEXT, rating REAL, stock INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS wishlist(
  user_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
  PRIMARY KEY(user_id, product_id));
CREATE TABLE IF NOT EXISTS cart(
  user_id INTEGER NOT NULL, product_id INTEGER NOT NULL, qty INTEGER NOT NULL,
  PRIMARY KEY(user_id, product_id));
CREATE TABLE IF NOT EXISTS orders(
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
  subtotal INTEGER, shipping INTEGER, total INTEGER NOT NULL,
  name TEXT, phone TEXT, address TEXT, payment TEXT,
  status TEXT NOT NULL, created INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS order_items(
  order_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
  name TEXT, price INTEGER, qty INTEGER, emoji TEXT, color TEXT);
"""

# (category, emoji, [(name, price, mrp, color, description), ...])
CATALOG = [
    ("Sunscreen", "🧴", [
        ("Sun Shield Gel SPF 50 PA++++", 399, 499, "#ffd166", "Lightweight, non-greasy gel with no white cast. Daily protection from UVA/UVB."),
        ("Matte Finish Sunscreen SPF 40", 349, 449, "#f4a261", "Oil-control matte sunscreen, perfect for oily skin."),
        ("Tinted Sunscreen SPF 50", 449, 599, "#e9b384", "Sunscreen plus a light tint that evens out your skin tone."),
        ("Kids Gentle Sunscreen SPF 30", 299, 379, "#ffe8a3", "Hypoallergenic, tear-free formula for sensitive skin."),
    ]),
    ("Foundation", "🫙", [
        ("Flawless Liquid Foundation", 599, 799, "#e8b894", "Medium to full coverage, 24-hour wear, natural finish."),
        ("HD Matte Foundation", 649, 849, "#d9a07a", "Soft-focus matte foundation that hides pores and fine lines."),
        ("Dewy Glow Foundation", 699, 899, "#f0c8a0", "Hydrating serum foundation with a radiant glow."),
        ("Stick Foundation Contour", 549, 699, "#c68a62", "Creamy stick for quick base and contouring."),
    ]),
    ("Lipstick", "💄", [
        ("Velvet Matte Lipstick - Ruby Red", 299, 399, "#c1121f", "Highly pigmented long-lasting matte. Classic ruby red."),
        ("Creamy Lipstick - Rose Nude", 279, 379, "#c9788a", "Moisturising creamy finish in an everyday rose nude."),
        ("Liquid Lipstick - Berry Crush", 349, 449, "#8e2a5b", "Smudge-proof liquid lipstick with a velvet finish."),
        ("Satin Lipstick - Coral Pop", 289, 389, "#ff6b6b", "Bright coral with a comfortable satin feel."),
        ("Lip Gloss - Crystal Shine", 249, 329, "#ff9ec4", "Non-sticky high-shine gloss with vitamin E."),
    ]),
    ("Lip Liner", "✏️", [
        ("Precision Lip Liner - Brown Nude", 199, 279, "#9c5a46", "Creamy, smooth lip liner that defines and prevents bleeding."),
        ("Lip Liner - Classic Red", 199, 279, "#b5121b", "Waterproof lip liner in a classic red shade."),
        ("Lip Liner - Mauve Pink", 199, 279, "#b66d8a", "Soft mauve pink liner, pairs with nude and pink lipsticks."),
    ]),
    ("Kajal", "👁️", [
        ("Smudge-Proof Kajal Black", 149, 199, "#1a1a1a", "Intense black, 24-hour smudge-proof, waterproof kajal."),
        ("Kajal Pencil with Almond Oil", 129, 179, "#2b2b2b", "Gentle on eyes, enriched with almond oil."),
        ("Colour Kajal - Emerald Green", 169, 229, "#0b6e4f", "A fun pop of green for waterline and lids."),
        ("Colour Kajal - Royal Blue", 169, 229, "#1d4e89", "Vibrant blue kajal, smooth glide."),
    ]),
    ("Mascara", "🪄", [
        ("Volume Boost Mascara", 349, 449, "#222222", "Dramatic volume with no clumps. Washes off easily."),
        ("Lengthening Mascara", 329, 429, "#2d2d2d", "Length and lift for fluttery lashes."),
        ("Waterproof Curl Mascara", 379, 499, "#111111", "Holds the curl all day, even in humidity."),
    ]),
    ("Eyeliner", "🖊️", [
        ("Liquid Eyeliner Jet Black", 229, 299, "#0d0d0d", "Ultra-fine brush tip for sharp wings, dries fast."),
        ("Gel Eyeliner with Brush", 349, 449, "#2a2a2a", "Creamy gel pot, deep black, 16-hour wear."),
        ("Felt-Tip Eyeliner Pen", 199, 269, "#1b1b1b", "Easy to control felt tip, perfect for beginners."),
        ("Glitter Eyeliner - Gold", 249, 329, "#d4a017", "Glittery gold liner for parties and festive looks."),
    ]),
    ("Eyeshadow", "🎨", [
        ("Nude Eyeshadow Palette (12 shades)", 799, 1099, "#c4906a", "Everyday neutrals, matte and shimmer."),
        ("Glam Shimmer Palette (9 shades)", 699, 949, "#b76e79", "Rose-gold shimmer palette for glam looks."),
        ("Smoky Eyes Quad", 399, 549, "#5c4b51", "Four blendable shades for a perfect smoky eye."),
    ]),
    ("Blush", "🌸", [
        ("Powder Blush - Peach Glow", 349, 449, "#ff9a76", "Silky powder blush with a natural flush."),
        ("Cream Blush - Rosy Cheeks", 399, 499, "#f08a9b", "Blendable cream blush for a dewy look."),
        ("Cheek Tint - Cherry", 299, 399, "#d62246", "Lip and cheek tint, buildable colour."),
    ]),
    ("Highlighter", "✨", [
        ("Glow Highlighter - Champagne", 449, 599, "#f3d9a4", "Buttery-smooth champagne glow for cheekbones."),
        ("Liquid Highlighter - Rose Gold", 499, 649, "#e6b8a2", "Dewy liquid highlighter, mixes with foundation."),
    ]),
    ("Concealer", "🩹", [
        ("Full Cover Concealer", 349, 449, "#e0b090", "Hides dark circles and blemishes, crease-proof."),
        ("Under-Eye Brightening Concealer", 399, 519, "#f1c9a5", "Light-reflecting formula to brighten tired eyes."),
    ]),
    ("Compact & Powder", "🪞", [
        ("Oil Control Compact", 299, 399, "#e5b99b", "Matte compact for touch-ups, controls oil for 8 hours."),
        ("Loose Setting Powder", 449, 579, "#f2dcc6", "Translucent powder that sets makeup without cakiness."),
    ]),
    ("Primer & Setting Spray", "💦", [
        ("Pore Minimizing Primer", 499, 649, "#d7c4e3", "Smooths skin and makes makeup last longer."),
        ("Makeup Setting Spray", 549, 699, "#bfe3f2", "Locks makeup in place for up to 16 hours."),
    ]),
    ("Nail Polish", "💅", [
        ("Gel Finish Nail Polish - Blush Pink", 149, 199, "#f4a6b7", "Chip-resistant, glossy gel finish."),
        ("Nail Polish - Wine Red", 149, 199, "#7b1e3a", "Deep wine red, rich colour in one coat."),
        ("Nail Polish Set (6 mini)", 399, 549, "#c77dff", "Six mini bottles in trending shades."),
    ]),
]
BRANDS = ["Glamora", "RoseVeil", "Nuvia", "PinkPetal", "Aurelle", "Luxe Desi"]


def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = db()
    conn.executescript(SCHEMA)
    if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        i = 0
        for cat, emoji, items in CATALOG:
            for name, price, mrp, color, desc in items:
                rating = round(3.9 + ((i * 37) % 11) / 10, 1)
                conn.execute(
                    "INSERT INTO products(name,brand,category,price,mrp,description,"
                    "color,emoji,rating,stock) VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (name, BRANDS[i % len(BRANDS)], cat, price, mrp, desc, color,
                     emoji, min(rating, 5.0), 25 + (i * 7) % 40))
                i += 1
    conn.commit()
    conn.close()


# --------------------------------------------------------------------- auth
def hash_pw(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()


class ApiError(Exception):
    def __init__(self, status, message):
        self.status, self.message = status, message


def need(cond, msg, status=400):
    if not cond:
        raise ApiError(status, msg)


# ------------------------------------------------------------------ handler
class Handler(BaseHTTPRequestHandler):
    server_version = "CosmetikWala/1.0"

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args))

    # ---- helpers
    def send_json(self, data, status=200, headers=None):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (headers or []):
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n == 0:
            return {}
        need(n < 100_000, "Request too large", 413)
        try:
            data = json.loads(self.rfile.read(n))
        except ValueError:
            raise ApiError(400, "Invalid JSON")
        need(isinstance(data, dict), "Invalid JSON")
        return data

    def current_user(self, conn):
        c = SimpleCookie(self.headers.get("Cookie", ""))
        if "sid" not in c:
            return None
        row = conn.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id "
            "WHERE s.token=? AND s.expires>?", (c["sid"].value, int(time.time()))).fetchone()
        return row

    def require_user(self, conn):
        u = self.current_user(conn)
        need(u, "Please login first", 401)
        return u

    # ---- routing
    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_DELETE(self):
        self.route("DELETE")

    def route(self, method):
        url = urlparse(self.path)
        path = url.path
        if not path.startswith("/api/"):
            if method != "GET":
                return self.send_json({"error": "Not found"}, 404)
            return self.serve_static(path)
        conn = db()
        try:
            if method == "POST":
                # basic CSRF defence: JSON content type only (cannot be sent by a plain HTML form)
                ct = self.headers.get("Content-Type", "")
                need(ct.startswith("application/json"), "Content-Type must be JSON", 415)
            result = self.api(conn, method, path, parse_qs(url.query))
            conn.commit()
            if isinstance(result, tuple):
                self.send_json(result[0], 200, result[1])
            else:
                self.send_json(result)
        except ApiError as e:
            conn.rollback()
            self.send_json({"error": e.message}, e.status)
        except Exception as e:  # pragma: no cover
            conn.rollback()
            print("ERROR", repr(e))
            self.send_json({"error": "Server error"}, 500)
        finally:
            conn.close()

    def serve_static(self, path):
        if path in ("", "/"):
            path = "/index.html"
        full = os.path.normpath(os.path.join(STATIC, path.lstrip("/")))
        if not full.startswith(STATIC + os.sep) or not os.path.isfile(full):
            full = os.path.join(STATIC, "index.html")  # SPA fallback
        with open(full, "rb") as f:
            body = f.read()
        ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
        self.send_response(200)
        self.send_header("Content-Type", ctype + ("; charset=utf-8" if ctype.startswith("text") or "javascript" in ctype else ""))
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    # ---- API
    def api(self, conn, method, path, q):
        parts = [p for p in path.split("/") if p][1:]  # drop 'api'
        key = (method, parts[0] if parts else "")

        # ---------- auth
        if key == ("POST", "register"):
            d = self.read_json()
            name = str(d.get("name", "")).strip()
            email = str(d.get("email", "")).strip().lower()
            pw = str(d.get("password", ""))
            need(2 <= len(name) <= 60, "Please enter your name")
            need("@" in email and "." in email and len(email) <= 120, "Enter a valid email")
            need(len(pw) >= 6, "Password must be at least 6 characters")
            need(not conn.execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone(),
                 "This email is already registered", 409)
            salt = secrets.token_hex(16)
            cur = conn.execute("INSERT INTO users(name,email,salt,pw_hash,created) VALUES(?,?,?,?,?)",
                               (name, email, salt, hash_pw(pw, salt), int(time.time())))
            return self.start_session(conn, cur.lastrowid, name, email)

        if key == ("POST", "login"):
            d = self.read_json()
            email = str(d.get("email", "")).strip().lower()
            u = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
            ok = u and hmac.compare_digest(u["pw_hash"], hash_pw(str(d.get("password", "")), u["salt"]))
            need(ok, "Wrong email or password", 401)
            return self.start_session(conn, u["id"], u["name"], u["email"])

        if key == ("POST", "logout"):
            c = SimpleCookie(self.headers.get("Cookie", ""))
            if "sid" in c:
                conn.execute("DELETE FROM sessions WHERE token=?", (c["sid"].value,))
            return {"ok": True}, [("Set-Cookie", "sid=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax")]

        if key == ("GET", "me"):
            u = self.current_user(conn)
            if not u:
                return {"user": None}
            return {"user": {"id": u["id"], "name": u["name"], "email": u["email"]},
                    **self.counts(conn, u["id"])}

        # ---------- catalogue
        if key == ("GET", "categories"):
            rows = conn.execute("SELECT category, emoji, COUNT(*) n FROM products "
                                "GROUP BY category ORDER BY MIN(id)").fetchall()
            return {"categories": [dict(r) for r in rows]}

        if key == ("GET", "products"):
            if len(parts) == 2:
                p = conn.execute("SELECT * FROM products WHERE id=?", (parts[1],)).fetchone()
                need(p, "Product not found", 404)
                return {"product": self.decorate(conn, [dict(p)])[0]}
            sql, args = "SELECT * FROM products WHERE 1=1", []
            cat = q.get("category", [""])[0]
            if cat:
                sql += " AND category=?"
                args.append(cat)
            term = q.get("q", [""])[0].strip()
            if term:
                sql += " AND (name LIKE ? OR brand LIKE ? OR category LIKE ? OR description LIKE ?)"
                args += ["%" + term + "%"] * 4
            order = {"price_asc": "price ASC", "price_desc": "price DESC", "rating": "rating DESC",
                     "discount": "(mrp-price)*1.0/mrp DESC"}.get(q.get("sort", [""])[0], "id ASC")
            rows = conn.execute(sql + " ORDER BY " + order, args).fetchall()
            return {"products": self.decorate(conn, [dict(r) for r in rows])}

        # ---------- wishlist
        if parts and parts[0] == "wishlist":
            u = self.require_user(conn)
            if method == "GET":
                rows = conn.execute("SELECT p.* FROM wishlist w JOIN products p ON p.id=w.product_id "
                                    "WHERE w.user_id=? ORDER BY p.id", (u["id"],)).fetchall()
                return {"products": self.decorate(conn, [dict(r) for r in rows], u["id"])}
            pid = self.pid(conn, parts, self.read_json() if method == "POST" else None)
            if method == "POST":
                conn.execute("INSERT OR IGNORE INTO wishlist VALUES(?,?)", (u["id"], pid))
            else:
                conn.execute("DELETE FROM wishlist WHERE user_id=? AND product_id=?", (u["id"], pid))
            return {"ok": True, **self.counts(conn, u["id"])}

        # ---------- cart
        if parts and parts[0] == "cart":
            u = self.require_user(conn)
            if method == "GET":
                return self.cart_view(conn, u["id"])
            if method == "POST":
                d = self.read_json()
                pid = self.pid(conn, parts, d)
                qty = int(d.get("qty", 1))
                need(-99 <= qty <= 99 and qty != 0 or d.get("set") is not None, "Bad quantity")
                row = conn.execute("SELECT qty FROM cart WHERE user_id=? AND product_id=?",
                                   (u["id"], pid)).fetchone()
                new = int(d["set"]) if d.get("set") is not None else (row["qty"] if row else 0) + qty
                stock = conn.execute("SELECT stock FROM products WHERE id=?", (pid,)).fetchone()["stock"]
                new = min(new, stock, 10)
                if new <= 0:
                    conn.execute("DELETE FROM cart WHERE user_id=? AND product_id=?", (u["id"], pid))
                else:
                    conn.execute("INSERT OR REPLACE INTO cart VALUES(?,?,?)", (u["id"], pid, new))
                return self.cart_view(conn, u["id"])
            if method == "DELETE":
                pid = self.pid(conn, parts, None)
                conn.execute("DELETE FROM cart WHERE user_id=? AND product_id=?", (u["id"], pid))
                return self.cart_view(conn, u["id"])

        # ---------- orders
        if key == ("POST", "orders"):
            u = self.require_user(conn)
            d = self.read_json()
            name = str(d.get("name", "")).strip()
            phone = str(d.get("phone", "")).strip()
            address = str(d.get("address", "")).strip()
            payment = d.get("payment", "COD")
            need(2 <= len(name) <= 60, "Enter your full name")
            need(phone.isdigit() and len(phone) == 10, "Enter a 10-digit mobile number")
            need(10 <= len(address) <= 300, "Enter your full delivery address")
            need(payment in ("COD", "UPI", "Card"), "Choose a payment method")
            cart = self.cart_view(conn, u["id"])
            need(cart["items"], "Your cart is empty")
            for it in cart["items"]:
                need(it["qty"] <= it["stock"], it["name"] + " is out of stock")
            cur = conn.execute(
                "INSERT INTO orders(user_id,subtotal,shipping,total,name,phone,address,payment,status,created)"
                " VALUES(?,?,?,?,?,?,?,?,?,?)",
                (u["id"], cart["subtotal"], cart["shipping"], cart["total"], name, phone, address,
                 payment, "Placed", int(time.time())))
            oid = cur.lastrowid
            for it in cart["items"]:
                conn.execute("INSERT INTO order_items VALUES(?,?,?,?,?,?,?)",
                             (oid, it["id"], it["name"], it["price"], it["qty"], it["emoji"], it["color"]))
                conn.execute("UPDATE products SET stock=stock-? WHERE id=?", (it["qty"], it["id"]))
            conn.execute("DELETE FROM cart WHERE user_id=?", (u["id"],))
            return {"ok": True, "order_id": oid}

        if key == ("GET", "orders"):
            u = self.require_user(conn)
            out = []
            for o in conn.execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC", (u["id"],)):
                d = dict(o)
                d["items"] = [dict(i) for i in conn.execute(
                    "SELECT * FROM order_items WHERE order_id=?", (o["id"],))]
                out.append(d)
            return {"orders": out}

        raise ApiError(404, "Not found")

    # ---- api helpers
    def start_session(self, conn, uid, name, email):
        token = secrets.token_urlsafe(32)
        conn.execute("INSERT INTO sessions VALUES(?,?,?)",
                     (token, uid, int(time.time()) + SESSION_DAYS * 86400))
        conn.execute("DELETE FROM sessions WHERE expires<?", (int(time.time()),))
        cookie = "sid=%s; Path=/; Max-Age=%d; HttpOnly; Secure; SameSite=Lax" % (token, SESSION_DAYS * 86400)
        return ({"user": {"id": uid, "name": name, "email": email}, **self.counts(conn, uid)},
                [("Set-Cookie", cookie)])

    def counts(self, conn, uid):
        w = conn.execute("SELECT COUNT(*) FROM wishlist WHERE user_id=?", (uid,)).fetchone()[0]
        c = conn.execute("SELECT COALESCE(SUM(qty),0) FROM cart WHERE user_id=?", (uid,)).fetchone()[0]
        return {"wishlist_count": w, "cart_count": c}

    def pid(self, conn, parts, body):
        raw = parts[1] if len(parts) > 1 else (body or {}).get("product_id")
        try:
            pid = int(raw)
        except (TypeError, ValueError):
            raise ApiError(400, "Bad product id")
        need(conn.execute("SELECT 1 FROM products WHERE id=?", (pid,)).fetchone(), "Product not found", 404)
        return pid

    def decorate(self, conn, products, uid=None):
        """Add in_wishlist flag for the logged-in user."""
        if uid is None:
            u = self.current_user(conn)
            uid = u["id"] if u else None
        wished = set()
        if uid:
            wished = {r[0] for r in conn.execute("SELECT product_id FROM wishlist WHERE user_id=?", (uid,))}
        for p in products:
            p["in_wishlist"] = p["id"] in wished
            p["discount"] = round(100 * (p["mrp"] - p["price"]) / p["mrp"])
        return products

    def cart_view(self, conn, uid):
        rows = conn.execute("SELECT p.*, c.qty FROM cart c JOIN products p ON p.id=c.product_id "
                            "WHERE c.user_id=? ORDER BY p.id", (uid,)).fetchall()
        items = [dict(r) for r in rows]
        subtotal = sum(i["price"] * i["qty"] for i in items)
        shipping = 0 if (subtotal >= FREE_SHIPPING_ABOVE or not items) else SHIPPING_FEE
        return {"items": items, "subtotal": subtotal, "shipping": shipping,
                "total": subtotal + shipping, "free_shipping_above": FREE_SHIPPING_ABOVE,
                "count": sum(i["qty"] for i in items)}


if __name__ == "__main__":
    init_db()
    print("Cosmetik Wala running at http://localhost:%d  (Ctrl+C to stop)" % PORT)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
