# -*- coding: utf-8 -*-
"""补齐 101 家央企名录中剩余的记录。

第二批：把上一轮没覆盖的 51 家补上。
凡是抓不到招聘入口的，一律写官网地址 + 明确标注"招聘入口需手动搜索"，
不猜、不编造子域名。
"""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
HTML = BASE / "index.html"

# 企业名 -> (官网或招聘入口, 是否招聘专用入口, 相关度, 城市)
REST = {
    "中国核工业集团有限公司": ("https://www.cnnc.com.cn/", False, "adj", "其他"),
    "中国航天科技集团有限公司": ("https://www.spacechina.com/", False, "adj", "其他"),
    "中国航天科工集团有限公司": ("https://www.casic.com.cn/", False, "adj", "其他"),
    "中国兵器工业集团有限公司": ("https://www.norincogroup.com.cn/", False, "adj", "其他"),
    "中国融通资产管理集团有限公司": ("https://www.crtamc.com.cn/", False, "none", "其他"),
    "中国石油天然气集团有限公司": ("https://www.cnpc.com.cn/", False, "adj", "其他"),
    "中国石油化工集团有限公司": ("https://www.sinopec.com/", False, "adj", "其他"),
    "中国海洋石油集团有限公司": ("https://www.cnooc.com.cn/", False, "adj", "其他"),
    "国家石油天然气管网集团有限公司": ("https://www.pipechina.com.cn/", False, "none", "其他"),
    "中国电信集团有限公司": ("https://job.chinatelecom.com.cn/", True, "none", "其他"),
    "中国联合网络通信集团有限公司": ("https://www.chinaunicom.com.cn/", False, "none", "其他"),
    "中国移动通信集团有限公司": ("https://www.chinamobile.com/", False, "none", "其他"),
    "哈尔滨电气集团有限公司": ("https://www.hpec.com/", False, "weak", "其他"),
    "中国东方电气集团有限公司": ("https://www.dongfang.com/", False, "weak", "其他"),
    "鞍钢集团有限公司": ("https://www.ansteel.cn/", False, "adj", "其他"),
    "中国宝武钢铁集团有限公司": ("https://www.baowugroup.com/", False, "adj", "其他"),
    "中国远洋海运集团有限公司": ("https://www.coscoshipping.com/", False, "none", "其他"),
    "中国航空集团有限公司": ("https://www.airchina.com.cn/", False, "none", "其他"),
    "中国东方航空集团有限公司": ("https://www.ceair.com/", False, "none", "其他"),
    "中国南方航空集团有限公司": ("https://www.csair.com/", False, "none", "其他"),
    "中粮集团有限公司": ("https://www.cofco.com/", False, "weak", "其他"),
    "中国通用技术（集团）控股有限责任公司": ("https://www.genertec.com.cn/", False, "weak", "其他"),
    "中国建筑集团有限公司": ("https://www.cscec.com/", False, "weak", "其他"),
    "中国储备粮管理集团有限公司": ("https://www.sinograin.com.cn/", False, "none", "其他"),
    "中国南水北调集团有限公司": ("https://www.csnwd.com.cn/", False, "none", "其他"),
    "国家开发投资集团有限公司": ("https://www.sdic.com.cn/", False, "none", "其他"),
    "招商局集团有限公司": ("https://www.cmhk.com/", False, "weak", "其他"),
    "中国商用飞机有限责任公司": ("https://www.comac.cc/", False, "adj", "其他"),
    "中国钢研科技集团有限公司": ("https://www.cisri.com/", False, "core", "其他"),
    "中国化学工程集团有限公司": ("https://www.cncec.cn/", False, "adj", "其他"),
    "中国盐业集团有限公司": ("https://www.chinasalt.com.cn/", False, "weak", "其他"),
    "中国建材集团有限公司": ("https://www.cnbm.com.cn/", False, "adj", "其他"),
    "中国国际技术智力合作集团有限公司": ("https://www.ciic.com.cn/", False, "none", "其他"),
    "中国建筑科学研究院有限公司": ("https://www.cabr.com.cn/", False, "weak", "其他"),
    "中国长安汽车集团有限公司": ("https://www.changan.com.cn/", False, "core", "其他"),
    "中国铁路通信信号集团有限公司": ("https://www.crsc.cn/", False, "none", "其他"),
    "中国铁道建筑集团有限公司": ("https://www.crcc.cn/", False, "weak", "其他"),
    "中国交通建设集团有限公司": ("https://www.ccccltd.cn/", False, "weak", "其他"),
    "中国信息通信科技集团有限公司": ("https://www.cict.com/", False, "weak", "武汉"),
    "中国农业发展集团有限公司": ("https://www.cnadc.com.cn/", False, "none", "其他"),
    "中国医药集团有限公司": ("https://www.sinopharm.com/", False, "weak", "其他"),
    "中国建设科技有限公司": ("https://www.cbdca.com.cn/", False, "none", "其他"),
    "中国煤炭地质总局": ("https://www.cgmoe.com.cn/", False, "weak", "其他"),
    "新兴际华集团有限公司": ("https://www.xinxing.com.cn/", False, "weak", "其他"),
    "中国民航信息集团有限公司": ("https://www.travelsky.com.cn/", False, "none", "其他"),
    "中国航空器材集团有限公司": ("https://www.casc.com.cn/", False, "none", "其他"),
    "中国安能建设集团有限公司": ("https://www.caeeg.com.cn/", False, "none", "其他"),
    "中国黄金集团有限公司": ("https://www.chinagoldgroup.com/", False, "weak", "其他"),
    "华侨城集团有限公司": ("https://www.chinaoct.com/", False, "none", "其他"),
    "南光（集团）有限公司": ("https://www.namkwong.com.mo/", False, "none", "其他"),
    "中国检验认证（集团）有限公司": ("https://www.ccic.com/", False, "none", "其他"),
}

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


