import os, hmac, hashlib, json, math, secrets, time
from urllib.parse import parse_qsl
from datetime import datetime, timezone, timedelta
from fastapi import FastAPI, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import psycopg
from psycopg.rows import dict_row

BOT_TOKEN = os.environ["BOT_TOKEN"]
DATABASE_URL = os.environ["DATABASE_URL"]
START_BALANCE = 1000
COOLDOWN_SECONDS = 15
MIN_BET = 10
MAX_INITDATA_AGE = 86400

app = FastAPI(title="ORBIT API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Replace with your published Mini App URL before production.
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row)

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
        raise HTTPException(401, "Telegram session expired; reopen the app")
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

def now():
    return datetime.now(timezone.utc)

def ensure_user(conn, user):
    conn.execute("""
      INSERT INTO players (telegram_id, username, first_name, balance)
      VALUES (%s, %s, %s, %s)
      ON CONFLICT (telegram_id) DO UPDATE SET
        username=EXCLUDED.username, first_name=EXCLUDED.first_name
    """, (user["id"], user["username"], user["first_name"], START_BALANCE))

def settle_expired(conn, uid):
    row = conn.execute("""
      SELECT * FROM game_rounds
      WHERE telegram_id=%s AND status IN ('waiting','running')
      ORDER BY id DESC LIMIT 1 FOR UPDATE
    """, (uid,)).fetchone()
    if not row:
        return
    t = now()
    if row["status"] == "waiting" and t >= row["starts_at"]:
        row = conn.execute("""
          UPDATE game_rounds SET status='running'
          WHERE id=%s RETURNING *
        """, (row["id"],)).fetchone()
    if row["status"] == "running":
        elapsed = max(0, (t-row["starts_at"]).total_seconds())
        multiplier = 1 + elapsed*.22 + (elapsed**1.35)*.08
        if row["auto_cashout"] and multiplier >= float(row["auto_cashout"]) and multiplier < float(row["crash_at"]):
            payout = int(row["bet"] * float(row["auto_cashout"]))
            conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s", (payout, uid))
            conn.execute("""UPDATE game_rounds SET status='cashed', cashout_multiplier=auto_cashout,
                            payout=%s, ended_at=%s WHERE id=%s""", (payout,t,row["id"]))
        elif multiplier >= float(row["crash_at"]):
            conn.execute("UPDATE game_rounds SET status='crashed', ended_at=%s WHERE id=%s", (t,row["id"]))

