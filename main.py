import os, hmac, hashlib, json, math, secrets, time, random, asyncio, string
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
ADMIN_IDS = [int(x) for x in os.environ.get("ADMIN_IDS", "").split(",") if x.strip().isdigit()]
TG_WEBHOOK_SECRET = os.environ.get("TG_WEBHOOK_SECRET", "")
CRYPTOPAY_TOKEN = os.environ.get("CRYPTOPAY_TOKEN", "")
CRYPTOPAY_API = "https://pay.crypt.bot/api"
STARS_TO_ORBIT = int(os.environ.get("STARS_TO_ORBIT", "6"))
ASSET_RATES = json.loads(os.environ.get("ASSET_RATES", '{"TON":2200,"USDT":400,"TRX":60}'))

START_BALANCE = 1000
MIN_BET = 10
MAX_BET = 5000 
MAX_INITDATA_AGE = 86400
MIN_STARS = 1
MAX_STARS = 10000
MIN_CRYPTO_ORBIT = 100
MAX_CRYPTO_ORBIT = 1_000_000
MIN_WITHDRAW_ORBIT = 500

BOX_1_CHANCES = [
    {"reward": 0, "chance": 0.25}, {"reward": 50, "chance": 0.30}, {"reward": 100, "chance": 0.25},
    {"reward": 150, "chance": 0.15}, {"reward": 500, "chance": 0.04}, {"reward": 1000, "chance": 0.01}
]
BOX_2_CHANCES = [
    {"reward": 0, "chance": 0.30}, {"reward": 200, "chance": 0.30}, {"reward": 500, "chance": 0.25},
    {"reward": 800, "chance": 0.10}, {"reward": 2500, "chance": 0.04}, {"reward": 10000, "chance": 0.01}
]
BOX_3_CHANCES = [
    {"reward": 0, "chance": 0.40}, {"reward": 500, "chance": 0.25}, {"reward": 2000, "chance": 0.20},
    {"reward": 5000, "chance": 0.10}, {"reward": 10000, "chance": 0.04}, {"reward": 50000, "chance": 0.01}
]
BOXES_CONFIG = {1: {"cost": 100, "chances": BOX_1_CHANCES}, 2: {"cost": 500, "chances": BOX_2_CHANCES}, 3: {"cost": 2000, "chances": BOX_3_CHANCES}}

app = FastAPI(title="ORBIT API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False, allow_methods=["GET", "POST"], allow_headers=["Authorization", "Content-Type"])

def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)

# Генератор случайного ID (12 символов)
def gen_tx_id():
    return ''.join(random.choices(string.ascii_uppercase + string.digits, k=12))

def send_admin_msg(text, reply_markup=None):
    ids = ADMIN_IDS if ADMIN_IDS else ([ADMIN_ID] if ADMIN_ID else [])
    if not ids:
        return
    for admin_id in ids:
        payload = {"chat_id": admin_id, "text": text, "parse_mode": "HTML"}
        if reply_markup: 
            payload["reply_markup"] = reply_markup
        try:
            res = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json=payload, timeout=5)
            if not res.ok:
                print(f"❌ TELEGRAM ERROR при отправке админу {admin_id}: {res.text}")
        except Exception as e:
            print(f"❌ PYTHON ERROR при отправке админу {admin_id}: {e}")

def send_user_msg(chat_id, text):
    try:
        res = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", 
                            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"}, timeout=5)
        if not res.ok:
            print(f"❌ TELEGRAM ERROR при отправке юзеру {chat_id}: {res.text}")
    except Exception as e:
        print(f"❌ PYTHON ERROR при отправке юзеру {chat_id}: {e}")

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

def require_cryptopay():
    if not CRYPTOPAY_TOKEN: raise HTTPException(503, "CryptoPay is not configured")

def now(): return datetime.now(timezone.utc)

def ensure_user(conn, user):
    conn.execute("""
      INSERT INTO players (telegram_id, username, first_name, balance)
      VALUES (%s, %s, %s, %s)
      ON CONFLICT (telegram_id) DO UPDATE SET username=EXCLUDED.username, first_name=EXCLUDED.first_name
    """, (user["id"], user["username"], user["first_name"], START_BALANCE))

def calc_multiplier(elapsed):
    if elapsed < 0: return 1.00
    ticks = math.floor(elapsed * (100 / 6.0))
    return round(1.00 + (ticks * 0.01), 2)

def calc_mines_multiplier(mines_count, opened_count):
    if opened_count == 0: return 1.00
    prob = 1.0
    for i in range(opened_count):
        prob *= (25 - mines_count - i) / (25 - i)
    mult = 0.97 / prob
    return round(mult, 2)

