#!/usr/bin/env python3
"""扫描站点目录里的歌曲页面，重生成 index.html 目录页。

用法：
    python update_index.py <站点目录> [--title 听歌学外语]

页面里由 build_page.py 写入的 <!--META {...}--> 提供歌名/歌手/语种/句数，
按文件生成时间排序，编号从 01 开始。跨页跳转的 sharecode 由页面脚本补，
所以卡片里的 href 只写相对路径。
"""
import argparse
import html
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")

CARD = ('  <a class="card" href="{key}.html">'
        '<span class="n">{n:02d}</span>'
        '<span class="body"><span class="t">{song}</span>'
        '<span class="m">{artist} · {lang} · {count} 句</span></span>'
        '<span class="go">进入 →</span></a>')


def scan(site):
    items = []
    for f in os.listdir(site):
        if not f.endswith(".html") or f == "index.html":
            continue
        p = os.path.join(site, f)
        s = open(p, encoding="utf-8").read()
        m = re.search(r"<!--META (\{.*?\})-->", s)
        if not m:
            continue
        try:
            meta = json.loads(m.group(1))
        except ValueError:
            continue
        meta["key"] = meta.get("key") or f[:-5]
        meta["mtime"] = os.path.getmtime(p)
        items.append(meta)
    # META 里写了 seq 就按 seq 排（编号稳定，不随复制/编辑时间乱跳），否则退回按文件时间
    return sorted(items, key=lambda x: (x.get("seq") if isinstance(x.get("seq"), int) else 10 ** 6,
                                        x["mtime"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("site", help="站点目录")
    ap.add_argument("--title", default="听歌学外语")
    ap.add_argument("--sub", default="逐句拆解 · 点歌词看解析 · 笔记存在本机")
    ap.add_argument("--foot", default="每首歌是一个独立页面，互不影响。想加新歌，让 AI 再加一个页面就行。")
    a = ap.parse_args()

    items = scan(a.site)
    if not items:
        raise SystemExit("目录里没有带 META 的歌曲页面：" + a.site)

    cards = []
    for i, m in enumerate(items, 1):
        cards.append(CARD.format(
            key=m["key"],
            n=i,
            song=html.escape(m.get("song") or m["key"]),
            artist=html.escape(m.get("artist") or ""),
            lang=html.escape(m.get("lang") or ""),
            count=m.get("n") or "?"))

    tpl = open(os.path.join(ASSETS, "index_template.html"), encoding="utf-8").read()
    out = (tpl.replace("{{TITLE}}", html.escape(a.title))
              .replace("{{SUB}}", html.escape(a.sub))
              .replace("{{FOOT}}", html.escape(a.foot))
              .replace("{{CARDS}}", "\n".join(cards)))
    dst = os.path.join(a.site, "index.html")
    open(dst, "w", encoding="utf-8").write(out)
    print("已写入 %s，共 %d 首：%s" % (dst, len(items), "、".join(x.get("song", "?") for x in items)))


if __name__ == "__main__":
    main()
