#!/usr/bin/env python3
"""把 song.json 渲染成可交互的学习页面。

用法：
    python build_page.py song.json -o out/maboy.html [--lang ko] [--force]

lang 决定用哪份「造句思维」模块：ko / ja / en。
写入前会做体检：缺生词、缺语法、骨架格式错、译文空——有问题先报出来，
不加 --force 就不落盘，避免带着半成品发布。
"""
import argparse
import html
import json
import os
import re
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(os.path.dirname(HERE), "assets")

ROLES = {"主语", "主题", "宾语", "谓语", "状语", "定语", "连接", "语气", "呼唤"}

CAP = {
    "ko": "本句骨架 · 这些块按顺序拼起来，谓语永远在最后",
    "ja": "本句骨架 · 这些块按顺序拼起来，谓语永远在最后",
    "en": "本句骨架 · 这些块按顺序拼起来，动词在中间，修饰往后挂",
}


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    for k in ("key", "rows"):
        if not d.get(k):
            raise SystemExit("song.json 缺少字段：%s" % k)
    return d


def check(d):
    """返回 (errors, warnings)。errors 阻止落盘，warnings 只提示。"""
    errs, warns = [], []
    for i, r in enumerate(d["rows"], 1):
        raw = (r.get("raw") or "").strip()
        if not raw:
            errs.append("第 %d 句：原句为空" % i)
        if not (r.get("cn") or "").strip():
            warns.append("第 %d 句：缺中文译文 —— %s" % (i, raw[:30]))
        if not (r.get("vocab") or "").strip():
            warns.append("第 %d 句：缺生词 —— %s" % (i, raw[:30]))
        if not (r.get("gram") or "").strip():
            warns.append("第 %d 句：缺语法 —— %s" % (i, raw[:30]))
        skel = (r.get("skel") or "").strip()
        if skel:
            for seg in skel.split("|"):
                if "^" not in seg:
                    errs.append("第 %d 句骨架缺角色标记（要用 词^角色）：%s" % (i, seg))
                    break
                role = seg.split("^", 1)[1].strip()
                if role not in ROLES:
                    errs.append("第 %d 句骨架角色「%s」不在允许范围 %s"
                                % (i, role, "/".join(sorted(ROLES))))
                    break
        if not skel:
            warns.append("第 %d 句：无骨架" % i)
        if not isinstance(r.get("rep", 0), int):
            errs.append("第 %d 句：rep 必须是整数" % i)
    return errs, warns


def to_row(r):
    """对象 → 页面用的 15 列数组（只有 0/1/3/4/12/13/14 有内容）。"""
    return [
        r.get("raw", ""), r.get("cn", ""), "",
        r.get("vocab", ""), r.get("gram", ""),
        "", "", "", "", "", "", "",
        int(r.get("rep", 0)), r.get("skel", ""), r.get("why", ""),
    ]


def render(d, lang, think_override=None):
    tpl = open(os.path.join(ASSETS, "template.html"), encoding="utf-8").read()
    think_path = think_override or d.get("think") or os.path.join(ASSETS, "think_%s.html" % lang)
    if not os.path.exists(think_path):
        raise SystemExit("没有 %s 的造句思维模块：%s" % (lang, think_path))
    think = open(think_path, encoding="utf-8").read()

    n = len(d["rows"])
    song = d.get("song") or d["key"]
    h1 = d.get("h1") or ("%s · %s" % (song, d["artist"])) if d.get("artist") else (d.get("h1") or song)
    sub = d.get("sub") or "%s%s · %d 句" % (
        (d.get("artist") + " · ") if d.get("artist") else "",
        d.get("langLabel", ""), n)

    data = json.dumps([to_row(r) for r in d["rows"]],
                      ensure_ascii=False, separators=(",", ":"))
    meta = {"song": song, "artist": d.get("artist", ""),
            "lang": d.get("langLabel", ""), "n": n, "key": d["key"]}

    out = tpl
    out = out.replace("<!--THINK-->", think)
    out = out.replace("const d=/*__DATA__*/[];", "const d=%s;" % data)
    out = out.replace("{{SKEL_CAP}}", CAP.get(lang, CAP["ko"]))
    out = out.replace("{{H1}}", html.escape(h1))
    out = out.replace("{{SUB}}", html.escape(sub))
    out = out.replace("{{SONG}}", song.replace("\\", "\\\\").replace("'", "\\'"))
    out = out.replace("{{KEY}}", d["key"])
    out = out.replace("<head>", '<head>\n<!--META %s-->'
                      % json.dumps(meta, ensure_ascii=False), 1)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("song", help="song.json")
    ap.add_argument("-o", "--out", required=True, help="输出 html 路径")
    ap.add_argument("--lang", choices=sorted(CAP), help="ko/ja/en，默认取 song.json 的 lang")
    ap.add_argument("--think", help="自定义造句思维模块 html（例证换成这首歌的句子时用），"
                                    "不传则用 assets/think_<lang>.html")
    ap.add_argument("--force", action="store_true", help="有错误也照样写入")
    a = ap.parse_args()

    d = load(a.song)
    lang = a.lang or d.get("lang")
    if lang not in CAP:
        raise SystemExit("需要 --lang ko|ja|en，song.json 里也可以写 lang")

    errs, warns = check(d)
    if warns:
        print("提示 %d 条：" % len(warns))
        for w in warns[:20]:
            print("  ·", w)
        if len(warns) > 20:
            print("  · …… 还有 %d 条" % (len(warns) - 20))
    if errs:
        print("错误 %d 条：" % len(errs))
        for e in errs[:20]:
            print("  ✗", e)
        if not a.force:
            raise SystemExit("体检未通过，未写入。修好再来，或用 --force 强写。")

    out = render(d, lang, a.think)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write(out)
    print("已生成 %s（%d 句，%d 字节）" % (a.out, len(d["rows"]), len(out)))

    # 顺手做一次 JS 语法检查（有 node 才做）
    if shutil.which("node"):
        m = re.search(r"<script>([\s\S]*)</script>", out)
        tmp = a.out + ".jscheck.js"
        open(tmp, "w", encoding="utf-8").write(m.group(1))
        rc = subprocess.call(["node", "--check", tmp],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.remove(tmp)
        print("JS 语法检查：", "通过" if rc == 0 else "失败（页面脚本有语法错误）")


if __name__ == "__main__":
    main()
