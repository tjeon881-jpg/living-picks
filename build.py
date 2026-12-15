#!/usr/bin/env python3
"""살림픽(living-picks) 페이지 빌드 — items.json → index.html

왜 있나
  지금까지 상품을 하나 열려면 index.html의 카드 HTML을 손으로 고치고 items.json도 같이
  고쳐야 했다(두 곳이 어긋나면 링크가 다른 상품으로 가는 사고). 이 스크립트는 반대로 한다:
  items.json 이 유일한 원본이고, index.html 은 거기서 다시 만들어진다.

  · open:true + partner_link 가 있는 상품만 카드로 나온다.
  · 열린 상품이 0개면 지금과 똑같은 '오픈 준비 중' 페이지가 나온다(바이트 동일 — 검증됨).
  · 열린 상품이 1개라도 있으면 히어로 배지·상태줄·카테고리 태그가 자동으로 라이브 문구로 바뀐다.

쓰는 법 (사이트 폴더에서)
  python3 build.py                 # 미리보기 — 무엇이 바뀌는지만 출력(파일 안 씀)
  python3 build.py --check         # index.html 이 items.json 과 맞는지 검사(맞으면 exit 0)
  python3 build.py --write         # index.html 다시 쓰기 + items.json 의 status/updated 갱신

  git add -A && git commit -m "상품 1개 오픈" && git push    # 푸시는 대표님 승인 뒤에

지켜야 하는 것 (검수 5문항과 같은 선)
  · open:true 는 status 가 verified_in_stock 이고 partner_link 가 채워진 상품만 허용한다.
  · 링크는 반드시 그 카드의 상품 링크여야 한다 — partner_link 가 비면 빌드가 멈춘다(추측 금지).
  · 공정위 대가성 표기(최상단 disclosure)는 이 스크립트가 건드리지 않는다.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ITEMS = HERE / "items.json"
PAGE = HERE / "index.html"

CATS = [
    ("kitchen", "주방"),
    ("bath", "욕실"),
    ("store", "수납"),
]

BADGE_DEFAULT = '<span class="badge">오픈 준비 중</span>'
STATUS_DEFAULT = "<span>생활꿀템 큐레이션 · 재고·품질 확인 후 순차 오픈 예정</span>"


def esc(text: str) -> str:
    return html.escape(str(text or ""), quote=True)


def load_items() -> dict:
    with ITEMS.open(encoding="utf-8") as fh:
        return json.load(fh)


def open_items(items: dict, cid: str) -> list:
    for cat in items.get("categories", []):
        if cat.get("id") == cid:
            return [i for i in cat.get("items", []) if i.get("open") is True]
    return []


def validate(items: dict) -> list:
    """열려는 상품이 검수 조건을 갖췄는지. 문제가 있으면 빌드를 멈춘다."""
    problems = []
    seen_links = {}
    for cat in items.get("categories", []):
        for it in cat.get("items", []):
            if it.get("open") is not True:
                continue
            no = it.get("no") or "?"
            if it.get("status") != "verified_in_stock":
                problems.append(f"{no}: status={it.get('status')!r} — verified_in_stock 만 열 수 있습니다")
            link = (it.get("partner_link") or "").strip()
            if not link:
                problems.append(f"{no}: partner_link 이 비었습니다(파트너스 링크 발급 전)")
            elif not re.match(r"^https://(link\.coupang\.com|www\.coupang\.com)/", link):
                problems.append(f"{no}: partner_link 가 쿠팡 주소가 아닙니다 — {link[:60]}")
            else:
                if link in seen_links:
                    problems.append(f"{no}: {seen_links[link]} 와 같은 링크입니다(상품당 1개)")
                seen_links[link] = no
            if not (it.get("card_title") or "").strip():
                problems.append(f"{no}: card_title 이 비었습니다")
            img = it.get("img") or ""
            if not img.startswith("assets/img/"):
                problems.append(f"{no}: img 경로가 assets/img/ 가 아닙니다")
            elif not (HERE / img).exists():
                problems.append(f"{no}: {img} 파일이 없습니다")
            if not (it.get("price") or "").strip():
                problems.append(f"{no}: price 가 비었습니다 — 확인한 판매가를 적어야 합니다")
    return problems


def item_block(it: dict) -> str:
    name = esc(it.get("card_title") or "")
    why = esc(it.get("why") or "")
    img = esc(it.get("img") or "")
    link = esc((it.get("partner_link") or "").strip())
    return (
        '      <div class="item">\n'
        f'        <img src="{img}" alt="{name} 사진" width="84" height="84" loading="lazy">\n'
        "        <div>\n"
        f'          <p class="name">{name}</p>\n'
        f'          <p class="why">{why}</p>\n'
        f'          <a class="go" href="{link}" target="_blank" rel="sponsored nofollow noopener">'
        '쿠팡에서 보기 <span class="ad-label">광고</span></a>\n'
        "        </div>\n"
        "      </div>"
    )


def cat_block(page: str, cid: str, label: str, items: dict) -> str:
    """해당 카테고리 article 하나를 items.json 기준으로 다시 만든다.

    열린 상품 0개일 때도 '닫힌 카드'로 다시 그린다 — 그래야 상품을 닫았을 때
    페이지가 원래의 '준비 중' 상태로 정확히 되돌아간다(한 방향 빌드가 아니다).
    """
    pat = re.compile(
        r'    <!-- %s -->\n    <article class="cat-card[^"]*" id="%s" aria-labelledby="%s-t">\n.*?\n    </article>'
        % (label, cid, cid),
        re.S,
    )
    m = pat.search(page)
    if not m:
        raise SystemExit(f"index.html 에서 '{label}' 카드 블록을 찾지 못했습니다 — 페이지 구조가 바뀌었는지 확인하세요")

    cat = next(c for c in items["categories"] if c["id"] == cid)
    opened = open_items(items, cid)
    no = {"kitchen": "01", "bath": "02", "store": "03"}[cid]
    head = (
        '    <!-- %s -->\n'
        '    <article class="cat-card%s" id="%s" aria-labelledby="%s-t">\n'
        '      <div class="cat-top">\n'
        '        <span class="cat-no" aria-hidden="true">%s</span>\n'
        '        <h2 id="%s-t">%s</h2>\n'
        "      </div>\n"
        "      <p>%s</p>\n"
    ) % (
        label,
        "" if opened else " is-soon",
        cid,
        cid,
        no,
        cid,
        esc(cat.get("name") or label),
        esc(cat.get("tagline") or ""),
    )
    tail = (
        '      <span class="tag">%d개 확인 완료</span>\n%s\n    </article>'
        % (len(opened), "\n".join(item_block(i) for i in opened))
        if opened
        else '      <span class="tag">준비 중</span>\n    </article>'
    )
    return page[: m.start()] + head + tail + page[m.end():]


def build(page: str, items: dict) -> str:
    for cid, label in CATS:
        page = cat_block(page, cid, label, items)
    total = sum(len(open_items(items, cid)) for cid, _ in CATS)
    page = re.sub(
        r'<span class="badge">[^<]*</span>',
        '<span class="badge">%s</span>' % ("확인 완료 %d개" % total if total else "오픈 준비 중"),
        page,
        count=1,
    )
    page = re.sub(
        r'(<span class="dot" aria-hidden="true"></span>\n  <span>)[^<]*(</span>)',
        lambda m: m.group(1)
        + ("생활꿀템 큐레이션 · 재고·가격을 확인한 상품만 열어 둡니다" if total
           else "생활꿀템 큐레이션 · 재고·품질 확인 후 순차 오픈 예정")
        + m.group(2),
        page,
        count=1,
    )
    return page


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="index.html 과 items.json 상태를 실제로 쓴다")
    ap.add_argument("--check", action="store_true", help="index.html 이 items.json 과 맞는지 검사만 한다")
    args = ap.parse_args()

    items = load_items()
    problems = validate(items)
    if problems:
        print("열 수 없는 상품이 있습니다 — 빌드를 멈춥니다:", file=sys.stderr)
        for p in problems:
            print("  ·", p, file=sys.stderr)
        return 2

    current = PAGE.read_text(encoding="utf-8")
    built = build(current, items)
    total = sum(len(open_items(items, cid)) for cid, _ in CATS)
    changed = built != current

    if args.check:
        if changed and not args.write:
            print("✗ index.html 이 items.json 과 다릅니다 — `python3 build.py --write` 로 맞추세요")
            return 1
        print("✓ index.html = items.json (열린 상품 %d개)" % total)
        return 0

    if not changed:
        print("변경 없음 — 열린 상품 %d개, index.html 그대로" % total)
        return 0

    if not args.write:
        print("[미리보기] index.html 이 이렇게 바뀝니다 — 열린 상품 %d개" % total)
        import difflib

        for line in difflib.unified_diff(
            current.splitlines(), built.splitlines(), "index.html(지금)", "index.html(빌드)", lineterm="", n=1
        ):
            print(line)
        print("\n실제로 쓰려면: python3 build.py --write")
        return 0

    PAGE.write_text(built, encoding="utf-8")
    items["status"] = "live" if total else "coming_soon"
    items["updated"] = date.today().isoformat()
    items["opened_count"] = total
    with ITEMS.open("w", encoding="utf-8") as fh:
        json.dump(items, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("✓ index.html 다시 씀 — 열린 상품 %d개, items.json status=%s" % (total, items["status"]))
    print("  다음: git add -A && git commit && git push  (푸시는 대표님 승인 뒤에)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
