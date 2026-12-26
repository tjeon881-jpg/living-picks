#!/usr/bin/env python3
"""살림픽(living-picks) 페이지 빌드 — items.json + guides.json → index.html

왜 있나
  지금까지 상품을 하나 열려면 index.html의 카드 HTML을 손으로 고치고 items.json도 같이
  고쳐야 했다(두 곳이 어긋나면 링크가 다른 상품으로 가는 사고). 이 스크립트는 반대로 한다:
  items.json 과 guides.json 이 유일한 원본이고, index.html 은 거기서 다시 만들어진다.

  · open:true + partner_link 가 있는 상품만 카드로 나온다.
  · 열린 상품이 0개면 지금과 똑같은 '오픈 준비 중' 페이지가 나온다(바이트 동일 — 검증됨).
  · 열린 상품이 1개라도 있으면 히어로 배지·상태줄·카테고리 태그가 자동으로 라이브 문구로 바뀐다.
  · guides.json 의 open:true 글은 상품 카드 위에 '살림 가이드' 섹션으로 나온다.
    글만 열려 있어도(상품 0개) 페이지는 라이브다 — 상품 카드만 있는 페이지는
    쿠팡 파트너스 운영정책의 '광고 비중 과다(B등급)' 위험이 있어, 글이 본체가 된다.
    글을 전부 닫으면 글 섹션이 사라지고 '오픈 준비 중' 상태로 정확히 돌아간다.

쓰는 법 (사이트 폴더에서)
  python3 build.py                 # 미리보기 — 무엇이 바뀌는지만 출력(파일 안 씀)
  python3 build.py --check         # index.html 이 items.json·guides.json 과 맞는지 검사(맞으면 exit 0)
  python3 build.py --write         # index.html 다시 쓰기 + items.json 의 status/updated 갱신

  git add -A && git commit -m "가이드 3편 공개" && git push    # 푸시는 대표님 승인 뒤에

지켜야 하는 것 (검수 5문항과 같은 선)
  · open:true 는 status 가 verified_in_stock 이고 partner_link 가 채워진 상품만 허용한다.
  · 링크는 반드시 그 카드의 상품 링크여야 한다 — partner_link 가 비면 빌드가 멈춘다(추측 금지).
  · 공정위 대가성 표기(최상단 disclosure)는 이 스크립트가 건드리지 않는다.
  · 글은 note(미사용 명시·출처) 없이 열 수 없다 — 직접 써 본 글이 아닌 스펙 비교를
    써 본 것처럼 읽히게 두지 않는다(대표님 확정 2026-12-15: 미사용 명시 스펙비교형).
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import urllib.parse
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ITEMS = HERE / "items.json"
GUIDES = HERE / "guides.json"
PAGE = HERE / "index.html"

CATS = [
    ("kitchen", "주방"),
    ("bath", "욕실"),
    ("store", "수납"),
]

GUIDE_MARK = "  <!-- 가이드 글 -->\n"

# ── 유입 추적(UTM) — guides.json `tracking.utm` 이 허용목록의 원본 ──
#  살림픽은 정적 GitHub Pages(서버 없음). 프로필 링크 1곳에 UTM 을 붙여 출처·CTA 변형을 나누고,
#  index.html 의 인라인 스크립트가 **허용된 값만** 읽어 브라우저 localStorage 에만 남긴다.
#  외부 전송·쿠키·개인 식별 0. 허용목록 밖의 값은 읽지도 저장하지도 않는다.
UTM_PARAMS = ("utm_source", "utm_medium", "utm_campaign", "utm_content")
UTM_ALLOWED = {
    "utm_source": ("threads", "instagram"),
    "utm_medium": ("social",),
    "utm_campaign": ("winter-humidifier",),
    "utm_content": ("cta-A", "cta-B", "cta-C"),
}
UTM_BASE = "https://tjeon881-jpg.github.io/living-picks/"
UTM_START = "<!-- 유입 추적(UTM): 시작 -->"
UTM_END = "<!-- 유입 추적(UTM): 끝 -->"

UTM_SCRIPT = r"""(function(){
  "use strict";
  var el = document.getElementById("utm-config");
  if (!el) return;
  var cfg = {};
  try { cfg = JSON.parse(el.textContent || "{}"); } catch (e) { return; }
  var allow = cfg.allow || {};
  var params = ["utm_source", "utm_medium", "utm_campaign", "utm_content"];
  var KEY = "livingpicks_utm_v1";
  var CLICKS = "livingpicks_clicks_v1";
  function read(key){ try { return JSON.parse(window.localStorage.getItem(key) || "null"); } catch (e) { return null; } }
  function write(key, val){ try { window.localStorage.setItem(key, JSON.stringify(val)); } catch (e) {} }
  var qs = null;
  try { qs = new URLSearchParams(window.location.search); } catch (e) {}
  if (qs) {
    var hit = {};
    var n = 0;
    params.forEach(function(p){
      var v = qs.get(p);
      if (v && Array.isArray(allow[p]) && allow[p].indexOf(v) !== -1) { hit[p] = v; n++; }
    });
    if (n > 0) {
      var prev = read(KEY) || {};
      write(KEY, { first: prev.first || hit, last: hit, last_at: new Date().toISOString() });
    }
  }
  document.addEventListener("click", function(ev){
    var t = ev.target;
    var a = t && t.closest ? t.closest('a[rel~="sponsored"]') : null;
    if (!a) return;
    var rec = read(KEY) || {};
    var arr = read(CLICKS);
    if (!Array.isArray(arr)) arr = [];
    arr.push({ at: new Date().toISOString(), href: String(a.getAttribute("href") || "").slice(0, 500), utm: rec.last || rec.first || null });
    if (arr.length > 30) arr = arr.slice(-30);
    write(CLICKS, arr);
  });
})();"""


def esc(text: str) -> str:
    return html.escape(str(text or ""), quote=True)


def load_items() -> dict:
    with ITEMS.open(encoding="utf-8") as fh:
        return json.load(fh)


def load_guides() -> dict:
    with GUIDES.open(encoding="utf-8") as fh:
        return json.load(fh)


def open_items(items: dict, cid: str) -> list:
    for cat in items.get("categories", []):
        if cat.get("id") == cid:
            return [i for i in cat.get("items", []) if i.get("open") is True]
    return []


def open_guides(guides: dict) -> list:
    return [g for g in guides.get("articles", []) if g.get("open") is True]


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


def validate_guides(guides: dict) -> list:
    """열려는 글이 갖춰야 할 것. 미사용 명시(note)가 없으면 빌드를 멈춘다."""
    problems = []
    seen = set()
    seen_link_no: set = set()
    for g in guides.get("articles", []):
        if g.get("open") is not True:
            continue
        no = g.get("no") or "?"
        slug = (g.get("slug") or "").strip()
        if not (g.get("title") or "").strip():
            problems.append(f"{no}: title 이 비었습니다")
        if not re.match(r"^[a-z0-9][a-z0-9-]{2,59}$", slug):
            problems.append(f"{no}: slug 는 소문자·숫자·하이픈 3~60자여야 합니다 — {slug!r}")
        elif slug in seen:
            problems.append(f"{no}: slug {slug!r} 가 중복입니다")
        seen.add(slug)
        link_no = g.get("link_no")
        if link_no is not None:
            if not isinstance(link_no, int) or isinstance(link_no, bool) or link_no < 1:
                problems.append(f"{no}: link_no 는 1 이상의 정수여야 합니다 — {link_no!r}")
            elif link_no in seen_link_no:
                problems.append(f"{no}: link_no {link_no} 가 다른 글과 중복입니다")
            else:
                seen_link_no.add(link_no)
        if not (g.get("note") or "").strip():
            problems.append(f"{no}: note(미사용 명시·출처) 가 비었습니다 — 직접 써 본 글이 아니면 그 사실을 적어야 합니다")
        if not g.get("blocks"):
            problems.append(f"{no}: blocks 가 비었습니다(본문 없음)")
        for b in g.get("blocks") or []:
            kind = b.get("kind")
            if kind in ("h", "p", "callout"):
                if not (b.get("text") or "").strip():
                    problems.append(f"{no}: {kind} 블록에 text 가 없습니다")
            elif kind in ("ol", "ul"):
                if not b.get("items"):
                    problems.append(f"{no}: {kind} 블록에 items 가 없습니다")
            elif kind == "table":
                rows = b.get("rows") or []
                heads = b.get("headers") or []
                if not rows:
                    problems.append(f"{no}: table 블록에 rows 가 없습니다")
                if len(heads) < 3:
                    problems.append(f"{no}: table headers 는 3칸(항목·A·B)이어야 합니다")
                for r in rows:
                    if len(r) != len(heads):
                        problems.append(f"{no}: table 행의 칸 수가 headers 와 다릅니다 — {r!r}")
                        break
            elif kind == "links":
                links = b.get("items") or []
                if not links:
                    problems.append(f"{no}: links 블록에 items 가 없습니다")
                for it in links:
                    if not (it.get("label") or "").strip():
                        problems.append(f"{no}: links 항목에 label 이 없습니다")
                    url = (it.get("url") or "").strip()
                    if not url.startswith("https://link.coupang.com/"):
                        problems.append(f"{no}: links 항목 URL 이 쿠팡 파트너스 단축 링크가 아닙니다 — {url[:60]}")
            else:
                problems.append(f"{no}: 알 수 없는 블록 kind={kind!r}")
    return problems


def validate_tracking(guides: dict) -> list[str]:
    """UTM 허용목록·예시 URL 이 규칙 안인지. 어긋나면 빌드를 멈춘다."""
    problems: list[str] = []
    utm = (guides.get("tracking") or {}).get("utm") if isinstance(guides.get("tracking"), dict) else None
    if not isinstance(utm, dict):
        return ["tracking.utm 이 없습니다 — UTM 파라미터 안내·허용목록이 필요합니다"]
    base = (utm.get("base_url") or "").strip()
    if base != UTM_BASE:
        problems.append(f"tracking.utm.base_url 이 살림픽 주소가 아닙니다 — {base!r}")
    allow = utm.get("allow")
    if not isinstance(allow, dict):
        problems.append("tracking.utm.allow 가 없습니다")
        return problems
    if set(allow) != set(UTM_PARAMS):
        problems.append(f"tracking.utm.allow 키는 {list(UTM_PARAMS)} 여야 합니다 — {sorted(allow)}")
    for p in UTM_PARAMS:
        vals = allow.get(p)
        if not isinstance(vals, list) or not vals:
            problems.append(f"tracking.utm.allow.{p} 가 비었습니다")
            continue
        bad = [v for v in vals if v not in UTM_ALLOWED[p]]
        if bad:
            problems.append(f"tracking.utm.allow.{p} 에 허용 밖 값 {bad} — 허용: {list(UTM_ALLOWED[p])}")
    examples = utm.get("examples") or []
    if not isinstance(examples, list) or len(examples) < 2:
        problems.append("tracking.utm.examples 가 2개 미만입니다")
        examples = []
    for url in examples:
        if not isinstance(url, str) or not url.startswith(base + "?"):
            problems.append(f"예시 URL 이 base_url 로 시작하지 않습니다 — {str(url)[:70]}")
            continue
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query, keep_blank_values=True)
        for p in q:
            if p not in UTM_PARAMS:
                problems.append(f"예시 URL 에 허용 외 파라미터 {p!r} — {url[:80]}")
        for p in UTM_PARAMS:
            for v in q.get(p, []):
                if v not in (allow.get(p) or []):
                    problems.append(f"예시 URL 의 {p}={v!r} 가 허용목록 밖입니다 — {url[:80]}")
        if not all(q.get(p) for p in UTM_PARAMS):
            problems.append(f"예시 URL 에 UTM 4개 값이 다 있지 않습니다 — {url[:80]}")
    if not (utm.get("link_rule") or "").strip():
        problems.append("tracking.utm.link_rule 이 비었습니다")
    return problems


def utm_config(guides: dict) -> dict:
    """index.html 에 심는 UTM 설정(허용목록만). 값은 모두 guides.json 허용목록 안에서만 나온다."""
    utm = ((guides.get("tracking") or {}).get("utm") or {})
    allow = utm.get("allow") or {}
    clean = {p: [v for v in (allow.get(p) or []) if v in UTM_ALLOWED[p]] for p in UTM_PARAMS}
    return {
        "version": utm.get("version") or 1,
        "base_url": utm.get("base_url") or UTM_BASE,
        "allow": clean,
        "link_rule": utm.get("link_rule") or "",
    }


def utm_links(guides: dict) -> list[dict]:
    """출처·CTA 변형 조합의 UTM 링크 목록(프로필 링크에 붙여 쓴다)."""
    cfg = utm_config(guides)
    base, allow = cfg["base_url"], cfg["allow"]
    out = []
    for source in allow.get("utm_source", []):
        for content in allow.get("utm_content", []):
            q = {
                "utm_source": source,
                "utm_medium": (allow.get("utm_medium") or [""])[0],
                "utm_campaign": (allow.get("utm_campaign") or [""])[0],
                "utm_content": content,
            }
            out.append({"source": source, "content": content,
                        "url": base + "?" + urllib.parse.urlencode(q)})
    return out


def utm_guide_text(guides: dict) -> str:
    links = utm_links(guides)
    allow = utm_config(guides)["allow"]
    lines = [
        "살림픽 UTM 링크 가이드 — 프로필 링크 1곳에 붙여 씁니다(게시 글 본문 링크 금지).",
        "규칙: " + (guides.get("tracking") or {}).get("utm", {}).get("link_rule", ""),
        "허용값: " + " · ".join(f"{p}={'|'.join(allow.get(p, []))}" for p in UTM_PARAMS),
        "",
    ]
    for i, link in enumerate(links, 1):
        lines.append(f"{i:02d}. [{link['source']} · {link['content']}] {link['url']}")
    lines.append("")
    lines.append("※ 이 값은 방문자 브라우저 localStorage 에만 남고 외부로 보내지 않습니다(쿠키·개인 식별 0).")
    return "\n".join(lines)


def utm_section(page: str, guides: dict) -> str:
    """index.html 의 유입 추적 블록을 guides.json 으로 다시 만든다(양방향)."""
    pat = re.compile(re.escape(UTM_START) + r".*?" + re.escape(UTM_END), re.S)
    if not pat.search(page):
        raise SystemExit("index.html 에 '유입 추적(UTM): 시작/끝' 마커가 없습니다 — 페이지 구조가 바뀌었는지 확인하세요")
    cfg_json = json.dumps(utm_config(guides), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    block = (
        UTM_START + "\n"
        '<script id="utm-config" type="application/json">' + cfg_json + "</script>\n"
        "<script>\n" + UTM_SCRIPT + "\n</script>\n"
        + UTM_END
    )
    return pat.sub(lambda _m: block, page, count=1)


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


def guide_blocks(blocks: list) -> str:
    out = []
    for b in blocks:
        kind = b.get("kind")
        if kind == "h":
            out.append(f'      <h4>{esc(b.get("text"))}</h4>')
        elif kind == "p":
            out.append(f'      <p>{esc(b.get("text"))}</p>')
        elif kind == "callout":
            out.append(f'      <p class="kd-callout">{esc(b.get("text"))}</p>')
        elif kind in ("ol", "ul"):
            items = "\n".join(f'        <li>{esc(t)}</li>' for t in b.get("items") or [])
            out.append(f"      <{kind}>\n{items}\n      </{kind}>")
        elif kind == "table":
            heads = b.get("headers") or []
            thead = "".join(
                f'<th scope="col">{esc(h)}</th>' if i else f'<th scope="col"><span class="sr-only">항목</span></th>'
                for i, h in enumerate(heads)
            )
            rows = "\n".join(
                '        <tr><th scope="row">%s</th>%s</tr>'
                % (esc(r[0]), "".join(f"<td>{esc(c)}</td>" for c in r[1:]))
                for r in b.get("rows") or []
            )
            out.append(
                '      <table class="spec">\n'
                f"        <thead><tr>{thead}</tr></thead>\n"
                f"        <tbody>\n{rows}\n        </tbody>\n"
                "      </table>"
            )
        elif kind == "links":
            links = b.get("items") or []
            if (b.get("title") or "").strip():
                out.append(f'      <h4>{esc(b.get("title"))}</h4>')
            rows = "\n".join(
                '        <li><a class="kd-link" href="%s" target="_blank" rel="sponsored nofollow noopener">'
                '<span class="kd-link-name">%s</span>'
                '<span class="kd-go">쿠팡에서 보기 <span class="ad-label">광고</span></span></a></li>'
                % (esc(it.get("url")), esc(it.get("label")))
                for it in links
            )
            out.append('      <ul class="kd-links">\n' + rows + "\n      </ul>")
    return "\n".join(out)


def guide_article(g: dict, idx: int) -> str:
    kicker = "가이드 %02d" % idx
    kind = (g.get("kind_label") or "").strip()
    if kind:
        kicker = f"{kicker} · {esc(kind)}"
    link_no = g.get("link_no")
    if isinstance(link_no, int) and not isinstance(link_no, bool):
        kicker = f'<span class="kd-no">[{link_no}번]</span> {kicker}'
    return (
        '    <article class="guide" id="%s">\n'
        '      <p class="kd-kicker">%s</p>\n'
        "      <h3>%s</h3>\n"
        '      <p class="kd-lead">%s</p>\n'
        "%s\n"
        '      <p class="kd-note">%s</p>\n'
        "    </article>"
    ) % (
        esc(g.get("slug")),
        kicker,
        esc(g.get("title")),
        esc(g.get("lead")),
        guide_blocks(g.get("blocks") or []),
        esc(g.get("note")),
    )


def guides_section(page: str, guides: dict) -> str:
    """가이드 섹션을 다시 만든다. 열린 글이 없으면 마커만 남겨 원래 상태로 되돌린다."""
    pat = re.compile(
        r"  <!-- 가이드 글 -->\n(?:  <section class=\"guides\" id=\"guides\" aria-labelledby=\"guides-t\">\n.*?\n  </section>\n)?",
        re.S,
    )
    if not pat.search(page):
        raise SystemExit("index.html 에 '<!-- 가이드 글 -->' 마커가 없습니다 — 페이지 구조가 바뀌었는지 확인하세요")

    opened = open_guides(guides)
    if not opened:
        return pat.sub(GUIDE_MARK, page, count=1)

    body = "\n".join(guide_article(g, i) for i, g in enumerate(opened, 1))

    def _nav_label(g: dict, i: int) -> str:
        label = esc(g.get("nav_label") or g.get("title"))
        link_no = g.get("link_no")
        if isinstance(link_no, int) and not isinstance(link_no, bool):
            return '<span class="kd-no">[%d번]</span> %s' % (link_no, label)
        return "%02d %s" % (i, label)

    nav = "".join(
        '      <a href="#%s">%s</a>\n' % (esc(g.get("slug")), _nav_label(g, i))
        for i, g in enumerate(opened, 1)
    )
    block = (
        GUIDE_MARK
        + '  <section class="guides" id="guides" aria-labelledby="guides-t">\n'
        '    <h2 class="kd-h" id="guides-t">살림 가이드</h2>\n'
        '    <p class="kd-sub">비교표·순서·도구 정리. 상품을 사기 전에 확인할 것을 먼저 적습니다.</p>\n'
        '    <nav class="kd-nav" aria-label="가이드 글 목록">\n'
        f"{nav}"
        "    </nav>\n"
        f"{body}\n"
        "  </section>\n"
    )
    return pat.sub(block, page, count=1)


def badge_text(total: int, gtotal: int) -> str:
    if total:
        return "확인 완료 %d개" % total
    if gtotal:
        return "가이드 %d편 공개" % gtotal
    return "오픈 준비 중"


def status_text(total: int, gtotal: int) -> str:
    if total:
        return "생활꿀템 큐레이션 · 재고·가격을 확인한 상품만 열어 둡니다"
    if gtotal:
        return "생활꿀템 가이드 공개 · 상품은 재고·가격 확인 후 순차 오픈"
    return "생활꿀템 큐레이션 · 재고·품질 확인 후 순차 오픈 예정"


def build(page: str, items: dict, guides: dict) -> str:
    for cid, label in CATS:
        page = cat_block(page, cid, label, items)
    page = guides_section(page, guides)
    page = utm_section(page, guides)
    total = sum(len(open_items(items, cid)) for cid, _ in CATS)
    gtotal = len(open_guides(guides))
    page = re.sub(
        r'<span class="badge">[^<]*</span>',
        '<span class="badge">%s</span>' % badge_text(total, gtotal),
        page,
        count=1,
    )
    page = re.sub(
        r'(<span class="dot" aria-hidden="true"></span>\n  <span>)[^<]*(</span>)',
        lambda m: m.group(1) + status_text(total, gtotal) + m.group(2),
        page,
        count=1,
    )
    return page


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="index.html 과 items.json 상태를 실제로 쓴다")
    ap.add_argument("--check", action="store_true", help="index.html 이 items.json·guides.json 과 맞는지 검사만 한다")
    ap.add_argument("--utm-guide", action="store_true", help="UTM 링크 가이드만 출력하고 끝낸다")
    args = ap.parse_args()

    items = load_items()
    guides = load_guides()
    problems = validate(items) + validate_guides(guides) + validate_tracking(guides)
    if problems:
        print("열 수 없는 항목이 있습니다 — 빌드를 멈춥니다:", file=sys.stderr)
        for p in problems:
            print("  ·", p, file=sys.stderr)
        return 2

    if args.utm_guide:
        print(utm_guide_text(guides))
        return 0

    current = PAGE.read_text(encoding="utf-8")
    built = build(current, items, guides)
    total = sum(len(open_items(items, cid)) for cid, _ in CATS)
    gtotal = len(open_guides(guides))
    changed = built != current

    if args.check:
        if changed and not args.write:
            print("✗ index.html 이 items.json·guides.json 과 다릅니다 — `python3 build.py --write` 로 맞추세요")
            return 1
        print("✓ index.html = items.json·guides.json (열린 상품 %d개 · 글 %d편)" % (total, gtotal))
        return 0

    if not changed:
        print("변경 없음 — 열린 상품 %d개 · 글 %d편, index.html 그대로" % (total, gtotal))
        return 0

    if not args.write:
        print("[미리보기] index.html 이 이렇게 바뀝니다 — 열린 상품 %d개 · 글 %d편" % (total, gtotal))
        import difflib

        for line in difflib.unified_diff(
            current.splitlines(), built.splitlines(), "index.html(지금)", "index.html(빌드)", lineterm="", n=1
        ):
            print(line)
        print("\n실제로 쓰려면: python3 build.py --write")
        return 0

    PAGE.write_text(built, encoding="utf-8")
    if total:
        items["status"] = "live"
    elif gtotal:
        items["status"] = "guides_only"
    else:
        items["status"] = "coming_soon"
    items["updated"] = date.today().isoformat()
    items["opened_count"] = total
    items["guides_count"] = gtotal
    with ITEMS.open("w", encoding="utf-8") as fh:
        json.dump(items, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("✓ index.html 다시 씀 — 열린 상품 %d개 · 글 %d편, items.json status=%s" % (total, gtotal, items["status"]))
    print("  다음: git add -A && git commit && git push  (푸시는 대표님 승인 뒤에)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
