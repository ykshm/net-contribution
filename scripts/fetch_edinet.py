"""EDINET API(Version 2)から、有価証券報告書の項目を取得して確かめる。

使い方: EDINET_API_KEY=... python3 scripts/fetch_edinet.py

APIキーは環境変数 EDINET_API_KEY から読む。ファイルにも標準出力にも書かない。
APIキーは URL に付けて送るので、URL とエラーの文面を、そのまま保存したり表示したりしない。
最後に、保存したファイルに APIキーが入っていないことを確かめる。

取得する内容は scripts/edinet_jobs.json に書く。保存するファイル:
  data/raw/edinet/status.json   実行の結果(成功したか、失敗の理由)
  data/raw/edinet/history.json  日付ごとの、書類一覧の件数、有価証券報告書の件数、CSV がある件数
  data/raw/edinet/probe.json    会社ごとの、有価証券報告書の CSV の中の、人件費や利益に関係する項目
  data/raw/edinet/index_*.json  期間を指定して作った、有価証券報告書の一覧

書類のファイル(ZIP)は保存しない。
"""
import csv
import datetime
import io
import json
import os
import pathlib
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

BASE = "https://api.edinet-fsa.go.jp/api/v2/"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "edinet"
JOBS = ROOT / "scripts" / "edinet_jobs.json"
NOW = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
WAIT = 2.0  # 呼び出しの間隔(秒)
KEY = os.environ.get("EDINET_API_KEY", "").strip()

# 有価証券報告書: 府令コード 010(企業内容等の開示に関する内閣府令)、書類種別コード 120
ORDINANCE, DOC_TYPE = "010", "120"
# CSV の中で残す項目(要素ID に、この語のどれかを含むもの)
KEEP = re.compile(
    r"Salar|Personnel|Employee|Wage|Bonus|Labor|RetirementBenefit|Welfare|Remuneration"
    r"|OperatingIncome|OperatingProfit|OperatingRevenue|NetSales|Revenue|GrossProfit|OrdinaryIncome"
    r"|ProfitLossBeforeTax|IncomeBeforeIncomeTaxes|ProfitLoss$|NetIncome|Depreciation|Amortization"
    r"|RentExpenses|TaxesAndDues|IncomeTaxes|SellingGeneralAndAdministrativeExpenses$|CostOfSales$",
    re.I)
CURRENT = ("当期", "当期末")


def clean(s):
    """文面から APIキーを取り除く。"""
    s = str(s)
    return s.replace(KEY, "***") if KEY else s


def get(path, params):
    """API を呼ぶ。返り値は (HTTP の状態, Content-Type, 本文のバイト列)。失敗したら (状態か None, 理由, b"")。"""
    url = BASE + path + "?" + urllib.parse.urlencode({**params, "Subscription-Key": KEY})
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "net-contribution (github.com/ykshm/net-contribution)"})
            with urllib.request.urlopen(req, timeout=90) as r:
                body = r.read()
                time.sleep(WAIT)
                return r.status, r.headers.get("Content-Type", ""), body
        except urllib.error.HTTPError as e:
            reason = clean(e.read()[:300].decode("utf-8", "replace"))
            time.sleep(WAIT * (attempt + 2))
            last = (e.code, reason, b"")
            if e.code in (400, 401, 403, 404):
                return last
        except Exception as e:  # 接続の失敗など。URL を含む文面は残さない
            time.sleep(WAIT * (attempt + 2))
            last = (None, type(e).__name__, b"")
    return last


def documents(date, kind=2):
    """書類一覧 API。返り値は (応答の JSON か None, 失敗の理由か None)。"""
    status, ctype, body = get("documents.json", {"date": date, "type": kind})
    if not body:
        return None, f"HTTP {status}: {ctype}"
    try:
        j = json.loads(body.decode("utf-8"))
    except Exception:
        return None, f"HTTP {status}: JSON として読めない"
    # 認証の失敗などは、HTTP が 200 でも本文に状態が入る
    code = str(j.get("statusCode") or (j.get("metadata") or {}).get("status") or "")
    if code and code != "200":
        return None, f"状態 {code}: {clean(j.get('message') or (j.get('metadata') or {}).get('message') or '')[:200]}"
    return j, None


