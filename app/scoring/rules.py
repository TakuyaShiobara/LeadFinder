"""Rule-based sales-priority scoring (0-100, no AI/LLM required).

Higher score = better sales target for a website-production pitch:
no site / an outdated site / no mobile support / likely independent &
small, all push the score up. A very polished site or an obvious big
chain push it down.
"""

from __future__ import annotations

from app.models import RawPlace, SiteAnalysis

# A small, static list of well-known Japanese chains. Not exhaustive by
# design -- it exists only to down-rank the most obvious "not a good sales
# target" cases without needing an external data source or AI call.
_CHAIN_KEYWORDS = [
    "スターバックス", "スタバ", "ドトール", "タリーズ", "コメダ珈琲", "コメダ",
    "サンマルクカフェ", "エクセルシオール", "プロント",
    "マクドナルド", "モスバーガー", "ケンタッキー", "バーガーキング",
    "吉野家", "すき家", "松屋", "なか卯",
    "サイゼリヤ", "ガスト", "ジョナサン", "びっくりドンキー", "ジョイフル",
    "セブンイレブン", "セブン-イレブン", "ファミリーマート", "ローソン", "ミニストップ",
    "無印良品", "ユニクロ", "ニトリ", "ダイソー", "セリア",
    "イオン", "西松屋", "QBハウス", "TSUTAYA", "蔦屋書店",
    "銀座カラー", "ホットペッパー",
]

_BASE_SCORE = 50
_MIN_SCORE = 0
_MAX_SCORE = 100


def score_lead(place: RawPlace, analysis: SiteAnalysis) -> tuple[int, str]:
    """Returns (priority_score, priority_reason)."""

    if getattr(place, "is_closed", False):
        return 0, "閉業・休業中の可能性があるため営業対象として不適切です"

    score = _BASE_SCORE
    reasons: list[str] = []

    is_chain = _looks_like_chain(place.name)

    if not analysis.has_site:
        score += 35
        reasons.append("ホームページが見つかりませんでした")
    else:
        if analysis.is_outdated == "古い":
            score += 20
            reasons.append("ホームページが古い可能性があります")
        if analysis.mobile_friendly == "非対応":
            score += 15
            reasons.append("スマホ表示に対応していない可能性があります")
        if analysis.https == "非対応":
            score += 10
            reasons.append("HTTPS(SSL)に対応していない可能性があります")
        if analysis.has_contact == "なし":
            score += 10
            reasons.append("問い合わせ導線が見当たりません")

        is_polished = (
            analysis.https == "対応"
            and analysis.mobile_friendly == "対応"
            and analysis.is_outdated == "新しい"
            and analysis.has_contact == "あり"
        )
        if is_polished:
            score -= 40
            reasons.append("ホームページが充実しているため優先度は低めです")

    if is_chain:
        score -= 50
        reasons.append("大手チェーンの可能性が高く優先度は低めです")
    elif not analysis.has_site or analysis.is_outdated == "古い":
        score += 10
        reasons.append("個人経営・小規模店舗の可能性があり新規開拓の余地があります")

    score = max(_MIN_SCORE, min(_MAX_SCORE, score))
    reason_text = "。".join(reasons) if reasons else "特筆すべき判定材料はありませんでした"
    return score, reason_text


def _looks_like_chain(name: str) -> bool:
    return any(keyword in name for keyword in _CHAIN_KEYWORDS)
