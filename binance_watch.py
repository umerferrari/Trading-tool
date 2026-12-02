"""Binance USD-M public research monitor; no order endpoints or exchange secrets."""
import asyncio
import json
import logging
import os
from pathlib import Path
import re
import sqlite3
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from binance_structure import Candle, candidate
from binance_market_gate import market_gate

REST="https://fapi.binance.com/fapi/v1"
WS="wss://fstream.binance.com/market/stream?streams="
SYMBOLS=("BTCUSDT","ETHUSDT","SOLUSDT","XRPUSDT","HYPEUSDT","ZECUSDT")
STEPS={"15m":900000,"1h":3600000}
LOG=logging.getLogger("binance-watch")

def now_ms(): return time.time_ns()//1_000_000

def request(url, data=None):
    payload=None if data is None else json.dumps(data).encode()
    req=Request(url,data=payload,headers={"Content-Type":"application/json","User-Agent":"FerrariQuantWatch/0.1"})
    with urlopen(req,timeout=10) as response:
        raw=response.read(2_000_001)
        if len(raw)>2_000_000: raise ValueError("response too large")
        return json.loads(raw)

def history(symbol, interval, cutoff):
    if symbol not in SYMBOLS or interval not in STEPS: raise ValueError("unknown market")
    step=STEPS[interval]
    end=cutoff//step*step
    rows=request(REST+"/klines?"+urlencode({"symbol":symbol,"interval":interval,"endTime":end-1,"limit":100}))
    if not isinstance(rows,list) or len(rows)!=100: raise ValueError("incomplete REST history")
    out=[]
    for row in rows:
        if not isinstance(row,list) or len(row)<7 or type(row[0]) is not int or row[6]!=row[0]+step-1:
            raise ValueError("invalid kline")
        out.append(Candle(row[0],*map(float,row[1:6])))
    return out

def market_snapshot(symbol):
    query="?"+urlencode({"symbol":symbol})
    info=request(REST+"/exchangeInfo")
    meta=next(x for x in info["symbols"] if x["symbol"]==symbol)
    book=request(REST+"/ticker/bookTicker"+query)
    mark=request(REST+"/premiumIndex"+query)
    oi=request(REST+"/openInterest"+query)
    return meta,book,mark,oi

def closed_event(raw, now):
    obj=json.loads(raw)
    d=obj.get("data",{})
    k=d.get("k",{})
    if d.get("e")!="kline" or k.get("x") is not True or k.get("i")!="15m": return None
    symbol=k.get("s")
    if symbol not in SYMBOLS or d.get("s")!=symbol: return None
    t=k.get("t"); end=k.get("T"); event=d.get("E")
    if any(type(v) is not int for v in (t,end,event)) or t%900000 or end!=t+899999: return None
    if not 0<=now-(end+1)<=90000 or not end<=event<=now+5000: return None
    return symbol,end+1

class Journal:
    def __init__(self,path):
        self.db=sqlite3.connect(path,timeout=10)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=FULL")
        self.db.execute("CREATE TABLE IF NOT EXISTS alerts (symbol TEXT, closed INTEGER, payload TEXT NOT NULL, delivery TEXT NOT NULL, PRIMARY KEY(symbol,closed))")
        self.db.commit()
    def reserve(self,symbol,closed,payload):
        with self.db:
            cur=self.db.execute("INSERT OR IGNORE INTO alerts VALUES(?,?,?,?)",(symbol,closed,json.dumps(payload,allow_nan=False),"reserved"))
            return cur.rowcount==1
    def state(self,symbol,closed,state):
        with self.db: self.db.execute("UPDATE alerts SET delivery=? WHERE symbol=? AND closed=?",(state,symbol,closed))

def message(symbol,p):
    g=p["market_gate"]
    from datetime import datetime, timezone, timedelta
    ts=datetime.fromtimestamp(p["closed_at"]/1000,timezone(timedelta(hours=5))).isoformat(timespec="minutes")
    return (f"PAPER WATCHLIST — GREEN NAHI\n{symbol} {p['side']} | {ts} PKT\n"
            f"Entry reference: {g['entry']} | SL: {g['stop']}\n"
            f"TP1/2/3: {', '.join(g['targets'])}\n"
            f"Quantity: {g['quantity']} | Notional: {float(g['notional']):.2f} USDT\n"
            f"Planned risk: {float(g['planned_risk']):.2f} USDT | Max assumed leverage: 2x\n"
            f"Net TP estimates: {', '.join(format(float(x),'.2f') for x in g['net_targets'])} USDT\n"
            f"Volume ratio: {p['fast']['volume_ratio']:.2f} | Funding: {g['funding_rate']}\n"
            "A+ probability verify nahi hui. Costs assumed hain; realized loss guarantee nahi.")

