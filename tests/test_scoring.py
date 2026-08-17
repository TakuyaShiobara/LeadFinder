from app.models import RawPlace, SiteAnalysis
from app.scoring.rules import score_lead


def _place(name="テスト店", is_closed=False):
    return RawPlace(name=name, business_type="カフェ", address="東京都テスト区1-1", phone="03-1234-5678", is_closed=is_closed)


def test_no_website_scores_high():
    score, reason = score_lead(_place(), SiteAnalysis(has_site=False))
    assert score >= 70
    assert "ホームページが見つかりません" in reason


def test_old_site_scores_high():
    analysis = SiteAnalysis(has_site=True, https="対応", mobile_friendly="非対応", is_outdated="古い", has_contact="なし")
    score, reason = score_lead(_place(), analysis)
    assert score >= 70
    assert "古い" in reason


def test_polished_modern_site_scores_low():
    analysis = SiteAnalysis(has_site=True, https="対応", mobile_friendly="対応", is_outdated="新しい", has_contact="あり")
    score, _ = score_lead(_place(), analysis)
    assert score <= 20


def test_chain_scores_low_even_without_site():
    analysis = SiteAnalysis(has_site=False)
    score, reason = score_lead(_place(name="スターバックスコーヒー中野店"), analysis)
    assert score < 60
    assert "チェーン" in reason


def test_closed_business_forced_to_zero():
    analysis = SiteAnalysis(has_site=True, https="対応", mobile_friendly="対応", is_outdated="新しい", has_contact="あり")
    score, reason = score_lead(_place(is_closed=True), analysis)
    assert score == 0
    assert "閉業" in reason


def test_score_is_clamped_between_0_and_100():
    analysis = SiteAnalysis(has_site=False)
    score, _ = score_lead(_place(name="独立系の小さなお店"), analysis)
    assert 0 <= score <= 100


def test_no_site_scores_higher_than_old_site_scores_higher_than_modern_site():
    no_site_score, _ = score_lead(_place(), SiteAnalysis(has_site=False))
    old_site_score, _ = score_lead(
        _place(),
        SiteAnalysis(has_site=True, https="対応", mobile_friendly="非対応", is_outdated="古い", has_contact="なし"),
    )
    modern_site_score, _ = score_lead(
        _place(),
        SiteAnalysis(has_site=True, https="対応", mobile_friendly="対応", is_outdated="新しい", has_contact="あり"),
    )
    assert no_site_score > modern_site_score
    assert old_site_score > modern_site_score