def is_report(d):
    return d.get("ordinanceCode") == ORDINANCE and d.get("docTypeCode") == DOC_TYPE


def probe_document(doc_id):
    """書類取得 API(type=5、CSV)。有価証券報告書の本体の CSV から、KEEP に合う当期の項目を取り出す。"""
    status, ctype, body = get(f"documents/{doc_id}", {"type": 5})
    if not body:
        return {"error": f"HTTP {status}: {ctype}"}
    if not body.startswith(b"PK"):
        try:
            j = json.loads(body.decode("utf-8"))
            return {"error": clean(json.dumps(j, ensure_ascii=False))[:300]}
        except Exception:
            return {"error": f"ZIP でも JSON でもない応答(Content-Type: {ctype})"}
    z = zipfile.ZipFile(io.BytesIO(body))
    names = z.namelist()
    out = {"zip_bytes": len(body), "files": names, "rows": 0, "header": None, "prefixes": {}, "contexts": {}, "items": []}
    for name in names:
        base = name.rsplit("/", 1)[-1]
        if not (base.lower().endswith(".csv") and base.startswith("jpcrp")):
            continue  # 監査報告書(jpaud)などは読まない
        raw = z.read(name)
        for enc in ("utf-16", "utf-8-sig", "cp932"):
            try:
                text = raw.decode(enc)
                break
            except Exception:
                text = None
        if text is None:
            out.setdefault("unreadable", []).append(base)
            continue
        rows = list(csv.reader(io.StringIO(text), delimiter="\t"))
        if not rows:
            continue
        if out["header"] is None:
            out["header"] = rows[0]
        for r in rows[1:]:
            if len(r) < 9:
                continue
            element, label, context, year, cons, period, unit_id, unit, value = r[:9]
            out["rows"] += 1
            prefix = element.split(":", 1)[0]
            out["prefixes"][prefix] = out["prefixes"].get(prefix, 0) + 1
            if year in CURRENT:
                out["contexts"][context] = out["contexts"].get(context, 0) + 1
            local = element.split(":", 1)[-1]
            if year in CURRENT and KEEP.search(local) and not local.endswith("TextBlock") and len(value) <= 40:
                out["items"].append([element, label, context, year, cons, period, unit, value])
    # 量を抑える。文脈(コンテキスト)の種類は、多いものから40個
    out["contexts"] = dict(sorted(out["contexts"].items(), key=lambda kv: -kv[1])[:40])
    out["items"] = out["items"][:1500]
    return out


