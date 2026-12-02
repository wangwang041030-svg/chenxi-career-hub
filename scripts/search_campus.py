# -*- coding: utf-8 -*-
"""通过搜索引擎，为高相关度央企找到「2027 届校园招聘」的直接入口。

比抓官网首页准：搜索结果里往往直接给出招聘公告页或校招专版。
只收录搜索命中的真实 URL，命中不到就留空。
"""
from __future__ import annotations

import json
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "_work" / "soe_campus_links.json"

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

BAD = ("bing.com", "duckduckgo", "go.microsoft", "baike.baidu", "zhihu.com/question",
       "so.com", "sogou.com", "wikipedia", "microsoft.com", "baidu.com/link")

# 只查与材料/化工/锂电相关度较高的央企（core + adj 里值得投的）
TARGETS = [
    ("中国船舶集团有限公司", "core"),
    ("国家电网有限公司", "core"),
    ("中国南方电网有限责任公司", "core"),
    ("中国华能集团有限公司", "core"),
    ("中国大唐集团有限公司", "core"),
    ("中国华电集团有限公司", "core"),
    ("国家电力投资集团有限公司", "core"),
    ("中国长江三峡集团有限公司", "core"),
    ("国家能源投资集团有限责任公司", "core"),
    ("东风汽车集团有限公司", "core"),
    ("中国中化控股有限责任公司", "core"),
    ("中国五矿集团有限公司", "core"),
    ("中国钢研科技集团有限公司", "core"),
    ("中国有色矿业集团有限公司", "core"),
    ("中国有研科技集团有限公司", "core"),
    ("矿冶科技集团有限公司", "core"),
    ("中国长安汽车集团有限公司", "core"),
    ("中国广核集团有限公司", "core"),
    ("中国电气装备集团有限公司", "core"),
    ("中国资源循环集团有限公司", "core"),
    ("中国稀土集团有限公司", "adj"),
    ("中国铝业集团有限公司", "adj"),
    ("中国宝武钢铁集团有限公司", "adj"),
    ("中国建材集团有限公司", "adj"),
    ("中国中车集团有限公司", "adj"),
    ("中国核工业集团有限公司", "adj"),
    ("中国航天科技集团有限公司", "adj"),
    ("中国航天科工集团有限公司", "adj"),
    ("中国航空工业集团有限公司", "adj"),
    ("中国电子科技集团有限公司", "adj"),
    ("中国兵器工业集团有限公司", "adj"),
    ("中国石油天然气集团有限公司", "adj"),
    ("中国石油化工集团有限公司", "adj"),
    ("中国海洋石油集团有限公司", "adj"),
    ("中国机械工业集团有限公司", "adj"),
]

QUERIES = ["{n} 2027届校园招聘", "{n} 校园招聘 官网"]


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
                if any(k in href for k in BAD):
                    continue
                if len(txt) < 5:
                    continue
                res.append({"text": txt[:60], "url": href[:200]})
            if res:
                return res[:8]
        except Exception:
            continue
    return []


def canonical(url: str) -> str:
    """去掉搜索跳转参数，尽量还原真实地址。"""
    m = re.search(r"[?&]u=a1([^&]+)", url)
    if m:
        try:
            return urllib.parse.unquote(m.group(1))
        except Exception:
            pass
    return url


def work(item):
    name, rel = item
    out = {"name": name, "relevance": rel, "hits": [], "query": ""}
    for tpl in QUERIES:
        q = tpl.format(n=name)
        hits = search(q)
        if hits:
            out["query"] = q
            out["hits"] = [{"text": h["text"], "url": canonical(h["url"])} for h in hits]
            break
        time.sleep(0.6)
    return out


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    results = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        for r in ex.map(work, TARGETS):
            results.append(r)
            first = r["hits"][0]["url"] if r["hits"] else "（无结果）"
            print(f"[{len(results):>2}/{len(TARGETS)}] {r['name'][:22]:<24} {first[:88]}")
    have = sum(1 for r in results if r["hits"])
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n搜到结果 {have}/{len(TARGETS)}，已写入 {OUT}")


if __name__ == "__main__":
    main()
