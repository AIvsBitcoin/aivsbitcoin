"""Record the value of each pot once an hour.

Reads the buys from the data block in index.html, prices everything at the
latest market price (Coinbase first, Kraken for anything Coinbase lacks) and
appends one row to history.json:
[unix time, AI value, Bitcoin value, Viewers value, AI cost, Bitcoin cost, Viewers cost]
"""
import json, re, sys, time, urllib.request

page, out = sys.argv[1], sys.argv[2]
html = open(page, encoding="utf-8").read()
m = re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)
D = json.loads(m.group(1))
picks, viewers = D.get("picks", []), D.get("viewers", [])
if not picks and not viewers:
    print("No buys yet, nothing to record.")
    sys.exit(0)

def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "aivsbitcoin.com"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

want = {"BTC"} | {p["ticker"] for p in picks + viewers}
prices = {}
try:
    rates = get("https://api.coinbase.com/v2/exchange-rates?currency=USD")["data"]["rates"]
    for t in want:
        x = float(rates.get(t, 0) or 0)
        if x > 0:
            prices[t] = 1 / x
except Exception as e:
    print("Coinbase failed:", e)
for t in want - prices.keys():
    try:
        res = get("https://api.kraken.com/0/public/Ticker?pair=%sUSD" % ("XBT" if t == "BTC" else t)).get("result") or {}
        if res:
            prices[t] = float(next(iter(res.values()))["c"][0])
    except Exception as e:
        print("Kraken failed for", t, e)
if not prices:
    print("No prices available, skipping this hour.")
    sys.exit(0)

def pot(items):
    v = sum(x["coins"] * prices[x["ticker"]] if x["ticker"] in prices else x["spent"] for x in items)
    return round(v, 2), round(sum(x["spent"] for x in items), 2)

btc = [{"ticker": "BTC", "coins": p["btcCoins"], "spent": p["btcSpent"]} for p in picks]
(av, ac), (bv, bc), (vv, vc) = pot(picks), pot(btc), pot(viewers)
try:
    H = json.load(open(out))
except Exception:
    H = {"rows": []}
H.setdefault("rows", []).append([int(time.time()), av, bv, vv, ac, bc, vc])
json.dump(H, open(out, "w"), separators=(",", ":"))
print("Recorded", H["rows"][-1])
