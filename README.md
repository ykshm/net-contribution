# net-contribution

ある人が、所属先(勤め先、国、自治体、社会保険)から受け取った額と、所属先に渡した額を計算し、所属先ごとの収支を出すサイト。

- 計算方法: [docs/method.md](docs/method.md)(サイトでは `site/method.html`。docs を直したら `scripts/build_docs.py` で作り直す)
- 統計の集め方: [docs/data-sources.md](docs/data-sources.md)(サイトでは `site/data-sources.html`)
- 計算ツール: `site/`(`index.html` をブラウザで開くと動く)
- 状態: 最初の版。計算方法の18章「後で扱うこと」の項目は未実装。

## データの取得

```
python3 scripts/fetch_dashboard.py   # 統計ダッシュボード API(登録不要)
python3 scripts/fetch_sna.py         # 内閣府 国民経済計算(openpyxl が必要)
python3 scripts/fetch_sna_extra.py   # 内閣府 国民経済計算(機能別支出、所得の発生勘定)
python3 scripts/fetch_municipal.py   # 統計ダッシュボード API(全市区町村の歳出と人口)
python3 scripts/build_public.py      # data/raw/ から data/public.json を作る
python3 scripts/build_municipal.py   # 市区町村ごとの指数を data/municipal.json と site/muni.js に作る
python3 scripts/fetch_school_municipal.py  # 統計ダッシュボード API(市区町村の学校費、児童生徒数、教員数)
python3 scripts/build_school_municipal.py  # 市区町村ごとの学校の1人当たり経費を site/school.js に作る
python3 scripts/build_estat.py       # data/raw/estat/ から労働分配率、年齢別年収、医療費のファイルを作る
python3 scripts/build_place.py      # 道路統計年報から道路の単価を data/place.json に作る
python3 scripts/build_mesh.py       # 500m区画の人口(2020年国勢調査)を site/mesh/ に作る
python3 scripts/build_allocation.py  # 機能別支出の構成比と、1人当たりの仕事の所得を data/allocation.json に作る
python3 scripts/build_history.py     # 過去の年の制度の値(税、社会保険料、児童手当)を data/history.json と site/history.js に作る(--fetch で賃金と物価の系列を取り直す)
python3 scripts/build_care.py        # 年齢階級別の、人口1人当たりの介護の給付額を data/care.json に作る(data/raw/elderly_research.json から)
python3 scripts/build_lifetime.py    # 年齢ごとの生存数と平均余命を data/lifetime.json と site/lifetime.js に作る(data/raw/life_table.json から)
python3 scripts/build_consumption.py # 年収の階級ごとの消費の割合を data/consumption.json と site/consumption.js に作る(data/raw/kakei_income_class.json から)
python3 scripts/build_company.py     # 上場している会社ごとの、1人当たりの人件費と労働分配率を data/company.json と site/company.json に作る(data/raw/edinet/ から。外部のライブラリは要らない)
```

サイトが読むデータ、説明のページ、検算:

```
python3 scripts/build_site.py        # data/ から site/data.js を作る
python3 scripts/build_docs.py        # docs/method.md と docs/data-sources.md から site/method.html と site/data-sources.html を作る(markdown パッケージが必要)
python3 tests/check_calc.py          # 計算ツールの結果を、別に書いた計算と突き合わせる(node が必要)
```

e-Stat API からの取得(`scripts/fetch_estat.py`)は GitHub Actions で走る。アプリケーションIDはリポジトリのシークレット `ESTAT_APP_ID` に登録してある。

EDINET API からの取得(`scripts/fetch_edinet.py`)も GitHub Actions で走り、`data/raw/edinet/` に、有価証券報告書の項目を1日に250社ずつ足す。APIキーはリポジトリのシークレット `EDINET_API_KEY` に登録してある。元データが増えたら、`scripts/build_company.py` で `data/company.json` と `site/company.json` を作り直す。検算(`tests/check_calc.py`)は、固定した元データ(`tests/fixtures/company_sample.json`)を使うので、元データが増えても結果は変わらない。
