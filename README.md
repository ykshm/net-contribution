# net-contribution

ある人が、所属先(勤め先、国、自治体、社会保険)から受け取った額と、所属先に渡した額を計算し、所属先ごとの収支を出すサイト。

- 計算方法: [docs/method.md](docs/method.md)
- 統計の集め方: [docs/data-sources.md](docs/data-sources.md)
- 状態: 統計を集めている段階。計算ツールは未実装。

## データの取得

```
python3 scripts/fetch_dashboard.py   # 統計ダッシュボード API(登録不要)
python3 scripts/fetch_sna.py         # 内閣府 国民経済計算(openpyxl が必要)
python3 scripts/build_public.py      # data/raw/ から data/public.json を作る
```
