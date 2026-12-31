"""2020年国勢調査の4次メッシュ(約500m四方)の人口を e-Stat の統計GIS から取得し、
site/mesh/<1次メッシュ>.json に変換する。住所から道路の長さを割り出す計算(docs/method.md の 13.6)が読む。

使い方: python3 scripts/build_mesh.py

出力: 1次メッシュごとに {"<メッシュコードの5〜9桁目>": 人口, ...}(人口が1人以上の区画だけ)と、
ファイルの一覧 site/mesh/index.json。取得した zip は .cache/mesh/ に置き、あるものは再取得しない。
site/mesh/index.json がすでにあれば、その一覧の1次メッシュだけを取得する。なければ、
緯度側30〜68、経度側22〜53の範囲を総当たりする(データがないコードは404が返る)。
"""
import io
import json
import pathlib
import time
import urllib.error
import urllib.request
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "site" / "mesh"
CACHE = ROOT / ".cache" / "mesh"
URL = "https://www.e-stat.go.jp/gis/statmap-search/data?statsId=T001141&code={}&downloadType=2"


def fetch(code):
    path = CACHE / f"pop_{code}.zip"
    if not path.exists():
        try:
            with urllib.request.urlopen(URL.format(code), timeout=120) as r:
                path.write_bytes(r.read())
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            path.write_bytes(b"")  # データがない1次メッシュ
        time.sleep(0.3)
    return path.read_bytes()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    index = OUT / "index.json"
    codes = (json.loads(index.read_text())["files"] if index.exists()
             else [f"{a:02d}{b:02d}" for a in range(30, 69) for b in range(22, 54)])
    files, cells, population = [], 0, 0
    for code in codes:
        raw = fetch(code)
        if not raw or not zipfile.is_zipfile(io.BytesIO(raw)):
            continue
        z = zipfile.ZipFile(io.BytesIO(raw))
        lines = z.read(z.namelist()[0]).decode("cp932", errors="replace").splitlines()  # 見出しの行に変換できない文字がある表がある。数値の列だけを使う
        header = lines[0].split(",")
        if header[0] != "KEY_CODE" or header[4] != "T001141001":
            raise RuntimeError(f"{code}: 列の並びが想定と違う {header[:6]}")
        d = {}
        for line in lines[2:]:
            c = line.split(",")
            if len(c) > 4 and c[4].strip().isdigit() and int(c[4]) >= 1:
                d[c[0].strip()[4:]] = int(c[4])
        if d:
            (OUT / f"{code}.json").write_text(json.dumps(d, separators=(",", ":")))
            files.append(code)
            cells += len(d)
            population += sum(d.values())
    index.write_text(json.dumps({"year": 2020, "statsId": "T001141", "files": sorted(files)}, separators=(",", ":")))
    print(f"{len(files)}ファイル、{cells:,}区画、人口の合計 {population:,}人")


if __name__ == "__main__":
    main()
