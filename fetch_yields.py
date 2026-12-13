#!/usr/bin/env python3
"""Nightly 2-year government bond yields for the BestOfTheBest bot.

Downloads each country's official daily 2-year yield, merges it into history.csv
(kept forever) and writes yields.csv (last 400 days) that the bot reads.
Sources (all official, free):
  USD  FRED DGS2                      EUR  ECB euro-area AAA 2y spot (YC)
  GBP  Bank of England 2y nominal spot (current-month file; history accumulates)
  JPY  Japan Ministry of Finance JGB 2y      CHF  SNB Confederation 2y (rendoblid)
  CAD  Bank of Canada 2y benchmark            AUD  RBA F2 2y
A source that fails just keeps its previous values; the bot treats data older
than 7 days as "no view" and trades normally.
"""
import csv, io, sys, zipfile, datetime as dt, urllib.request

UA = {"User-Agent": "Mozilla/5.0 (botb-yields)"}
CUR = ["USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD"]

def get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()

def num(x):
    try:
        x = str(x).strip().strip('"')
        return float(x) if x not in ("", ".", "-") else None
    except ValueError:
        return None

def usd(start):
    out = {}
    for row in csv.reader(io.StringIO(get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2&cosd={start}").decode())):
        if len(row) >= 2 and row[0][:2] in ("19", "20") and num(row[1]) is not None:
            out[row[0]] = num(row[1])
    return out

def eur(start):
    t = get(f"https://data-api.ecb.europa.eu/service/data/YC/B.U2.EUR.4F.G_N_A.SV_C_YM.SR_2Y?format=csvdata&detail=dataonly&startPeriod={start}").decode()
    r = list(csv.reader(io.StringIO(t))); h = r[0]; di, vi = h.index("TIME_PERIOD"), h.index("OBS_VALUE")
    return {x[di]: num(x[vi]) for x in r[1:] if len(x) > vi and num(x[vi]) is not None}

def cad(start):
    t = get(f"https://www.bankofcanada.ca/valet/observations/BD.CDN.2YR.DQ.YLD/csv?start_date={start}").decode("utf-8-sig")
    t = t.split('"OBSERVATIONS"')[1]
    return {x[0]: num(x[1]) for x in csv.reader(io.StringIO(t)) if len(x) >= 2 and x[0][:2] == "20" and num(x[1]) is not None}

def aud(start):
    t = get("https://www.rba.gov.au/statistics/tables/csv/f2-data.csv").decode("utf-8-sig", "replace")
    out = {}
    for x in csv.reader(io.StringIO(t)):
        if len(x) >= 2 and num(x[1]) is not None:
            try: d = dt.datetime.strptime(x[0].strip(), "%d-%b-%Y").date().isoformat()
            except ValueError: continue
            if d >= start: out[d] = num(x[1])
    return out

def jpy(start):
    out = {}
    for u in ("https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/historical/jgbcme_all.csv",
              "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/jgbcme.csv"):
        rows = list(csv.reader(io.StringIO(get(u).decode("cp932", "replace"))))
        hdr = next(r for r in rows if r and r[0].strip() == "Date"); i2 = hdr.index("2Y")
        for x in rows:
            if len(x) > i2 and num(x[i2]) is not None:
                try: d = dt.datetime.strptime(x[0].strip(), "%Y/%m/%d").date().isoformat()
                except ValueError: continue
                if d >= start: out[d] = num(x[i2])
    return out

def gbp(start):
    import openpyxl
    z = zipfile.ZipFile(io.BytesIO(get("https://www.bankofengland.co.uk/-/media/boe/files/statistics/yield-curves/latest-yield-curve-data.zip", 120)))
    name = next(n for n in z.namelist() if "Nominal daily" in n)
    ws = openpyxl.load_workbook(io.BytesIO(z.read(name)), read_only=True, data_only=True)["4. spot curve"]
    rows = list(ws.iter_rows(values_only=True))
    yrs = rows[3]; col = next(i for i, v in enumerate(yrs) if isinstance(v, (int, float)) and abs(v - 2.0) < 1e-9)
    return {r[0].date().isoformat(): float(r[col]) for r in rows[5:] if isinstance(r[0], dt.datetime) and isinstance(r[col], (int, float))}

def chf(start):
    t = get("https://data.snb.ch/api/cube/rendoblid/data/csv/en").decode("utf-8-sig")
    out = {}
    for x in csv.reader(io.StringIO(t), delimiter=";"):
        if len(x) >= 3 and x[1] == "2J" and x[0] >= start and num(x[2]) is not None:
            out[x[0]] = num(x[2])
    return out

def main():
    hist = {}
    try:
        with open("history.csv") as f:
            for r in csv.DictReader(f):
                hist[r["date"]] = {c: num(r.get(c, "")) for c in CUR}
    except FileNotFoundError:
        pass
    start = (dt.date.today() - dt.timedelta(days=400)).isoformat()
    status = {}
    for c, fn in zip(CUR, (usd, eur, gbp, jpy, chf, cad, aud)):
        try:
            data = fn(start); n = 0
            for d, v in data.items():
                hist.setdefault(d, {k: None for k in CUR})[c] = v; n += 1
            status[c] = f"ok ({n} days, last {max(data) if data else '-'})"
        except Exception as e:
            status[c] = f"FAILED: {type(e).__name__}: {e}"[:200]
    dates = sorted(d for d in hist if d[:2] in ("19", "20"))
    with open("history.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date"] + CUR)
        for d in dates: w.writerow([d] + ["" if hist[d][c] is None else f"{hist[d][c]:.4f}" for c in CUR])
    cut = (dt.date.today() - dt.timedelta(days=400)).isoformat()
    with open("yields.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date"] + CUR)
        for d in dates:
            if d >= cut: w.writerow([d] + ["" if hist[d][c] is None else f"{hist[d][c]:.4f}" for c in CUR])
    with open("status.txt", "w") as f:
        f.write(f"updated {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC\n" + "".join(f"{c}: {s}\n" for c, s in status.items()))
    print(open("status.txt").read())
    return 0 if sum(s.startswith("ok") for s in status.values()) >= 4 else 1

if __name__ == "__main__":
    sys.exit(main())
