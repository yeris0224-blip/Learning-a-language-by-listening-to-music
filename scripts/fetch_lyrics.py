#!/usr/bin/env python3
"""拉取网易云歌词，按时间戳配对原文与中文翻译，去重后输出待填写的 song.json。

用法：
    python fetch_lyrics.py <网易云分享链接或歌曲ID> -o song.json [--key maboy]

只做确定性工作：短链解析、时间戳配对（±0.6s）、原文去重。不做任何语言判断。
输出的 rows 里 vocab / gram / skel / why 全是空串，等模型逐句填。
"""
import argparse
import json
import re
import sys
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
HDR = {"User-Agent": UA, "Referer": "https://music.163.com/",
       "Accept": "application/json, text/plain, */*"}

# 网易云歌词文件头部常混入制作人员名单，不是唱词。
# 关键词到冒号之间可能夹英文角色名，如「总监制 Directed by：」「混音/录制/和声 Mixed/Recorded/… By：」，
# 所以不能要求关键词后面紧跟冒号，放一段（限长）任意字符再找冒号。
CREDIT = re.compile(
    r"^\s*(作词|作曲|编曲|总监制|制作指导|制作助理|制作人?|出品人?|监制|混音|母带|录音|配唱|和声|吉他|贝斯|鼓|键盘|"
    r"弦乐|OP|SP|发行|策划|统筹|企划|封面|美术|翻译|词曲|Produced|Written|Lyrics?|Composer|"
    r"Arranger|Mixed|Mastered|Directed|Recorded|Background\s+Vocal)",
    re.I,
)
CREDIT_TAIL = re.compile(r".{0,90}[:：]")
NOISE = re.compile(r"^(纯音乐，请欣赏|暂无歌词|此歌曲为没有填词的纯音乐.*)$")


def is_credit(line):
    """制作名单行：行首是角色词，且后面 90 字内出现冒号。
    冒号这一条是防误伤——歌词里「鼓」「翻译」开头的句子不带冒号。"""
    s = line.strip()
    m = CREDIT.match(s)
    if not m:
        return False
    rest = s[m.end():]
    return bool(CREDIT_TAIL.match(rest))


def fetch(url):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=20) as r:
        return r.read().decode("utf-8", "replace")


def resolve_song_id(arg):
    """接受歌曲ID、music.163.com 链接、163cn.tv 短链。"""
    if arg.isdigit():
        return int(arg)
    final = arg
    try:
        req = urllib.request.Request(arg, headers=HDR)
        with urllib.request.urlopen(req, timeout=20) as r:
            final = r.geturl()
    except Exception as e:
        print("短链解析失败，尝试直接正则匹配：", e, file=sys.stderr)
    for pat in (r"[?&#]id=(\d+)", r"/song/(\d+)", r"/m/song/(\d+)"):
        m = re.search(pat, final)
        if m:
            return int(m.group(1))
    raise SystemExit("无法从链接中解析歌曲ID：" + final)


def parse_lrc(lrc):
    """LRC → [(秒, 文本)]，一行多个时间戳会展开。"""
    out = []
    for line in lrc.splitlines():
        stamps = re.findall(r"\[(\d+):(\d+(?:[.:]\d+)?)\]", line)
        if not stamps:
            continue
        text = re.sub(r"\[[^\]]*\]", "", line).strip()
        for mm, ss in stamps:
            t = int(mm) * 60 + float(ss.replace(":", "."))
            out.append((t, text))
    out.sort(key=lambda x: x[0])
    return out


def normalize(s):
    return re.sub(r"\s+", "", s).lower()


def build(song_id, tol=0.6):
    detail = json.loads(fetch(
        "https://music.163.com/api/song/detail?ids=[%d]" % song_id))
    songs = detail.get("songs") or []
    if not songs:
        raise SystemExit("拿不到歌曲信息，ID 是否正确？")
    meta = songs[0]
    title = meta.get("name", "")
    artists = " / ".join(a.get("name", "") for a in meta.get("artists", []))

    data = json.loads(fetch(
        "https://music.163.com/api/song/lyric?id=%d&lv=1&kv=1&tv=-1" % song_id))
    if not data.get("lrc") or not data["lrc"].get("lyric"):
        raise SystemExit("这首歌没有歌词（可能是纯音乐或版权受限）")

    orig = [(t, s) for t, s in parse_lrc(data["lrc"]["lyric"]) if s]
    tr = data.get("tlyric") or {}
    trans = parse_lrc(tr.get("lyric", "")) if tr.get("lyric") else []

    rows, seen, dup = [], {}, 0
    for t, s in orig:
        if is_credit(s) or NOISE.match(s):
            continue
        cn = ""
        if trans:
            best = min(trans, key=lambda x: abs(x[0] - t))
            if abs(best[0] - t) <= tol and best[1]:
                cn = best[1]
        key = normalize(s)
        if key in seen:
            rows[seen[key]]["rep"] += 1
            dup += 1
            continue
        seen[key] = len(rows)
        rows.append({"raw": s, "cn": cn, "vocab": "", "gram": "",
                     "rep": 0, "skel": "", "why": ""})

    missing = sum(1 for r in rows if not r["cn"])
    print("歌曲：%s — %s" % (title, artists))
    print("唯一句 %d 条，重复 %d 条，无译文 %d 条" % (len(rows), dup, missing))
    if missing:
        print("（无译文的句子需要自己译，或改用时轴对它）", file=sys.stderr)
    return {"song": title, "artist": artists, "songId": song_id, "rows": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src", help="网易云分享链接 / 短链 / 歌曲ID")
    ap.add_argument("-o", "--out", default="song.json")
    ap.add_argument("--key", help="页面文件名（英文小写），默认用歌曲ID")
    ap.add_argument("--tol", type=float, default=0.6, help="原译文配对容差秒数")
    a = ap.parse_args()

    song_id = resolve_song_id(a.src)
    d = build(song_id, a.tol)
    d["key"] = a.key or ("s%d" % song_id)
    json.dump(d, open(a.out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("已写入", a.out, "（key=%s）" % d["key"])


if __name__ == "__main__":
    main()
