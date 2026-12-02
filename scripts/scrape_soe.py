# -*- coding: utf-8 -*-
"""批量抓取 101 家央企官网的招聘入口。

策略：
  1. 先访问官网首页，校验 <title> 里确实出现该企业关键词（防止域名记错）
  2. 再从 HTML 里抽 href 含招聘/人才/recruit/hotjob/zhaopin 的链接
  3. 把结果写成 JSON，供后续合并进网站

只收录**实际抓到的链接**，抓不到就留空，绝不猜。
"""
from __future__ import annotations

import json
import re
import socket
import ssl
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "_work" / "soe_links.json"

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
TIMEOUT = 20

# (序号, 集团名称, 官网, title 里应出现的校验词, 与材料/锂电的相关度)
# 相关度：core=锂电/负极/电池直接相关，adj=材料/化工相关，weak=弱相关，none=无关
SOE = [
    (1, "中国核工业集团有限公司", "https://www.cnnc.com.cn", "核工业", "adj"),
    (2, "中国航天科技集团有限公司", "https://www.spacechina.com", "航天科技", "adj"),
    (3, "中国航天科工集团有限公司", "https://www.casic.com.cn", "航天科工", "adj"),
    (4, "中国航空工业集团有限公司", "https://www.avic.com", "航空工业", "adj"),
    (5, "中国船舶集团有限公司", "https://www.cssc.net.cn", "船舶", "core"),
    (6, "中国兵器工业集团有限公司", "https://www.norincogroup.com.cn", "兵器", "adj"),
    (7, "中国兵器装备集团有限公司", "https://www.csgc.com.cn", "兵器装备", "adj"),
    (8, "中国电子科技集团有限公司", "https://www.cetc.com.cn", "电子科技", "adj"),
    (9, "中国航空发动机集团有限公司", "https://www.aecc.cn", "航空发动机", "adj"),
    (10, "中国特种化工集团有限公司", "", "", "weak"),
    (11, "中国融通资产管理集团有限公司", "https://www.crtamc.com.cn", "融通", "none"),
    (12, "中国石油天然气集团有限公司", "https://www.cnpc.com.cn", "石油", "adj"),
    (13, "中国石油化工集团有限公司", "https://www.sinopec.com", "石化", "adj"),
    (14, "中国海洋石油集团有限公司", "https://www.cnooc.com.cn", "海洋石油", "adj"),
    (15, "国家石油天然气管网集团有限公司", "https://www.pipechina.com.cn", "管网", "none"),
    (16, "国家电网有限公司", "https://www.sgcc.com.cn", "国家电网", "core"),
    (17, "中国南方电网有限责任公司", "https://www.csg.cn", "南方电网", "core"),
    (18, "中国华能集团有限公司", "https://www.chng.com.cn", "华能", "core"),
    (19, "中国大唐集团有限公司", "https://www.china-cdt.com", "大唐", "core"),
    (20, "中国华电集团有限公司", "https://www.chd.com.cn", "华电", "core"),
    (21, "国家电力投资集团有限公司", "https://www.spic.com.cn", "电投", "core"),
    (22, "中国长江三峡集团有限公司", "https://www.ctg.com.cn", "三峡", "core"),
    (23, "中国雅江集团有限公司", "", "", "none"),
    (24, "国家能源投资集团有限责任公司", "https://www.ceic.com", "国家能源", "core"),
    (25, "中国电信集团有限公司", "https://www.chinatelecom.com.cn", "电信", "none"),
    (26, "中国联合网络通信集团有限公司", "https://www.chinaunicom.com.cn", "联通", "none"),
    (27, "中国移动通信集团有限公司", "https://www.chinamobile.com", "移动", "none"),
    (28, "中国卫星网络集团有限公司", "", "", "none"),
    (29, "国家数据集团有限公司", "", "", "none"),
    (30, "中国电子信息产业集团有限公司", "https://www.cec.com.cn", "电子信息", "adj"),
    (31, "中国第一汽车集团有限公司", "https://www.faw.com.cn", "一汽", "weak"),
    (32, "东风汽车集团有限公司", "https://www.dfmc.com.cn", "东风", "core"),
    (33, "中国一重集团有限公司", "https://www.cfhi.com", "一重", "weak"),
    (34, "中国机械工业集团有限公司", "https://www.sinomach.com.cn", "机械工业", "adj"),
    (35, "哈尔滨电气集团有限公司", "https://www.hpec.com", "电气", "weak"),
    (36, "中国东方电气集团有限公司", "https://www.dongfang.com", "东方电气", "weak"),
    (37, "鞍钢集团有限公司", "https://www.ansteel.cn", "鞍钢", "adj"),
    (38, "中国宝武钢铁集团有限公司", "https://www.baowugroup.com", "宝武", "adj"),
    (39, "中国矿产资源集团有限公司", "", "", "none"),
    (40, "中国铝业集团有限公司", "https://www.chalco.com.cn", "铝业", "adj"),
    (41, "中国远洋海运集团有限公司", "https://www.coscoshipping.com", "远洋", "none"),
    (42, "中国航空集团有限公司", "https://www.airchina.com.cn", "航空", "none"),
    (43, "中国东方航空集团有限公司", "https://www.ceair.com", "东航", "none"),
    (44, "中国南方航空集团有限公司", "https://www.csair.com", "南航", "none"),
    (45, "中国中化控股有限责任公司", "https://www.sinochem.com", "中化", "core"),
    (46, "中粮集团有限公司", "https://www.cofco.com", "中粮", "weak"),
    (47, "中国五矿集团有限公司", "https://www.minmetals.com.cn", "五矿", "core"),
    (48, "中国通用技术（集团）控股有限责任公司", "https://www.genertec.com.cn", "通用技术", "weak"),
    (49, "中国建筑集团有限公司", "https://www.cscec.com", "建筑", "weak"),
    (50, "中国储备粮管理集团有限公司", "https://www.sinograin.com.cn", "储备粮", "none"),
    (51, "中国南水北调集团有限公司", "https://www.csnwd.com.cn", "南水北调", "none"),
    (52, "国家开发投资集团有限公司", "https://www.sdic.com.cn", "开发投资", "none"),
    (53, "招商局集团有限公司", "https://www.cmhk.com", "招商局", "weak"),
    (54, "华润（集团）有限公司", "https://www.crc.com.hk", "华润", "weak"),
    (55, "中国旅游集团有限公司", "https://www.ctg.cn", "旅游", "none"),
    (56, "中国商用飞机有限责任公司", "https://www.comac.cc", "商用飞机", "adj"),
    (57, "中国节能环保集团有限公司", "https://www.cecep.cn", "节能", "weak"),
    (58, "中国国际工程咨询有限公司", "https://www.ciecc.com.cn", "工程咨询", "none"),
    (59, "中国诚通控股集团有限公司", "https://www.cctgroup.com.cn", "诚通", "none"),
    (60, "中国中煤能源集团有限公司", "https://www.chinacoal.com", "中煤", "weak"),
    (61, "中国煤炭科工集团有限公司", "https://www.ccteg.cn", "煤炭科工", "adj"),
    (62, "中国机械科学研究总院集团有限公司", "https://www.cam.com.cn", "机械科学", "adj"),
    (63, "中国钢研科技集团有限公司", "https://www.cisri.com", "钢研", "core"),
    (64, "中国化学工程集团有限公司", "https://www.cncec.cn", "化学工程", "adj"),
    (65, "中国盐业集团有限公司", "https://www.chinasalt.com.cn", "盐业", "weak"),
    (66, "中国建材集团有限公司", "https://www.cnbm.com.cn", "建材", "adj"),
    (67, "中国有色矿业集团有限公司", "https://www.cnmc.com.cn", "有色", "core"),
    (68, "中国稀土集团有限公司", "https://www.cmoc.com", "稀土", "adj"),
    (69, "中国资源循环集团有限公司", "", "", "core"),
    (70, "中国有研科技集团有限公司", "https://www.grinm.com", "有研", "core"),
    (71, "矿冶科技集团有限公司", "https://www.bgrimm.com", "矿冶", "core"),
    (72, "中国国际技术智力合作集团有限公司", "https://www.ciic.com.cn", "技术智力", "none"),
    (73, "中国建筑科学研究院有限公司", "https://www.cabr.com.cn", "建筑科学", "weak"),
    (74, "中国中车集团有限公司", "https://www.crrcgc.cc", "中车", "adj"),
    (75, "中国长安汽车集团有限公司", "https://www.changan.com.cn", "长安", "core"),
    (76, "中国铁路通信信号集团有限公司", "https://www.crsc.cn", "通信信号", "none"),
    (77, "中国铁路工程集团有限公司", "https://www.crec.cn", "铁路工程", "weak"),
    (78, "中国铁道建筑集团有限公司", "https://www.crcc.cn", "铁道建筑", "weak"),
    (79, "中国交通建设集团有限公司", "https://www.ccccltd.cn", "交通建设", "weak"),
    (80, "中国信息通信科技集团有限公司", "https://www.cict.com", "信息通信", "weak"),
    (81, "中国农业发展集团有限公司", "https://www.cnadc.com.cn", "农业发展", "none"),
    (82, "中国林业集团有限公司", "https://www.cfgc.cn", "林业", "none"),
    (83, "中国医药集团有限公司", "https://www.sinopharm.com", "医药", "weak"),
    (84, "中国保利集团有限公司", "https://www.poly.com.cn", "保利", "none"),
    (85, "中国建设科技有限公司", "https://www.cbdca.com.cn", "建设科技", "none"),
    (86, "中国冶金地质总局", "https://www.cgmh.com.cn", "冶金地质", "weak"),
    (87, "中国煤炭地质总局", "https://www.cgmoe.com.cn", "煤炭地质", "weak"),
    (88, "新兴际华集团有限公司", "https://www.xinxing.com.cn", "新兴际华", "weak"),
    (89, "中国民航信息集团有限公司", "https://www.travelsky.com.cn", "民航信息", "none"),
    (90, "中国航空器材集团有限公司", "https://www.casc.com.cn", "航空器材", "none"),
    (91, "中国电力建设集团有限公司", "https://www.powerchina.cn", "电力建设", "weak"),
    (92, "中国能源建设集团有限公司", "https://www.ceec.net.cn", "能源建设", "weak"),
    (93, "中国安能建设集团有限公司", "https://www.caeeg.com.cn", "安能", "none"),
    (94, "中国黄金集团有限公司", "https://www.chinagoldgroup.com", "黄金", "weak"),
    (95, "中国广核集团有限公司", "https://www.cgnpc.com.cn", "广核", "core"),
    (96, "华侨城集团有限公司", "https://www.oct.com.cn", "华侨城", "none"),
    (97, "南光（集团）有限公司", "https://www.namkwong.com.mo", "南光", "none"),
    (98, "中国电气装备集团有限公司", "https://www.cee-group.cn", "电气装备", "core"),
    (99, "中国物流集团有限公司", "https://www.chinalogisticsgroup.com.cn", "物流", "none"),
    (100, "中国国新控股有限责任公司", "https://www.crhc.cn", "国新", "none"),
    (101, "中国检验认证（集团）有限公司", "https://www.ccic.com", "检验认证", "none"),
]

