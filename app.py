import os, sqlite3, json, logging
from datetime import datetime, timezone
import requests
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("crypto-radar")
app = FastAPI(title="Crypto Radar")
DB_PATH = os.getenv("DB_PATH", "/data/radar.db")

def connect_db():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.execute("""CREATE TABLE IF NOT EXISTS snapshots(
      id INTEGER PRIMARY KEY, ts TEXT, venue TEXT, pair TEXT, last REAL,
      change_24h REAL, quote_volume REAL, raw TEXT)""")
    c.commit()
    return c

def num(x):
    try: return float(x)
    except (TypeError, ValueError): return None

def gate_scan():
    h = {"User-Agent":"crypto-radar/0.1"}
    p = requests.get("https://api.gateio.ws/api/v4/spot/currency_pairs", headers=h, timeout=20)
    p.raise_for_status()
    tradable = {x.get("id") for x in p.json() if x.get("trade_status") == "tradable"}
    t = requests.get("https://api.gateio.ws/api/v4/spot/tickers", headers=h, timeout=20)
    t.raise_for_status()
    out=[]
    for x in t.json():
        if x.get("currency_pair") in tradable:
            out.append({"venue":"Gate.io","pair":x.get("currency_pair"),
              "last":num(x.get("last")),"change_24h":num(x.get("change_percentage")),
              "quote_volume":num(x.get("quote_volume")),"raw":x})
    return out

def lbank_scan():
    h={"User-Agent":"crypto-radar/0.1"}
    r=requests.get("https://api.lbkex.com/v2/ticker/24hr.do",headers=h,timeout=20)
    r.raise_for_status()
    j=r.json()
    d=j.get("data",j) if isinstance(j,dict) else j
    if isinstance(d,dict): d=d.get("ticker",d.get("list",[]))
    if not isinstance(d,list): raise ValueError("Unexpected LBank response format")
    out=[]
    for x in d:
        if not isinstance(x,dict): continue
        pair=x.get("symbol") or x.get("symbolName") or x.get("pair")
        if pair:
            ticker=x.get("ticker") if isinstance(x.get("ticker"),dict) else {}
            out.append({"venue":"LBank","pair":pair,
              "last":num(ticker.get("latest",x.get("latest"))),
              "change_24h":num(x.get("change",x.get("changeRate"))),
              "quote_volume":num(x.get("turnover",x.get("amount"))),"raw":x})
    if not out: raise ValueError("No parseable LBank ticker rows; verify API response")
    return out

@app.get("/", response_class=HTMLResponse)
def home():
    return """<h1>Crypto Radar</h1><p>Starter service. Test <a href='/health'>health</a>,
    <a href='/scan'>scan</a>, <a href='/status'>status</a>, <a href='/docs'>API docs</a>.</p>"""

@app.get("/health")
def health():
    return {"ok":True,"utc":datetime.now(timezone.utc).isoformat()}

@app.get("/scan")
def scan():
    result={"started_utc":datetime.now(timezone.utc).isoformat(),"venues":{}}
    rows=[]
    for name,fn in [("Gate.io",gate_scan),("LBank",lbank_scan)]:
        try:
            got=fn(); rows.extend(got)
            result["venues"][name]={"ok":True,"rows":len(got)}
        except Exception as e:
            log.exception("%s scan failed",name)
            result["venues"][name]={"ok":False,"error":str(e)}
    if rows:
        ts=datetime.now(timezone.utc).isoformat()
        with connect_db() as c:
            c.executemany("INSERT INTO snapshots(ts,venue,pair,last,change_24h,quote_volume,raw) VALUES(?,?,?,?,?,?,?)",
             [(ts,x["venue"],x["pair"],x["last"],x["change_24h"],x["quote_volume"],json.dumps(x["raw"])) for x in rows])
        result["saved_at_utc"]=ts
    result["total_rows_saved"]=len(rows)
    return result

@app.get("/status")
def status():
    with connect_db() as c:
        n=c.execute("SELECT COUNT(*) FROM snapshots").fetchone()[0]
        latest=c.execute("SELECT MAX(ts) FROM snapshots").fetchone()[0]
        venues=c.execute("SELECT venue,COUNT(*) FROM snapshots GROUP BY venue").fetchall()
    return {"snapshot_rows":n,"latest_snapshot_utc":latest,"rows_by_venue":dict(venues)}

@app.get("/recent")
def recent(limit:int=50):
    limit=max(1,min(limit,500))
    with connect_db() as c:
        rows=c.execute("SELECT ts,venue,pair,last,change_24h,quote_volume FROM snapshots ORDER BY id DESC LIMIT ?",(limit,)).fetchall()
    return [{"ts":r[0],"venue":r[1],"pair":r[2],"last":r[3],"change_24h":r[4],"quote_volume":r[5]} for r in rows]

@app.on_event("startup")
def startup():
    connect_db().close()
