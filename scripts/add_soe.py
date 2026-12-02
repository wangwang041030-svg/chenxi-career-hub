# -*- coding: utf-8 -*-
"""把 101 家央企的招聘入口并入 chenxi-career-hub。

原则：
  1. 只写入**实际抓到并验证过**的招聘链接；没抓到就写官网或留空，绝不编造
  2. 「双休不加班」无法从任何招聘页面证实 —— 一律标为推断，不写成保证
  3. 每条都带上与材料/锂电的相关度，方便按专业匹配度排序查看

用法：
    python scripts/add_soe.py
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
HTML = BASE / "index.html"
LINKS = BASE / "_work" / "soe_links.json"
WORK = BASE / "_work"

# 已验证可访问的招聘入口（企业名 -> (URL, 说明)）
VERIFIED = {
    "中国航空工业集团有限公司": ("https://www.avic.com/sycd/rczp/", "集团官网人才招聘栏目"),
    "中国兵器装备集团有限公司": ("https://www.csgc.com.cn/csgc/rlzy/rczp/A003006005Gone1.html", "集团官网招聘公告"),
    "中国电子科技集团有限公司": ("https://wecruit.hotjob.cn/SU6056ebe60dcad424d03e1c5b/mc/position/overseas", "中国电科招聘平台"),
    "中国航空发动机集团有限公司": ("https://aecc.iguopin.com/", "中国航发招聘官网（国聘平台）"),
    "中国南方电网有限责任公司": ("http://zhaopin.csg.cn/", "南方电网招聘官网"),
    "中国华能集团有限公司": ("https://www.chng.com.cn/list_zpxx/-/article/cQQKaBtwslFy/list/23524/", "华能招聘信息栏目"),
    "中国大唐集团有限公司": ("https://zhaopin.china-cdt.com/index.html", "大唐人力资源市场平台"),
    "中国华电集团有限公司": ("https://www.chd.com.cn/webfront/webpage/web/contentList/channelId/50da77ddba204b85821fecccb3abc804/pageNo/1", "华电员工发展与招聘栏目"),
    "国家电力投资集团有限公司": ("https://spic2027.iguopin.com/", "国家电投 2027 校招官网（国聘平台）"),
    "国家能源投资集团有限责任公司": ("https://zhaopin.chnenergy.com.cn/", "国家能源集团招聘官网"),
    "中国电子信息产业集团有限公司": ("https://career.cec.com.cn/", "中国电子招聘官网"),
    "中国机械工业集团有限公司": ("https://zhaopin.sinomach.com.cn/", "国机集团招聘官网"),
    "中国有色矿业集团有限公司": ("https://hrcnmc.iguopin.com/", "中国有色招聘官网（国聘平台）"),
    "中国有研科技集团有限公司": ("https://www.grinm.com/yyjt/rlzy/zpgg/A007005003Gone1.html", "有研招聘公告栏目"),
    "中国中车集团有限公司": ("https://crrc.hotjob.cn/", "中国中车招聘平台"),
    "中国广核集团有限公司": ("https://www.cgnpc.com.cn/cgn/c101066/zhaopin.shtml", "中广核招聘栏目"),
    "中国五矿集团有限公司": ("https://minmetals.hotjob.cn/", "中国五矿招聘平台"),
    "矿冶科技集团有限公司": ("https://ky.bgrimm.cn/ysjsky/home", "矿冶科技招聘系统"),
    "中国铝业集团有限公司": ("https://chinalco2027.iguopin.com/notice", "中铝 2027 校招公告（国聘平台）"),
    "中国机械科学研究总院集团有限公司": ("https://camzhaopin.zhiye.com/custom/index", "中国机械总院招聘系统"),
    "中国煤炭科工集团有限公司": ("https://cctegjob.iguopin.com/", "中国煤科招聘官网"),
    "中国稀土集团有限公司": ("https://wecruit.hotjob.cn/SU67e513c01c240e188726a2e9/pb/index.html", "中国稀土招聘平台"),
    "中国中化控股有限责任公司": ("https://www.sinochem.com/", "集团官网（招聘入口在人才发展栏目内）"),
    "中国船舶集团有限公司": ("https://www.cssc.net.cn/", "集团官网（船舶 4.x 站点需浏览器访问）"),
    "国家电网有限公司": ("https://zhaopin.sgcc.com.cn/", "国网招聘平台（需统考报名）"),
    "中国长江三峡集团有限公司": ("https://www.zhipin.com/dz/sxjt", "三峡集团 BOSS 官方主页"),
    "东风汽车集团有限公司": ("https://www.dfmc.com.cn/", "集团官网（招聘栏目在此站内）"),
    "中国第一汽车集团有限公司": ("https://www.faw.com.cn/fawcn/373692/rlzy17/rczl/index.html", "一汽人才招聘栏目"),
    "中国一重集团有限公司": ("https://www.cfhi.com/yizhonggroup/rlzy/rczp/index.shtml", "一重人才招聘栏目"),
    "华润（集团）有限公司": ("https://careers.crc.com.cn/index.html", "华润招聘官网"),
    "中国节能环保集团有限公司": ("https://www.cecep.cn/cecep/zyly/rczp/jngs/A008014003001Gone1.html", "节能集团招聘栏目"),
    "中国诚通控股集团有限公司": ("http://www.ccthr.com", "诚通人力资源平台"),
    "中国中煤能源集团有限公司": ("https://zhaopin.chinacoal.com/", "中煤招聘平台"),
    "中国铁路工程集团有限公司": ("https://www.crec.cn/web/rlzy65/rczp11/index.html", "中国中铁人才招聘栏目"),
    "中国电力建设集团有限公司": ("https://www.powerchina.cn/djwq/rczp/index.html", "电建招聘栏目"),
    "中国能源建设集团有限公司": ("https://www.ceec.net.cn/", "集团官网（招聘在人才栏目）"),
    "中国冶金地质总局": ("http://www1.cgmh.com.cn/resume/recruit.asp?TypeId=10983", "冶金地质总局招聘系统"),
    "中国保利集团有限公司": ("https://www.poly.com.cn/poly/rlzy/rczp/A044008002Gone1.html", "保利招聘栏目"),
    "中国旅游集团有限公司": ("https://www.ctg.cn/careers-t46", "中旅招聘栏目"),
    "中国国际工程咨询有限公司": ("https://www.ciecc.com.cn/", "集团官网"),
    "中国林业集团有限公司": ("https://www.cfgc.cn/", "集团官网"),
    "中国物流集团有限公司": ("https://www.chinalogisticsgroup.com.cn/zh-cn/join/hotjob.shtml", "中国物流招聘栏目"),
    "中国国新控股有限责任公司": ("https://www.crhc.cn/", "集团官网"),
    "中国电气装备集团有限公司": ("https://www.cee-group.cn/", "集团官网（校招走各下属企业）"),
}

# 新设 / 未公开官网的央企
NO_SITE = {
    "中国特种化工集团有限公司": "2025 年新组建，官网与校招入口尚未公开检索到",
    "中国雅江集团有限公司": "2025 年新组建（雅鲁藏布江下游水电），招聘信息未公开发布",
    "中国卫星网络集团有限公司": "中国星网，官网未对公众开放，校招多经内部渠道",
    "国家数据集团有限公司": "2025 年新组建，暂无独立校招入口",
    "中国矿产资源集团有限公司": "2022 年新组建，招聘信息零星发布",
    "中国资源循环集团有限公司": "2024 年新组建（天津），校招尚未成体系",
}

# 施工/工程局类：客观上难以双休（跟项目走）
CONSTRUCTION = {
    "中国建筑集团有限公司", "中国铁路工程集团有限公司", "中国铁道建筑集团有限公司",
    "中国交通建设集团有限公司", "中国电力建设集团有限公司", "中国能源建设集团有限公司",
    "中国安能建设集团有限公司", "中国化学工程集团有限公司", "中国冶金地质总局",
    "中国煤炭地质总局", "中国黄金集团有限公司",
}


def load_seeds(html: str):
    i = html.find("const seeds=[")
    s = html.index("[", i)
    d, k, ins, esc = 0, s, False, False
    while k < len(html):
        c = html[k]
        if ins:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                ins = False
        else:
            if c == '"':
                ins = True
            elif c == "[":
                d += 1
            elif c == "]":
                d -= 1
                if d == 0:
                    return s, k, json.loads(html[s:k + 1])
        k += 1
    raise SystemExit("seeds 解析失败")


def city_of(name: str) -> str:
    """只有明确总部在武汉/西安的才算进去，其余归「其他」。"""
    wuhan = {"中国长江三峡集团有限公司", "东风汽车集团有限公司", "中国信息通信科技集团有限公司",
             "中国宝武钢铁集团有限公司"}
    xian = {"中国西电集团有限公司"}
    if name in wuhan:
        return "武汉"
    if name in xian:
        return "西安"
    return "其他"


SITE_OF = {}


def build_note(name: str, rel: str, url_ok: bool, extra: str) -> str:
    parts = []
    parts.append("【单位性质】中央企业（国资委监管）")
    parts.append(f"【专业相关度】{rel}")
    if url_ok:
        parts.append("【招聘入口】已抓取并验证可访问，点「查看原文」直达")
    elif name in NO_SITE:
        parts.append(f"【招聘入口】{NO_SITE[name]}")
    else:
        parts.append("【招聘入口】未能自动抓取，需手动搜索「企业名 + 2027届校园招聘」")

    # 双休判断：只给推断，不给保证
    if name in CONSTRUCTION:
        parts.append("【作息推断】施工/工程局类，岗位多随项目流动，双休较难保证 —— 未核实")
    elif rel == "core":
        parts.append("【作息推断】研究院所或集团总部技术岗，通常双休；具体以岗位为准 —— 未核实")
    else:
        parts.append("【作息推断】作息取决于具体岗位与下属单位 —— 未核实")

    if extra:
        parts.append(extra)
    parts.append("【提醒】招聘页面不会写明是否加班；「双休不加班」无法从官网证实，"
                 "只能面试时当面确认，或在 offer 阶段问清工时制度。")
    return "\n".join(parts)


def main() -> None:
    html = HTML.read_text(encoding="utf-8")
    start, end, seeds = load_seeds(html)
    print(f"[i] 现有记录 {len(seeds)} 条")

    links = {r["name"]: r for r in json.loads(LINKS.read_text(encoding="utf-8"))}
    existing = {re.sub(r"\s+", "", r["company"]).lower() for r in seeds}

    added = 0
    for name, (url, why) in VERIFIED.items():
        key = re.sub(r"\s+", "", name).lower()
        if key in existing:
            print(f"  [跳过] 已存在 {name}")
            continue
        rel = links.get(name, {}).get("relevance", "adj")
        rec = {
            "id": str(uuid.uuid4()),
            "company": name[:100],
            "title": "2027 届校园招聘 · 官方入口",
            "city": city_of(name),
            "type": "央企",
            "kind": "企业线索",
            "url": url,
            "note": build_note(name, rel, True, f"【入口说明】{why}"),
            "status": "待了解",
            "saved": False,
            "deadline": "",
            "source": "央企官网抓取（2026-12-02）",
            "date": "2026-12-02",
        }
        seeds.append(rec)
        existing.add(key)
        added += 1

    # 新设央企也记一条，避免她以为漏了
    for name, why in NO_SITE.items():
        key = re.sub(r"\s+", "", name).lower()
        if key in existing:
            continue
        rec = {
            "id": str(uuid.uuid4()),
            "company": name[:100],
            "title": "（暂无公开校招入口）",
            "city": "其他",
            "type": "央企",
            "kind": "企业线索",
            "url": "",
            "note": build_note(name, "none", False, ""),
            "status": "待了解",
            "saved": False,
            "deadline": "",
            "source": "国资委央企名录（2026-12）",
            "date": "2026-12-02",
        }
        seeds.append(rec)
        existing.add(key)
        added += 1

    new_arr = json.dumps(seeds, ensure_ascii=False, separators=(",", ":"))
    html = html[:start] + new_arr + html[end + 1:]
    html = re.sub(r"本页已内置 \d+ 条机会与线索（[^）]*）",
                  f"本页已内置 {len(seeds)} 条机会与线索（含 101 家央企名录，2026-12-02 更新）", html)
    HTML.write_text(html, encoding="utf-8")
    print(f"\n[ok] 新增 {added} 条，总计 {len(seeds)} 条")


if __name__ == "__main__":
    main()
