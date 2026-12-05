# Add near the top
import time
RATES_CACHE = {"data": {}, "last_updated": 0}
SOLA_PER_USDT = 400 # Base rate

def fetch_dynamic_rates():
    now_ts = time.time()
    if now_ts - RATES_CACHE["last_updated"] < 600: # 10 min cache
        return RATES_CACHE["data"]

    if not CRYPTOPAY_TOKEN:
        return ASSET_RATES # Fallback to env

    try:
        r = requests.get(f"{CRYPTOPAY_API}/getExchangeRates", headers={"Crypto-Pay-API-Token": CRYPTOPAY_TOKEN}, timeout=5).json()
        if not r.get("ok"): return ASSET_RATES
        
        rates = r.get("result", [])
        # Find USDT to TON, etc.
        # CryptoBot returns list of dicts: source, target, rate
        # We want to know how many USDT is 1 TON.
        ton_usdt = next((float(x["rate"]) for x in rates if x["source"] == "TON" and x["target"] == "USDT"), None)
        trx_usdt = next((float(x["rate"]) for x in rates if x["source"] == "TRX" and x["target"] == "USDT"), None)
        
        new_rates = {"USDT": SOLA_PER_USDT}
        if ton_usdt: new_rates["TON"] = int(ton_usdt * SOLA_PER_USDT)
        else: new_rates["TON"] = ASSET_RATES.get("TON", 2200)
        
        if trx_usdt: new_rates["TRX"] = int(trx_usdt * SOLA_PER_USDT)
        else: new_rates["TRX"] = ASSET_RATES.get("TRX", 60)

        RATES_CACHE["data"] = new_rates
        RATES_CACHE["last_updated"] = now_ts
        return new_rates
    except Exception as e:
        print(f"Rates fetch error: {e}")
        return ASSET_RATES
