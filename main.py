import os, hmac, hashlib, json, math, secrets, time, random
from urllib.parse import parse_qsl
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
import requests

BOT_TOKEN = os.environ["BOT_TOKEN"]
DATABASE_URL = os.environ["DATABASE_URL"]
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))
TG_WEBHOOK_SECRET = os.environ.get("TG_WEBHOOK_SECRET", "")
CRYPTOPAY_TOKEN = os.environ.get("CRYPTOPAY_TOKEN", "")
CRYPTOPAY_API = "https://pay.crypt.bot/api"
STARS_TO_ORBIT = int(os.environ.get("STARS_TO_ORBIT", "6"))
ASSET_RATES = json.loads(os.environ.get("ASSET_RATES", '{"TON":2200,"USDT":400,"TRX":60}'))

START_BALANCE = 1000
COOLDOWN_SECONDS = 10
MIN_BET = 10
MAX_BET = 5000 
MAX_INITDATA_AGE = 86400
MIN_STARS = 1
MAX_STARS = 10000
MIN_CRYPTO_ORBIT = 100
MAX_CRYPTO_ORBIT = 1_000_000
MIN_WITHDRAW_ORBIT = 500

# Константа для скорости: 100 тиков (от 1.00 до 2.00) за 6 секунд
TICKS_PER_SECOND = 100.0 / 6.0 

app = FastAPI(title="ORBIT API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)

def send_admin_msg(text):
    if ADMIN_ID:
        try:
            requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                          json={"chat_id": ADMIN_ID, "text": text, "parse_mode": "HTML"}, timeout=5)
        except:
            pass

def send_user_msg(chat_id, text):
    try:
        requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                      json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}, timeout=5)
    except:
        pass

def verify_init_data(init_data: str) -> dict:
    if not init_data:
        raise HTTPException(401, "Telegram authorization required")
    values = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = values.pop("hash", None)
    if not received_hash:
        raise HTTPException(401, "Invalid Telegram initData")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(values.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash):
        raise HTTPException(401, "Telegram signature mismatch")
    auth_date = int(values.get("auth_date", "0"))
    if time.time() - auth_date > MAX_INITDATA_AGE:
        raise HTTPException(401, "Telegram session expired")
    try:
        user = json.loads(values["user"])
        uid = int(user["id"])
    except Exception:
        raise HTTPException(401, "Telegram user data missing")
    return {"id": uid, "username": user.get("username"), "first_name": user.get("first_name", "")}

def current_user(authorization: str | None):
    if not authorization or not authorization.startswith("tma "):
        raise HTTPException(401, "Missing Telegram initData")
    return verify_init_data(authorization[4:])

def require_cryptopay():
    if not CRYPTOPAY_TOKEN:
        raise HTTPException(503, "CryptoPay is not configured")

def now():
    return datetime.now(timezone.utc)

def ensure_user(conn, user):
    conn.execute("""
      INSERT INTO players (telegram_id, username, first_name, balance)
      VALUES (%s, %s, %s, %s)
      ON CONFLICT (telegram_id) DO UPDATE SET
        username=EXCLUDED.username, first_name=EXCLUDED.first_name
    """, (user["id"], user["username"], user["first_name"], START_BALANCE))

def calc_multiplier(elapsed):
    if elapsed < 0: return 1.00
    ticks = math.floor(elapsed * TICKS_PER_SECOND)
    return round(1.00 + (ticks * 0.01), 2)

def time_to_crash(crash_at):
    return (float(crash_at) - 1.00) * 100.0 / TICKS_PER_SECOND

def settle_expired(conn, uid):
    row = conn.execute("SELECT * FROM game_rounds WHERE telegram_id=%s AND status IN ('waiting','running','cashed') ORDER BY id DESC LIMIT 1 FOR UPDATE", (uid,)).fetchone()
    if not row: return
    t = now()
    
    if row["status"] == "waiting" and t >= row["starts_at"]:
        row = conn.execute("UPDATE game_rounds SET status='running' WHERE id=%s RETURNING *", (row["id"],)).fetchone()
        
    if row["status"] in ("running", "cashed"):
        elapsed = max(0, (t - row["starts_at"]).total_seconds())
        multiplier = calc_multiplier(elapsed)
        crash_duration = time_to_crash(row["crash_at"])
        end_time = row["starts_at"] + timedelta(seconds=crash_duration)
        
        if row["status"] == "running":
            if multiplier >= float(row["crash_at"]):
                conn.execute("UPDATE game_rounds SET status='crashed', ended_at=%s WHERE id=%s", (end_time, row["id"]))
            elif row["auto_cashout"] and multiplier >= float(row["auto_cashout"]):
                payout = int(row["bet"] * float(row["auto_cashout"]))
                conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (payout, uid))
                conn.execute("UPDATE game_rounds SET status='cashed', cashout_multiplier=auto_cashout, payout=%s WHERE id=%s", (payout, row["id"]))
                row["status"] = "cashed"
        
        if row["status"] == "cashed":
            if t >= end_time:
                conn.execute("UPDATE game_rounds SET ended_at=%s WHERE id=%s", (end_time, row["id"]))

