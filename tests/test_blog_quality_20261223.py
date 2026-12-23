from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


def test_high_fever_page_uses_kdca_guidance_and_disclaimer():
    html = read("kor/column/high-fever-myths-children-2026.html")
    assert "참고용 일반 정보" in html
    assert "질병관리청" in html
    assert "38.0℃" in html
    assert "하정훈" not in html
    assert "재검토 2026-12-23" in html or "재검토: 2026-12-23" in html


def test_maplestory_m_page_does_not_promise_unverified_thirty_minutes():
    html = read("kor/column/maplestory-m-250-level-union-guide-2026.html")
    assert "<title>메이플스토리M 250레벨·유니온 연동 확인 순서" in html
    assert "30분 컷" not in html
    assert "30분 안에 끝난다고 약속하지 않습니다" in html
    assert '"dateModified":"2026-08-11"' in html


def test_crimson_starter_does_not_promise_500_silver():
    html = read("kor/column/crimson-desert-starter-gear-guide-2026.html")
    assert "500실버" not in html.split("<body", 1)[0]
    assert "붉은사막500실버" not in html
    assert "2026년 3월 19일" in html


def test_medical_pages_drop_unverified_specialist_authorship():
    pages = [
        "kor/column/newborn-jaundice-breastfeeding-2026.html",
        "kor/column/roseola-fever-rash-baby-2026.html",
        "kor/column/sacral-dimple-baby-guide-2026.html",
        "kor/column/toe-walking-autism-children-2026.html",
        "kor/column/pediatric-appendicitis-symptoms-guide-2026.html",
        "kor/column/baby-no-stool-days-newborn-care-2026.html",
        "kor/column/baby-cold-no-sick-family-2026.html",
        "kor/column/baby-formula-after-one-year-2026.html",
        "kor/column/cheese-baby-toddler-guide-2026.html",
    ]
    for relative in pages:
        html = read(relative)
        assert "하정훈" not in html, relative
        assert "참고용" in html, relative
        assert "G-QP5Q67GE5B" in html, relative
        assert "ca-pub-8830524482034754" in html, relative


def test_jaundice_page_keeps_fifth_hundred_contract_and_aap_guidance():
    html = read("kor/column/newborn-jaundice-breastfeeding-2026.html")
    assert "fifth-hundred-ga4-priority-2026-08-11" in html
    assert '"dateModified":"2026-08-11"' in html
    assert "8~12회" in html
    assert "햇볕" in html
    assert "/kor/util/" not in html


def test_cheese_and_otitis_pages_use_official_sources_without_specialist_byline():
    cheese = read("kor/column/cheese-baby-toddler-guide-2026.html")
    otitis = read("kor/column/otitis-media-children-guide-2026.html")
    wedding = read("kor/column/wedding-director-parent-entrance-song-2026.html")
    assert "cdc.gov/listeria/prevention" in cheese
    assert "하정훈" not in cheese
    assert "/kor/util/" not in cheese
    assert "cdc.gov/ear-infection/about" in otitis
    assert "열흘(10일)" not in otitis
    assert "참고용 일반 정보" in otitis
    assert "<title>혼주입장곡 고르는 순서" in wedding
    assert "/kor/util/" not in wedding
    assert "YouTube 자막" not in wedding


def test_palworld_world_tree_page_keeps_review_date_and_in_lane_links():
    html = read("kor/column/palworld-world-tree-holy-water-guide.html")
    assert "검토일: 2026-09-09" in html
    assert "세계수 성수" in html
    assert "/kor/util/" not in html
    assert "kor/util/percent" not in html
