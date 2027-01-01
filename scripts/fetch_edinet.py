"""EDINET API(Version 2)から、有価証券報告書の項目を取得して確かめる。

使い方: EDINET_API_KEY=... python3 scripts/fetch_edinet.py

APIキーは環境変数 EDINET_API_KEY から読む。ファイルにも標準出力にも書かない。
APIキーは URL に付けて送るので、URL とエラーの文面を、そのまま保存したり表示したりしない。
最後に、保存したファイルに APIキーが入っていないことを確かめる。

取得する内容は scripts/edinet_jobs.json に書く。保存するファイル:
  data/raw/edinet/status.json   実行の結果(成功したか、失敗の理由)
  data/raw/edinet/history.json  日付ごとの、書類一覧の件数、有価証券報告書の件数、CSV がある件数
  data/raw/edinet/probe.json    会社ごとの、有価証券報告書の CSV の中の、人件費や利益に関係する項目(調べるときだけ作る)
  data/raw/edinet/index_*.json  期間を指定して作った、有価証券報告書の一覧
  data/raw/edinet/past.json            過去の年度の取得の説明、どの日付まで一覧を取ったか、失敗した書類の記録
  data/raw/edinet/past_index_*.json    過去の年度の、提出の年ごとの、有価証券報告書の一覧
  data/raw/edinet/past_<年>_<文字>.json  過去の年度の、会社ごとの項目(決算期の年と、証券コードの先頭の1文字ごと)
  data/raw/edinet/companies.json    extract の段階の説明、件数、失敗した書類の記録
  data/raw/edinet/companies_*.json  会社ごとの、従業員数、平均年間給与、利益などの項目(extract の段階が、少しずつ足す。
                                    証券コードの先頭の1文字ごとにファイルを分ける)

負荷を抑えるための決まり:
  呼び出しの間隔は10秒(環境変数 EDINET_WAIT)。1回の実行で API を呼ぶ回数は1,000回まで(環境変数 EDINET_LIMIT)。
  429(大量のリクエスト)が返ったら、再試行せずに、その回の実行を止める。
  上限の件数は、書類一覧と書類取得を合わせた、API を呼ぶ回数で数える(初めの認証の確認の1回を除く)。
  一度取った書類は、二度と取らない。取るのは CSV(type=5)だけ。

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
WAIT = float(os.environ.get("EDINET_WAIT", "10"))  # 呼び出しの間隔(秒)
LIMIT = int(os.environ.get("EDINET_LIMIT", "1000"))  # 1回の実行で API を呼ぶ回数の上限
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
            if e.code in (400, 401, 403, 404, 429):  # 429(大量のリクエスト)は再試行しない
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


# extract の段階で残す項目。キーは保存するときの短い名前、値は要素ID(接頭辞を除く)
SHORT = {
    "NumberOfEmployees": "employees",
    "AverageAnnualSalaryInformationAboutReportingCompanyInformationAboutEmployees": "avg_salary",
    "AverageAgeYearsInformationAboutReportingCompanyInformationAboutEmployees": "avg_age",
    "AverageLengthOfServiceYearsInformationAboutReportingCompanyInformationAboutEmployees": "avg_tenure",
}
# 利益と売上(会計基準によって要素の名前が違うので、名前の形で拾う)
PROFIT = re.compile(
    r"^(OperatingIncome|OrdinaryIncome|IncomeBeforeIncomeTaxes|ProfitLoss|NetSales|OperatingRevenue\d?|GrossProfit|Revenue\d?)$"
    r"|^(OperatingProfitLoss|ProfitLossBeforeTax|Revenue|NetSales|ProfitLoss)IFRS$"
    r"|(OperatingIncomeLoss|BeforeIncomeTaxes|BeforeTax|Revenues?|NetSales|OrdinaryIncomeLoss)\w*(USGAAP|IFRS)?SummaryOfBusinessResults$")
# 人件費に当たる項目(載せている会社だけ)
LABOR = re.compile(r"Salar|PersonnelExpenses|EmployeeBenefitsExpense|LaborCost|RetirementBenefitExpenses|WelfareExpenses|BonusesSGA|ProvisionForBonusesSGA")
LABOR_SKIP = re.compile(r"Differences|Ratio|Remuneration|Director|Officer|TextBlock|Payable|Accrued|IncreaseDecrease|OpeCF")
DEI = ("AccountingStandardsDEI", "WhetherConsolidatedFinancialStatementsArePreparedDEI", "CurrentFiscalYearEndDateDEI", "TypeOfCurrentPeriodDEI")
# 連結と提出会社の、当期の値だけを残す(セグメントごとの値は残さない)
CONTEXTS = {
    "CurrentYearDuration": "D", "CurrentYearInstant": "I",
    "CurrentYearDuration_NonConsolidatedMember": "DN", "CurrentYearInstant_NonConsolidatedMember": "IN",
}


def number(v):
    try:
        f = float(v)
        return int(f) if f == int(f) else f
    except Exception:
        return v


def extract_document(doc_id):
    """書類取得 API(type=5、CSV)。返り値は (項目の辞書か None, 失敗の理由か None, 429 かどうか)。"""
    status, ctype, body = get(f"documents/{doc_id}", {"type": 5})
    if status == 429:
        return None, "429", True
    if not body:
        return None, f"HTTP {status}: {ctype}"[:200], False
    if not body.startswith(b"PK"):
        try:
            j = json.loads(body.decode("utf-8"))
            code = str(j.get("StatusCode") or j.get("statusCode") or (j.get("metadata") or {}).get("status") or "")
            return None, f"状態 {code}: {clean(j.get('message') or (j.get('metadata') or {}).get('message') or '')[:120]}", code == "429"
        except Exception:
            return None, "ZIP でも JSON でもない応答", False
    try:
        z = zipfile.ZipFile(io.BytesIO(body))
    except Exception:
        return None, "ZIP として読めない", False
    out, dei, rows_read = {}, {}, 0
    for name in z.namelist():
        base = name.rsplit("/", 1)[-1]
        if not (base.lower().endswith(".csv") and base.startswith("jpcrp")):
            continue
        raw = z.read(name)
        text = None
        for enc in ("utf-16", "utf-8-sig", "cp932"):
            try:
                text = raw.decode(enc)
                break
            except Exception:
                pass
        if text is None:
            continue
        for r in csv.reader(io.StringIO(text), delimiter="\t"):
            if len(r) < 9 or r[0] == "要素ID":
                continue
            rows_read += 1
            element, _label, context, _year, _cons, _period, _unit_id, _unit, value = r[:9]
            prefix, _, local = element.partition(":")
            if prefix == "jpdei_cor" and local in DEI:
                dei[local] = value
                continue
            ctx = CONTEXTS.get(context)
            if ctx is None or len(value) > 30:
                continue
            if local in SHORT:
                key = SHORT[local]
            elif PROFIT.search(local) or (LABOR.search(local) and not LABOR_SKIP.search(local) and ctx in ("D", "DN")):
                key = local
            else:
                continue
            out.setdefault(key, {}).setdefault(ctx, number(value))
    if not rows_read:
        return None, "有価証券報告書の本体の CSV に行がない", False
    return {"dei": dei, "items": out, "rows": rows_read}, None, False


def latest_reports(index):
    """一覧から、上場している会社ごとに、決算期が最も新しい有価証券報告書を1件選ぶ。証券コードの順に並べる。"""
    ix = {k: i for i, k in enumerate(index["fields"])}
    best = {}
    for r in index["rows"]:
        sec = r[ix["secCode"]]
        if not sec or sec == "00000" or r[ix["csvFlag"]] != "1" or r[ix["formCode"]] != "030000":
            continue
        if str(r[ix["legalStatus"]]) not in ("1", "2"):
            continue
        key = r[ix["edinetCode"]]
        rank = (r[ix["periodEnd"]] or "", r[ix["submitDateTime"]] or "")
        if key not in best or rank > best[key][0]:
            best[key] = (rank, {k: r[ix[k]] for k in ("docID", "edinetCode", "secCode", "filerName", "periodStart", "periodEnd", "submitDateTime")})
    return sorted((v[1] for v in best.values()), key=lambda d: d["secCode"])


def group_of(code):
    """会社のデータを分けて保存するときの、ファイルの区分(証券コードの先頭の1文字)。"""
    return code[:1]


def read_companies(job):
    """保存してある会社のデータを読む。companies.json は説明と失敗の記録、companies_<区分>.json が会社ごとの項目。"""
    path = OUT / "companies.json"
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    else:
        data = {"errors": {}}
    data["description"] = job["note"]
    data["index"] = job["index"]
    data["files"] = "会社ごとの項目は、証券コードの先頭の1文字ごとに companies_<先頭の1文字>.json に分けて保存する。"
    data["contexts"] = {"D": "当期、連結(連結財務諸表を作っていない会社は、値がない)", "I": "当期末、連結(同)", "DN": "当期、提出会社", "IN": "当期末、提出会社"}
    companies = dict(data.pop("companies", {}))  # 分ける前の形で保存したものがあれば引き継ぐ
    for p in sorted(OUT.glob("companies_*.json")):
        companies.update(json.loads(p.read_text(encoding="utf-8"))["companies"])
    return data, companies


def write_companies(data, companies, changed=None):
    """会社ごとに1行で書く(差分が小さくなるように)。changed に区分を渡すと、その区分のファイルだけを書く。"""
    OUT.mkdir(parents=True, exist_ok=True)
    groups = {}
    for code in sorted(companies):
        groups.setdefault(group_of(code), []).append(code)
    for g, codes in groups.items():
        if changed is not None and g not in changed:
            continue
        lines = ['{', ' "companies": {']
        for i, c in enumerate(codes):
            lines.append(f"  {json.dumps(c)}: " + json.dumps(companies[c], ensure_ascii=False, separators=(",", ":")) + ("," if i < len(codes) - 1 else ""))
        lines += [" }", "}"]
        (OUT / f"companies_{g}.json").write_text("\n".join(lines) + "\n", encoding="utf-8")
    data["count"] = len(companies)
    write("companies.json", data)


STOP_429 = "429(大量のリクエスト)が返ったので、この回の実行を止めた"
STOP_FAIL = "失敗が5件続いたので、この回の実行を止めた"


class Budget:
    """1回の実行で API を呼ぶ回数の上限(書類一覧と書類取得を合わせて数える)。"""

    def __init__(self, n):
        self.left = n

    def take(self):
        if self.left <= 0:
            return False
        self.left -= 1
        return True


def fetch_documents(targets, budget, save, errors):
    """targets の書類を順に取る。返り値は (取れた件数, 失敗の件数, 止めた理由か None)。"""
    got = failed = streak = 0
    for t in targets:
        if not budget.take():
            break
        result, err, too_many = extract_document(t["docID"])
        if too_many:
            return got, failed, STOP_429
        if err:
            errors[t["docID"]] = {"secCode": t.get("secCode"), "periodEnd": t.get("periodEnd"), "error": err, "at": NOW}
            failed += 1
            streak += 1
            if streak >= 5:
                return got, failed, STOP_FAIL
            continue
        streak = 0
        save(t, result)
        got += 1
    return got, failed, None


def jst_today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=9)).date()


def first_available(today):
    """書類が閲覧できる最も古い提出日。提出から10年で閲覧できなくなるので、10年前の翌日とする。"""
    try:
        d = today.replace(year=today.year - 10)
    except ValueError:  # 2月29日
        d = today.replace(year=today.year - 10, day=28)
    return d + datetime.timedelta(days=1)


# ---- 過去の年度(直近の年度より前の、閲覧できる約10年分) ----
PAST_FIELDS = ["docID", "edinetCode", "secCode", "periodEnd", "submitDate"]


def read_past(job):
    """過去の年度の、一覧と会社ごとの項目を読む。"""
    path = OUT / "past.json"
    meta = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"next_date": job["from"], "errors": {}}
    meta["description"] = job["note"]
    meta["files"] = ("past_index_<提出の年>.json は、その年に提出された有価証券報告書の一覧(列は fields)。"
                     "past_<決算期の年>_<証券コードの先頭の1文字>.json は、会社ごとの項目。キーは「EDINETコード_決算期の末日」。")
    index = {}
    for p in sorted(OUT.glob("past_index_*.json")):
        index[p.stem.rsplit("_", 1)[-1]] = json.loads(p.read_text(encoding="utf-8"))["rows"]
    store = {}
    for p in sorted(OUT.glob("past_[0-9][0-9][0-9][0-9]_*.json")):
        store[p.stem[len("past_"):]] = json.loads(p.read_text(encoding="utf-8"))["companies"]
    return meta, index, store


def write_past(meta, index, store, changed_index, changed_store):
    OUT.mkdir(parents=True, exist_ok=True)
    for year in changed_index:
        rows = index[year]
        lines = ["{", ' "fields": ' + json.dumps(PAST_FIELDS) + ",", ' "rows": [']
        lines += ["  " + json.dumps(r, ensure_ascii=False, separators=(",", ":")) + ("," if i < len(rows) - 1 else "") for i, r in enumerate(rows)]
        lines += [" ]", "}"]
        (OUT / f"past_index_{year}.json").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for key in changed_store:
        comp = store[key]
        codes = sorted(comp)
        lines = ["{", ' "companies": {']
        lines += [f"  {json.dumps(c)}: " + json.dumps(comp[c], ensure_ascii=False, separators=(",", ":")) + ("," if i < len(codes) - 1 else "") for i, c in enumerate(codes)]
        lines += [" }", "}"]
        (OUT / f"past_{key}.json").write_text("\n".join(lines) + "\n", encoding="utf-8")
    meta["index_rows"] = sum(len(r) for r in index.values())
    meta["count"] = sum(len(c) for c in store.values())
    meta["updated"] = NOW
    write("past.json", meta)


def index_past(job, meta, index, budget, until, max_calls, changed):
    """過去の日付の書類一覧を、古い日付から順に取る。until の日付まで、max_calls 回まで。
    返り値は (取った日数, 止めた理由か None)。"""
    day = datetime.date.fromisoformat(meta["next_date"])
    first = first_available(jst_today())
    if day < first:  # 閲覧できる期間を過ぎた日付は飛ばす
        day = first
    end = min(until, datetime.date.fromisoformat(job["to"]))
    days = 0
    while day <= end and days < max_calls:
        if day.weekday() < 5:
            if not budget.take():
                break
            j, err = documents(day.isoformat(), kind=2)
            if err and re.search(r"\b429\b", err):
                meta["next_date"] = day.isoformat()
                return days, STOP_429
            if err and not re.search(r"\b404\b", err):
                meta["next_date"] = day.isoformat()
                return days, f"書類一覧 API が失敗した({day.isoformat()}): {err}"
            days += 1
            if err:
                meta["not_found_days"] = meta.get("not_found_days", 0) + 1  # 閲覧できる期間を過ぎた日付など
            if not err:
                year = day.isoformat()[:4]
                have = {r[0] for r in index.get(year, [])}
                for d in j.get("results") or []:
                    sec = d.get("secCode")
                    if (is_report(d) and sec and sec != "00000" and d.get("csvFlag") == "1" and d.get("formCode") == "030000"
                            and str(d.get("legalStatus")) in ("1", "2") and d.get("docID") not in have):
                        index.setdefault(year, []).append([d.get("docID"), d.get("edinetCode"), sec, d.get("periodEnd"), (d.get("submitDateTime") or day.isoformat())[:10]])
                        changed.add(year)
        day += datetime.timedelta(days=1)
    meta["next_date"] = day.isoformat()
    return days, None


def past_targets(index, store, errors, first):
    """過去の年度の一覧から、まだ取っていない書類を、提出日の古い順に並べる。会社と決算期ごとに、提出が最も新しい1件。"""
    best = {}
    for rows in index.values():
        for doc, edinet, sec, period, submit in rows:
            key = (edinet, period)
            if key not in best or submit > best[key]["submitDate"]:
                best[key] = {"docID": doc, "edinetCode": edinet, "secCode": sec, "periodEnd": period, "submitDate": submit}
    done = {c["docID"] for comp in store.values() for c in comp.values()} | set(errors)
    todo = [t for t in best.values() if t["docID"] not in done and t["submitDate"] >= first.isoformat() and t["periodEnd"]]
    return sorted(todo, key=lambda t: (t["submitDate"], t["secCode"])), len(best)


def extract(jobs, status):
    """会社の書類を、まだ取っていないものから取る。1回の実行で API を呼ぶ回数は LIMIT まで。順は次のとおり。
    1. 過去の年度のうち、閲覧できる期間(提出から10年)がもうすぐ終わる書類
    2. 直近の年度の書類
    3. 過去の年度の書類(提出日の古い順)
    """
    budget = Budget(LIMIT)
    stopped = None
    today = jst_today()
    first = first_available(today)

    # 直近の年度
    job = jobs["extract"]
    data, companies = read_companies(job)
    targets = latest_reports(json.loads((OUT / job["index"]).read_text(encoding="utf-8")))
    done = {c["docID"] for c in companies.values()} | set(data["errors"])
    todo = [t for t in targets if t["docID"] not in done]

    # 過去の年度
    pjob = jobs.get("past") if "past" in jobs.get("run", []) else None
    past_step = None
    if pjob:
        meta, index, store = read_past(pjob)
        changed_index, changed_store = set(), set()
        urgent_until = first + datetime.timedelta(days=pjob["urgent_days"])
        past_step = {"step": "過去の年度", "first_available": first.isoformat(), "index_days": 0, "got": 0, "failed": 0}

        def save_past(t, result):
            key = f"{t['periodEnd'][:4]}_{group_of(t['secCode'])}"
            store.setdefault(key, {})[f"{t['edinetCode']}_{t['periodEnd']}"] = {**t, **result}
            changed_store.add(key)

        def run_past(limit_date=None):
            nonlocal stopped
            ptodo, _ = past_targets(index, store, meta["errors"], first)
            if limit_date is not None:
                ptodo = [t for t in ptodo if t["submitDate"] <= limit_date.isoformat()]
            g, f, stop = fetch_documents(ptodo, budget, save_past, meta["errors"])
            past_step["got"] += g
            past_step["failed"] += f
            stopped = stopped or stop

        # 1. もうすぐ閲覧できなくなる日付の一覧と書類
        n, stop = index_past(pjob, meta, index, budget, urgent_until, LIMIT, changed_index)
        past_step["index_days"] += n
        stopped = stopped or stop
        if not stopped:
            run_past(urgent_until)

    # 2. 直近の年度
    got = failed = 0
    if not stopped:
        def save_latest(t, result):
            companies[t["secCode"][:4]] = {**t, **result}
        got, failed, stopped = fetch_documents(todo, budget, save_latest, data["errors"])
    data["updated"] = NOW
    write_companies(data, companies)
    step = {"step": "会社の項目を取る", "targets": len(targets), "got": got, "failed": failed,
            "done": len(companies), "errors": len(data["errors"]),
            "remaining": len(targets) - len({c["docID"] for c in companies.values()} | set(data["errors"])),
            "wait_seconds": WAIT, "limit": LIMIT}
    status["steps"].append(step)

    # 3. 過去の年度の残り(直近の年度が終わってから)
    if pjob:
        if not stopped and step["remaining"] == 0:
            n, stop = index_past(pjob, meta, index, budget, datetime.date.fromisoformat(pjob["to"]), pjob["index_per_run"], changed_index)
            past_step["index_days"] += n
            stopped = stopped or stop
            if not stopped:
                run_past()
        ptodo, total = past_targets(index, store, meta["errors"], first)
        write_past(meta, index, store, changed_index, changed_store)
        past_step.update({"next_date": meta["next_date"], "index_rows": meta["index_rows"], "targets_so_far": total,
                          "done": meta["count"], "errors": len(meta["errors"]), "remaining_so_far": len(ptodo)})
        status["steps"].append(past_step)
    if stopped:
        status["steps"][-1]["stopped"] = stopped
    return stopped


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

    stopped = None
    if "extract" in run:
        stopped = extract(jobs, status)

    status["ok"] = stopped is None
    if stopped:
        status["reason"] = stopped
    write("status.json", status)
    bad = check_no_key()
    if bad:
        print("APIキーが入ったファイルを消した:", ", ".join(bad))
        return 1
    print(json.dumps(status, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
