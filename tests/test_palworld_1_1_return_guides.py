from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
PAGES = {
    "palworld-1-1-returning-player-checklist.html": [
        "1.1.1",
        "생산 대기열",
        "글로벌 팰박스",
        "공식 자료",
    ],
    "palworld-1-1-new-player-start-guide.html": [
        "레벨 상한",
        "10분",
        "palworld-1-0-beginner-first-day-guide.html",
        "공식 자료",
    ],
    "palworld-1-1-tower-boss-outfit-dresser-guide.html": [
        "앤티크 드레서",
        "방어구",
        "공식 자료",
    ],
}


def test_return_guides_are_complete_and_linked():
    overview = (ROOT / "kor/column/palworld-1-1-side-by-side-update-guide.html").read_text(encoding="utf-8")
    sitemap = (ROOT / "kor/column/sitemap.xml").read_text(encoding="utf-8")
    for filename, phrases in PAGES.items():
        html = (ROOT / "kor/column" / filename).read_text(encoding="utf-8")
        url = f"https://emfls.github.io/kor/column/{filename}"
        assert f'<link rel="canonical" href="{url}">' in html
        assert 'name="description"' in html
        assert 'name="viewport"' in html
        assert "application/ld+json" in html
        assert "광고" in html
        assert 'data-ad-slot="6016035748"' in html
        assert "<footer>" in html
        footer = html.split("<footer>", 1)[1]
        assert "adsbygoogle" not in footer
        for phrase in phrases:
            assert phrase in html
        assert f'href="/kor/column/{filename}"' in overview
        assert url in sitemap
        assert "월 검색량" not in html


def test_return_guides_keep_localhost_ads_off():
    for filename in PAGES:
        html = (ROOT / "kor/column" / filename).read_text(encoding="utf-8")
        assert "localhost" in html
        assert "ca-pub-8830524482034754" in html