@app.on_event("startup")
def startup():
    with db() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS players (
          telegram_id BIGINT PRIMARY KEY, username TEXT, first_name TEXT NOT NULL DEFAULT '',
          balance BIGINT NOT NULL DEFAULT 1000, created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        CREATE TABLE IF NOT EXISTS game_rounds (
          id BIGSERIAL PRIMARY KEY, telegram_id BIGINT NOT NULL REFERENCES players(telegram_id),
          bet BIGINT NOT NULL, status TEXT NOT NULL CHECK(status IN ('waiting','running','cashed','crashed')),
          auto_cashout NUMERIC(8,2), crash_at NUMERIC(8,2) NOT NULL,
          starts_at TIMESTAMPTZ NOT NULL, ended_at TIMESTAMPTZ,
          cashout_multiplier NUMERIC(8,2), payout BIGINT NOT NULL DEFAULT 0,
          created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );
        CREATE INDEX IF NOT EXISTS game_rounds_player_idx ON game_rounds(telegram_id, id DESC);
        """)

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/api/me")
def me(authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        settle_expired(conn, user["id"])
        player = conn.execute("SELECT balance, username, first_name FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        rounds = conn.execute("""SELECT id, bet, status, auto_cashout, cashout_multiplier, payout, crash_at, created_at
                                 FROM game_rounds WHERE telegram_id=%s ORDER BY id DESC LIMIT 20""", (user["id"],)).fetchall()
    return {"telegram_id": user["id"], "balance": player["balance"], "username": player["username"],
            "first_name": player["first_name"], "history": rounds}

class BetIn(BaseModel):
    amount: int = Field(ge=MIN_BET, le=1_000_000)
    auto_cashout: float | None = Field(default=None, ge=1.01, le=1000)

@app.post("/api/bet")
def place_bet(data: BetIn, authorization: str | None = Header(default=None)):
    user = current_user(authorization)
    with db() as conn:
        ensure_user(conn, user)
        settle_expired(conn, user["id"])
        conn.execute("SELECT telegram_id FROM players WHERE telegram_id=%s FOR UPDATE", (user["id"],))
        active = conn.execute("""SELECT id FROM game_rounds WHERE telegram_id=%s
                                 AND status IN ('waiting','running') LIMIT 1""", (user["id"],)).fetchone()
        if active:
            raise HTTPException(409, "You already have an active round")
        player = conn.execute("SELECT balance FROM players WHERE telegram_id=%s", (user["id"],)).fetchone()
        if data.amount > player["balance"]:
            raise HTTPException(400, "Insufficient balance")
        t=now()
        starts=t+timedelta(seconds=COOLDOWN_SECONDS)
        crash=round(1.12+secrets.randbelow(4800)/1000,2)
        conn.execute("UPDATE players SET balance=balance-%s WHERE telegram_id=%s", (data.amount,user["id"]))
        roundrow=conn.execute("""INSERT INTO game_rounds
          (telegram_id,bet,status,auto_cashout,crash_at,starts_at)
          VALUES (%s,%s,'waiting',%s,%s,%s) RETURNING id, status, starts_at""",
          (user["id"],data.amount,data.auto_cashout,crash,starts)).fetchone()
        balance=conn.execute("SELECT balance FROM players WHERE telegram_id=%s",(user["id"],)).fetchone()["balance"]
    return {"round_id":roundrow["id"],"status":roundrow["status"],"starts_at":roundrow["starts_at"],"balance":balance}

@app.get("/api/state")
def state(authorization: str | None = Header(default=None)):
    user=current_user(authorization)
    with db() as conn:
        ensure_user(conn,user)
        settle_expired(conn,user["id"])
        player=conn.execute("SELECT balance FROM players WHERE telegram_id=%s",(user["id"],)).fetchone()
        r=conn.execute("""SELECT * FROM game_rounds WHERE telegram_id=%s ORDER BY id DESC LIMIT 1""",(user["id"],)).fetchone()
    if not r:
        return {"balance":player["balance"],"round":None}
    t=now()
    phase=r["status"]
    multiplier=1.0
    if phase=="waiting":
        remaining=max(0,(r["starts_at"]-t).total_seconds())
    elif phase=="running":
        remaining=0
        elapsed=max(0,(t-r["starts_at"]).total_seconds())
        multiplier=round(1+elapsed*.22+(elapsed**1.35)*.08,2)
    else:
        remaining=max(0,COOLDOWN_SECONDS-(t-r["ended_at"]).total_seconds()) if r["ended_at"] else 0
    return {"balance":player["balance"],"round":{"id":r["id"],"bet":r["bet"],"status":phase,
      "multiplier":multiplier,"auto_cashout":float(r["auto_cashout"]) if r["auto_cashout"] else None,
      "crash_at":float(r["crash_at"]) if phase in ("crashed","cashed") else None,
      "payout":r["payout"],"remaining":remaining}}

@app.post("/api/cashout")
def cashout(authorization: str | None = Header(default=None)):
    user=current_user(authorization)
    with db() as conn:
        ensure_user(conn,user)
        settle_expired(conn,user["id"])
        conn.execute("SELECT telegram_id FROM players WHERE telegram_id=%s FOR UPDATE",(user["id"],))
        r=conn.execute("""SELECT * FROM game_rounds WHERE telegram_id=%s AND status='running'
                          ORDER BY id DESC LIMIT 1 FOR UPDATE""",(user["id"],)).fetchone()
        if not r:
            raise HTTPException(409,"No running round")
        elapsed=max(0,(now()-r["starts_at"]).total_seconds())
        mult=1+elapsed*.22+(elapsed**1.35)*.08
        if mult>=float(r["crash_at"]):
            conn.execute("UPDATE game_rounds SET status='crashed',ended_at=%s WHERE id=%s",(now(),r["id"]))
            raise HTTPException(409,"Rocket already crashed")
        if r["auto_cashout"] and mult>=float(r["auto_cashout"]):
            target=float(r["auto_cashout"])
        else:
            target=math.floor(mult*100)/100
        payout=int(r["bet"]*target)
        conn.execute("UPDATE players SET balance=balance+%s WHERE telegram_id=%s",(payout,user["id"]))
        conn.execute("""UPDATE game_rounds SET status='cashed',cashout_multiplier=%s,payout=%s,ended_at=%s
                        WHERE id=%s""",(target,payout,now(),r["id"]))
        balance=conn.execute("SELECT balance FROM players WHERE telegram_id=%s",(user["id"],)).fetchone()["balance"]
    return {"balance":balance,"payout":payout,"multiplier":target}
