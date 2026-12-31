// 住所から、その人に割り当たる市区町村道の長さを出す。規則は docs/method.md の 13.6。
// 1. 住所を国土地理院の住所検索で緯度経度に変える。
// 2. 周辺(半径2km)の道路中心線(国土地理院のベクトルタイル)を10mごとに区切る。
// 3. 各区間を、最も近い「人が住んでいる500m区画」(2020年国勢調査の4次メッシュ)に割り当てる。
// 4. 本人の区画に割り当たった市区町村道の長さを、その区画の人口で割る。
(function (root) {
  "use strict";
  const DLAT = 1 / 1.5 / 8 / 10 / 2, DLON = 1 / 8 / 10 / 2; // 500m区画の大きさ(度)
  const Z = 16, N = 2 ** Z;
  const GEOCODER = "https://msearch.gsi.go.jp/address-search/AddressSearch?q=";
  const TILES = "https://cyberjapandata.gsi.go.jp/xyz/experimental_rdcl/" + Z + "/";
  const MUNICIPAL = "市区町村道等";

  const cellOf = (lat, lon) => [Math.floor(lat / DLAT + 1e-9), Math.floor((lon - 100) / DLON + 1e-9)];
  // 全国通しの(行, 列)から9桁のメッシュコードを作る。1次メッシュの中に160×160の区画がある。
  function meshCode(i, j) {
    const p = Math.floor(i / 160), u = Math.floor(j / 160);
    let ri = i - p * 160, rj = j - u * 160;
    const q = Math.floor(ri / 20), v = Math.floor(rj / 20);
    ri -= q * 20; rj -= v * 20;
    const r = Math.floor(ri / 2), w = Math.floor(rj / 2), s = ri - r * 2, x = rj - w * 2;
    return String(p).padStart(2, "0") + String(u).padStart(2, "0") + q + v + r + w + (s * 2 + x + 1);
  }
  const tileXY = (lat, lon) => [Math.floor((lon + 180) / 360 * N),
    Math.floor((1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * N)];
  function tileBounds(x, y) {
    const lat = (yy) => Math.atan(Math.sinh(Math.PI * (1 - 2 * yy / N))) * 180 / Math.PI;
    return [lat(y + 1), x / N * 360 - 180, lat(y), (x + 1) / N * 360 - 180];
  }

  const meshFiles = {};
  function meshFile(m1, base) {
    if (!(m1 in meshFiles)) {
      meshFiles[m1] = fetch(base + m1 + ".json").then((r) => (r.ok ? r.json() : {})).catch(() => ({}));
    }
    return meshFiles[m1];
  }

  async function geocode(address) {
    const r = await fetch(GEOCODER + encodeURIComponent(address));
    if (!r.ok) throw new Error("住所の検索に失敗した");
    const list = await r.json();
    if (!list.length) throw new Error("この住所は見つからなかった");
    const [lon, lat] = list[0].geometry.coordinates;
    return { lat, lon, title: list[0].properties.title };
  }

  async function analyse(lat, lon, opt) {
    const o = Object.assign({ radius: 2000, step: 10, meshBase: "mesh/" }, opt);
    const ky = 111320, kx = 111320 * Math.cos(lat * Math.PI / 180);
    let [hi, hj] = cellOf(lat, lon);
    const n = Math.floor(o.radius / 460) + 3;
    const keys = [];
    for (let i = hi - n; i <= hi + n; i++) for (let j = hj - n; j <= hj + n; j++) keys.push([i, j, meshCode(i, j)]);
    const files = {};
    await Promise.all([...new Set(keys.map((k) => k[2].slice(0, 4)))].map(async (m1) => { files[m1] = await meshFile(m1, o.meshBase); }));
    const centres = [];
    let areaPop = 0;
    for (const [i, j, c] of keys) {
      const pop = files[c.slice(0, 4)][c.slice(4)] || 0;
      if (pop > 0) { centres.push([(i + 0.5) * DLAT, 100 + (j + 0.5) * DLON, i, j, pop]); areaPop += pop; }
    }
    if (!centres.length) throw new Error("周辺に、人が住んでいる区画が見つからなかった");
    const dist2 = (c, la, lo) => ((c[1] - lo) * kx) ** 2 + ((c[0] - la) * ky) ** 2;
    const nearest = (la, lo) => centres.reduce((best, c) => (dist2(c, la, lo) < dist2(best, la, lo) ? c : best));
    // 住所の点が人口0の区画に落ちた場合は、最も近い、人が住んでいる区画を本人の区画とする
    let home = centres.find((c) => c[2] === hi && c[3] === hj), moved = false;
    if (!home) { home = nearest(lat, lon); moved = true; hi = home[2]; hj = home[3]; }

    const [x0, y1] = tileXY(lat - o.radius / ky, lon - o.radius / kx), [x1, y0] = tileXY(lat + o.radius / ky, lon + o.radius / kx);
    const tiles = [];
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) tiles.push([x, y]);
    const features = await Promise.all(tiles.map(([x, y]) =>
      fetch(TILES + x + "/" + y + ".geojson").then((r) => (r.ok ? r.json() : { features: [] })).then((g) => [x, y, g.features])
        .catch(() => { throw new Error("道路のデータを取得できなかった"); })));
    const assigned = {}, inRadius = {};
    for (const [x, y, fs] of features) {
      const [la0, lo0, la1, lo1] = tileBounds(x, y);
      for (const f of fs) {
        const cat = f.properties.rdCtg || "不明", g = f.geometry;
        const lines = g.type === "LineString" ? [g.coordinates] : g.type === "MultiLineString" ? g.coordinates : [];
        for (const line of lines) {
          for (let k = 0; k + 1 < line.length; k++) {
            const [ax, ay] = line[k], [bx, by] = line[k + 1];
            const seg = Math.hypot((bx - ax) * kx, (by - ay) * ky), parts = Math.max(1, Math.floor(seg / o.step));
            for (let t = 0; t < parts; t++) {
              const mx = ax + (bx - ax) * (t + 0.5) / parts, my = ay + (by - ay) * (t + 0.5) / parts;
              if (!(la0 <= my && my < la1 && lo0 <= mx && mx < lo1)) continue; // タイルの外にはみ出た分は、隣のタイルで数える
              if (Math.hypot((mx - lon) * kx, (my - lat) * ky) > o.radius) continue;
              const d = seg / parts;
              inRadius[cat] = (inRadius[cat] || 0) + d;
              const c = nearest(my, mx);
              if (c[2] === hi && c[3] === hj) assigned[cat] = (assigned[cat] || 0) + d;
            }
          }
        }
      }
    }
    const municipal = assigned[MUNICIPAL] || 0;
    return { lat, lon, code: meshCode(hi, hj), population: home[4], moved, assigned, inRadius, municipal,
      metersPerPerson: municipal / home[4], areaPopulation: areaPop, tiles: tiles.length, radius: o.radius };
  }

  async function lookup(address, opt) {
    const g = await geocode(address);
    return Object.assign({ title: g.title }, await analyse(g.lat, g.lon, opt));
  }

  root.NCPlace = { lookup, analyse, geocode, meshCode, cellOf };
})(typeof window !== "undefined" ? window : globalThis);
