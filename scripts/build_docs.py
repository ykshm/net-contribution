"""docs/ の説明文書(Markdown)を、サイトの中で読めるページ(HTML)に変える。

使い方: python3 scripts/build_docs.py

- docs/method.md       → site/method.html(計算方法の全文)
- docs/data-sources.md → site/data-sources.html(統計の集め方)

Python の markdown パッケージが必要(表、コードブロック、目次の拡張を使う)。
書体と配色は site/index.html と同じにしている。配色を変えるときは、両方を直す。
見出しの id は、章の番号から作る(「## 12. …」は sec-12、「### 3.6 …」は sec-3-6)。site/index.html の「用語」と site/app.js の注記が、この id にリンクしている。
"""
import html
import pathlib
import re

import markdown

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
SITE = ROOT / "site"

# (元のファイル, 出力するファイル, 相手のページへのリンクの文字)
PAGES = [
    ("method.md", "method.html", "統計の集め方"),
    ("data-sources.md", "data-sources.html", "計算方法の全文"),
]
LINKS = {src: out for src, out, _ in PAGES}


def slugify(value, separator):
    """見出しの id。章の番号で始まる見出しは sec-3-6 の形、番号がない見出しは見出しの文字から作る。"""
    m = re.match(r"\s*(\d+(?:\.\d+)*)[.\s]", value + " ")
    if m:
        return "sec-" + m.group(1).replace(".", "-")
    return re.sub(r"[\s、。()()「」:/]+", separator, value).strip(separator) or "sec"


