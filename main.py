import os, hmac, hashlib, json, math, secrets, time, random, asyncio, string, logging
from urllib.parse import parse_qsl
from datetime import datetime, timezone, timedelta, date
from fastapi import FastAPI, HTTPException, Header, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import ConnectionPool
import requests

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
log = logging.getLogger("orbit-api")

BOT_TOKEN = os.environ["BOT_TOKEN"]
DATABASE_URL = os.environ["DATABASE_URL"]
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip().isdigit()]
TG_WEBHOOK_SECRET = os.environ.get("TG_WEBHOOK_SECRET", "")
CRYPTOPAY_TOKEN = os.environ.get("CRYPTOPAY_TOKEN", "")
CRYPTOPAY_API = "https://pay.crypt.bot/api"

SOLA_PER_USDT = int(os.environ.get("SOLA_PER_USDT", "400"))
STARS_TO_ORBIT = int(os.environ.get("STARS_TO_ORBIT", "10"))
FALLBACK_RATES = {"USDT": 400, "TRX": 60}
RATES_CACHE = {"data": FALLBACK_RATES, "last_updated": 0}

# === НОВОЕ: настройки наценки и сбора ===
UAH_MARKUP = float(os.environ.get("UAH_MARKUP", "3.0"))      # наценка к курсу, грн на USD
DEPOSIT_FEE_UAH = float(os.environ.get("DEPOSIT_FEE_UAH", "5.0"))  # фикс. сбор, грн
UAH_RATE_TTL = 900  # 15 минут
UAH_RATE_CACHE = {"data": None, "last_updated": 0}

START_BALANCE = 1000
MIN_BET = 10
MAX_BET = 100000
MAX_INITDATA_AGE = 86400
MIN_STARS = 1
MAX_STARS = 10000
MIN_CRYPTO_ORBIT = 100
MAX_CRYPTO_ORBIT = 1_000_000
MIN_WITHDRAW_ORBIT = 500
WITHDRAW_UNLOCK_SOLA = 2000

DAILY_STREAK_REWARDS = [50, 75, 100, 125, 150, 200, 500]
REFERRAL_PERCENT = 5

PLINKO_MULTIPLIERS = {
    "low":    [1.5, 1.2, 1.1, 1.0, 0.5, 1.0, 1.1, 1.2, 1.5],
    "medium": [3.0, 1.5, 1.2, 0.8, 0.3, 0.8, 1.2, 1.5, 3.0],
    "high":   [10.0, 3.0, 1.5, 0.5, 0.0, 0.5, 1.5, 3.0, 10.0],
}

BOX_1_CHANCES = [{"reward": 0, "chance": 0.25}, {"reward": 20, "chance": 0.30}, {"reward": 50, "chance": 0.25}, {"reward": 100, "chance": 0.15}, {"reward": 250, "chance": 0.04}, {"reward": 500, "chance": 0.01}]
BOX_2_CHANCES = [{"reward": 0, "chance": 0.30}, {"reward": 100, "chance": 0.30}, {"reward": 200, "chance": 0.25}, {"reward": 500, "chance": 0.10}, {"reward": 1000, "chance": 0.04}, {"reward": 3000, "chance": 0.01}]
BOX_3_CHANCES = [{"reward": 0, "chance": 0.40}, {"reward": 200, "chance": 0.25}, {"reward": 500, "chance": 0.20}, {"reward": 1500, "chance": 0.10}, {"reward": 5000, "chance": 0.04}, {"reward": 10000, "chance": 0.01}]
BOX_4_CHANCES = [{"reward": 0, "chance": 0.35}, {"reward": 500, "chance": 0.25}, {"reward": 1500, "chance": 0.20}, {"reward": 5000, "chance": 0.10}, {"reward": 20000, "chance": 0.09}, {"reward": 50000, "chance": 0.01}]
BOX_5_CHANCES = [{"reward": 0, "chance": 0.40}, {"reward": 1000, "chance": 0.20}, {"reward": 3000, "chance": 0.20}, {"reward": 10000, "chance": 0.10}, {"reward": 50000, "chance": 0.09}, {"reward": 150000, "chance": 0.01}]
BOX_6_CHANCES = [{"reward": 0, "chance": 0.50}, {"reward": 3000, "chance": 0.20}, {"reward": 10000, "chance": 0.15}, {"reward": 30000, "chance": 0.10}, {"reward": 150000, "chance": 0.04}, {"reward": 1000000, "chance": 0.01}]

BOXES_CONFIG = {
    1: {"cost": 50, "chances": BOX_1_CHANCES}, 2: {"cost": 200, "chances": BOX_2_CHANCES},
    3: {"cost": 500, "chances": BOX_3_CHANCES}, 4: {"cost": 1500, "chances": BOX_4_CHANCES},
    5: {"cost": 3000, "chances": BOX_5_CHANCES}, 6: {"cost": 10000, "chances": BOX_6_CHANCES}
}

app = FastAPI(title="ORBIT API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://anonymoususer137137.github.io",
        "https://telegram.org",
        "https://web.telegram.org",
        "https://t.me",
    ],
    allow_origin_regex=r"https://([a-z0-9-]+\.)*telegram\.org",
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"]
)

pool = ConnectionPool(DATABASE_URL, min_size=2, max_size=20, kwargs={"row_factory": dict_row}, open=True, timeout=10)
def db(): return pool.connection()

# ==================== HELPERS ====================

def send_admin_msg(text):
    ids = ADMIN_IDS if ADMIN_IDS else ([ADMIN_ID] if ADMIN_ID else [])
    if not ids: return
    for admin_id in ids:
        try: requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json={"chat_id": admin_id, "text": text, "parse_mode": "HTML"}, timeout=3)
        except: pass

def send_user_msg(chat_id, text):
    try:
        res = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}, timeout=3)
        return res.json().get("ok", False)
    except: return False

