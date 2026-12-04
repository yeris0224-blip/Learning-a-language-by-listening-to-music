#!/usr/bin/env python3
"""把 song.json + 造句思维模块转成飞书文档可用的 XML 片段。

用法：
    python build_doc.py think song.json --lang ko > think.xml
    python build_doc.py skel  song.json            > skel.xml
    python build_doc.py all   song.json --lang ko > all.xml

然后用 lark-cli 追加：
    lark-cli docs +update --doc <doc_id> --command append --content @all.xml --as user
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")

TAB_RE = r'<button class="tab2[^"]*" data-t="\d+" type="button">(.+?)</button>'
PANE_RE = r'<div class="tpane[^"]*" data-p="(\d+)">'


def esc(t):
    """只转义裸 &，已有的实体保留（飞书 XML 要求）。"""
    return re.sub(r"&(?!(amp|lt|gt|quot|nbsp|#\d+);)", "&amp;", t)


def split_panes(block):
    """按 div 嵌套深度切出每个 tpane 的内容，避免正则被 pgrid 干扰。"""
    out = []
    for m in re.finditer(PANE_RE, block):
        start, depth, i, end = m.end(), 1, m.end(), len(block)
        while depth > 0:
            no, nc = block.find("<div", i), block.find("</div>", i)
            if nc < 0:
                break
            if 0 <= no < nc:
                depth += 1
                i = no + 4
            else:
                depth -= 1
                i = nc + 6
                if depth == 0:
                    end = nc
        out.append((int(m.group(1)), block[start:end]))
    return out


def pgrid(inner):
    pairs = re.findall(
        r'<span class="pk">(.*?)</span>\s*<span class="pv">(.*?)</span>',
        inner, re.S)
    lis = "".join("<li><b>%s</b>　%s</li>" % (p.strip(), v.strip()) for p, v in pairs)
    return "<ul>" + lis + "</ul>"


def to_xml(body):
    body = re.sub(r'<div class="pgrid">(.*?)</div>', lambda m: pgrid(m.group(1)),
                  body, flags=re.S)
    body = re.sub(r'<span class="ex">(.*?)</span>',
                  lambda m: "<blockquote><p>" + m.group(1) + "</p></blockquote>",
                  body, flags=re.S)
    body = re.sub(r'<span class="blk[^"]*">(.*?)</span>', r"<b>\1</b>", body, flags=re.S)
    body = re.sub(r'<span[^>]*>(.*?)</span>', r"\1", body, flags=re.S)  # 去掉裸 span
    body = re.sub(r"<p>\s*</p>", "", body)
    body = body.replace("<br>", "\n").replace("<br/>", "\n")
    return "\n".join(l.strip() for l in body.strip().splitlines() if l.strip())


def gen_think(lang):
    path = os.path.join(ASSETS, "think_%s.html" % lang)
    block = open(path, encoding="utf-8").read()
    name = {"ko": "韩语", "ja": "日语", "en": "英语"}[lang]
    tabs = re.findall(TAB_RE, block)
    lead = re.search(r'<p class="lead">(.*?)</p>', block, re.S)
    parts = ["<h1>造句思维 · %s</h1>" % name]
    if lead:
        parts.append("<p>%s</p>" % to_xml(lead.group(1)).replace("\n", " "))
    for k, body in split_panes(block):
        title = tabs[k] if k < len(tabs) else "第%d节" % (k + 1)
        parts.append("<h2>%s</h2>" % esc(title))
        parts.append(to_xml(body))
    return "\n".join(p for p in parts if p.strip())


def gen_skel(d, start=1, end=None):
    rows = d["rows"]
    end = end or len(rows)
    trs = []
    for n, r in enumerate(rows, 1):
        if n < start or n > end:
            continue
        skel = (r.get("skel") or "").strip()
        cells = "＋".join(s.replace("^", "·") for s in skel.split("|")) if skel else "（无）"
        why = (r.get("why") or "").strip()
        note = ("<br>为什么：" + esc(why)) if why else ""
        trs.append("<tr><td><p>%d</p></td><td><p>%s</p></td><td><p>%s%s</p></td></tr>"
                   % (n, esc(r.get("raw", "")), esc(cells), note))
    head = "<tr><th><p>#</p></th><th><p>原句</p></th><th><p>骨架拆解</p></th></tr>"
    intro = ("<h1>逐句骨架</h1>\n<p>每句的成分怎么摆。颜色和顺序在网页版里是色块，"
             "这里用「成分·角色」的文字表示。标了「为什么」的是有句法特点的句子。</p>")
    return "%s\n<table><thead>%s</thead><tbody>%s</tbody></table>" % (
        intro if start <= 1 else "", head, "".join(trs))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["think", "skel", "all"])
    ap.add_argument("song", help="song.json")
    ap.add_argument("--lang", choices=["ko", "ja", "en"])
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int)
    a = ap.parse_args()

    d = json.load(open(a.song, encoding="utf-8"))
    lang = a.lang or d.get("lang")
    chunks = []
    if a.mode in ("think", "all"):
        if lang not in ("ko", "ja", "en"):
            raise SystemExit("需要 --lang ko|ja|en")
        chunks.append(gen_think(lang))
    if a.mode in ("skel", "all"):
        chunks.append(gen_skel(d, a.start, a.end))
    sys.stdout.write("\n".join(chunks))


if __name__ == "__main__":
    main()