TEMPLATE = """<!DOCTYPE html>
<html lang="ja">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | あなたの価値は?</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+JP:wght@400;500;600&family=Zen+Old+Mincho:wght@600;700&display=swap" rel="stylesheet">
<style>
/* 書体と配色は index.html と同じ。scripts/build_docs.py が作るファイルなので、直すときは build_docs.py を直す。 */
:root{{--bg:#f4f6f4;--surface:#fff;--ink:#1b2422;--muted:#5a6663;--line:#d3dad7;--accent:#0b5d57;
 --display:"Zen Old Mincho","Hiragino Mincho ProN","Yu Mincho",serif;--body:"IBM Plex Sans JP","Hiragino Sans","Yu Gothic",sans-serif}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{color-scheme:dark;--bg:#111615;--surface:#1a211f;--ink:#e5ebe9;--muted:#9aa7a3;--line:#2d3936;--accent:#5cc3b6}}}}
:root[data-theme="dark"]{{color-scheme:dark;--bg:#111615;--surface:#1a211f;--ink:#e5ebe9;--muted:#9aa7a3;--line:#2d3936;--accent:#5cc3b6}}
*{{box-sizing:border-box}}
html{{scroll-padding-top:12px}}
body{{margin:0;background:var(--bg);color:var(--ink);font:400 16px/1.8 var(--body);font-variant-numeric:tabular-nums}}
a{{color:var(--accent)}}
:focus-visible{{outline:2px solid var(--accent);outline-offset:2px}}
.page{{max-width:1180px;margin:0 auto;padding:24px 16px 64px;display:grid;gap:24px}}
.page>*{{min-width:0}}
.top{{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:.92rem}}
.contents{{background:var(--surface);border:1px solid var(--line);border-radius:6px;padding:14px 16px;font-size:.9rem;line-height:1.6}}
.contents h2{{font:600 1rem var(--display);margin:0 0 6px;padding:0;border:0}}
.contents ul{{margin:0;padding-left:1.1em;display:grid;gap:4px}}
.contents>div>ul{{padding-left:0;list-style:none}}
.contents ul ul{{margin-top:4px;font-size:.86rem}}
.contents a{{text-decoration:none}}
.contents a:hover{{text-decoration:underline}}
/* 狭い画面では、目次は章だけを出す。広い画面では、左に固定して節も出す。 */
@media (max-width:899px){{.contents ul ul{{display:none}}}}
@media (min-width:900px){{
  .page{{grid-template-columns:270px minmax(0,1fr);align-items:start}}
  .top{{grid-column:1/-1}}
  .contents{{position:sticky;top:12px;max-height:calc(100vh - 24px);overflow:auto}}
}}
article{{background:var(--surface);border:1px solid var(--line);border-top:3px solid var(--accent);border-radius:6px;padding:20px 20px 32px;max-width:52em}}
article>*{{min-width:0}}
h1,h2,h3,h4{{font-family:var(--display);line-height:1.4;text-wrap:balance}}
h1{{font-size:clamp(1.6rem,5vw,2.2rem);margin:0 0 12px}}
h2{{font-size:1.35rem;margin:40px 0 10px;padding-top:14px;border-top:1px solid var(--line)}}
h3{{font-size:1.12rem;margin:28px 0 8px}}
h4{{font:600 1rem var(--body);margin:22px 0 6px}}
p{{margin:10px 0}}
ul,ol{{margin:10px 0;padding-left:1.3em;display:grid;gap:4px}}
li>ul,li>ol{{margin:4px 0}}
:target{{outline:2px solid var(--accent);outline-offset:4px;border-radius:2px}}
code{{font-family:ui-monospace,"SFMono-Regular",Menlo,Consolas,monospace;font-size:.88em;background:var(--bg);border:1px solid var(--line);border-radius:3px;padding:0 4px;overflow-wrap:anywhere}}
pre{{background:var(--bg);border:1px solid var(--line);border-radius:4px;padding:12px;overflow-x:auto;line-height:1.6;font-size:.88rem}}
pre code{{background:none;border:0;padding:0;font-size:inherit;overflow-wrap:normal}}
.scroll{{overflow-x:auto;margin:12px 0}}
table{{border-collapse:collapse;width:100%;font-size:.88rem}}
th,td{{padding:6px 8px;border-bottom:1px solid var(--line);text-align:left;vertical-align:top;min-width:5em}}
thead th{{color:var(--muted);font-weight:500;border-bottom:1px solid var(--ink);white-space:nowrap}}
.foot{{color:var(--muted);font-size:.85rem}}
</style>
</head>
<body>
<div class="page">
<nav class="top" aria-label="ほかのページ"><a href="index.html">計算ツールに戻る(あなたの価値は?)</a><a href="{other_href}">{other_name}</a><a href="index.html#terms">用語</a></nav>
<nav class="contents" aria-label="目次"><h2>目次</h2>{toc}</nav>
<article>
{body}
<p class="foot">このページは、リポジトリの docs/{source} から scripts/build_docs.py で作った。</p>
</article>
</div>
</body>
</html>
"""


def build(source, out, other_name):
    text = (DOCS / source).read_text(encoding="utf-8")
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists"],
        extension_configs={"toc": {"slugify": slugify, "toc_depth": "2-3"}},
    )
    body = md.convert(text)
    # ほかの説明文書へのリンクを、サイトの中のページに向ける
    for src, page in LINKS.items():
        body = body.replace(f'href="{src}"', f'href="{page}"').replace(f'href="{src}#', f'href="{page}#')
    # 幅の広い表は、表の枠の中で横に送る
    body = body.replace("<table>", '<div class="scroll"><table>').replace("</table>", "</table></div>")
    title = re.search(r"^# (.+)$", text, re.M).group(1).strip()
    other = next(page for src, page, _ in PAGES if src != source)
    page = TEMPLATE.format(title=html.escape(title), toc=md.toc, body=body, source=source,
                           other_href=other, other_name=html.escape(other_name))
    (SITE / out).write_text(page, encoding="utf-8")
    print(f"site/{out} を作った({len(page):,} 文字)")


def main():
    for source, out, other_name in PAGES:
        build(source, out, other_name)


if __name__ == "__main__":
    main()