async def game_loop():
    await asyncio.sleep(2)
    while True:
        try:
            with db() as conn:
                starts_at = now() + timedelta(seconds=10)
                r = random.random()
                crash = round(0.96 / (1 - r), 2)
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
                    
                    elapsed = (now() - start_time).total_seconds()
                    mult = calc_multiplier(elapsed)
                    
                    auto_bets = conn.execute("SELECT b.* FROM bets b WHERE b.round_id=%s AND b.status='active' AND b.auto_cashout IS NOT NULL AND b.auto_cashout <= %s", (round_id, mult)).fetchall()
                    
                    for bet in auto_bets:
                        payout = int(bet["amount"] * float(bet["auto_cashout"]))
                        conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (payout, bet["telegram_id"]))
                        conn.execute("UPDATE bets SET status='cashed', cashout_multiplier=auto_cashout, payout=%s WHERE id=%s", (payout, bet["id"]))
                
                await asyncio.sleep(0.1)
                
            with db() as conn:
                conn.execute("UPDATE rounds SET status='crashed' WHERE id=%s AND status='running'", (round_id,))
                conn.execute("UPDATE bets SET status='lost' WHERE round_id=%s AND status='active'", (round_id,))
                
            await asyncio.sleep(4)
            
        except Exception as e:
            print(f"Game loop error: {e}")
            await asyncio.sleep(5)