@app.on_event("startup")
def startup():
    with db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS players (telegram_id BIGINT PRIMARY KEY, username TEXT, first_name TEXT NOT NULL DEFAULT '', balance BIGINT NOT NULL DEFAULT 1000, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS game_rounds (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), bet BIGINT NOT NULL, status TEXT NOT NULL CHECK(status IN ('waiting','running','cashed','crashed')), auto_cashout NUMERIC(8,2), crash_at NUMERIC(8,2) NOT NULL, starts_at TIMESTAMPTZ NOT NULL, ended_at TIMESTAMPTZ, cashout_multiplier NUMERIC(8,2), payout BIGINT NOT NULL DEFAULT 0, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
        conn.execute("CREATE INDEX IF NOT EXISTS game_rounds_player_idx ON game_rounds(telegram_id, id DESC)")
        conn.execute("CREATE TABLE IF NOT EXISTS deposits (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), provider TEXT NOT NULL, external_id TEXT UNIQUE NOT NULL, amount_in NUMERIC(20,8) NOT NULL, currency TEXT NOT NULL, rate_snapshot NUMERIC(20,8) NOT NULL, amount_credit BIGINT NOT NULL, status TEXT NOT NULL CHECK (status IN ('pending','paid','failed')), raw JSONB, paid_at TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS withdrawals (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), amount_debit BIGINT NOT NULL, amount_out NUMERIC(20,8) NOT NULL, currency TEXT NOT NULL, address TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('pending','paid','rejected')), admin_comment TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), completed_at TIMESTAMPTZ)")

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/api/rates")
def rates():
    return {"stars_to_orbit": STARS_TO_ORBIT, "asset_rates": ASSET_RATES, "min_crypto_orbit": MIN_CRYPTO_ORBIT, "min_withdraw_orbit": MIN_WITHDRAW_ORBIT}

@app.get("/api/me")
def me(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        settle_expired(conn, user["id"])
        player = conn.execute("SELECT balance, username, first_name FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        rounds = conn.execute("SELECT id, bet, status, cashout_multiplier, crash_at, created_at FROM game_rounds WHERE telegram_id=%s AND status IN ('cashed', 'crashed') ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        deposits = conn.execute("SELECT id, provider, amount_in, currency, amount_credit, status, created_at, paid_at FROM deposits WHERE telegram_id=%s ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        withdrawals = conn.execute("SELECT id, amount_debit, amount_out, currency, address, status, admin_comment, created_at, completed_at FROM withdrawals WHERE telegram_id=%s ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
    return {"telegram_id": user["id"], "balance": player["balance"], "username": player["username"], "first_name": player["first_name"], "history": rounds, "deposits": deposits, "withdrawals": withdrawals}

class BetIn(BaseModel):
    amount: int = Field(ge=MIN_BET, le=MAX_BET)
    auto_cashout: float | None = Field(default=None, ge=1.01, le=1000)

@app.post("/api/bet")
def place_bet(data: BetIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        settle_expired(conn, user["id"])
        conn.execute("SELECT telegram_id FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],))
        active = conn.execute("SELECT id FROM game_rounds WHERE telegram_id=%s AND status IN ('waiting','running','cashed') LIMIT 1", (user["id"],)).fetchone()
        if active: raise HTTPException(409, "You already have an active round")
        player = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        if data.amount > player["balance"]: raise HTTPException(400, "Insufficient balance")
        t = now()
        starts = t + timedelta(seconds=COOLDOWN_SECONDS)
        
        r = random.random()
        crash = round(0.96 / (1 - r), 2)
        if crash < 1.01: crash = 1.01
        if crash > 1000: crash = 1000
        
        conn.execute("UPDATE players SET balance=balance-%s WHERE telegram_id=%s", (data.amount, user["id"]))
        roundrow = conn.execute("INSERT INTO game_rounds (telegram_id,bet,status,auto_cashout,crash_at,starts_at) VALUES (%s,%s,'waiting',%s,%s,%s) RETURNING id, status, starts_at", (user["id"], data.amount, data.auto_cashout, crash, starts)).fetchone()
        balance = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()["balance"]
    return {"round_id": roundrow["id"], "status": roundrow["status"], "starts_at": roundrow["starts_at"], "balance": balance}

@app.get("/api/state")
def state(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        settle_expired(conn, user["id"])
        player = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        r = conn.execute("SELECT * FROM game_rounds WHERE telegram_id=%s ORDER BY id DESC LIMIT 1", (user["id"],)).fetchone()
    if not r: return {"balance": player["balance"], "round": None}
    
    t = now(); phase = r["status"]; multiplier = 1.00; remaining = 0
    crash_duration = time_to_crash(r["crash_at"])
    end_time = r["starts_at"] + timedelta(seconds=crash_duration)
    
    if phase == "waiting": 
        remaining = max(0, (r["starts_at"] - t).total_seconds())
    elif phase in ("running", "cashed"): 
        remaining = max(0, (end_time - t).total_seconds())
        elapsed = max(0, (t - r["starts_at"]).total_seconds())
        multiplier = calc_multiplier(elapsed)
    else: 
        remaining = max(0, COOLDOWN_SECONDS - (t - r["ended_at"]).total_seconds()) if r["ended_at"] else 0
    
    actual_crash = float(r["crash_at"]) if phase in ("crashed","cashed") else None
    actual_cashout = float(r["cashout_multiplier"]) if r["cashout_multiplier"] else None
    
    return {"balance": player["balance"], "round": {"id": r["id"], "bet": r["bet"], "status": phase, "multiplier": multiplier, "starts_at": r["starts_at"].isoformat(), "auto_cashout": float(r["auto_cashout"]) if r["auto_cashout"] else None, "crash_at": actual_crash, "cashout_multiplier": actual_cashout, "payout": r["payout"], "remaining": remaining}}

@app.post("/api/cashout")
def cashout(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        settle_expired(conn, user["id"])
        conn.execute("SELECT telegram_id FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],))
        r = conn.execute("SELECT * FROM game_rounds WHERE telegram_id=%s AND status='running' ORDER BY id DESC LIMIT 1 FOR UPDATE", (user["id"],)).fetchone()
        if not r: raise HTTPException(409, "No running round")
        
        crash_duration = time_to_crash(r["crash_at"])
        end_time = r["starts_at"] + timedelta(seconds=crash_duration)
        if now() >= end_time:
            conn.execute("UPDATE game_rounds SET status='crashed', ended_at=%s WHERE id=%s", (end_time, r["id"]))
            raise HTTPException(409, "Rocket already crashed")
            
        elapsed = max(0, (now() - r["starts_at"]).total_seconds())
        mult = calc_multiplier(elapsed)
        payout = int(r["bet"] * mult)
        
        conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (payout, user["id"]))
        conn.execute("UPDATE game_rounds SET status='cashed', cashout_multiplier=%s, payout=%s WHERE id=%s", (mult, payout, r["id"]))
        balance = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()["balance"]
    return {"balance": balance, "payout": payout, "multiplier": mult}

class StarsIn(BaseModel):
    amount_stars: int = Field(ge=MIN_STARS, le=MAX_STARS)

class CryptoIn(BaseModel):
    asset: str
    amount: float = Field(gt=0)

@app.post("/api/deposit/stars/invoice")
def stars_invoice(data: StarsIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    credit = int(data.amount_stars * STARS_TO_ORBIT)
    ext_id = f"stars:{user['id']}:{secrets.token_hex(8)}"
    with db() as conn:
        ensure_user(conn, user)
        conn.execute("INSERT INTO deposits (telegram_id, provider, external_id, amount_in, currency, rate_snapshot, amount_credit, status) VALUES (%s,'stars',%s,%s,'XTR',%s,%s,'pending')", (user["id"], ext_id, data.amount_stars, STARS_TO_ORBIT, credit))
    r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/createInvoiceLink", json={"title": f"{data.amount_stars} ⭐ → {credit} ◈", "description": "Пополнение баланса ORBIT", "payload": ext_id, "currency": "XTR", "prices": [{"label": "ORBIT", "amount": data.amount_stars}]}, timeout=10).json()
    if not r.get("ok"): raise HTTPException(502, f"Telegram invoice failed: {r.get('description', 'unknown')}")
    return {"invoice_url": r["result"], "credit": credit}

@app.post("/api/deposit/crypto/invoice")
def crypto_invoice(data: CryptoIn, authorization: str | None = Header(default=None)):
    require_cryptopay()
    user = current_user(authorization)
    if data.asset not in ASSET_RATES: raise HTTPException(400, "Unsupported asset")
    rate = ASSET_RATES[data.asset]
    credit = int(data.amount * rate)
    if credit < MIN_CRYPTO_ORBIT or credit > MAX_CRYPTO_ORBIT: raise HTTPException(400, "Amount out of limits")
    ext_id = f"cp:{user['id']}:{secrets.token_hex(8)}"
    with db() as conn:
        ensure_user(conn, user)
        conn.execute("INSERT INTO deposits (telegram_id, provider, external_id, amount_in, currency, rate_snapshot, amount_credit, status) VALUES (%s,'cryptopay',%s,%s,%s,%s,%s,'pending')", (user["id"], ext_id, data.amount, data.asset, rate, credit))
    r = requests.post(f"{CRYPTOPAY_API}/createInvoice", headers={"Crypto-Pay-API-Token": CRYPTOPAY_TOKEN}, json={"asset": data.asset, "amount": str(data.amount), "description": f"ORBIT +{credit} ◈", "payload": ext_id}, timeout=10).json()
    if not r.get("ok"): raise HTTPException(502, f"CryptoPay failed")
    return {"pay_url": r["result"]["bot_invoice_url"], "credit": credit}

class WithdrawIn(BaseModel):
    amount_orbit: int = Field(ge=MIN_WITHDRAW_ORBIT)
    asset: str
    address: str = Field(min_length=10)

@app.post("/api/withdraw/request")
def withdraw_req(data: WithdrawIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if data.asset not in ASSET_RATES: raise HTTPException(400, "Unsupported asset")
    rate = ASSET_RATES[data.asset]
    with db() as conn:
        ensure_user(conn, user)
        conn.execute("SELECT telegram_id FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],))
        p = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        if data.amount_orbit > p["balance"]: raise HTTPException(400, "Insufficient balance")
        pending_total = conn.execute("SELECT COALESCE(SUM(amount_debit), 0) as total FROM withdrawals WHERE telegram_id=%s AND status='pending'", (user["id"],)).fetchone()["total"]
        if pending_total + data.amount_orbit > p["balance"]: raise HTTPException(400, "Сумма всех активных заявок превышает ваш баланс")
        amount_out = data.amount_orbit / rate
        conn.execute("UPDATE players SET balance=balance-%s WHERE telegram_id=%s", (data.amount_orbit, user["id"]))
        wid = conn.execute("INSERT INTO withdrawals (telegram_id, amount_debit, amount_out, currency, address, status) VALUES (%s,%s,%s,%s,%s,'pending') RETURNING id", (user["id"], data.amount_orbit, amount_out, data.asset, data.address)).fetchone()["id"]
    send_admin_msg(f"🔔 <b>Новая заявка на вывод!</b>\nID: <code>{wid}</code>\nUser: {user['username'] or user['id']}\nСумма: {data.amount_orbit} ◈\nВыплатить: {amount_out:.6f} {data.asset}\nАдрес: <code>{data.address}</code>")
    return {"withdrawal_id": wid, "status": "pending"}

@app.get("/api/withdrawals")
def get_withdrawals(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        w = conn.execute("SELECT id, amount_debit, amount_out, currency, address, status, admin_comment, created_at FROM withdrawals WHERE telegram_id=%s ORDER BY id DESC", (user["id"],)).fetchall()
    return {"withdrawals": w}

@app.get("/api/admin/withdrawals")
def admin_withdrawals(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if user["id"] != ADMIN_ID: raise HTTPException(403, "Admin only")
    with db() as conn:
        w = conn.execute("SELECT w.*, p.username FROM withdrawals w JOIN players p ON w.telegram_id=p.telegram_id ORDER BY w.id DESC").fetchall()
    return {"withdrawals": w}

class ApproveIn(BaseModel):
    w_id: int
    comment: str = "Paid manually"

@app.post("/api/admin/withdrawals/approve")
def admin_approve(data: ApproveIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if user["id"] != ADMIN_ID: raise HTTPException(403)
    with db() as conn:
        conn.execute("UPDATE withdrawals SET status='paid', admin_comment=%s, completed_at=NOW() WHERE id=%s", (data.comment, data.w_id))
    return {"ok": True}

@app.post("/api/admin/withdrawals/reject")
def admin_reject(data: ApproveIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if user["id"] != ADMIN_ID: raise HTTPException(403)
    with db() as conn:
        w = conn.execute("SELECT * FROM withdrawals WHERE id=%s AND status='pending' FOR UPDATE", (data.w_id,)).fetchone()
        if w:
            conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (w["amount_debit"], w["telegram_id"]))
            conn.execute("UPDATE withdrawals SET status='rejected', admin_comment=%s, completed_at=NOW() WHERE id=%s", (data.comment, data.w_id))
    return {"ok": True}

@app.post("/api/telegram/webhook")
async def tg_webhook(request: Request, x_telegram_bot_api_secret_token: str = Header(default="")):
    if not TG_WEBHOOK_SECRET or not hmac.compare_digest(x_telegram_bot_api_secret_token, TG_WEBHOOK_SECRET): raise HTTPException(403)
    update = await request.json()
    
    pcq = update.get("pre_checkout_query")
    if pcq:
        try: requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/answerPreCheckoutQuery", json={"pre_checkout_query_id": pcq["id"], "ok": True}, timeout=10)
        except: pass
        return {"ok": True}
        
    sp = (update.get("message") or {}).get("successful_payment")
    if sp:
        ext_id = sp.get("invoice_payload")
        if ext_id:
            with db() as conn:
                dep = conn.execute("SELECT * FROM deposits WHERE external_id=%s AND status='pending' FOR UPDATE", (ext_id,)).fetchone()
                if dep:
                    conn.execute("UPDATE deposits SET status='paid', paid_at=NOW(), raw=%s WHERE id=%s", (Jsonb(sp), dep["id"]))
                    conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (dep["amount_credit"], dep["telegram_id"]))
            return {"ok": True}

    msg = update.get("message")
    if msg and "text" in msg:
        text = msg["text"].strip()
        chat_id = msg["chat"]["id"]
        user_id = msg["from"]["id"]
        
        if text.startswith("/start"):
            send_user_msg(chat_id, "Привет! Это ORBIT. Открывай мини-апп и играй 🚀\n\nДля админа:\n/add <сумма> — выдать баланс\n/set <сумма> — установить баланс")
        elif text.startswith("/add ") or text.startswith("/set "):
            if user_id != ADMIN_ID:
                send_user_msg(chat_id, "⛔ У тебя нет прав для этой команды.")
                return {"ok": True}
            parts = text.split()
            if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
                send_user_msg(chat_id, "❌ Неверный формат. Пример: <code>/add 5000</code> или <code>/set 1000</code>")
                return {"ok": True}
            amount = int(parts[1])
            cmd = parts[0]
            with db() as conn:
                ensure_user(conn, {"id": user_id, "username": msg["from"].get("username"), "first_name": msg["from"].get("first_name", "")})
                if cmd == "/add":
                    conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (amount, user_id))
                    msg_text = f"✅ Начислено <b>{amount} ◈</b> на твой баланс."
                else:
                    conn.execute("UPDATE players SET balance=%s WHERE telegram_id=%s", (amount, user_id))
                    msg_text = f"✅ Баланс изменен на <b>{amount} ◈</b>."
                new_bal = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user_id,)).fetchone()["balance"]
            send_user_msg(chat_id, f"{msg_text}\nТекущий баланс: <b>{new_bal} ◈</b>")
            return {"ok": True}
    return {"ok": True}

def verify_cp_sig(body: bytes, sig: str) -> bool:
    secret = hashlib.sha256(CRYPTOPAY_TOKEN.encode()).digest()
    return hmac.compare_digest(hmac.new(secret, body, hashlib.sha256).hexdigest(), sig or "")

@app.post("/api/cryptopay/webhook")
async def cp_webhook(request: Request):
    require_cryptopay()
    body = await request.body(); sig = request.headers.get("crypto-pay-api-signature", "")
    if not verify_cp_sig(body, sig): raise HTTPException(403, "bad signature")
    u = json.loads(body)
    if u.get("update_type") != "invoice_paid": return {"ok": True}
    ext_id = (u.get("payload") or {}).get("payload")
    if not ext_id: return {"ok": True}
    with db() as conn:
        dep = conn.execute("SELECT * FROM deposits WHERE external_id=%s AND status='pending' FOR UPDATE", (ext_id,)).fetchone()
        if dep:
            conn.execute("UPDATE deposits SET status='paid', paid_at=NOW(), raw=%s WHERE id=%s", (Jsonb(u), dep["id"]))
            conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (dep["amount_credit"], dep["telegram_id"]))
    return {"ok": True}