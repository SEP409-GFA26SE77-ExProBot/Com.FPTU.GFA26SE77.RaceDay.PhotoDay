from __future__ import annotations

from app.core.status import OcrJobStatus
from app.services.confidence import (
    _report_confidence,
    classify,
    extract_bib_candidates,
)
from app.services.ocr_engine import OcrCandidate

IMG_SIZE = (1024, 682)


def test_filters_watermark_years_and_phone_numbers():
    cands = [
        OcrCandidate("VNEXPRESS MARATHON", 0.99, [14, 12, 145, 27]),
        OcrCandidate("QUY NHON20", 0.72, [9, 16, 154, 62]),
        OcrCandidate("2026", 0.98, [400, 350, 480, 390]),
        OcrCandidate("0981234567", 0.97, [400, 400, 560, 440]),
    ]
    res = classify(cands, set(), threshold_auto=0.85, threshold_review_min=0.50, image_size=IMG_SIZE)
    assert res.status == OcrJobStatus.no_bib
    assert res.tags == []


def test_ignores_top_left_watermark_zone_even_for_digits():
    cands = [
        OcrCandidate("80183", 0.99, [20, 20, 120, 60]),  # top-left watermark strip
    ]
    res = classify(cands, set(), threshold_auto=0.85, threshold_review_min=0.50, image_size=IMG_SIZE)
    assert res.status == OcrJobStatus.no_bib
    assert "ignored_watermark_zone" in res.reasons


def test_soft_caps_overconfident_paddle_scores():
    assert _report_confidence(0.89) == 0.89
    assert _report_confidence(0.90) == 0.90
    assert _report_confidence(0.95) == 0.925
    assert _report_confidence(1.00) == 0.95


def test_ambiguous_sequence_across_prefixes_routes_to_needs_review():
    ambiguous_roster = {"A0020", "210020"}
    res = classify(
        [OcrCandidate("0020", 0.95, [450, 340, 530, 390])],
        ambiguous_roster,
        threshold_auto=0.85,
        threshold_review_min=0.50,
        image_size=IMG_SIZE,
    )
    assert res.status == OcrJobStatus.needs_review
    assert res.tags[0][0] == "0020"


def test_roster_prefix_sequence_auto_tags_and_supports_3digit_funrun():
    roster = {"A0020", "318"}
    res = classify(
        [
            OcrCandidate("0020", 0.95, [420, 350, 500, 400]),
            OcrCandidate("318", 0.92, [200, 340, 260, 390]),
        ],
        roster,
        threshold_auto=0.85,
        threshold_review_min=0.50,
        image_size=IMG_SIZE,
    )
    assert res.status == OcrJobStatus.auto_tagged
    assert {tag[0] for tag in res.tags} == {"A0020", "318"}


def test_low_confidence_or_out_of_roster_routes_to_needs_review():
    roster = {"80183"}
    res = classify(
        [OcrCandidate("99999", 0.91, [450, 340, 540, 390])],
        roster,
        threshold_auto=0.85,
        threshold_review_min=0.50,
        image_size=IMG_SIZE,
    )
    assert res.status == OcrJobStatus.needs_review
    assert res.tags[0][0] == "99999"


def test_below_review_floor_yields_no_bib():
    res = classify(
        [OcrCandidate("80183", 0.30, [450, 340, 540, 390])],
        {"80183"},
        threshold_auto=0.85,
        threshold_review_min=0.50,
        image_size=IMG_SIZE,
    )
    assert res.status == OcrJobStatus.no_bib
    assert res.tags == []


def test_extract_bib_candidates_handles_letter_and_km_prefixes():
    assert "A0020" in extract_bib_candidates("A0020")
    assert "210020" in extract_bib_candidates("210020")
    assert "009" in extract_bib_candidates("009")
    assert extract_bib_candidates("0981234567") == []