KW = ("招聘", "人才", "recruit", "hotjob", "zhaopin", "zhiye", "career", "job", "hr.")
SKIP = ("mohrss", "gov.cn/zhengce", "javascript:", "#", "mailto:", "tel:")


def fetch(url: str):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx).read()


def decode(raw: bytes) -> str:
    m = re.search(rb'charset=["\']?([\w-]+)', raw[:4000])
    enc = m.group(1).decode("ascii", "ignore") if m else "utf-8"
    for e in (enc, "utf-8", "gb18030"):
        try:
            return raw.decode(e)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def probe(item):
    idx, name, site, token, rel = item
    out = {"idx": idx, "name": name, "site": site, "relevance": rel,
           "title": "", "ok": False, "portal": "", "links": [], "error": ""}
    if not site:
        out["error"] = "未配置官网（新设或未公开）"
        return out
    try:
        raw = fetch(site)
        html = decode(raw)
        t = re.search(r"<title>(.*?)</title>", html, re.S | re.I)
        out["title"] = re.sub(r"\s+", " ", t.group(1)).strip()[:60] if t else ""
        out["ok"] = True
        if token and token not in out["title"] and token not in html[:20000]:
            out["error"] = f"标题未含校验词「{token}」，可能是错误域名"
        found = []
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S | re.I):
            href, txt = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
            if not href or any(s in href.lower() for s in SKIP):
                continue
            if any(k in href.lower() for k in KW) or "招聘" in txt:
                if href.startswith("/"):
                    href = site.rstrip("/") + href
                elif not href.startswith("http"):
                    continue
                found.append({"text": txt[:30], "url": href[:160]})
        seen, uniq = set(), []
        for f in found:
            if f["url"] not in seen:
                seen.add(f["url"])
                uniq.append(f)
        out["links"] = uniq[:8]
        # 优先挑独立招聘门户
        for f in uniq:
            if any(k in f["url"].lower() for k in ("hotjob", "zhaopin", "career", "hr.", "recruit")):
                out["portal"] = f["url"]
                break
        if not out["portal"] and uniq:
            out["portal"] = uniq[0]["url"]
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {str(e)[:60]}"
    return out


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    results = []
    with ThreadPoolExecutor(max_workers=10) as ex:
        for r in ex.map(probe, SOE):
            results.append(r)
            flag = "OK " if r["ok"] else "-- "
            portal = r["portal"] or r["error"]
            print(f"{flag}[{r['idx']:>3}] {r['name'][:24]:<26} {portal[:70]}")

    ok = sum(1 for r in results if r["ok"])
    got = sum(1 for r in results if r["portal"])
    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n可访问 {ok}/101，拿到招聘入口 {got}/101")
    print(f"已写入 {OUT}")


if __name__ == "__main__":
    main()