def verify_init_data(init_data: str) -> dict:
    if not init_data: raise HTTPException(401, "Telegram authorization required")
    values = dict(parse_qsl(init_data, keep_blank_values=True))
    received_hash = values.pop("hash", None)
    if not received_hash: raise HTTPException(401, "Invalid Telegram initData")
    check_string = "\n".join(f"{k}={v}" for k, v in sorted(values.items()))
    secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
    calculated = hmac.new(secret_key, check_string.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(calculated, received_hash): raise HTTPException(401, "Telegram signature mismatch")
    auth_date = int(values.get("auth_date", "0"))
    if time.time() - auth_date > MAX_INITDATA_AGE: raise HTTPException(401, "Telegram session expired")
    try:
        user = json.loads(values["user"])
        uid = int(user["id"])
    except: raise HTTPException(401, "Telegram user data missing")
    return {"id": uid, "username": user.get("username"), "first_name": user.get("first_name", "")}

def current_user(authorization: str | None):
    if not authorization or not authorization.startswith("tma "): raise HTTPException(401, "Missing Telegram initData")
    return verify_init_data(authorization[4:])

def check_admin(user: dict):
    if user["id"] != ADMIN_ID and user["id"] not in ADMIN_IDS:
        raise HTTPException(403, "Admin only")

def require_cryptopay():
    if not CRYPTOPAY_TOKEN: raise HTTPException(503, "CryptoPay is not configured")

def now(): return datetime.now(timezone.utc)
def today_utc(): return datetime.now(timezone.utc).date()

def calc_multiplier(elapsed):
    if elapsed < 0: return 1.00
    ticks = math.floor(elapsed * (100 / 6.0))
    return round(1.00 + (ticks * 0.01), 2)

def calc_mines_multiplier(mines_count, opened_count):
    if opened_count == 0: return 1.00
    prob = 1.0
    for i in range(opened_count):
        prob *= (25 - mines_count - i) / (25 - i)
    return round(0.97 / prob, 2)

def mines_public(game: dict) -> dict:
    return {"id": game["id"], "bet": game["bet"], "mines_count": game["mines_count"],
            "opened_cells": game["opened_cells"] or [], "status": game["status"],
            "multiplier": float(game["multiplier"]), "payout": game["payout"]}

def generate_ticket_number(conn):
    while True:
        num = "SLN-" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
        if not conn.execute("SELECT 1 FROM withdrawals WHERE ticket_number=%s", (num,)).fetchone(): return num

# ==================== AUDIT: balance_change ====================

def balance_change(conn, uid: int, delta: int, reason: str, ref_id: str | None = None,
                   total_earned_delta: int = 0, admin_id: int | None = None) -> int:
    """
    Атомарно меняет баланс игрока и пишет запись в balance_log.
    Возвращает новый баланс.
    """
    row = conn.execute(
        "UPDATE players SET balance=balance+%s, total_earned=total_earned+%s "
        "WHERE telegram_id=%s RETURNING balance",
        (delta, total_earned_delta, uid)
    ).fetchone()
    if not row:
        raise HTTPException(404, f"Player {uid} not found")
    new_bal = row["balance"]
    before = new_bal - delta
    conn.execute(
        "INSERT INTO balance_log (telegram_id, delta, reason, ref_id, balance_before, balance_after, total_earned_delta, admin_id) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
        (uid, delta, reason, ref_id, before, new_bal, total_earned_delta, admin_id)
    )
    return new_bal

def create_player(conn, uid: int, username: str | None, first_name: str, referrer_id: int | None = None):
    conn.execute(
        "INSERT INTO players (telegram_id, username, first_name, balance, referrer_id) VALUES (%s,%s,%s,%s,%s)",
        (uid, username, first_name, START_BALANCE, referrer_id)
    )
    conn.execute(
        "INSERT INTO balance_log (telegram_id, delta, reason, balance_before, balance_after) "
        "VALUES (%s,%s,'init',0,%s)",
        (uid, START_BALANCE, START_BALANCE)
    )

def ensure_user(conn, user):
    p = conn.execute("SELECT 1 FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
    if not p:
        create_player(conn, user["id"], user.get("username"), user.get("first_name", ""))

# ==================== RATES ====================

def get_dynamic_rates():
    now_ts = time.time()
    if now_ts - RATES_CACHE["last_updated"] < 300: return RATES_CACHE["data"]
    if not CRYPTOPAY_TOKEN: return FALLBACK_RATES
    try:
        res = requests.get(f"{CRYPTOPAY_API}/getExchangeRates", headers={"Crypto-Pay-API-Token": CRYPTOPAY_TOKEN}, timeout=5).json()
        if not res.get("ok"): return RATES_CACHE["data"]
        rates = res.get("result", [])
        trx_usdt = next((float(x["rate"]) for x in rates if x["source"] == "TRX" and x["target"] == "USDT"), None)
        new_rates = {"USDT": SOLA_PER_USDT}
        new_rates["TRX"] = max(1, int(trx_usdt * SOLA_PER_USDT)) if trx_usdt else FALLBACK_RATES["TRX"]
        RATES_CACHE["data"] = new_rates
        RATES_CACHE["last_updated"] = now_ts
        return new_rates
    except: return RATES_CACHE["data"]

def get_uah_rate(force: bool = False) -> dict:
    """
    ИИ-модуль курса: опрашивает несколько источников, берёт медиану,
    добавляет наценку UAH_MARKUP и фикс. сбор DEPOSIT_FEE_UAH.
    Кэш — 15 минут.
    """
    now_ts = time.time()
    if not force and UAH_RATE_CACHE["data"] and (now_ts - UAH_RATE_CACHE["last_updated"]) < UAH_RATE_TTL:
        return UAH_RATE_CACHE["data"]

    sources = []

    # 1) Monobank
    try:
        r = requests.get("https://api.monobank.ua/bank/currency", timeout=3)
        if r.status_code == 200:
            for item in r.json():
                if item.get("currencyCodeA") == 840 and item.get("currencyCodeB") == 980:
                    v = item.get("rateBuy") or item.get("rateSell")
                    if v: sources.append(("monobank", float(v))); break
    except Exception as e:
        log.debug(f"monobank rate failed: {e}")

    # 2) НБУ
    try:
        r = requests.get("https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange?valcode=USD&json", timeout=3)
        if r.status_code == 200:
            data = r.json()
            if data and data[0].get("rate"):
                sources.append(("nbu", float(data[0]["rate"])))
    except Exception as e:
        log.debug(f"nbu rate failed: {e}")

    # 3) ПриватБанк
    try:
        r = requests.get("https://api.privatbank.ua/p24api/pubinfo?exchange&json&coursid=11", timeout=3)
        if r.status_code == 200:
            for item in r.json():
                if item.get("ccy") == "USD" and item.get("base_ccy") == "UAH":
                    v = float(item.get("buy") or item.get("sale") or 0)
                    if v: sources.append(("privat", v)); break
    except Exception as e:
        log.debug(f"privat rate failed: {e}")

    if sources:
        vals = sorted(s[1] for s in sources)
        median = vals[len(vals) // 2]
    else:
        median = 42.0
        sources = [("fallback", 42.0)]

    result = {
        "uah_per_usd": round(median, 2),
        "uah_per_usd_marked": round(median + UAH_MARKUP, 2),
        "deposit_fee_uah": DEPOSIT_FEE_UAH,
        "sources": [{"name": n, "rate": round(v, 2)} for n, v in sources],
        "updated_at": now_ts,
        "ttl_seconds": UAH_RATE_TTL,
    }
    UAH_RATE_CACHE["data"] = result
    UAH_RATE_CACHE["last_updated"] = now_ts
    return result

async def rate_refresh_loop():
    """Фоновая задача: обновляет курс каждые 15 мин."""
    await asyncio.sleep(5)
    while True:
        try:
            await asyncio.to_thread(get_uah_rate, True)
            log.info("✅ UAH rate refreshed")
        except Exception as e:
            log.warning(f"rate refresh error: {e}")
        await asyncio.sleep(UAH_RATE_TTL)

# ==================== GAME LOOP ====================

def plinko_simulate(risk: str) -> int:
    buckets = PLINKO_MULTIPLIERS.get(risk, PLINKO_MULTIPLIERS["medium"])
    position = 0
    for _ in range(8):
        position += random.choice([0, 1])
    return min(position, len(buckets) - 1)

async def game_loop():
    await asyncio.sleep(2)
    while True:
        try:
            with db() as conn:
                starts_at = now() + timedelta(seconds=10)
                crash = round(0.96 / (1 - random.random()), 2)
                if crash < 1.01: crash = 1.01
                if crash > 1000: crash = 1000
                round_id = conn.execute("INSERT INTO rounds (status, starts_at, crash_point) VALUES ('waiting', %s, %s) RETURNING id", (starts_at, crash)).fetchone()["id"]
            await asyncio.sleep(10)
            start_time = now()
            with db() as conn:
                conn.execute("UPDATE rounds SET status='running', start_time=%s WHERE id=%s", (start_time, round_id))
                conn.execute("UPDATE bets SET status='active' WHERE round_id=%s AND status='pending'", (round_id,))
            duration = max(0.5, (float(crash) - 1.0) * 6.0)
            end_time = start_time + timedelta(seconds=duration)
            while now() < end_time:
                with db() as conn:
                    r = conn.execute("SELECT status FROM rounds WHERE id=%s", (round_id,)).fetchone()
                    if not r or r["status"] == 'crashed': break
                    mult = calc_multiplier((now() - start_time).total_seconds())
                    auto_bets = conn.execute("SELECT b.* FROM bets b WHERE b.round_id=%s AND b.status='active' AND b.auto_cashout IS NOT NULL AND b.auto_cashout <= %s FOR UPDATE", (round_id, mult)).fetchall()
                    for bet in auto_bets:
                        payout = int(bet["amount"] * float(bet["auto_cashout"]))
                        profit = max(0, payout - bet["amount"])
                        upd = conn.execute("UPDATE bets SET status='cashed', cashout_multiplier=%s, payout=%s WHERE id=%s AND status='active' RETURNING id", (bet["auto_cashout"], payout, bet["id"])).fetchone()
                        if upd:
                            balance_change(conn, bet["telegram_id"], payout, "auto_cashout",
                                           ref_id=f"bet:{bet['id']}", total_earned_delta=profit)
                await asyncio.sleep(0.1)
            with db() as conn:
                conn.execute("UPDATE rounds SET status='crashed' WHERE id=%s AND status='running'", (round_id,))
                conn.execute("UPDATE bets SET status='lost' WHERE round_id=%s AND status='active'", (round_id,))
            await asyncio.sleep(4)
        except Exception as e:
            log.exception(f"Game loop error: {e}"); await asyncio.sleep(5)

async def reminder_loop():
    await asyncio.sleep(10)
    while True:
        try:
            with db() as conn:
                old_orders = conn.execute("""
                    SELECT id, ticket_number, telegram_id, amount_debit
                    FROM withdrawals
                    WHERE status='pending'
                    AND created_at < NOW() - INTERVAL '24 hours'
                    AND COALESCE(reminded, FALSE) = FALSE
                """).fetchall()
            for o in old_orders:
                msg = f"⏳ <b>Напоминание по заявке {o['ticket_number']}</b>\n\nВаша заявка на вывод <b>{o['amount_debit']} ◈</b> всё ещё находится в обработке (уже более 24 часов).\n\nЕсли у вас есть вопросы, вы можете обратиться в поддержку в приложении."
                delivered = await asyncio.to_thread(send_user_msg, o["telegram_id"], msg)
                if delivered:
                    with db() as conn:
                        conn.execute("UPDATE withdrawals SET reminded = TRUE WHERE id=%s", (o["id"],))
            await asyncio.sleep(3600)
        except Exception as e:
            log.exception(f"Reminder loop error: {e}"); await asyncio.sleep(600)

async def audit_loop():
    """Раз в час проверяет глобальные аномалии и шлёт админу."""
    await asyncio.sleep(60)
    while True:
        try:
            await asyncio.sleep(3600)
            with db() as conn:
                neg = conn.execute("SELECT COUNT(*) as c FROM players WHERE balance < 0").fetchone()["c"]
                stuck_bets = conn.execute("""
                    SELECT COUNT(*) as c FROM bets b JOIN rounds r ON b.round_id=r.id
                    WHERE b.status='pending' AND r.status NOT IN ('waiting')
                """).fetchone()["c"]
            if neg or stuck_bets:
                send_admin_msg(
                    f"⚠️ <b>Аудит балансов</b>\n\n"
                    f"Отрицательных балансов: <b>{neg}</b>\n"
                    f"Зависших pending-ставок: <b>{stuck_bets}</b>"
                )
        except Exception as e:
            log.exception(f"audit_loop: {e}")

# ==================== STARTUP ====================

@app.on_event("startup")
async def startup():
    with db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS players (telegram_id BIGINT PRIMARY KEY, username TEXT, first_name TEXT NOT NULL DEFAULT '', balance BIGINT NOT NULL DEFAULT 1000, total_earned BIGINT DEFAULT 0, reward_claimed BOOLEAN DEFAULT FALSE, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
        conn.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS total_earned BIGINT DEFAULT 0")
        conn.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS reward_claimed BOOLEAN DEFAULT FALSE")
        conn.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS has_deposited BOOLEAN DEFAULT FALSE")
        conn.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS daily_streak INT DEFAULT 0")
        conn.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS last_daily_claim DATE")
        conn.execute("ALTER TABLE players ADD COLUMN IF NOT EXISTS referrer_id BIGINT")

        conn.execute("CREATE TABLE IF NOT EXISTS rounds (id BIGSERIAL PRIMARY KEY, status TEXT NOT NULL CHECK(status IN ('waiting','running','crashed')), starts_at TIMESTAMPTZ, start_time TIMESTAMPTZ, crash_point NUMERIC(10,2) NOT NULL, created_at TIMESTAMPTZ DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS bets (id BIGSERIAL PRIMARY KEY, round_id BIGINT NOT NULL REFERENCES rounds(id), telegram_id BIGINT NOT NULL, amount BIGINT NOT NULL, auto_cashout NUMERIC(8,2), status TEXT NOT NULL CHECK(status IN ('pending','active','cashed','lost')), cashout_multiplier NUMERIC(8,2), payout BIGINT, created_at TIMESTAMPTZ DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS deposits (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), provider TEXT NOT NULL, external_id TEXT UNIQUE NOT NULL, amount_in NUMERIC(20,8) NOT NULL, currency TEXT NOT NULL, rate_snapshot NUMERIC(20,8) NOT NULL, amount_credit BIGINT NOT NULL, status TEXT NOT NULL CHECK (status IN ('pending','paid','failed')), raw JSONB, paid_at TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS withdrawals (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), amount_debit BIGINT NOT NULL, amount_out NUMERIC(20,8) NOT NULL, currency TEXT NOT NULL, address TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('pending','paid','rejected')), admin_comment TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), completed_at TIMESTAMPTZ)")
        conn.execute("CREATE TABLE IF NOT EXISTS box_openings (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), box_type INT NOT NULL, cost BIGINT NOT NULL, reward BIGINT NOT NULL, created_at TIMESTAMPTZ DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS mines_games (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), bet BIGINT NOT NULL, mines_count INT NOT NULL, grid_state JSONB NOT NULL, opened_cells INT[] NOT NULL DEFAULT '{}', status TEXT NOT NULL CHECK (status IN ('active','cashed','lost')), multiplier NUMERIC(10,2) NOT NULL DEFAULT 1.00, payout BIGINT NOT NULL DEFAULT 0, created_at TIMESTAMPTZ DEFAULT NOW(), ended_at TIMESTAMPTZ)")

        conn.execute("ALTER TABLE withdrawals ADD COLUMN IF NOT EXISTS ticket_number TEXT UNIQUE")
        conn.execute("ALTER TABLE withdrawals ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ DEFAULT NOW()")
        conn.execute("ALTER TABLE withdrawals ADD COLUMN IF NOT EXISTS reminded BOOLEAN DEFAULT FALSE")

        conn.execute("CREATE TABLE IF NOT EXISTS withdrawal_history (id BIGSERIAL PRIMARY KEY, withdrawal_id BIGINT REFERENCES withdrawals(id), status TEXT NOT NULL, created_at TIMESTAMPTZ DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS support_tickets (id BIGSERIAL PRIMARY KEY, ticket_number TEXT UNIQUE NOT NULL, withdrawal_id BIGINT REFERENCES withdrawals(id), telegram_id BIGINT NOT NULL, reason TEXT NOT NULL, message TEXT, status TEXT NOT NULL DEFAULT 'new', created_at TIMESTAMPTZ DEFAULT NOW(), updated_at TIMESTAMPTZ DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS support_messages (id BIGSERIAL PRIMARY KEY, ticket_id BIGINT REFERENCES support_tickets(id), sender_id BIGINT NOT NULL, is_admin BOOLEAN DEFAULT FALSE, message TEXT NOT NULL, delivered BOOLEAN DEFAULT FALSE, created_at TIMESTAMPTZ DEFAULT NOW())")

        conn.execute("""CREATE TABLE IF NOT EXISTS promo_codes (
            id BIGSERIAL PRIMARY KEY,
            code TEXT UNIQUE NOT NULL,
            amount BIGINT NOT NULL,
            max_uses INT NOT NULL DEFAULT 1,
            used_count INT NOT NULL DEFAULT 0,
            created_by BIGINT,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS promo_uses (
            id BIGSERIAL PRIMARY KEY,
            promo_id BIGINT REFERENCES promo_codes(id),
            telegram_id BIGINT NOT NULL,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            UNIQUE(promo_id, telegram_id)
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS plinko_games (
            id BIGSERIAL PRIMARY KEY,
            telegram_id BIGINT NOT NULL REFERENCES players(telegram_id),
            bet BIGINT NOT NULL,
            risk TEXT NOT NULL,
            bucket_index INT NOT NULL,
            multiplier NUMERIC(10,2) NOT NULL,
            payout BIGINT NOT NULL,
            created_at TIMESTAMPTZ DEFAULT NOW()
        )""")

        # === НОВОЕ: balance_log для аудита ===
        conn.execute("""CREATE TABLE IF NOT EXISTS balance_log (
            id BIGSERIAL PRIMARY KEY,
            telegram_id BIGINT NOT NULL,
            delta BIGINT NOT NULL,
            reason TEXT NOT NULL,
            ref_id TEXT,
            balance_before BIGINT,
            balance_after BIGINT NOT NULL,
            total_earned_delta BIGINT NOT NULL DEFAULT 0,
            admin_id BIGINT,
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        )""")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_balance_log_tid ON balance_log(telegram_id, created_at DESC)")

        conn.execute("CREATE INDEX IF NOT EXISTS idx_bets_round_id ON bets(round_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_bets_telegram_id ON bets(telegram_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_withdrawals_telegram_id ON withdrawals(telegram_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_deposits_telegram_id ON deposits(telegram_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_mines_telegram_id ON mines_games(telegram_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_support_tickets_telegram_id ON support_tickets(telegram_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_plinko_telegram_id ON plinko_games(telegram_id)")

        # === Seed: для игроков без логов — зафиксировать текущий баланс как seed ===
        seed_rows = conn.execute("""
            SELECT p.telegram_id, p.balance FROM players p
            WHERE NOT EXISTS (SELECT 1 FROM balance_log l WHERE l.telegram_id = p.telegram_id)
        """).fetchall()
        for row in seed_rows:
            conn.execute(
                "INSERT INTO balance_log (telegram_id, delta, reason, balance_before, balance_after) "
                "VALUES (%s,%s,'seed',0,%s)",
                (row["telegram_id"], row["balance"], row["balance"])
            )
        if seed_rows:
            log.info(f"🔧 Seed balance_log для {len(seed_rows)} старых игроков")

    asyncio.create_task(game_loop())
    asyncio.create_task(reminder_loop())
    asyncio.create_task(rate_refresh_loop())
    asyncio.create_task(audit_loop())
    log.info("✅ Система запущена и подключена к БД")

@app.on_event("shutdown")
async def shutdown(): pool.close()

# ==================== PUBLIC ====================

@app.get("/health")
def health(): return {"ok": True}

@app.get("/api/rates")
def rates():
    return {
        "stars_to_orbit": STARS_TO_ORBIT,
        "asset_rates": get_dynamic_rates(),
        "min_crypto_orbit": MIN_CRYPTO_ORBIT,
        "min_withdraw_orbit": MIN_WITHDRAW_ORBIT,
        "unlock_sola": WITHDRAW_UNLOCK_SOLA,
        "uah": get_uah_rate(),
    }

@app.get("/api/feed")
def feed():
    with db() as conn:
        r = conn.execute("SELECT id FROM rounds ORDER BY id DESC LIMIT 1").fetchone()
        if not r: return {"feed": []}
        rows = conn.execute("SELECT b.amount as bet, b.status, b.cashout_multiplier, b.payout, p.first_name FROM bets b JOIN players p ON b.telegram_id = p.telegram_id WHERE b.round_id = %s ORDER BY b.id DESC LIMIT 30", (r["id"],)).fetchall()
    return {"feed": rows}

@app.get("/api/recent-crashes")
def recent_crashes():
    with db() as conn:
        rows = conn.execute("SELECT crash_point FROM rounds WHERE status = 'crashed' ORDER BY id DESC LIMIT 10").fetchall()
    return {"crashes": [float(r["crash_point"]) for r in rows]}

@app.get("/api/state")
def state(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        r = conn.execute("SELECT * FROM rounds ORDER BY id DESC LIMIT 1").fetchone()
        bet = conn.execute("SELECT * FROM bets WHERE round_id=%s AND telegram_id=%s", (r["id"], user["id"])).fetchone() if r else None
        p = conn.execute("SELECT balance, total_earned, reward_claimed, has_deposited FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        mines_game = conn.execute("SELECT * FROM mines_games WHERE telegram_id=%s AND status='active' ORDER BY id DESC LIMIT 1", (user["id"],)).fetchone()

    mines_pub = mines_public(mines_game) if mines_game else None
    if not r:
        return {"balance": p["balance"], "total_earned": p["total_earned"], "reward_claimed": p["reward_claimed"],
                "has_deposited": p["has_deposited"], "round": None, "bet": None, "mines": mines_pub}
    mult = 1.0
    if r["status"] == 'running': mult = calc_multiplier(max(0, (now() - r["start_time"]).total_seconds()))
    elif r["status"] == 'crashed': mult = float(r["crash_point"])
    return {
        "balance": p["balance"], "total_earned": p["total_earned"], "reward_claimed": p["reward_claimed"],
        "has_deposited": p["has_deposited"],
        "round": {"id": r["id"], "status": r["status"], "multiplier": mult,
                  "crash_point": float(r["crash_point"]) if r["status"] == 'crashed' else None,
                  "start_time": r["start_time"].isoformat() if r["start_time"] else None,
                  "remaining": max(0, (r["starts_at"] - now()).total_seconds()) if r["status"] == 'waiting' else 0},
        "bet": {"id": bet["id"], "amount": bet["amount"], "status": bet["status"],
                "auto_cashout": float(bet["auto_cashout"]) if bet["auto_cashout"] else None,
                "payout": bet["payout"],
                "cashout_multiplier": float(bet["cashout_multiplier"]) if bet["cashout_multiplier"] else None} if bet else None,
        "mines": mines_pub,
    }

@app.get("/api/me")
def me(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        player = conn.execute("SELECT balance, username, first_name, total_earned, reward_claimed, has_deposited, daily_streak, last_daily_claim, referrer_id FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        rounds = conn.execute("SELECT b.id, b.amount as bet, b.status, b.cashout_multiplier, b.payout, r.crash_point FROM bets b JOIN rounds r ON b.round_id = r.id WHERE b.telegram_id = %s AND b.status IN ('cashed', 'lost') ORDER BY b.id DESC LIMIT 20", (user["id"],)).fetchall()
        boxes = conn.execute("SELECT id, box_type, cost, reward, created_at FROM box_openings WHERE telegram_id = %s ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        mines = conn.execute("SELECT id, bet, mines_count, opened_cells, status, multiplier, payout, created_at FROM mines_games WHERE telegram_id = %s AND status IN ('cashed', 'lost') ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        plinko = conn.execute("SELECT id, bet, risk, bucket_index, multiplier, payout, created_at FROM plinko_games WHERE telegram_id = %s ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        deposits = conn.execute("SELECT id, provider, amount_in, currency, amount_credit, status, created_at, paid_at FROM deposits WHERE telegram_id=%s ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        withdrawals = conn.execute("SELECT id, ticket_number, amount_debit, amount_out, currency, address, status, admin_comment, created_at, updated_at FROM withdrawals WHERE telegram_id=%s ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
    return {
        "telegram_id": user["id"], "balance": player["balance"],
        "total_earned": player["total_earned"], "reward_claimed": player["reward_claimed"],
        "has_deposited": player["has_deposited"], "daily_streak": player["daily_streak"],
        "last_daily_claim": player["last_daily_claim"].isoformat() if player["last_daily_claim"] else None,
        "first_name": player["first_name"], "referrer_id": player["referrer_id"],
        "history": rounds, "boxes": boxes, "mines": mines, "plinko": plinko,
        "deposits": deposits, "withdrawals": withdrawals,
    }

@app.post("/api/acknowledge_unlock")
def acknowledge_unlock(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        conn.execute("UPDATE players SET reward_claimed = TRUE WHERE telegram_id = %s", (user["id"],))
    return {"ok": True}

# ==================== DAILY BONUS ====================

@app.get("/api/daily/status")
def daily_status(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        p = conn.execute("SELECT has_deposited, daily_streak, last_daily_claim FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()

    td = today_utc()
    last_claim = p["last_daily_claim"]
    streak = p["daily_streak"]
    can_claim = True
    if last_claim and last_claim == td: can_claim = False
    if last_claim and (td - last_claim).days > 1: streak = 0
    day_index = min(streak, len(DAILY_STREAK_REWARDS) - 1)
    next_reward = DAILY_STREAK_REWARDS[day_index]
    return {
        "has_deposited": p["has_deposited"],
        "can_claim": can_claim and p["has_deposited"],
        "streak": streak, "next_reward": next_reward,
        "rewards_schedule": DAILY_STREAK_REWARDS,
        "last_claim": last_claim.isoformat() if last_claim else None,
    }

@app.post("/api/daily/claim")
def daily_claim(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        p = conn.execute("SELECT has_deposited, daily_streak, last_daily_claim FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],)).fetchone()
        if not p["has_deposited"]:
            raise HTTPException(400, "Для ежедневного бонуса сначала пополните баланс минимум на $1 или 25 звёзд")
        td = today_utc()
        last_claim = p["last_daily_claim"]
        if last_claim and last_claim == td:
            raise HTTPException(400, "Вы уже забрали бонус сегодня")
        streak = p["daily_streak"]
        if last_claim and (td - last_claim).days > 1: streak = 0
        day_index = min(streak, len(DAILY_STREAK_REWARDS) - 1)
        reward = DAILY_STREAK_REWARDS[day_index]
        new_streak = streak + 1
        if new_streak > 7: new_streak = 1
        new_bal = balance_change(conn, user["id"], reward, "daily_bonus", ref_id=f"daily:{td}")
        conn.execute("UPDATE players SET daily_streak=%s, last_daily_claim=%s WHERE telegram_id=%s", (new_streak, td, user["id"]))
    return {"ok": True, "reward": reward, "streak": new_streak, "balance": new_bal}

# ==================== REFERRAL ====================

@app.get("/api/referral/info")
def referral_info(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        ref_count = conn.execute("SELECT COUNT(*) as c FROM players WHERE referrer_id=%s", (user["id"],)).fetchone()["c"]
        ref_earnings = conn.execute("""
            SELECT COALESCE(SUM(d.amount_credit), 0) as total
            FROM deposits d
            JOIN players p ON d.telegram_id = p.telegram_id
            WHERE p.referrer_id=%s AND d.status='paid'
        """, (user["id"],)).fetchone()["total"]
        ref_bonus = int(ref_earnings * REFERRAL_PERCENT / 100)
    return {
        "referral_link": f"https://t.me/solana_arcade_bot?start=ref_{user['id']}",
        "referral_count": ref_count, "total_earned_from_refs": ref_bonus, "percent": REFERRAL_PERCENT,
    }

@app.get("/api/leaderboard")
def leaderboard():
    with db() as conn:
        rows = conn.execute("""
            SELECT first_name, total_earned FROM players
            WHERE total_earned > 0 ORDER BY total_earned DESC LIMIT 20
        """).fetchall()
    return {"leaderboard": rows}

# ==================== PLINKO ====================

class PlinkoIn(BaseModel):
    bet: int = Field(ge=MIN_BET, le=MAX_BET)
    risk: str = "medium"

@app.post("/api/plinko/play")
def plinko_play(data: PlinkoIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if data.risk not in PLINKO_MULTIPLIERS:
        raise HTTPException(400, "Неверный уровень риска. Выберите: low, medium, high")
    with db() as conn:
        ensure_user(conn, user)
        p = conn.execute("SELECT balance FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],)).fetchone()
        if data.bet > p["balance"]: raise HTTPException(400, "Недостаточно ◈")

        bucket_index = plinko_simulate(data.risk)
        multiplier = PLINKO_MULTIPLIERS[data.risk][bucket_index]
        payout = int(data.bet * multiplier)
        profit = max(0, payout - data.bet)

        # списываем ставку
        balance_change(conn, user["id"], -data.bet, "plinko_bet", ref_id=f"plinko:{bucket_index}")
        # начисляем выигрыш (если есть)
        if payout > 0:
            new_bal = balance_change(conn, user["id"], payout, "plinko_win",
                                     ref_id=f"plinko:{bucket_index}", total_earned_delta=profit)
        else:
            new_bal = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()["balance"]

        conn.execute("INSERT INTO plinko_games (telegram_id, bet, risk, bucket_index, multiplier, payout) VALUES (%s,%s,%s,%s,%s,%s)",
                     (user["id"], data.bet, data.risk, bucket_index, multiplier, payout))
    return {"ok": True, "bucket_index": bucket_index, "multiplier": multiplier, "payout": payout, "balance": new_bal, "buckets": PLINKO_MULTIPLIERS[data.risk]}

# ==================== PROMO ====================

class PromoActivateIn(BaseModel):
    code: str

@app.post("/api/promo/activate")
def promo_activate(data: PromoActivateIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    code = data.code.strip().upper()
    with db() as conn:
        ensure_user(conn, user)
        promo = conn.execute("SELECT * FROM promo_codes WHERE code=%s FOR UPDATE", (code,)).fetchone()
        if not promo: raise HTTPException(404, "Промокод не найден")
        if promo["used_count"] >= promo["max_uses"]: raise HTTPException(400, "Промокод исчерпан")
        already = conn.execute("SELECT 1 FROM promo_uses WHERE promo_id=%s AND telegram_id=%s", (promo["id"], user["id"])).fetchone()
        if already: raise HTTPException(400, "Вы уже активировали этот промокод")
        conn.execute("INSERT INTO promo_uses (promo_id, telegram_id) VALUES (%s, %s)", (promo["id"], user["id"]))
        conn.execute("UPDATE promo_codes SET used_count=used_count+1 WHERE id=%s", (promo["id"],))
        new_bal = balance_change(conn, user["id"], promo["amount"], "promo", ref_id=f"promo:{code}")
    return {"ok": True, "amount": promo["amount"], "balance": new_bal}

# ==================== ROCKET ====================

class BetIn(BaseModel):
    amount: int = Field(ge=MIN_BET, le=MAX_BET)
    auto_cashout: float | None = Field(default=None, ge=1.01, le=1000)

@app.post("/api/bet")
def place_bet(data: BetIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        # FIX: блокируем раунд, чтобы не было гонки с transition
        r = conn.execute("SELECT * FROM rounds ORDER BY id DESC LIMIT 1 FOR UPDATE").fetchone()
        if not r or r["status"] != 'waiting': raise HTTPException(400, "Ставки закрыты. Ждите следующий раунд.")
        if conn.execute("SELECT id FROM bets WHERE round_id=%s AND telegram_id=%s", (r["id"], user["id"])).fetchone():
            raise HTTPException(400, "Вы уже сделали ставку.")
        p = conn.execute("SELECT balance FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],)).fetchone()
        if data.amount > p["balance"]: raise HTTPException(400, "Недостаточно ◈")

        bet_row = conn.execute("INSERT INTO bets (round_id, telegram_id, amount, auto_cashout, status) VALUES (%s, %s, %s, %s, 'pending') RETURNING id",
                               (r["id"], user["id"], data.amount, data.auto_cashout)).fetchone()
        new_bal = balance_change(conn, user["id"], -data.amount, "bet", ref_id=f"bet:{bet_row['id']}")
        return {"ok": True, "balance": new_bal}

@app.post("/api/cashout")
def cashout(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        r = conn.execute("SELECT * FROM rounds ORDER BY id DESC LIMIT 1").fetchone()
        if not r or r["status"] != 'running': raise HTTPException(400, "Раунд еще не начался или уже закончился")
        bet = conn.execute("SELECT * FROM bets WHERE round_id=%s AND telegram_id=%s FOR UPDATE", (r["id"], user["id"])).fetchone()
        if not bet or bet["status"] != 'active': raise HTTPException(400, "У вас нет активной ставки")
        mult = calc_multiplier(max(0, (now() - r["start_time"]).total_seconds()))
        if mult >= float(r["crash_point"]): raise HTTPException(400, "Ракета уже упала")
        payout = int(bet["amount"] * mult)
        profit = max(0, payout - bet["amount"])
        upd = conn.execute("UPDATE bets SET status='cashed', cashout_multiplier=%s, payout=%s WHERE id=%s AND status='active' RETURNING id",
                           (mult, payout, bet["id"])).fetchone()
        if not upd: raise HTTPException(400, "Ставка уже закрыта")
        new_bal = balance_change(conn, user["id"], payout, "cashout", ref_id=f"bet:{bet['id']}", total_earned_delta=profit)
        return {"ok": True, "balance": new_bal, "payout": payout, "multiplier": mult}

@app.get("/api/boxes/info")
def boxes_info():
    return {"boxes": [
        {"id": 1, "cost": 50, "max_reward": 500}, {"id": 2, "cost": 200, "max_reward": 3000},
        {"id": 3, "cost": 500, "max_reward": 10000}, {"id": 4, "cost": 1500, "max_reward": 50000},
        {"id": 5, "cost": 3000, "max_reward": 150000}, {"id": 6, "cost": 10000, "max_reward": 1000000}
    ]}

class BoxSpinIn(BaseModel):
    box_id: int = Field(ge=1, le=6)

@app.post("/api/boxes/spin")
def spin_box(data: BoxSpinIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    box_config = BOXES_CONFIG.get(data.box_id)
    if not box_config: raise HTTPException(400, "Неверный ID бокса")
    cost = box_config["cost"]
    chances = box_config["chances"]
    with db() as conn:
        ensure_user(conn, user)
        has_opened = conn.execute("SELECT 1 FROM box_openings WHERE telegram_id=%s LIMIT 1", (user["id"],)).fetchone()
        p = conn.execute("SELECT balance FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],)).fetchone()
        if p["balance"] < cost: raise HTTPException(400, "Недостаточно ◈")
        rewards = [c["reward"] for c in chances]
        probabilities = [c["chance"] for c in chances]
        result = random.choices(rewards, weights=probabilities, k=1)[0]
        if not has_opened and result == 0:
            if random.random() < 0.70:
                pos_chances = [c for c in chances if c["reward"] > 0]
                pos_rewards = [c["reward"] for c in pos_chances]
                pos_probs = [c["chance"] for c in pos_chances]
                result = random.choices(pos_rewards, weights=pos_probs, k=1)[0]
        profit = max(0, result - cost)
        # списание
        balance_change(conn, user["id"], -cost, "box_cost", ref_id=f"box:{data.box_id}")
        # начисление
        if result > 0:
            new_balance = balance_change(conn, user["id"], result, "box_reward",
                                         ref_id=f"box:{data.box_id}", total_earned_delta=profit)
        else:
            new_balance = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()["balance"]
        conn.execute("INSERT INTO box_openings (telegram_id, box_type, cost, reward) VALUES (%s, %s, %s, %s)",
                     (user["id"], data.box_id, cost, result))
    return {"ok": True, "reward": result, "balance": new_balance}

# ==================== MINES ====================

class MinesStartIn(BaseModel):
    bet: int = Field(ge=MIN_BET, le=MAX_BET)
    mines_count: int = Field(ge=1, le=24)

@app.post("/api/mines/start")
def mines_start(data: MinesStartIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        active = conn.execute("SELECT id FROM mines_games WHERE telegram_id=%s AND status='active'", (user["id"],)).fetchone()
        if active: raise HTTPException(400, "У вас уже есть активная игра в Мины")
        p = conn.execute("SELECT balance FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],)).fetchone()
        if data.bet > p["balance"]: raise HTTPException(400, "Недостаточно ◈")
        grid = [True] * data.mines_count + [False] * (25 - data.mines_count)
        random.shuffle(grid)
        game_id = conn.execute("INSERT INTO mines_games (telegram_id, bet, mines_count, grid_state, opened_cells, status, multiplier) VALUES (%s, %s, %s, %s, '{}', 'active', 1.00) RETURNING id",
                               (user["id"], data.bet, data.mines_count, Jsonb(grid))).fetchone()["id"]
        new_bal = balance_change(conn, user["id"], -data.bet, "mines_start", ref_id=f"mines:{game_id}")
        return {"ok": True, "game_id": game_id, "balance": new_bal}

class MinesRevealIn(BaseModel):
    cell_index: int = Field(ge=0, le=24)

@app.post("/api/mines/reveal")
def mines_reveal(data: MinesRevealIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        game = conn.execute("SELECT * FROM mines_games WHERE telegram_id=%s AND status='active' FOR UPDATE", (user["id"],)).fetchone()
        if not game: raise HTTPException(400, "Нет активной игры")
        opened = list(game["opened_cells"] or [])
        if data.cell_index in opened: raise HTTPException(400, "Эта клетка уже открыта")
        grid = game["grid_state"]
        is_mine = bool(grid[data.cell_index])
        if is_mine:
            conn.execute("UPDATE mines_games SET status='lost', ended_at=NOW() WHERE id=%s", (game["id"],))
            new_bal = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()["balance"]
            return {"ok": True, "is_mine": True, "cell": data.cell_index, "balance": new_bal}
        opened.append(data.cell_index)
        new_mult = calc_mines_multiplier(game["mines_count"], len(opened))
        if len(opened) == 25 - game["mines_count"]:
            payout = int(game["bet"] * new_mult)
            profit = max(0, payout - game["bet"])
            conn.execute("UPDATE mines_games SET status='cashed', opened_cells=%s, multiplier=%s, payout=%s, ended_at=NOW() WHERE id=%s",
                         (opened, new_mult, payout, game["id"]))
            new_bal = balance_change(conn, user["id"], payout, "mines_win", ref_id=f"mines:{game['id']}", total_earned_delta=profit)
            return {"ok": True, "is_mine": False, "cell": data.cell_index, "multiplier": new_mult, "auto_win": True, "payout": payout, "balance": new_bal}
        conn.execute("UPDATE mines_games SET opened_cells=%s, multiplier=%s WHERE id=%s", (opened, new_mult, game["id"]))
        new_bal = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()["balance"]
        return {"ok": True, "is_mine": False, "cell": data.cell_index, "multiplier": new_mult, "balance": new_bal}

@app.post("/api/mines/cashout")
def mines_cashout(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        game = conn.execute("SELECT * FROM mines_games WHERE telegram_id=%s AND status='active' FOR UPDATE", (user["id"],)).fetchone()
        if not game: raise HTTPException(400, "Нет активной игры")
        opened = list(game["opened_cells"] or [])
        if len(opened) == 0: raise HTTPException(400, "Вы не открыли ни одной клетки")
        new_mult = calc_mines_multiplier(game["mines_count"], len(opened))
        payout = int(game["bet"] * new_mult)
        profit = max(0, payout - game["bet"])
        conn.execute("UPDATE mines_games SET status='cashed', multiplier=%s, payout=%s, ended_at=NOW() WHERE id=%s AND status='active'",
                     (new_mult, payout, game["id"]))
        new_bal = balance_change(conn, user["id"], payout, "mines_cashout", ref_id=f"mines:{game['id']}", total_earned_delta=profit)
        return {"ok": True, "balance": new_bal, "payout": payout, "multiplier": new_mult}

# ==================== DEPOSITS ====================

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
        conn.execute("INSERT INTO deposits (telegram_id, provider, external_id, amount_in, currency, rate_snapshot, amount_credit, status) VALUES (%s,'stars',%s,%s,'XTR',%s,%s,'pending')",
                     (user["id"], ext_id, data.amount_stars, STARS_TO_ORBIT, credit))
    r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/createInvoiceLink",
                      json={"title": f"{data.amount_stars} ⭐ → {credit} ◈", "description": "Пополнение баланса ORBIT",
                            "payload": ext_id, "currency": "XTR",
                            "prices": [{"label": "ORBIT", "amount": data.amount_stars}]}, timeout=10).json()
    if not r.get("ok"): raise HTTPException(502, f"Telegram invoice failed: {r.get('description', 'unknown')}")
    return {"invoice_url": r["result"], "credit": credit}

@app.post("/api/deposit/crypto/invoice")
def crypto_invoice(data: CryptoIn, authorization: str | None = Header(default=None)):
    require_cryptopay()
    user = current_user(authorization)
    current_rates = get_dynamic_rates()
    if data.asset not in current_rates: raise HTTPException(400, "Unsupported asset")
    rate = current_rates[data.asset]
    credit = int(data.amount * rate)
    if credit < MIN_CRYPTO_ORBIT or credit > MAX_CRYPTO_ORBIT:
        raise HTTPException(400, "Amount out of limits")
    ext_id = f"cp:{user['id']}:{secrets.token_hex(8)}"
    with db() as conn:
        ensure_user(conn, user)
        conn.execute("INSERT INTO deposits (telegram_id, provider, external_id, amount_in, currency, rate_snapshot, amount_credit, status) VALUES (%s,'cryptopay',%s,%s,%s,%s,%s,'pending')",
                     (user["id"], ext_id, data.amount, data.asset, rate, credit))
    r = requests.post(f"{CRYPTOPAY_API}/createInvoice",
                      headers={"Crypto-Pay-API-Token": CRYPTOPAY_TOKEN},
                      json={"asset": data.asset, "amount": str(data.amount),
                            "description": f"ORBIT +{credit} ◈", "payload": ext_id}, timeout=10).json()
    if not r.get("ok"): raise HTTPException(502, f"CryptoPay failed: {r.get('error', 'Unknown')}")
    pay_url = r["result"]["bot_invoice_url"]
    # FIX: возвращаем оба поля — фронт может искать invoice_url или pay_url
    return {"pay_url": pay_url, "invoice_url": pay_url, "credit": credit}

# ==================== WITHDRAWALS ====================

class WithdrawIn(BaseModel):
    amount_orbit: int = Field(ge=MIN_WITHDRAW_ORBIT)
    asset: str
    address: str = Field(min_length=10)

@app.post("/api/withdraw/request")
def withdraw_req(data: WithdrawIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    is_admin_flag = user["id"] == ADMIN_ID or user["id"] in ADMIN_IDS
    current_rates = get_dynamic_rates()
    if data.asset not in current_rates: raise HTTPException(400, "Unsupported asset")
    rate = current_rates[data.asset]
    with db() as conn:
        ensure_user(conn, user)
        if not is_admin_flag:
            p_info = conn.execute("SELECT total_earned FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
            if not p_info or p_info["total_earned"] < WITHDRAW_UNLOCK_SOLA:
                raise HTTPException(400, f"Вывод доступен только после накопления {WITHDRAW_UNLOCK_SOLA} SOLA чистого профита.")
        p = conn.execute("SELECT balance FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],)).fetchone()
        pending_total = conn.execute("SELECT COALESCE(SUM(amount_debit), 0) as total FROM withdrawals WHERE telegram_id=%s AND status='pending'", (user["id"],)).fetchone()["total"]
        if pending_total + data.amount_orbit > p["balance"]:
            raise HTTPException(400, "Сумма всех активных заявок превышает ваш баланс")
        amount_out = data.amount_orbit / rate
        t_num = generate_ticket_number(conn)
        wid = conn.execute("INSERT INTO withdrawals (telegram_id, amount_debit, amount_out, currency, address, status, ticket_number) VALUES (%s,%s,%s,%s,%s,'pending',%s) RETURNING id",
                           (user["id"], data.amount_orbit, amount_out, data.asset, data.address, t_num)).fetchone()["id"]
        conn.execute("INSERT INTO withdrawal_history (withdrawal_id, status) VALUES (%s, 'pending')", (wid,))
        balance_change(conn, user["id"], -data.amount_orbit, "withdraw_request", ref_id=f"wd:{wid}")
    send_admin_msg(f"🔔 <b>Новая заявка на вывод!</b>\nID: <code>{wid}</code>\nНомер: <b>{t_num}</b>\nUser: {user['first_name'] or user['id']}\nСумма: {data.amount_orbit} ◈\nВыплатить: {amount_out:.6f} {data.asset}\nАдрес: <code>{data.address}</code>")
    return {"withdrawal_id": wid, "ticket_number": t_num, "status": "pending"}

@app.get("/api/withdrawals")
def get_withdrawals(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        w = conn.execute("SELECT w.id, w.ticket_number, w.amount_debit, w.amount_out, w.currency, w.address, w.status, w.admin_comment, w.created_at, w.updated_at FROM withdrawals w WHERE w.telegram_id=%s ORDER BY w.id DESC", (user["id"],)).fetchall()
        for item in w:
            item["history"] = conn.execute("SELECT status, created_at FROM withdrawal_history WHERE withdrawal_id=%s ORDER BY id", (item["id"],)).fetchall()
    return {"withdrawals": w}

# ==================== ADMIN: WITHDRAWALS ====================

@app.get("/api/admin/withdrawals")
def admin_withdrawals(authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        w = conn.execute("SELECT w.*, p.first_name FROM withdrawals w JOIN players p ON w.telegram_id=p.telegram_id ORDER BY w.id DESC").fetchall()
        for item in w:
            item["history"] = conn.execute("SELECT status, created_at FROM withdrawal_history WHERE withdrawal_id=%s ORDER BY id", (item["id"],)).fetchall()
    return {"withdrawals": w}

class ApproveIn(BaseModel):
    w_id: int
    comment: str = "Paid manually"

@app.post("/api/admin/withdrawals/approve")
def admin_approve(data: ApproveIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        w = conn.execute("SELECT telegram_id, ticket_number, amount_debit, amount_out, currency FROM withdrawals WHERE id=%s AND status='pending' FOR UPDATE", (data.w_id,)).fetchone()
        if not w: raise HTTPException(404, "Заявка не найдена или уже обработана")
        conn.execute("UPDATE withdrawals SET status='paid', admin_comment=%s, completed_at=NOW(), updated_at=NOW() WHERE id=%s", (data.comment, data.w_id))
        conn.execute("INSERT INTO withdrawal_history (withdrawal_id, status) VALUES (%s, 'paid')", (data.w_id,))
    send_user_msg(w["telegram_id"], f"✅ <b>Заявка на вывод {w['ticket_number']} выплачена!</b>\n\nСумма: {w['amount_debit']} ◈\nК получению: {float(w['amount_out']):.6f} {w['currency']}")
    return {"ok": True}

@app.post("/api/admin/withdrawals/reject")
def admin_reject(data: ApproveIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    # FIX: дефолтный комментарий для reject — человечный
    comment = data.comment if data.comment and data.comment != "Paid manually" else "Отклонено администратором"
    with db() as conn:
        w = conn.execute("SELECT * FROM withdrawals WHERE id=%s AND status='pending' FOR UPDATE", (data.w_id,)).fetchone()
        if w:
            balance_change(conn, w["telegram_id"], w["amount_debit"], "withdraw_reject",
                           ref_id=f"wd:{w['id']}", admin_id=user["id"])
            conn.execute("UPDATE withdrawals SET status='rejected', admin_comment=%s, completed_at=NOW(), updated_at=NOW() WHERE id=%s",
                         (comment, data.w_id))
            conn.execute("INSERT INTO withdrawal_history (withdrawal_id, status) VALUES (%s, 'rejected')", (data.w_id,))
            send_user_msg(w["telegram_id"], f"❌ <b>Заявка на вывод {w['ticket_number']} отклонена.</b>\n\nСумма: {w['amount_debit']} ◈ возвращена на ваш баланс.\nПричина: {comment}")
    return {"ok": True}

# ==================== SUPPORT ====================

class TicketCreate(BaseModel):
    withdrawal_id: int
    reason: str
    message: str = ""

@app.post("/api/support/create")
def create_ticket(data: TicketCreate, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        w = conn.execute("SELECT id FROM withdrawals WHERE id=%s AND telegram_id=%s", (data.withdrawal_id, user["id"])).fetchone()
        if not w: raise HTTPException(403, "Заявка не найдена или не принадлежит вам")
        existing = conn.execute("SELECT id FROM support_tickets WHERE withdrawal_id=%s AND telegram_id=%s AND status != 'closed'",
                                (data.withdrawal_id, user["id"])).fetchone()
        if existing:
            tid = existing["id"]
            conn.execute("INSERT INTO support_messages (ticket_id, sender_id, is_admin, message) VALUES (%s, %s, FALSE, %s)", (tid, user["id"], data.message))
            conn.execute("UPDATE support_tickets SET status='new', updated_at=NOW() WHERE id=%s", (tid,))
            return {"ok": True, "ticket_number": "EXISTING"}
        else:
            t_num = "TKT-" + ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
            tid = conn.execute("INSERT INTO support_tickets (ticket_number, withdrawal_id, telegram_id, reason, message) VALUES (%s, %s, %s, %s, %s) RETURNING id",
                               (t_num, data.withdrawal_id, user["id"], data.reason, data.message)).fetchone()["id"]
            conn.execute("INSERT INTO support_messages (ticket_id, sender_id, is_admin, message) VALUES (%s, %s, FALSE, %s)", (tid, user["id"], data.message))
    send_admin_msg(f"🆘 <b>Новое обращение в поддержку!</b>\nНомер: {t_num}\nЗаявка: {data.withdrawal_id}\nПричина: {data.reason}\nСообщение: {data.message}")
    return {"ok": True, "ticket_number": t_num}

@app.get("/api/admin/support")
def admin_support(authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        tickets = conn.execute("""
            SELECT t.*, w.ticket_number as w_number, w.amount_debit, w.currency, w.amount_out,
                   w.created_at as w_created, w.status as w_status, p.first_name
            FROM support_tickets t
            JOIN withdrawals w ON t.withdrawal_id = w.id
            JOIN players p ON t.telegram_id = p.telegram_id
            ORDER BY t.id DESC
        """).fetchall()
        for t in tickets:
            t["messages"] = conn.execute("SELECT * FROM support_messages WHERE ticket_id=%s ORDER BY id", (t["id"],)).fetchall()
    return {"tickets": tickets}

class ReplyIn(BaseModel):
    ticket_id: int
    message: str

@app.post("/api/admin/support/reply")
def admin_support_reply(data: ReplyIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        t = conn.execute("SELECT telegram_id FROM support_tickets WHERE id=%s", (data.ticket_id,)).fetchone()
        if not t: raise HTTPException(404, "Тикет не найден")
        mid = conn.execute("INSERT INTO support_messages (ticket_id, sender_id, is_admin, message, delivered) VALUES (%s, %s, TRUE, %s, FALSE) RETURNING id",
                           (data.ticket_id, user["id"], data.message)).fetchone()["id"]
        conn.execute("UPDATE support_tickets SET status='answered', updated_at=NOW() WHERE id=%s", (data.ticket_id,))
    delivered = send_user_msg(t["telegram_id"], f"💬 <b>Ответ поддержки:</b>\n\n{data.message}")
    with db() as conn:
        conn.execute("UPDATE support_messages SET delivered=%s WHERE id=%s", (delivered, mid))
    return {"ok": True, "delivered": delivered}

class CloseTicketIn(BaseModel):
    ticket_id: int
    status: str

@app.post("/api/admin/support/status")
def admin_support_status(data: CloseTicketIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        conn.execute("UPDATE support_tickets SET status=%s, updated_at=NOW() WHERE id=%s", (data.status, data.ticket_id))
    return {"ok": True}

# ==================== ADMIN: USER ACTIONS ====================

class AdminUserAction(BaseModel):
    target_id: int
    amount: int = 0
    action: str

@app.post("/api/admin/user_action")
def admin_user_action(data: AdminUserAction, authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        conn.execute("INSERT INTO players (telegram_id, username, first_name, balance) VALUES (%s, NULL, 'Player', 0) ON CONFLICT (telegram_id) DO NOTHING", (data.target_id,))
        # ensure balance_log seed for new player created by admin
        if not conn.execute("SELECT 1 FROM balance_log WHERE telegram_id=%s LIMIT 1", (data.target_id,)).fetchone():
            conn.execute("INSERT INTO balance_log (telegram_id, delta, reason, balance_before, balance_after) VALUES (%s, 0, 'init', 0, 0)", (data.target_id,))
        p = conn.execute("SELECT telegram_id, username, first_name, balance FROM players WHERE telegram_id=%s", (data.target_id,)).fetchone()
        if data.action == 'check':
            return {"ok": True, "msg": f"Игрок: {p['first_name']}\nТекущий баланс: {p['balance']} ◈"}
        if data.action == 'add':
            new_bal = balance_change(conn, data.target_id, data.amount, "admin_add",
                                     ref_id=f"admin:{user['id']}", admin_id=user["id"])
            msg = f"Начислено {data.amount} ◈"
        elif data.action == 'set':
            delta = data.amount - p["balance"]
            new_bal = balance_change(conn, data.target_id, delta, "admin_set",
                                     ref_id=f"admin:{user['id']}", admin_id=user["id"])
            msg = f"Баланс изменен на {data.amount} ◈"
        else:
            raise HTTPException(400, "Неверное действие")
        return {"ok": True, "msg": f"{msg}\nНовый баланс: {new_bal} ◈"}

@app.post("/api/admin/leaderboard/clear")
def admin_leaderboard_clear(authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        cur = conn.execute("UPDATE players SET total_earned = 0 WHERE total_earned > 0")
        cleared = cur.rowcount
    return {"ok": True, "cleared": cleared, "msg": f"Сброшено игроков: {cleared}\n⚠️ Разблокировка вывода (2000) тоже сброшена"}

# ==================== ADMIN: DIAGNOSTICS ====================

@app.get("/api/admin/diagnostics")
def admin_diagnostics(authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    webhook_status = "❌ Ошибка"
    try:
        r = requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getWebhookInfo", timeout=3).json()
        if r.get("ok") and r["result"].get("url"): webhook_status = f"✅ Активен ({r['result']['url']})"
    except: pass
    with db() as conn:
        pending = conn.execute("SELECT COUNT(*) as c FROM withdrawals WHERE status='pending'").fetchone()["c"]
        total_players = conn.execute("SELECT COUNT(*) as c FROM players").fetchone()["c"]
        total_promos = conn.execute("SELECT COUNT(*) as c FROM promo_codes").fetchone()["c"]
    return {
        "admin_id": f"✅ ADMIN_ID: Настроен ({ADMIN_ID}). Твой ID: {user['id']}.",
        "db": "✅ База данных: Подключена.",
        "webhook": f"✅ Webhook: {webhook_status}.",
        "cryptopay": f"{'✅' if CRYPTOPAY_TOKEN else '❌'} CryptoPay: Токен {'задан' if CRYPTOPAY_TOKEN else 'отсутствует'}.",
        "pending": pending, "total_players": total_players, "total_promos": total_promos,
    }

@app.post("/api/admin/test_notify")
def admin_test_notify(authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    try:
        res = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                            json={"chat_id": ADMIN_ID, "text": "🔔 <b>Тестовое уведомление</b>\nСистема работает исправно!", "parse_mode": "HTML"}, timeout=5)
        return {"ok": True, "tg": res.json()}
    except Exception as e:
        return {"ok": False, "error": str(e)}

# ==================== ADMIN: DASHBOARD + AUDIT ====================

@app.get("/api/admin/dashboard")
def admin_dashboard(authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        total_balance = conn.execute("SELECT COALESCE(SUM(balance),0) as s FROM players").fetchone()["s"]
        total_players = conn.execute("SELECT COUNT(*) as c FROM players").fetchone()["c"]

        deposits_paid = conn.execute("SELECT COALESCE(SUM(amount_credit),0) as s FROM deposits WHERE status='paid'").fetchone()["s"]
        withdrawals_paid = conn.execute("SELECT COALESCE(SUM(amount_debit),0) as s FROM withdrawals WHERE status='paid'").fetchone()["s"]
        withdrawals_pending = conn.execute("SELECT COALESCE(SUM(amount_debit),0) as s FROM withdrawals WHERE status='pending'").fetchone()["s"]

        rocket_bet = conn.execute("SELECT COALESCE(SUM(amount),0) as s FROM bets").fetchone()["s"]
        rocket_payout = conn.execute("SELECT COALESCE(SUM(payout),0) as s FROM bets WHERE payout IS NOT NULL").fetchone()["s"]

        box_bet = conn.execute("SELECT COALESCE(SUM(cost),0) as s FROM box_openings").fetchone()["s"]
        box_payout = conn.execute("SELECT COALESCE(SUM(reward),0) as s FROM box_openings").fetchone()["s"]

        plinko_bet = conn.execute("SELECT COALESCE(SUM(bet),0) as s FROM plinko_games").fetchone()["s"]
        plinko_payout = conn.execute("SELECT COALESCE(SUM(payout),0) as s FROM plinko_games").fetchone()["s"]

        mines_bet = conn.execute("SELECT COALESCE(SUM(bet),0) as s FROM mines_games").fetchone()["s"]
        mines_payout = conn.execute("SELECT COALESCE(SUM(payout),0) as s FROM mines_games WHERE status='cashed'").fetchone()["s"]

    total_wager = rocket_bet + box_bet + plinko_bet + mines_bet
    total_payout = rocket_payout + box_payout + plinko_payout + mines_payout
    house_profit = total_wager - total_payout

    def _rtp(b, p): return round(p / b * 100, 2) if b else 0

    return {
        "players": total_players,
        "total_balance": total_balance,
        "deposits_paid": deposits_paid,
        "withdrawals_paid": withdrawals_paid,
        "withdrawals_pending": withdrawals_pending,
        "games": {
            "rocket": {"bet": rocket_bet, "payout": rocket_payout, "profit": rocket_bet - rocket_payout, "rtp": _rtp(rocket_bet, rocket_payout)},
            "boxes":  {"bet": box_bet,    "payout": box_payout,    "profit": box_bet - box_payout,    "rtp": _rtp(box_bet, box_payout)},
            "plinko": {"bet": plinko_bet, "payout": plinko_payout, "profit": plinko_bet - plinko_payout, "rtp": _rtp(plinko_bet, plinko_payout)},
            "mines":  {"bet": mines_bet,  "payout": mines_payout,  "profit": mines_bet - mines_payout,  "rtp": _rtp(mines_bet, mines_payout)},
        },
        "total_wager": total_wager,
        "total_payout": total_payout,
        "house_profit": house_profit,
        "house_edge_pct": round(house_profit / total_wager * 100, 2) if total_wager else 0,
    }

@app.get("/api/admin/audit/recent")
def admin_audit_recent(limit: int = 100, authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    limit = min(max(limit, 1), 500)
    with db() as conn:
        rows = conn.execute("""
            SELECT l.*, p.first_name FROM balance_log l
            LEFT JOIN players p ON l.telegram_id = p.telegram_id
            ORDER BY l.id DESC LIMIT %s
        """, (limit,)).fetchall()
    return {"log": rows}

@app.get("/api/admin/audit/check/{telegram_id}")
def admin_audit_check(telegram_id: int, authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        p = conn.execute("SELECT * FROM players WHERE telegram_id=%s", (telegram_id,)).fetchone()
        if not p: raise HTTPException(404, "Player not found")

        log_sum = conn.execute("SELECT COALESCE(SUM(delta),0) as s FROM balance_log WHERE telegram_id=%s", (telegram_id,)).fetchone()["s"]
        log_count = conn.execute("SELECT COUNT(*) as c FROM balance_log WHERE telegram_id=%s", (telegram_id,)).fetchone()["c"]

        expected_earned = 0
        expected_earned += conn.execute("SELECT COALESCE(SUM(GREATEST(payout - amount, 0)),0) as s FROM bets WHERE telegram_id=%s AND status='cashed'", (telegram_id,)).fetchone()["s"]
        expected_earned += conn.execute("SELECT COALESCE(SUM(GREATEST(reward - cost, 0)),0) as s FROM box_openings WHERE telegram_id=%s", (telegram_id,)).fetchone()["s"]
        expected_earned += conn.execute("SELECT COALESCE(SUM(GREATEST(payout - bet, 0)),0) as s FROM plinko_games WHERE telegram_id=%s", (telegram_id,)).fetchone()["s"]
        expected_earned += conn.execute("SELECT COALESCE(SUM(GREATEST(payout - bet, 0)),0) as s FROM mines_games WHERE telegram_id=%s AND status='cashed'", (telegram_id,)).fetchone()["s"]

        recent = conn.execute("SELECT * FROM balance_log WHERE telegram_id=%s ORDER BY id DESC LIMIT 20", (telegram_id,)).fetchall()

    return {
        "ok": p["balance"] == log_sum,
        "player": {"telegram_id": p["telegram_id"], "balance": p["balance"], "total_earned": p["total_earned"], "first_name": p["first_name"]},
        "balance_audit": {
            "log_sum": log_sum, "log_entries": log_count,
            "diff": p["balance"] - log_sum,
            "ok": p["balance"] == log_sum,
            "note": "balance must equal sum(balance_log.delta) — включая seed/init",
        },
        "total_earned_audit": {
            "actual": p["total_earned"], "expected_from_games": expected_earned,
            "diff": p["total_earned"] - expected_earned,
            "note": "diff > 0 может быть после admin_leaderboard_clear или promo/referral",
        },
        "recent_log": recent,
    }

@app.get("/api/admin/audit/full")
def admin_audit_full(authorization: str | None = Header(default=None)):
    user = current_user(authorization); check_admin(user)
    with db() as conn:
        negative = conn.execute("SELECT telegram_id, first_name, balance FROM players WHERE balance < 0 LIMIT 20").fetchall()
        stuck_bets = conn.execute("""
            SELECT b.*, r.status as r_status FROM bets b JOIN rounds r ON b.round_id=r.id
            WHERE b.status='pending' AND r.status NOT IN ('waiting') LIMIT 20
        """).fetchall()
        old_wd = conn.execute("""
            SELECT id, telegram_id, amount_debit, created_at FROM withdrawals
            WHERE status='pending' AND created_at < NOW() - INTERVAL '3 days' LIMIT 20
        """).fetchall()
        old_mines = conn.execute("""
            SELECT id, telegram_id, bet, created_at FROM mines_games
            WHERE status='active' AND created_at < NOW() - INTERVAL '24 hours' LIMIT 20
        """).fetchall()

        # Проверка баланса для всех: сумма логов vs actual (только для тех, у кого есть логи)
        mismatched = conn.execute("""
            SELECT p.telegram_id, p.first_name, p.balance,
                   COALESCE((SELECT SUM(delta) FROM balance_log WHERE telegram_id = p.telegram_id), 0) as log_sum
            FROM players p
            WHERE EXISTS (SELECT 1 FROM balance_log WHERE telegram_id = p.telegram_id)
            LIMIT 100
        """).fetchall()
        mismatched = [m for m in mismatched if m["balance"] != m["log_sum"]]

        # Зависшие pending-выводы старше 7 дней
        old_wd_7d = conn.execute("""
            SELECT COUNT(*) as c FROM withdrawals
            WHERE status='pending' AND created_at < NOW() - INTERVAL '7 days'
        """).fetchone()["c"]

    problems = []
    if negative: problems.append(f"❌ Отрицательных балансов: {len(negative)}")
    if stuck_bets: problems.append(f"❌ Зависших pending-ставок: {len(stuck_bets)}")
    if old_wd: problems.append(f"⚠️ Старых pending-выводов: {len(old_wd)}")
    if old_mines: problems.append(f"⚠️ Старых активных mines: {len(old_mines)}")
    if mismatched: problems.append(f"❌ Расхождение баланс ≠ sum(логов): {len(mismatched)}")
    if old_wd_7d: problems.append(f"⚠️ Выводов старше 7 дней: {old_wd_7d}")

    return {
        "ok": len(problems) == 0,
        "problems": problems,
        "negative": negative,
        "stuck_bets": stuck_bets[:10],
        "old_withdrawals": old_wd[:10],
        "old_mines": old_mines[:10],
        "balance_mismatch": mismatched[:20],
    }

# ==================== TELEGRAM WEBHOOK ====================

def _credit_deposit(conn, ext_id, raw_data):
    dep = conn.execute("SELECT * FROM deposits WHERE external_id=%s AND status='pending' FOR UPDATE", (ext_id,)).fetchone()
    if not dep: return
    conn.execute("UPDATE deposits SET status='paid', paid_at=NOW(), raw=%s WHERE id=%s", (Jsonb(raw_data), dep["id"]))
    balance_change(conn, dep["telegram_id"], dep["amount_credit"], "deposit", ref_id=f"dep:{dep['id']}")
    conn.execute("UPDATE players SET has_deposited=TRUE WHERE telegram_id=%s", (dep["telegram_id"],))

    player = conn.execute("SELECT referrer_id FROM players WHERE telegram_id=%s", (dep["telegram_id"],)).fetchone()
    if player and player["referrer_id"]:
        ref_bonus = int(dep["amount_credit"] * REFERRAL_PERCENT / 100)
        if ref_bonus > 0:
            balance_change(conn, player["referrer_id"], ref_bonus, "referral_bonus", ref_id=f"dep:{dep['id']}")

@app.post("/api/telegram/webhook")
async def tg_webhook(request: Request, x_telegram_bot_api_secret_token: str = Header(default="")):
    if not TG_WEBHOOK_SECRET or not hmac.compare_digest(x_telegram_bot_api_secret_token, TG_WEBHOOK_SECRET):
        raise HTTPException(403)
    update = await request.json()
    pcq = update.get("pre_checkout_query")
    if pcq:
        try: requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/answerPreCheckoutQuery",
                           json={"pre_checkout_query_id": pcq["id"], "ok": True}, timeout=10)
        except: pass
        return {"ok": True}
    sp = (update.get("message") or {}).get("successful_payment")
    if sp:
        ext_id = sp.get("invoice_payload")
        if ext_id:
            with db() as conn:
                _credit_deposit(conn, ext_id, sp)
            return {"ok": True}
    msg = update.get("message")
    if msg and "text" in msg:
        text = msg["text"].strip(); chat_id = msg["chat"]["id"]; user_id = msg["from"]["id"]

        if text.startswith("/start"):
            parts = text.split()
            if len(parts) > 1 and parts[1].startswith("ref_"):
                try:
                    referrer_id = int(parts[1][4:])
                    if referrer_id != user_id:
                        with db() as conn:
                            existing = conn.execute("SELECT referrer_id FROM players WHERE telegram_id=%s", (user_id,)).fetchone()
                            if not existing:
                                create_player(conn, user_id, msg["from"].get("username"),
                                              msg["from"].get("first_name", ""), referrer_id)
                            elif existing and not existing["referrer_id"]:
                                conn.execute("UPDATE players SET referrer_id=%s WHERE telegram_id=%s AND referrer_id IS NULL",
                                             (referrer_id, user_id))
                except (ValueError, IndexError):
                    pass
            send_user_msg(chat_id, "Привет! Это SOLANA ARCADE. Открывай мини-апп и играй 🚀\n\nДля админа:\n/add <сумма> — выдать баланс\n/set <сумма> — установить баланс\n/createpromo КОД СУММА АКТИВАЦИИ — создать промокод")

        elif text.startswith("/createpromo"):
            if user_id != ADMIN_ID and user_id not in ADMIN_IDS:
                send_user_msg(chat_id, "⛔ У тебя нет прав для этой команды."); return {"ok": True}
            parts = text.split()
            if len(parts) != 4:
                send_user_msg(chat_id, "❌ Формат: <code>/createpromo КОД СУММА АКТИВАЦИИ</code>\n\nПример: <code>/createpromo BONUS500 500 100</code>"); return {"ok": True}
            code = parts[1].upper()
            try:
                amount = int(parts[2]); max_uses = int(parts[3])
                if amount <= 0 or max_uses <= 0: raise ValueError
            except ValueError:
                send_user_msg(chat_id, "❌ Сумма и количество активаций должны быть положительными числами"); return {"ok": True}
            with db() as conn:
                existing = conn.execute("SELECT 1 FROM promo_codes WHERE code=%s", (code,)).fetchone()
                if existing:
                    send_user_msg(chat_id, f"❌ Промокод <b>{code}</b> уже существует"); return {"ok": True}
                conn.execute("INSERT INTO promo_codes (code, amount, max_uses, created_by) VALUES (%s, %s, %s, %s)",
                             (code, amount, max_uses, user_id))
            send_user_msg(chat_id, f"✅ Промокод создан!\n\nКод: <b>{code}</b>\nСумма: <b>{amount} ◈</b>\nАктиваций: <b>{max_uses}</b>")
            return {"ok": True}

        elif text.startswith("/add ") or text.startswith("/set "):
            if user_id != ADMIN_ID and user_id not in ADMIN_IDS:
                send_user_msg(chat_id, "⛔ У тебя нет прав для этой команды."); return {"ok": True}
            parts = text.split()
            if len(parts) != 2 or not parts[1].lstrip("-").isdigit():
                send_user_msg(chat_id, "❌ Неверный формат. Пример: <code>/add 5000</code> или <code>/set 1000</code>"); return {"ok": True}
            amount = int(parts[1]); cmd = parts[0]
            with db() as conn:
                ensure_user(conn, {"id": user_id, "username": msg["from"].get("username"), "first_name": msg["from"].get("first_name", "")})
                if cmd == "/add":
                    new_bal = balance_change(conn, user_id, amount, "admin_add", ref_id=f"tg:{user_id}", admin_id=user_id)
                    msg_text = f"✅ Начислено <b>{amount} ◈</b> на твой баланс."
                else:
                    cur = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user_id,)).fetchone()["balance"]
                    delta = amount - cur
                    new_bal = balance_change(conn, user_id, delta, "admin_set", ref_id=f"tg:{user_id}", admin_id=user_id)
                    msg_text = f"✅ Баланс изменен на <b>{amount} ◈</b>."
            send_user_msg(chat_id, f"{msg_text}\nТекущий баланс: <b>{new_bal} ◈</b>"); return {"ok": True}
    return {"ok": True}

# ==================== CRYPTOPAY WEBHOOK ====================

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
        _credit_deposit(conn, ext_id, u)
    return {"ok": True}
