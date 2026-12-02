# -*- coding: utf-8 -*-
"""为央企找「2027 届校园招聘」入口 —— 用多查询 + 域名过滤。

上一版的问题：搜索引擎把 gov.cn 首页塞进结果，被当成命中。
这一版加三道过滤：
  1. 黑名单域名（gov.cn 首页、百科、问答）
  2. 只认 URL 里出现公司拼音/英文代号，或含 zhaopin/hotjob/campus/recruit 的
  3. 同一个 URL 被多家命中时降权（说明是通用页）
"""
from __future__ import annotations

import json
import re
import ssl
import time
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "_work" / "soe_campus_links.json"
LINK_OUT = BASE / "_work" / "soe_campus_clean.json"

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

# 指向"首页/百科/问答"这类无信息量的地址
BAD_HOST = ("gov.cn", "baike.baidu", "zhihu.com", "wikipedia", "bing.com", "duckduckgo",
            "so.com", "sogou.com", "microsoft.com", "sasac.gov.cn", "mohrss.gov.cn",
            "qcc.com", "tianyancha.com", "aiqicha.baidu")
# 明显是招聘平台的路径特征
GOOD_PATH = ("zhaopin", "recruit", "campus", "hotjob", "job", "career", "hr", "zp", "xiaoyuan")

# (公司名, 相关度, URL 中可能出现的英文/拼音代号)
TARGETS = [
    ("中国船舶集团有限公司", "core", ["cssc"]),
    ("国家电网有限公司", "core", ["sgcc"]),
    ("中国南方电网有限责任公司", "core", ["csg"]),
    ("中国华能集团有限公司", "core", ["chng", "huaneng"]),
    ("中国大唐集团有限公司", "core", ["china-cdt", "datang", "cdt"]),
    ("中国华电集团有限公司", "core", ["chd", "huadian"]),
    ("国家电力投资集团有限公司", "core", ["spic", "chint"]),
    ("中国长江三峡集团有限公司", "core", ["ctg", "sanxia"]),
    ("国家能源投资集团有限责任公司", "core", ["chnenergy", "ceic"]),
    ("东风汽车集团有限公司", "core", ["dfmc", "dongfeng"]),
    ("中国中化控股有限责任公司", "core", ["sinochem"]),
    ("中国五矿集团有限公司", "core", ["minmetals", "wukuang"]),
    ("中国钢研科技集团有限公司", "core", ["cisri", "gangyan"]),
    ("中国有色矿业集团有限公司", "core", ["cnmc"]),
    ("中国有研科技集团有限公司", "core", ["grinm", "youyan"]),
    ("矿冶科技集团有限公司", "core", ["bgrimm", "kuangye"]),
    ("中国长安汽车集团有限公司", "core", ["changan"]),
    ("中国广核集团有限公司", "core", ["cgnpc", "cgn"]),
    ("中国电气装备集团有限公司", "core", ["cee-group", "cee"]),
    ("中国资源循环集团有限公司", "core", ["zyxh", "ziyuanxunhuan"]),
    ("中国稀土集团有限公司", "adj", ["cmoc", "xitu"]),
    ("中国铝业集团有限公司", "adj", ["chalco", "chinalco"]),
    ("中国宝武钢铁集团有限公司", "adj", ["baowu", "baosteel"]),
    ("中国建材集团有限公司", "adj", ["cnbm"]),
    ("中国中车集团有限公司", "adj", ["crrc"]),
    ("中国核工业集团有限公司", "adj", ["cnnc"]),
    ("中国航天科技集团有限公司", "adj", ["spacechina", "cast"]),
    ("中国航天科工集团有限公司", "adj", ["casic"]),
    ("中国航空工业集团有限公司", "adj", ["avic"]),
    ("中国电子科技集团有限公司", "adj", ["cetc"]),
    ("中国兵器工业集团有限公司", "adj", ["norinco"]),
    ("中国石油天然气集团有限公司", "adj", ["cnpc", "petrochina"]),
    ("中国石油化工集团有限公司", "adj", ["sinopec"]),
    ("中国海洋石油集团有限公司", "adj", ["cnooc"]),
    ("中国机械工业集团有限公司", "adj", ["sinomach"]),
]