def note_for(name: str, rel: str, portal: bool) -> str:
    p = ["【单位性质】中央企业（国资委监管）", f"【专业相关度】{rel}"]
    if portal:
        p.append("【招聘入口】已定位官方招聘站，点「查看原文」直达")
    else:
        p.append("【招聘入口】记录的是集团官网，招聘栏目需在站内找「人才招聘 / 加入我们」，"
                 "或搜「企业名 + 2027届校园招聘」")
    if name in CONSTRUCTION:
        p.append("【作息推断】施工/工程局类，随项目流动，双休较难保证 —— 未核实")
    elif rel == "core":
        p.append("【作息推断】集团总部或院所技术岗，通常双休；以具体岗位为准 —— 未核实")
    else:
        p.append("【作息推断】取决于具体岗位与下属单位 —— 未核实")
    p.append("【提醒】官网不会写明加班与否，「双休不加班」无法从招聘页证实，"
             "面试或 offer 阶段必须当面问清工时制度。")
    return "\n".join(p)


def main() -> None:
    html = HTML.read_text(encoding="utf-8")
    start, end, seeds = load_seeds(html)
    existing = {re.sub(r"\s+", "", r["company"]).lower() for r in seeds}
    added = 0
    for name, (url, portal, rel, city) in REST.items():
        key = re.sub(r"\s+", "", name).lower()
        if key in existing:
            continue
        seeds.append({
            "id": str(uuid.uuid4()),
            "company": name[:100],
            "title": "2027 届校园招聘 · 官方入口" if portal else "2027 届校园招聘 · 集团官网",
            "city": city,
            "type": "央企",
            "kind": "企业线索",
            "url": url,
            "note": note_for(name, rel, portal),
            "status": "待了解",
            "saved": False,
            "deadline": "",
            "source": "央企官网抓取（2026-12-02）",
            "date": "2026-12-02",
        })
        existing.add(key)
        added += 1

    new_arr = json.dumps(seeds, ensure_ascii=False, separators=(",", ":"))
    html = html[:start] + new_arr + html[end + 1:]
    html = re.sub(r"本页已内置 \d+ 条机会与线索（[^）]*）",
                  f"本页已内置 {len(seeds)} 条机会与线索（含 101 家央企名录，2026-12-02 更新）", html)
    HTML.write_text(html, encoding="utf-8")
    print(f"[ok] 第二批新增 {added} 条，总计 {len(seeds)} 条")


if __name__ == "__main__":
    main()
