# -*- coding: utf-8 -*-
"""把 38 条岗位并入 chenxi-career-hub 的 index.html。

做四件事：
  1. 读取 index.html 里内嵌的 seeds 数组（349 条）
  2. 读入 career-hub-import-38.json，转换字段后追加（去重）
  3. 删掉三处 UI 文案：左上角「晨曦」、中间「武汉/西安优先…」、左下角「王晨曦」
  4. 把写死的「349」改成实际条数

用法：
    python scripts/merge_chenxi.py
"""
from __future__ import annotations

import json
import re
import sys
import uuid
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent          # 仓库根目录
SRC_HTML = BASE / "index.html"
IMPORT_JSON = Path(r"C:\Users\cxwan\AppData\Local\Temp\codex-file-preview-x7XGtn\career-hub-import-38.json")
OUT_HTML = BASE / "index.html"

# 站点只接受这些枚举值，其余归入"其他"
CITY_OK = {"武汉", "西安"}
TYPE_OK = {"央企", "国企"}
KIND_OK = {"招聘公告", "企业线索"}
STATUS_OK = {"待了解", "准备投递", "已投递", "笔试", "面试", "已获Offer", "未通过", "已结束"}


def find_seeds_array(html: str):
    """返回 (start, end) —— seeds 数组 '[' 到 ']' 的下标。"""
    i = html.find("const seeds=[")
    if i < 0:
        raise SystemExit("找不到 const seeds=[")
    start = html.index("[", i)
    depth, k = 0, start
    in_str, esc = False, False
    while k < len(html):
        c = html[k]
        if in_str:
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
        else:
            if c == '"':
                in_str = True
            elif c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    return start, k
        k += 1
    raise SystemExit("seeds 数组没有闭合")


def to_city(v: str) -> str:
    return v if v in CITY_OK else "其他"


def to_type(v: str) -> str:
    """站点只有 央企 / 国企 / 其他 三档。

    研究院所在国内基本是国企或事业单位性质，归到「国企」，
    否则用户按「央企/国企」筛选时会漏掉 712 所、西安热工院这类重点单位。
    """
    if v in TYPE_OK:
        return v
    if v == "研究院所":
        return "国企"
    return "其他"


def to_kind(v: str) -> str:
    return v if v in KIND_OK else "企业线索"


def to_status(v: str) -> str:
    return v if v in STATUS_OK else "待了解"


def convert(rec: dict) -> dict:
    """把导入 JSON 的单条记录，转成站点要求的形状。"""
    note = rec.get("note") or ""
    return {
        "id": str(uuid.uuid4()),
        "company": str(rec.get("company", ""))[:100],
        "title": str(rec.get("title", ""))[:150],
        "city": to_city(rec.get("city", "")),
        "type": to_type(rec.get("type", "")),
        "kind": to_kind(rec.get("kind", "")),
        "url": rec.get("url") or "",
        "note": str(note)[:10000],
        "status": to_status(rec.get("status", "")),
        "saved": rec.get("saved") is True,
        "deadline": rec.get("deadline") if re.match(r"^\d{4}-\d{2}-\d{2}$", rec.get("deadline") or "") else "",
        "source": str(rec.get("source", "手动导入"))[:150],
        "date": str(rec.get("date", ""))[:10],
    }


def dedup_key(rec: dict) -> str:
    return re.sub(r"\s+", "", f"{rec.get('company','')}|{rec.get('title','')}").lower()


def main() -> None:
    html = SRC_HTML.read_text(encoding="utf-8")

    start, end = find_seeds_array(html)
    seeds = json.loads(html[start:end + 1])
    print(f"[i] 原有种子: {len(seeds)} 条")

    payload = json.loads(IMPORT_JSON.read_text(encoding="utf-8-sig"))
    incoming = payload["records"] if isinstance(payload, dict) else payload
    print(f"[i] 待导入: {len(incoming)} 条")

    existing = {dedup_key(r) for r in seeds}
    added, skipped = [], 0
    for rec in incoming:
        conv = convert(rec)
        if not conv["company"] or not conv["title"]:
            skipped += 1
            continue
        k = dedup_key(conv)
        if k in existing:
            skipped += 1
            continue
        existing.add(k)
        added.append(conv)

    merged = seeds + added
    print(f"[i] 新增 {len(added)} 条，跳过重复/无效 {skipped} 条")
    print(f"[i] 合并后总计: {len(merged)} 条")

    # 用紧凑 JSON 替换原数组
    new_arr = json.dumps(merged, ensure_ascii=False, separators=(",", ":"))
    html = html[:start] + new_arr + html[end + 1:]

    # ---- 删掉三处文案 ----
    edits = []

    # 1) 左上角 logo：C / 晨曦 + CAREER WORKSPACE
    before = html
    html = html.replace(
        '<div class="logo">C / 晨曦<small>CAREER WORKSPACE</small></div>',
        '<div class="logo">求职工作台<small>CAREER HUB</small></div>'
    )
    if html != before:
        edits.append("左上角 logo 已替换")

    # 2) 中间 hero 的「武汉 / 西安优先 · 央国企优先 · 材料研发与工程技术」
    before = html
    html = re.sub(
        r'<p>武汉\s*/\s*西安优先[^<]*</p>',
        '',
        html
    )
    if html != before:
        edits.append("hero 里的“武汉/西安优先…”已删除")

    # 3) 左下角「王晨曦」「先进院 · 材料硕士」
    before = html
    html = html.replace('王晨曦<small>先进院 · 材料硕士</small>', '')
    if html != before:
        edits.append("左下角“王晨曦 先进院·材料硕士”已删除")

    # 4) 页脚版权里的「晨曦」
    before = html
    html = html.replace('<span>晨曦 · 求职信息站</span>', '<span>求职信息站</span>')
    if html != before:
        edits.append("页脚“晨曦 · 求职信息站”已改名")

    # 5) 写死的条数提示
    before = html
    html = re.sub(
        r'本页已内置 \d+ 条机会与线索（备份导出于 [\d-]+）',
        f'本页已内置 {len(merged)} 条机会与线索（含 {len(added)} 条新导入，备份导出于 2026-11-21）',
        html
    )
    if html != before:
        edits.append(f"写死的“349”已改为 {len(merged)}")

    # 6) 版本键改名，强制浏览器丢弃旧缓存（否则仍显示 349）
    before = html
    html = html.replace("KEY='chenxi-career-v1'", "KEY='chenxi-career-v2'")
    if html != before:
        edits.append("localStorage 键升级为 v2（避免读到旧缓存）")

    for e in edits:
        print(f"  [ok] {e}")

    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"\n[ok] 已写入 {OUT_HTML}")
    print(f"[ok] 文件大小: {OUT_HTML.stat().st_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