QUERIES = [
    "{n} 2027届 校园招聘",
    "{n} 2027 校招 网申",
    "{n} 招聘 官网 应届生",
]


def search(q: str):
    for base in ("https://cn.bing.com/search?q=", "https://duckduckgo.com/html/?q="):
        try:
            u = base + urllib.parse.quote(q)
            raw = urllib.request.urlopen(
                urllib.request.Request(u, headers=UA), timeout=25, context=CTX
            ).read()
            if len(raw) < 500:
                continue
            b = raw.decode("utf-8", "replace")
            res = []
            for m in re.finditer(r'<a[^>]+href="(https?://[^"]+)"[^>]*>(.*?)</a>', b, re.S):
                href = m.group(1)
                txt = re.sub(r"<[^>]+>", "", m.group(2)).strip()
                if len(txt) < 5:
                    continue
                res.append({"text": txt[:70], "url": unquote_redirect(href)[:220]})
            if res:
                return res
        except Exception:
            continue
    return []


def unquote_redirect(url: str) -> str:
    m = re.search(r"[?&]u=a1([^&]+)", url)
    if m:
        try:
            return urllib.parse.unquote(m.group(1))
        except Exception:
            pass
    return url


def host_of(u: str) -> str:
    try:
        return urllib.parse.urlparse(u).netloc.lower()
    except Exception:
        return ""


def usable(url: str, codes, name: str) -> bool:
    if not url.startswith("http"):
        return False
    h = host_of(url)
    if not h:
        return False
    if any(b in h for b in BAD_HOST):
        return False
    path = urllib.parse.urlparse(url).path.lower() + urllib.parse.urlparse(url).query.lower()
    hit_code = any(c in h or c in path for c in codes)
    hit_path = any(k in path for k in GOOD_PATH)
    # 学校就业网/招聘平台也算可用线索
    hit_school = any(k in h for k in ("job.", "career.", "jy.", "job.sjtu", "iguopin", "hotjob", "zhiye", "51job", "yingjiesheng"))
    return hit_code or hit_path or hit_school


def work(item):
    name, rel, codes = item
    out = {"name": name, "relevance": rel, "best": "", "bestText": "", "hits": []}
    for tpl in QUERIES:
        q = tpl.format(n=name)
        hits = search(q)
        good = [h for h in hits if usable(h["url"], codes, name)]
        # 去重
        seen, uniq = set(), []
        for g in good:
            if g["url"] in seen:
                continue
            seen.add(g["url"])
            uniq.append(g)
        if uniq:
            out["hits"] = uniq[:5]
            out["best"] = uniq[0]["url"]
            out["bestText"] = uniq[0]["text"]
            break
        time.sleep(0.5)
    return out


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    results = []
    with ThreadPoolExecutor(max_workers=3) as ex:
        for i, r in enumerate(ex.map(work, TARGETS), 1):
            results.append(r)
            print(f"[{i:>2}/{len(TARGETS)}] {r['name'][:20]:<22} {(r['best'] or '（无）')[:90]}")

    # 交叉去重：同一 URL 被 ≥3 家命中，说明是通用聚合页，降级
    cnt = Counter(r["best"] for r in results if r["best"])
    generic = {u for u, c in cnt.items() if c >= 3}
    for r in results:
        if r["best"] in generic:
            r["suspect"] = "多家共用，可能是聚合页"
            print(f"  [降级] {r['name']} -> {r['best']}")

    have = sum(1 for r in results if r["best"])
    LINK_OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n拿到候选链接 {have}/{len(TARGETS)}")
    print(f"已写入 {LINK_OUT}")


if __name__ == "__main__":
    main()