@app.on_event("startup")
async def startup():
    with db() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS players (telegram_id BIGINT PRIMARY KEY, username TEXT, first_name TEXT NOT NULL DEFAULT '', balance BIGINT NOT NULL DEFAULT 1000, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS rounds (id BIGSERIAL PRIMARY KEY, status TEXT NOT NULL CHECK(status IN ('waiting','running','crashed')), starts_at TIMESTAMPTZ, start_time TIMESTAMPTZ, crash_point NUMERIC(10,2) NOT NULL, created_at TIMESTAMPTZ DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS bets (id BIGSERIAL PRIMARY KEY, round_id BIGINT NOT NULL REFERENCES rounds(id), telegram_id BIGINT NOT NULL, amount BIGINT NOT NULL, auto_cashout NUMERIC(8,2), status TEXT NOT NULL CHECK(status IN ('pending','active','cashed','lost')), cashout_multiplier NUMERIC(8,2), payout BIGINT, created_at TIMESTAMPTZ DEFAULT NOW())")
        
        conn.execute("CREATE TABLE IF NOT EXISTS deposits (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), provider TEXT NOT NULL, external_id TEXT UNIQUE NOT NULL, amount_in NUMERIC(20,8) NOT NULL, currency TEXT NOT NULL, rate_snapshot NUMERIC(20,8) NOT NULL, amount_credit BIGINT NOT NULL, status TEXT NOT NULL CHECK (status IN ('pending','paid','failed')), raw JSONB, paid_at TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW())")
        conn.execute("ALTER TABLE deposits ADD COLUMN IF NOT EXISTS transaction_id VARCHAR(12) UNIQUE")
        
        conn.execute("CREATE TABLE IF NOT EXISTS withdrawals (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), amount_debit BIGINT NOT NULL, amount_out NUMERIC(20,8) NOT NULL, currency TEXT NOT NULL, address TEXT NOT NULL, status TEXT NOT NULL CHECK (status IN ('pending','paid','rejected')), admin_comment TEXT, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(), completed_at TIMESTAMPTZ)")
        conn.execute("ALTER TABLE withdrawals ADD COLUMN IF NOT EXISTS transaction_id VARCHAR(12) UNIQUE")
        
        conn.execute("CREATE TABLE IF NOT EXISTS box_openings (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), box_type INT NOT NULL, cost BIGINT NOT NULL, reward BIGINT NOT NULL, created_at TIMESTAMPTZ DEFAULT NOW())")
        conn.execute("CREATE TABLE IF NOT EXISTS mines_games (id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id), bet BIGINT NOT NULL, mines_count INT NOT NULL, grid_state JSONB NOT NULL, opened_cells INT[] NOT NULL DEFAULT '{}', status TEXT NOT NULL CHECK (status IN ('active','cashed','lost')), multiplier NUMERIC(10,2) NOT NULL DEFAULT 1.00, payout BIGINT NOT NULL DEFAULT 0, created_at TIMESTAMPTZ DEFAULT NOW(), ended_at TIMESTAMPTZ)")
    
    asyncio.create_task(game_loop())

@app.get("/health")
def health(): return {"ok": True}

@app.get("/api/rates")
def rates(): return {"stars_to_orbit": STARS_TO_ORBIT, "asset_rates": ASSET_RATES, "min_crypto_orbit": MIN_CRYPTO_ORBIT, "min_withdraw_orbit": MIN_WITHDRAW_ORBIT}

@app.get("/api/feed")
def feed():
    with db() as conn:
        r = conn.execute("SELECT id FROM rounds ORDER BY id DESC LIMIT 1").fetchone()
        if not r: return {"feed": []}
        rows = conn.execute("SELECT b.amount as bet, b.status, b.cashout_multiplier, b.payout, p.username, p.first_name FROM bets b JOIN players p ON b.telegram_id = p.telegram_id WHERE b.round_id = %s ORDER BY b.id DESC", (r["id"],)).fetchall()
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
        bet = None
        if r: bet = conn.execute("SELECT * FROM bets WHERE round_id=%s AND telegram_id=%s", (r["id"], user["id"])).fetchone()
        p = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        
        mines_game = conn.execute("SELECT * FROM mines_games WHERE telegram_id=%s AND status='active' ORDER BY id DESC LIMIT 1", (user["id"],)).fetchone()
        
    if not r: return {"balance": p["balance"], "round": None, "bet": None, "mines": mines_game}
        
    mult = 1.0
    if r["status"] == 'running':
        elapsed = max(0, (now() - r["start_time"]).total_seconds())
        mult = calc_multiplier(elapsed)
    elif r["status"] == 'crashed': mult = float(r["crash_point"])
    elif r["status"] == 'waiting': mult = 1.0
        
    return {
        "balance": p["balance"],
        "round": {"id": r["id"], "status": r["status"], "multiplier": mult, "crash_point": float(r["crash_point"]) if r["status"] == 'crashed' else None, "start_time": r["start_time"].isoformat() if r["start_time"] else None, "remaining": max(0, (r["starts_at"] - now()).total_seconds()) if r["status"] == 'waiting' else 0},
        "bet": {"id": bet["id"], "amount": bet["amount"], "status": bet["status"], "auto_cashout": float(bet["auto_cashout"]) if bet["auto_cashout"] else None, "payout": bet["payout"], "cashout_multiplier": float(bet["cashout_multiplier"]) if bet["cashout_multiplier"] else None} if bet else None,
        "mines": mines_game
    }

@app.get("/api/me")
def me(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        player = conn.execute("SELECT balance, username, first_name FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        rounds = conn.execute("SELECT b.id, b.amount as bet, b.status, b.cashout_multiplier, b.payout, r.crash_point FROM bets b JOIN rounds r ON b.round_id = r.id WHERE b.telegram_id = %s AND b.status IN ('cashed', 'lost') ORDER BY b.id DESC LIMIT 20", (user["id"],)).fetchall()
        boxes = conn.execute("SELECT id, box_type, cost, reward, created_at FROM box_openings WHERE telegram_id = %s ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        mines = conn.execute("SELECT id, bet, mines_count, opened_cells, status, multiplier, payout, created_at FROM mines_games WHERE telegram_id = %s AND status IN ('cashed', 'lost') ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        deposits = conn.execute("SELECT id, transaction_id, provider, amount_in, currency, amount_credit, status, created_at, paid_at FROM deposits WHERE telegram_id=%s ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
        withdrawals = conn.execute("SELECT id, transaction_id, amount_debit, amount_out, currency, address, status, admin_comment, created_at, completed_at FROM withdrawals WHERE telegram_id=%s ORDER BY id DESC LIMIT 20", (user["id"],)).fetchall()
    return {"telegram_id": user["id"], "balance": player["balance"], "username": player["username"], "first_name": player["first_name"], "history": rounds, "boxes": boxes, "mines": mines, "deposits": deposits, "withdrawals": withdrawals}

class BetIn(BaseModel):
    amount: int = Field(ge=MIN_BET, le=MAX_BET)
    auto_cashout: float | None = Field(default=None, ge=1.01, le=1000)

@app.post("/api/bet")
def place_bet(data: BetIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        r = conn.execute("SELECT * FROM rounds ORDER BY id DESC LIMIT 1").fetchone()
        if not r or r["status"] != 'waiting': raise HTTPException(400, "Ставки закрыты. Ждите следующий раунд.")
        active = conn.execute("SELECT id FROM bets WHERE round_id=%s AND telegram_id=%s", (r["id"], user["id"])).fetchone()
        if active: raise HTTPException(400, "Вы уже сделали ставку.")
        p = conn.execute("SELECT balance FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],)).fetchone()
        if data.amount > p["balance"]: raise HTTPException(400, "Недостаточно ◈")
        conn.execute("UPDATE players SET balance=balance-%s WHERE telegram_id=%s", (data.amount, user["id"]))
        conn.execute("INSERT INTO bets (round_id, telegram_id, amount, auto_cashout, status) VALUES (%s, %s, %s, %s, 'pending')", (r["id"], user["id"], data.amount, data.auto_cashout))
        return {"ok": True, "balance": p["balance"] - data.amount}

@app.post("/api/cashout")
def cashout(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        r = conn.execute("SELECT * FROM rounds ORDER BY id DESC LIMIT 1").fetchone()
        if not r or r["status"] != 'running': raise HTTPException(400, "Раунд еще не начался или уже закончился")
        bet = conn.execute("SELECT * FROM bets WHERE round_id=%s AND telegram_id=%s FOR UPDATE", (r["id"], user["id"])).fetchone()
        if not bet or bet["status"] != 'active': raise HTTPException(400, "У вас нет активной ставки")
        elapsed = max(0, (now() - r["start_time"]).total_seconds())
        mult = calc_multiplier(elapsed)
        if mult >= float(r["crash_point"]): raise HTTPException(400, "Ракета уже упала")
        payout = int(bet["amount"] * mult)
        conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (payout, user["id"]))
        conn.execute("UPDATE bets SET status='cashed', cashout_multiplier=%s, payout=%s WHERE id=%s", (mult, payout, bet["id"]))
        b = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        return {"ok": True, "balance": b["balance"], "payout": payout, "multiplier": mult}

@app.get("/api/boxes/info")
def boxes_info():
    return {"boxes": [{"id": 1, "cost": 100, "max_reward": 1000}, {"id": 2, "cost": 500, "max_reward": 10000}, {"id": 3, "cost": 2000, "max_reward": 50000}]}

class BoxSpinIn(BaseModel):
    box_id: int = Field(ge=1, le=3)

@app.post("/api/boxes/spin")
def spin_box(data: BoxSpinIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    box_config = BOXES_CONFIG.get(data.box_id)
    if not box_config: raise HTTPException(400, "Неверный ID бокса")
    cost = box_config["cost"]
    chances = box_config["chances"]
    with db() as conn:
        ensure_user(conn, user)
        p = conn.execute("SELECT balance FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],)).fetchone()
        if p["balance"] < cost: raise HTTPException(400, "Недостаточно ◈")
        conn.execute("UPDATE players SET balance=balance-%s WHERE telegram_id=%s", (cost, user["id"]))
        rewards = [c["reward"] for c in chances]
        probabilities = [c["chance"] for c in chances]
        result = random.choices(rewards, weights=probabilities, k=1)[0]
        if result > 0: conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (result, user["id"]))
        conn.execute("INSERT INTO box_openings (telegram_id, box_type, cost, reward) VALUES (%s, %s, %s, %s)", (user["id"], data.box_id, cost, result))
        new_balance = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()["balance"]
    return {"ok": True, "reward": result, "balance": new_balance}

# ============ ИГРА МИНЫ ============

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
        
        conn.execute("UPDATE players SET balance=balance-%s WHERE telegram_id=%s", (data.bet, user["id"]))
        
        grid = [True] * data.mines_count + [False] * (25 - data.mines_count)
        random.shuffle(grid)
        
        game_id = conn.execute("""
            INSERT INTO mines_games (telegram_id, bet, mines_count, grid_state, opened_cells, status, multiplier)
            VALUES (%s, %s, %s, %s, '{}', 'active', 1.00) RETURNING id
        """, (user["id"], data.bet, data.mines_count, Jsonb(grid))).fetchone()["id"]
        
        return {"ok": True, "game_id": game_id, "balance": p["balance"] - data.bet}

class MinesRevealIn(BaseModel):
    cell_index: int = Field(ge=0, le=24)

@app.post("/api/mines/reveal")
def mines_reveal(data: MinesRevealIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        game = conn.execute("SELECT * FROM mines_games WHERE telegram_id=%s AND status='active' FOR UPDATE", (user["id"],)).fetchone()
        if not game: raise HTTPException(400, "Нет активной игры")
        
        opened = game["opened_cells"]
        if data.cell_index in opened: raise HTTPException(400, "Эта клетка уже открыта")
        
        grid = game["grid_state"]
        is_mine = bool(grid[data.cell_index])
        
        if is_mine:
            conn.execute("UPDATE mines_games SET status='lost', ended_at=NOW() WHERE id=%s", (game["id"],))
            return {"ok": True, "is_mine": True, "cell": data.cell_index}
            
        else:
            opened.append(data.cell_index)
            new_mult = calc_mines_multiplier(game["mines_count"], len(opened))
            
            if len(opened) == 25 - game["mines_count"]:
                payout = int(game["bet"] * new_mult)
                conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (payout, user["id"]))
                conn.execute("UPDATE mines_games SET status='cashed', opened_cells=%s, multiplier=%s, payout=%s, ended_at=NOW() WHERE id=%s", (opened, new_mult, payout, game["id"]))
                b = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
                return {"ok": True, "is_mine": False, "cell": data.cell_index, "multiplier": new_mult, "auto_win": True, "payout": payout, "balance": b["balance"]}
            
            conn.execute("UPDATE mines_games SET opened_cells=%s, multiplier=%s WHERE id=%s", (opened, new_mult, game["id"]))
            return {"ok": True, "is_mine": False, "cell": data.cell_index, "multiplier": new_mult}

@app.post("/api/mines/cashout")
def mines_cashout(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        game = conn.execute("SELECT * FROM mines_games WHERE telegram_id=%s AND status='active' FOR UPDATE", (user["id"],)).fetchone()
        if not game: raise HTTPException(400, "Нет активной игры")
        
        opened = game["opened_cells"]
        if len(opened) == 0: raise HTTPException(400, "Вы не открыли ни одной клетки")
        
        new_mult = calc_mines_multiplier(game["mines_count"], len(opened))
        payout = int(game["bet"] * new_mult)
        
        conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (payout, user["id"]))
        conn.execute("UPDATE mines_games SET status='cashed', multiplier=%s, payout=%s, ended_at=NOW() WHERE id=%s", (new_mult, payout, game["id"]))
        
        b = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        return {"ok": True, "balance": b["balance"], "payout": payout, "multiplier": new_mult}

# ============ ДЕПОЗИТЫ / ВЫВОДЫ / ВЕБХУКИ ============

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
    tx_id = gen_tx_id()
    with db() as conn:
        ensure_user(conn, user)
        conn.execute("INSERT INTO deposits (telegram_id, provider, external_id, transaction_id, amount_in, currency, rate_snapshot, amount_credit, status) VALUES (%s,'stars',%s,%s,%s,'XTR',%s,%s,'pending')", (user["id"], ext_id, tx_id, data.amount_stars, STARS_TO_ORBIT, credit))
    r = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/createInvoiceLink", json={"title": f"{data.amount_stars} ⭐ → {credit} ◈", "description": "Пополнение баланса ORBIT", "payload": ext_id, "currency": "XTR", "prices": [{"label": "ORBIT", "amount": data.amount_stars}]}, timeout=10).json()
    if not r.get("ok"): raise HTTPException(502, f"Telegram invoice failed: {r.get('description', 'unknown')}")
    return {"invoice_url": r["result"], "credit": credit, "tx_id": tx_id}

@app.post("/api/deposit/crypto/invoice")
def crypto_invoice(data: CryptoIn, authorization: str | None = Header(default=None)):
    require_cryptopay()
    user = current_user(authorization)
    if data.asset not in ASSET_RATES: raise HTTPException(400, "Unsupported asset")
    rate = ASSET_RATES[data.asset]
    credit = int(data.amount * rate)
    if credit < MIN_CRYPTO_ORBIT or credit > MAX_CRYPTO_ORBIT: raise HTTPException(400, "Amount out of limits")
    ext_id = f"cp:{user['id']}:{secrets.token_hex(8)}"
    tx_id = gen_tx_id()
    with db() as conn:
        ensure_user(conn, user)
        conn.execute("INSERT INTO deposits (telegram_id, provider, external_id, transaction_id, amount_in, currency, rate_snapshot, amount_credit, status) VALUES (%s,'cryptopay',%s,%s,%s,%s,%s,%s,'pending')", (user["id"], ext_id, tx_id, data.amount, data.asset, rate, credit))
    r = requests.post(f"{CRYPTOPAY_API}/createInvoice", headers={"Crypto-Pay-API-Token": CRYPTOPAY_TOKEN}, json={"asset": data.asset, "amount": str(data.amount), "description": f"ORBIT +{credit} ◈", "payload": ext_id}, timeout=10).json()
    if not r.get("ok"): raise HTTPException(502, f"CryptoPay failed")
    return {"pay_url": r["result"]["bot_invoice_url"], "credit": credit, "tx_id": tx_id}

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
        tx_id = gen_tx_id()
        conn.execute("UPDATE players SET balance=balance-%s WHERE telegram_id=%s", (data.amount_orbit, user["id"]))
        wid = conn.execute("INSERT INTO withdrawals (telegram_id, transaction_id, amount_debit, amount_out, currency, address, status) VALUES (%s,%s,%s,%s,%s,%s,'pending') RETURNING id", (user["id"], tx_id, data.amount_orbit, amount_out, data.asset, data.address)).fetchone()["id"]
    
    send_admin_msg(
        f"🔔 <b>Новая заявка на вывод!</b>\nTXID: <code>{tx_id}</code>\nUser: {user['username'] or user['id']}\nСумма: {data.amount_orbit} ◈\nВыплатить: {amount_out:.6f} {data.asset}\nАдрес: <code>{data.address}</code>",
        reply_markup={
            "inline_keyboard": [[
                {"text": "✅ Оплачено", "callback_data": f"approve_{wid}"},
                {"text": "❌ Отклонить", "callback_data": f"reject_{wid}"}
            ]]
        }
    )
    
    return {"withdrawal_id": wid, "status": "pending", "tx_id": tx_id}

@app.get("/api/withdrawals")
def get_withdrawals(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        w = conn.execute("SELECT id, transaction_id, amount_debit, amount_out, currency, address, status, admin_comment, created_at FROM withdrawals WHERE telegram_id=%s ORDER BY id DESC", (user["id"],)).fetchall()
    return {"withdrawals": w}

@app.get("/api/admin/withdrawals")
def admin_withdrawals(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if user["id"] != ADMIN_ID and user["id"] not in ADMIN_IDS: raise HTTPException(403, "Admin only")
    with db() as conn:
        w = conn.execute("SELECT w.*, p.username FROM withdrawals w JOIN players p ON w.telegram_id=p.telegram_id ORDER BY w.id DESC").fetchall()
    return {"withdrawals": w}

class ApproveIn(BaseModel):
    w_id: int
    comment: str = "Paid manually"

@app.post("/api/admin/withdrawals/approve")
def admin_approve(data: ApproveIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if user["id"] != ADMIN_ID and user["id"] not in ADMIN_IDS: raise HTTPException(403)
    with db() as conn:
        conn.execute("UPDATE withdrawals SET status='paid', admin_comment=%s, completed_at=NOW() WHERE id=%s", (data.comment, data.w_id))
    return {"ok": True}

@app.post("/api/admin/withdrawals/reject")
def admin_reject(data: ApproveIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    if user["id"] != ADMIN_ID and user["id"] not in ADMIN_IDS: raise HTTPException(403)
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
    
    cq = update.get("callback_query")
    if cq:
        user_id = cq["from"]["id"]
        if user_id != ADMIN_ID and user_id not in ADMIN_IDS:
            requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/answerCallbackQuery", json={"callback_query_id": cq["id"], "text": "Нет прав"})
            return {"ok": True}
            
        data = cq["data"]
        action, wid = data.split("_")
        wid = int(wid)
        
        requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/answerCallbackQuery", json={"callback_query_id": cq["id"]})
        
        with db() as conn:
            w = conn.execute("SELECT * FROM withdrawals WHERE id=%s FOR UPDATE", (wid,)).fetchone()
            if not w or w["status"] != 'pending':
                return {"ok": True}
                
            if action == "approve":
                conn.execute("UPDATE withdrawals SET status='paid', completed_at=NOW() WHERE id=%s", (wid,))
                send_user_msg(w["telegram_id"], f"✅ Ваша заявка на вывод {w['amount_debit']} ◈ (TXID: {w['transaction_id']}) одобрена и выплачена!")
                new_text = f"✅ <b>ВЫПЛАЧЕНО</b>\nTXID: {w['transaction_id']}\nUser: {w['telegram_id']}\nСумма: {w['amount_debit']} ◈"
            else:
                conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (w["amount_debit"], w["telegram_id"]))
                conn.execute("UPDATE withdrawals SET status='rejected', completed_at=NOW() WHERE id=%s", (wid,))
                send_user_msg(w["telegram_id"], f"❌ Ваша заявка на вывод {w['amount_debit']} ◈ (TXID: {w['transaction_id']}) отклонена. Средства возвращены на баланс.")
                new_text = f"❌ <b>ОТКЛОНЕНО</b>\nTXID: {w['transaction_id']}\nUser: {w['telegram_id']}\nСумма: {w['amount_debit']} ◈"
                
        try:
            requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/editMessageText", json={
                "chat_id": cq["message"]["chat"]["id"],
                "message_id": cq["message"]["message_id"],
                "text": new_text,
                "parse_mode": "HTML"
            })
        except: pass
        return {"ok": True}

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
            send_user_msg(chat_id, "Привет! Это SOLANA. Открывай мини-апп и играй 🚀\n\nПолезные команды:\n/deposit — как пополнить\n/withdraw_status — статус вывода\n/support — связь с админом")
            
        # КОМАНДЫ ДЛЯ ИГРОКОВ
        elif text == "/deposit":
            send_user_msg(chat_id, "💳 <b>Как пополнить баланс:</b>\n1. Зайди в приложение\n2. Нажми кнопку «Пополнить»\n3. Выбери Stars или Крипту\n\nЕсли оплата прошла, а баланс не изменился, напиши:\n/deposit_help <номер_транзакции>")
            
        elif text.startswith("/deposit_help"):
            parts = text.split()
            tx_id = parts[1] if len(parts) > 1 else "Не указан"
            send_admin_msg(f"⚠️ <b>Проблема с депозитом!</b>\nUser: <code>{user_id}</code>\nTXID: <code>{tx_id}</code>\nПроверь в базе.")
            send_user_msg(chat_id, "✅ Запрос передан админу. Ожидайте ответа.")
            
        elif text == "/withdraw_status":
            with db() as conn:
                w_list = conn.execute("SELECT transaction_id, amount_debit, status, created_at FROM withdrawals WHERE telegram_id=%s ORDER BY id DESC LIMIT 3", (user_id,)).fetchall()
            
            if not w_list:
                send_user_msg(chat_id, "📭 У вас нет заявок на вывод.")
            else:
                msg_text = "📊 <b>Последние заявки:</b>\n\n"
                for w in w_list:
                    status_emoji = "⏳" if w['status']=='pending' else "✅" if w['status']=='paid' else "❌"
                    msg_text += f"{status_emoji} <code>{w['transaction_id']}</code> — {w['amount_debit']} ◈\n"
                send_user_msg(chat_id, msg_text + "\nЕсли заявка висит долго, напиши:\n/withdraw_help <номер_транзакции>")

        elif text.startswith("/withdraw_help"):
            parts = text.split()
            tx_id = parts[1] if len(parts) > 1 else "Не указан"
            send_admin_msg(f"⚠️ <b>Проблема с выводом!</b>\nUser: <code>{user_id}</code>\nTXID: <code>{tx_id}</code>\nПроверь статус.")
            send_user_msg(chat_id, "✅ Запрос передан админу. Ожидайте ответа.")

        elif text == "/support":
            admin_username = "@admin" 
            send_user_msg(chat_id, f"🛠 По всем вопросам пиши: {admin_username}")

        elif text.startswith("/report"):
            parts = text.split(maxsplit=1)
            if len(parts) < 2:
                send_user_msg(chat_id, "❌ Напиши текст проблемы: <code>/report У меня не работает кнопка</code>")
            else:
                report_text = parts[1]
                send_admin_msg(f"📩 <b>Репорт от игрока!</b>\nUser: <code>{user_id}</code>\nТекст: {report_text}")
                send_user_msg(chat_id, "✅ Твой репорт отправлен админу.")

        # КОМАНДЫ ДЛЯ АДМИНА
        elif text == "/check":
            if user_id != ADMIN_ID and user_id not in ADMIN_IDS:
                send_user_msg(chat_id, "⛔ У тебя нет прав для этой команды.")
                return {"ok": True}
            
            msg_parts = ["⚙️ <b>ДИАГНОСТИКА СИСТЕМЫ</b>\n"]
            if ADMIN_ID == 0 and not ADMIN_IDS:
                msg_parts.append("❌ <b>ADMIN_ID:</b> Не задан.")
            else:
                actual_admin = ADMIN_IDS[0] if ADMIN_IDS else ADMIN_ID
                msg_parts.append(f"✅ <b>ADMIN_ID:</b> Настроен ({actual_admin}). Твой ID: {user_id}.")
            try:
                with db() as conn:
                    conn.execute("SELECT 1")
                msg_parts.append("✅ <b>База данных:</b> Подключена.")
            except Exception as e:
                msg_parts.append(f"❌ <b>База данных:</b> Ошибка! ({e})")
            try:
                r = requests.get(f"https://api.telegram.org/bot{BOT_TOKEN}/getWebhookInfo", timeout=5).json()
                if r.get("ok"):
                    url = r["result"].get("url")
                    if url: msg_parts.append("✅ <b>Webhook:</b> Установлен.")
                    else: msg_parts.append("❌ <b>Webhook:</b> Не установлен!")
            except:
                msg_parts.append("⚠️ <b>Webhook:</b> Ошибка проверки.")
            if not CRYPTOPAY_TOKEN: msg_parts.append("⚠️ <b>CryptoPay:</b> Токен не задан.")
            else: msg_parts.append("✅ <b>CryptoPay:</b> Токен задан.")

            msg_parts.append("\n📜 <b>СТАТУС КОМАНД:</b>")
            if TG_WEBHOOK_SECRET and r.get("ok") and r["result"].get("url"):
                 msg_parts.append("✅ /start — работает (Webhook активен)")
            else:
                 msg_parts.append("❌ /start — Webhook не активен!")
            try:
                with db() as conn:
                    conn.execute("SELECT id FROM withdrawals LIMIT 1")
                msg_parts.append("✅ /withdrawals — работает (База доступна)")
            except Exception:
                msg_parts.append("❌ /withdrawals — ошибка БД")
            try:
                with db() as conn:
                    conn.execute("SELECT telegram_id FROM players LIMIT 1")
                msg_parts.append("✅ /add и /set — работают (База доступна)")
            except Exception:
                msg_parts.append("❌ /add и /set — ошибка БД")
            msg_parts.append("✅ /check — работает")

            msg_parts.append("\n🔔 <b>Тест уведомления:</b>")
            try:
                res = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json={"chat_id": ADMIN_ID or user_id, "text": "🔔 Тест", "parse_mode": "HTML"}, timeout=5)
                if res.ok: msg_parts.append("✅ Тестовое уведомление отправлено.")
                else: msg_parts.append(f"❌ Ошибка: {res.text}")
            except Exception as e: msg_parts.append(f"❌ Ошибка: {e}")
            try:
                with db() as conn:
                    pending = conn.execute("SELECT COUNT(*) as c FROM withdrawals WHERE status='pending'").fetchone()["c"]
                msg_parts.append(f"\n⏳ <b>Заявок в ожидании:</b> {pending}")
            except: pass
            send_user_msg(chat_id, "\n".join(msg_parts))
            return {"ok": True}
            
        elif text in ("/withdrawals", "/requests"):
            if user_id != ADMIN_ID and user_id not in ADMIN_IDS:
                send_user_msg(chat_id, "⛔ У тебя нет прав для этой команды.")
                return {"ok": True}
            
            try:
                with db() as conn:
                    pending = conn.execute("SELECT * FROM withdrawals WHERE status='pending' ORDER BY id ASC LIMIT 10").fetchall()
                    
                if not pending:
                    send_user_msg(chat_id, "📭 Нет активных заявок на вывод.")
                    return {"ok": True}
                    
                for w in pending:
                    text_msg = f"🔔 <b>Заявка на вывод</b>\nTXID: <code>{w['transaction_id']}</code>\nUser: <code>{w['telegram_id']}</code>\nСумма: {w['amount_debit']} ◈\nВыплатить: {float(w['amount_out']):.6f} {w['currency']}\nАдрес: <code>{w['address']}</code>"
                    reply_markup = {
                        "inline_keyboard": [[
                            {"text": "✅ Оплачено", "callback_data": f"approve_{w['id']}"},
                            {"text": "❌ Отклонить", "callback_data": f"reject_{w['id']}"}
                        ]]
                    }
                    payload = {
                        "chat_id": chat_id,
                        "text": text_msg,
                        "parse_mode": "HTML",
                        "reply_markup": reply_markup
                    }
                    res = requests.post(f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage", json=payload, timeout=5)
                    if not res.ok:
                        send_user_msg(chat_id, f"❌ Ошибка Telegram: {res.text}")
                    time.sleep(0.3)
            except Exception as e:
                send_user_msg(chat_id, f"❌ Ошибка Python: {e}")
                
            return {"ok": True}

        elif text.startswith("/add ") or text.startswith("/set "):
            if user_id != ADMIN_ID and user_id not in ADMIN_IDS:
                send_user_msg(chat_id, "⛔ У тебя нет прав для этой команды.")
                return {"ok": True}
            
            parts = text.split()
            cmd = parts[0]
            target_id = user_id
            amount = 0
            
            if len(parts) == 2 and parts[1].lstrip("-").isdigit():
                amount = int(parts[1])
            elif len(parts) == 3 and parts[1].isdigit() and parts[2].lstrip("-").isdigit():
                target_id = int(parts[1])
                amount = int(parts[2])
            else:
                send_user_msg(chat_id, "❌ Неверный формат. Пример: <code>/set 5000</code> или <code>/set 7436871613 5000</code>")
                return {"ok": True}

            with db() as conn:
                if target_id != user_id:
                    target_player = conn.execute("SELECT telegram_id FROM players WHERE telegram_id=%s", (target_id,)).fetchone()
                    if not target_player:
                        send_user_msg(chat_id, f"❌ Пользователь с ID <code>{target_id}</code> не найден.")
                        return {"ok": True}
                
                ensure_user(conn, {"id": user_id, "username": msg["from"].get("username"), "first_name": msg["from"].get("first_name", "")})
                conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (amount, target_id))
                new_bal = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (target_id,)).fetchone()["balance"]
            
            msg_text = f"✅ Начислено <b>{amount} ◈</b> пользователю <code>{target_id}</code>." if target_id != user_id else f"✅ Начислено <b>{amount} ◈</b> на твой баланс."
            send_user_msg(chat_id, f"{msg_text}\nНовый баланс: <b>{new_bal} ◈</b>")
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
