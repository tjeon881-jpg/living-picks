#!/usr/bin/env python3
"""살림픽 UTM 파라미터 가이드·빌드 검사 (2026-12-23 보강).

실행: python3 -m pytest ai-revenue/living-picks-site/test_build_utm.py -q
브라우저 불필요(HTML·설정·허용목록만 검사). 클라이언트 기록은 2026-12-23 Playwright 로 별도 실측.
"""
import copy
import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def _load_build():
    spec = importlib.util.spec_from_file_location("living_picks_build", HERE / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_build_check_passes():
    r = subprocess.run([sys.executable, str(HERE / "build.py"), "--check"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    assert "✓" in r.stdout


def test_tracking_config_valid():
    b = _load_build()
    guides = b.load_guides()
    assert b.validate_tracking(guides) == []
    cfg = b.utm_config(guides)
    assert cfg["allow"]["utm_source"] == ["threads", "instagram"]
    assert cfg["allow"]["utm_medium"] == ["social"]
    assert cfg["allow"]["utm_campaign"] == ["winter-humidifier"]
    assert cfg["allow"]["utm_content"] == ["cta-A", "cta-B", "cta-C"]


def test_disallowed_utm_value_is_rejected():
    b = _load_build()
    guides = copy.deepcopy(b.load_guides())
    guides["tracking"]["utm"]["allow"]["utm_source"].append("email")
    problems = b.validate_tracking(guides)
    assert any("허용 밖" in p for p in problems), problems
    # 허용 밖 값은 index.html 설정에도 실리지 않는다
    cfg = b.utm_config(guides)
    assert "email" not in cfg["allow"]["utm_source"]


def test_utm_example_outside_allowlist_is_rejected():
    b = _load_build()
    guides = copy.deepcopy(b.load_guides())
    guides["tracking"]["utm"]["examples"][0] = (
        "https://tjeon881-jpg.github.io/living-picks/?utm_source=threads&utm_medium=social"
        "&utm_campaign=winter-humidifier&utm_content=cta-Z"
    )
    problems = b.validate_tracking(guides)
    assert any("허용목록 밖" in p for p in problems), problems


def test_utm_guide_lists_six_links():
    b = _load_build()
    guides = b.load_guides()
    links = b.utm_links(guides)
    assert len(links) == 6
    for link in links:
        assert link["url"].startswith(b.UTM_BASE + "?")
        assert "utm_source=" + link["source"] in link["url"]
        assert "utm_content=" + link["content"] in link["url"]
    text = b.utm_guide_text(guides)
    assert text.count("utm_source=") >= 6
    assert "localStorage" in text


def test_index_html_has_utm_block_and_no_external_call():
    html = (HERE / "index.html").read_text(encoding="utf-8")
    assert "<!-- 유입 추적(UTM): 시작 -->" in html and "<!-- 유입 추적(UTM): 끝 -->" in html
    start = html.index("<!-- 유입 추적(UTM): 시작 -->")
    end = html.index("<!-- 유입 추적(UTM): 끝 -->")
    block = html[start:end]
    assert 'id="utm-config"' in block
    assert "livingpicks_utm_v1" in block and "livingpicks_clicks_v1" in block
    # 외부로 보내는 코드가 없어야 한다(외부 전송·쿠키 0)
    for banned in ("fetch(", "XMLHttpRequest", "sendBeacon", "document.cookie", "navigator.sendBeacon"):
        assert banned not in block
    # 개인정보 문구가 UTM 사실을 반영
    assert "localStorage" in html