def send(token,chat,body):
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+",token) or not re.fullmatch(r"-?[0-9]+",chat):
        raise ValueError("invalid local Telegram configuration")
    url="https://api.telegram.org/bot"+token+"/sendMessage"
    for attempt in range(2):
        try:
            result=request(url,{"chat_id":chat,"text":body,"allow_paid_broadcast":False})
            return "sent" if result.get("ok") is True else "rejected"
        except HTTPError as exc:
            if exc.code!=429 or attempt: return "rejected" if 400<=exc.code<500 else "unknown"
            try: delay=int(json.loads(exc.read(8192))["parameters"]["retry_after"])
            except (ValueError,KeyError,TypeError): return "rejected"
            if not 1<=delay<=30:return "rejected"
            time.sleep(delay)
        except Exception:
            # A timeout can mean the message was delivered. Never blindly resend.
            return "unknown"
    return "rejected"

async def evaluate_event(journal,token,chat,event,research_alerts):
    symbol,closed=event
    if not 0<=now_ms()-closed<=90000:return
    fast,slow=await asyncio.gather(asyncio.to_thread(history,symbol,"15m",closed),asyncio.to_thread(history,symbol,"1h",closed))
    if not 0<=now_ms()-closed<=90000:return
    p=candidate(fast,slow,closed)
    if not p:return
    snapshot=await asyncio.to_thread(market_snapshot,symbol)
    observed=now_ms()
    if not 0<=observed-closed<=90000:return
    gate=market_gate(p,*snapshot,observed)
    if not gate["eligible"]:
        LOG.info("risk gate blocked %s: %s",symbol,gate["reason"])
        return
    p["market_gate"]=gate
    if not journal.reserve(symbol,closed,p):return
    LOG.info("watchlist %s at %s",symbol,closed)
    # Failed baseline: retain candidates locally by default. Explicit research
    # opt-in never changes their grade or authorizes trading.
    state="local-only"
    if token and research_alerts:
        if 0<=now_ms()-closed<=90000:
            state=await asyncio.to_thread(send,token,chat,message(symbol,p))
        else:
            state="expired"
    journal.state(symbol,closed,state)
    LOG.info("delivery %s %s",symbol,state)

async def run(journal,token,chat,research_alerts=False):
    from websockets.asyncio.client import connect
    streams="/".join(s.lower()+"@kline_15m" for s in SYMBOLS)
    delay=1
    queue=asyncio.Queue(maxsize=2*len(SYMBOLS))
    # One worker keeps SQLite access serialized while the reader stays responsive.
    # Bounded queue and freshness gates intentionally discard overload, not invent data.
    async def worker():
        while True:
            event=await queue.get()
            try:
                await evaluate_event(journal,token,chat,event,research_alerts)
            except Exception as exc:
                LOG.warning("event rejected: %s",type(exc).__name__)
            finally:
                queue.task_done()
    task=asyncio.create_task(worker())
    try:
        while True:
            try:
                async with connect(WS+streams,open_timeout=15,close_timeout=5,ping_interval=20,ping_timeout=20,max_size=65536,max_queue=64) as ws:
                    while True:
                        raw=await asyncio.wait_for(ws.recv(),timeout=45)
                        delay=1
                        try:
                            event=closed_event(raw,now_ms())
                            if event is not None:
                                queue.put_nowait(event)
                        except asyncio.QueueFull:
                            LOG.warning("watch queue full; candidate dropped")
                        except (ValueError,TypeError,AttributeError):
                            LOG.warning("malformed stream event rejected")
            except Exception as exc:
                LOG.warning("stream disconnected: %s; retry in %ss",type(exc).__name__,delay)
                await asyncio.sleep(delay)
                delay=min(delay*2,60)
    finally:
        task.cancel()
        await asyncio.gather(task,return_exceptions=True)

def main():
    os.umask(0o077)
    logging.basicConfig(level=logging.INFO,format="%(asctime)s %(levelname)s %(message)s")
    token=os.getenv("TELEGRAM_BOT_TOKEN","");chat=os.getenv("TELEGRAM_CHAT_ID","")
    if bool(token)!=bool(chat):raise SystemExit("Set both Telegram variables or neither")
    if token and (not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+",token) or not re.fullmatch(r"-?[0-9]+",chat)):
        raise SystemExit("Invalid Telegram configuration")
    root=Path("data/binance-watch");root.mkdir(parents=True,exist_ok=True)
    journal=Journal(root/"alerts.sqlite3")
    research_alerts=os.getenv("BINANCE_RESEARCH_ALERTS", "0")=="1"
    try: asyncio.run(run(journal,token,chat,research_alerts))
    except KeyboardInterrupt: pass
    finally: journal.db.close()

if __name__=="__main__":main()
