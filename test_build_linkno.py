#!/usr/bin/env python3
"""살림픽 프로필 링크 번호 매칭([1번]) · 가습기 3종 단축 링크 블록 검사 (2026-12-27).

실행: python3 -m pytest ai-revenue/living-picks-site/test_build_linkno.py -q
브라우저 불필요(HTML·guides.json 만 검사).
"""
import copy
import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load_build():
    spec = importlib.util.spec_from_file_location("living_picks_build_linkno", HERE / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_g4_has_link_no_1_and_html_shows_it():
    b = _load_build()
    guides = b.load_guides()
    g4 = next(g for g in guides["articles"] if g.get("no") == "G4")
    assert g4.get("link_no") == 1
    assert g4.get("slug") == "humidifier-ultrasonic-heated-hybrid"
    html = (HERE / "index.html").read_text(encoding="utf-8")
    # 목록 칩과 글 머리 모두 [1번] 표시 — 가습기 글에만
    assert '<a href="#humidifier-ultrasonic-heated-hybrid"><span class="kd-no">[1번]</span> 가습기 3방식 비교</a>' in html
    assert '<p class="kd-kicker"><span class="kd-no">[1번]</span> 가이드 04 · 스펙 비교</p>' in html
    assert html.count('<span class="kd-no">[1번]</span>') == 2
    for slug in ("drain-trap-silicone-vs-steel", "bathroom-mold-order", "december-deep-clean-tools"):
        assert f'<a href="#{slug}"><span class="kd-no">' not in html


def test_humidifier_short_links_present_with_sponsored_rel():
    html = (HERE / "index.html").read_text(encoding="utf-8")
    for url in ("https://link.coupang.com/a/jLPayEMJrM",
                "https://link.coupang.com/a/jLPdbUVRKu",
                "https://link.coupang.com/a/jLPb78LFNA"):
        assert f'<a class="kd-link" href="{url}" target="_blank" rel="sponsored nofollow noopener">' in html
    assert html.count('<ul class="kd-links">') == 1
    # 상단 공정위 대가성 표기는 그대로
    assert "이 페이지의 링크는 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다." in html


def test_link_no_must_be_positive_and_unique():
    b = _load_build()
    guides = copy.deepcopy(b.load_guides())
    bad = next(g for g in guides["articles"] if g.get("no") == "G4")
    bad["link_no"] = 0
    assert any("link_no" in p for p in b.validate_guides(guides)), b.validate_guides(guides)
    guides = copy.deepcopy(b.load_guides())
    first = next(g for g in guides["articles"] if g.get("no") == "G1")
    first["link_no"] = 1
    assert any("중복" in p for p in b.validate_guides(guides)), b.validate_guides(guides)


def test_links_block_rejects_non_partner_url():
    b = _load_build()
    guides = copy.deepcopy(b.load_guides())
    g4 = next(g for g in guides["articles"] if g.get("no") == "G4")
    block = next(x for x in g4["blocks"] if x.get("kind") == "links")
    block["items"][0]["url"] = "https://www.coupang.com/vp/products/123"
    problems = b.validate_guides(guides)
    assert any("단축 링크가 아닙니다" in p for p in problems), problems


def test_build_check_passes():
    r = subprocess.run([sys.executable, str(HERE / "build.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