def write(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def check_no_key():
    """保存したファイルに APIキーが入っていないことを確かめる。入っていたら、そのファイルを消して失敗にする。"""
    bad = []
    for p in OUT.glob("*.json"):
        if KEY and KEY in p.read_text(encoding="utf-8"):
            p.unlink()
            bad.append(p.name)
    return bad


def main():
    jobs = json.loads(JOBS.read_text(encoding="utf-8"))
    status = {"run_at": NOW, "ok": False, "steps": []}
    if not KEY:
        status["reason"] = "環境変数 EDINET_API_KEY が設定されていない(GitHub のシークレット EDINET_API_KEY が登録されていない)"
        write("status.json", status)
        print(status["reason"])
        return 1

    # 1. 認証が通るかを、1日分の書類一覧(件数だけ)で確かめる
    first = jobs["list_dates"]["to"]
    j, err = documents(first, kind=1)
    if err:
        status["reason"] = f"書類一覧 API が失敗した({first}): {err}"
        write("status.json", status)
        print(status["reason"])
        return 1
    status["steps"].append({"step": "認証", "date": first, "count": (j.get("metadata") or {}).get("resultset", {}).get("count")})

    run = jobs.get("run", [])
    if "history" in run:
        # 何年度まで遡れるか
        history = {"description": jobs["history_dates"]["note"], "fetched": NOW, "dates": []}
        for date in jobs["history_dates"]["dates"]:
            j, err = documents(date, kind=2)
            if err:
                history["dates"].append({"date": date, "error": err})
                continue
            res = j.get("results") or []
            reports = [d for d in res if is_report(d)]
            history["dates"].append({
                "date": date,
                "count": (j.get("metadata") or {}).get("resultset", {}).get("count"),
                "reports": len(reports),
                "reports_with_csv": sum(1 for d in reports if d.get("csvFlag") == "1"),
                "reports_with_xbrl": sum(1 for d in reports if d.get("xbrlFlag") == "1"),
                "reports_with_pdf": sum(1 for d in reports if d.get("pdfFlag") == "1"),
                "legal_status": sorted({str(d.get("legalStatus")) for d in reports}),
                "keys": sorted(res[0].keys()) if res else [],
            })
        write("history.json", history)
        status["steps"].append({"step": "遡れる範囲", "dates": len(history["dates"])})

    if "probe" in run:
        # 会社の有価証券報告書を探す
        want = set(jobs["sec_codes"]["codes"])
        start = datetime.date.fromisoformat(jobs["list_dates"]["from"])
        end = datetime.date.fromisoformat(jobs["list_dates"]["to"])
        found, errors = {}, []
        day = start
        while day <= end:
            if day.weekday() < 5:
                j, err = documents(day.isoformat(), kind=2)
                if err:
                    errors.append({"date": day.isoformat(), "error": err})
                else:
                    for d in j.get("results") or []:
                        code = (d.get("secCode") or "")[:4]
                        if code in want and is_report(d) and code not in found:
                            found[code] = {k: d.get(k) for k in (
                                "docID", "edinetCode", "secCode", "filerName", "docDescription", "periodStart", "periodEnd",
                                "submitDateTime", "formCode", "csvFlag", "xbrlFlag", "pdfFlag", "legalStatus")}
            day += datetime.timedelta(days=1)
        status["steps"].append({"step": "会社の書類を探す", "found": len(found), "wanted": len(want), "errors": errors})

        # CSV の中の項目を確かめる
        probe = {"description": "会社ごとの、有価証券報告書の CSV(書類取得 API の type=5)の中の、人件費や利益に関係する当期の項目。"
                                "items の列は、要素ID、項目名、コンテキストID、相対年度、連結・個別、期間・時点、単位、値。",
                 "fetched": NOW, "not_found": sorted(want - set(found)), "companies": {}}
        for code in sorted(found):
            meta = found[code]
            entry = {"document": meta}
            if meta.get("csvFlag") == "1":
                entry["csv"] = probe_document(meta["docID"])
            else:
                entry["csv"] = {"error": "CSV がない書類"}
            probe["companies"][code] = entry
        write("probe.json", probe)
        status["steps"].append({"step": "項目を確かめる", "companies": len(probe["companies"]),
                                "with_items": sum(1 for c in probe["companies"].values() if c["csv"].get("items"))})

    if "index" in run:
        # 有価証券報告書の一覧を作る(書類一覧 API だけを使う。書類のファイルは取らない)
        job = jobs["index"]
        fields = ["docID", "edinetCode", "secCode", "filerName", "periodStart", "periodEnd", "submitDateTime", "formCode", "csvFlag", "legalStatus"]
        rows, errors, days = [], [], 0
        day, end = datetime.date.fromisoformat(job["from"]), datetime.date.fromisoformat(job["to"])
        while day <= end:
            if day.weekday() < 5:
                j, err = documents(day.isoformat(), kind=2)
                days += 1
                if err:
                    errors.append({"date": day.isoformat(), "error": err})
                else:
                    rows += [[d.get(k) for k in fields] for d in (j.get("results") or []) if is_report(d)]
            day += datetime.timedelta(days=1)
        write(job["file"], {"description": job["note"], "fetched": NOW, "from": job["from"], "to": job["to"],
                            "fields": fields, "count": len(rows), "errors": errors, "rows": rows})
        status["steps"].append({"step": "一覧を作る", "days": days, "reports": len(rows), "errors": len(errors)})

    status["ok"] = True
    write("status.json", status)
    bad = check_no_key()
    if bad:
        print("APIキーが入ったファイルを消した:", ", ".join(bad))
        return 1
    print(json.dumps(status, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
