# app/main.py
import os
from fastapi import FastAPI, Request, HTTPException
import httpx
import asyncio

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
    raise RuntimeError("Missing TELEGRAM_TOKEN or TELEGRAM_CHAT_ID env vars")

TELEGRAM_API = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"

app = FastAPI()

async def send_telegram(text: str):
    async with httpx.AsyncClient(timeout=10) as client:
        payload = {"chat_id": TELEGRAM_CHAT_ID, "text": text, "parse_mode": "Markdown"}
        r = await client.post(TELEGRAM_API, json=payload)
        r.raise_for_status()

def extract_signal(payload: dict) -> str:
    # Reasonable default: look for explicit "signal" or "message" fields or text like BUY/SELL
    for key in ("signal","side","action","message","text"):
        v = payload.get(key)
        if isinstance(v, str) and v.strip().upper() in {"BUY","SELL"}:
            return v.strip().upper()
    # fallback: search values or nested fields
    text_blob = " ".join(str(v) for v in payload.values())
    if "BUY" in text_blob.upper(): return "BUY"
    if "SELL" in text_blob.upper(): return "SELL"
    return ""

@app.post("/webhook")
async def tradingview_webhook(request: Request, x_tv_secret: str = Header(default="")):
    # Auth: check header OR body key (TradingView sends body, not headers)
    body = await request.json()
    if WEBHOOK_SECRET and body.get("key") != WEBHOOK_SECRET:
        raise HTTPException(status_code=403, detail="Unauthorized")

    signal = extract_signal(body)   # from main.py — robust multi-field lookup
    if not signal:
        raise HTTPException(status_code=400, detail="No BUY/SELL signal found")
    
    symbol = body.get("symbol", "unknown")
    price  = body.get("price") or body.get("close", "?")   # TV variable fallback
    
    msg = f"📡 *{signal}* — `{symbol}`\n💰 Price: `{price}`"
    await send_telegram(msg)   # async with timeout from main.py
    return {"status": "ok", "signal": signal}


    price = body.get("price") or body.get("close")
    message = f"*{signal} signal*\nSymbol: `{symbol}`\nPrice: `{price}`\nRaw: `{body}`"
    # send to telegram asynchronously but await to handle errors
    await send_telegram(message)
    return {"status":"ok","signal":signal}
