from __future__ import annotations

import io
import json

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.core.status import OcrJobStatus
from app.main import app
from app.services import pipeline as pipeline_mod
from app.services.detector import DetectResult, PersonRoi
from app.services.ocr_engine import OcrCandidate


def _png_bytes() -> bytes:
    img = Image.new("RGB", (640, 480), color=(240, 240, 240))
    draw = ImageDraw.Draw(img)
    for x in range(40, 600, 40):
        draw.rectangle([x, 80, x + 20, 400], fill=(15, 15, 15))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


class _FakeDetector:
    enabled = True
    device = "cpu"

    def detect(self, image: Image.Image) -> DetectResult:
        crop = image.crop((160, 120, 480, 360))
        return DetectResult(
            rois=[PersonRoi(bbox=[160.0, 120.0, 480.0, 360.0], confidence=0.92, crop=crop, band="chest", person_index=0)],
            person_count=1,
            person_boxes=[[120.0, 40.0, 520.0, 460.0]],
        )


class _FakeEngine:
    name = "fake-paddle"
    device = "cpu"

    def recognize(self, _image: Image.Image) -> list[OcrCandidate]:
        return [OcrCandidate("80183", 0.96, [80.0, 80.0, 200.0, 140.0])]


def test_healthz_returns_ok(monkeypatch):
    monkeypatch.setattr(pipeline_mod, "get_detector", lambda: _FakeDetector())
    monkeypatch.setattr(pipeline_mod, "get_engine", lambda: _FakeEngine())
    with TestClient(app) as client:
        r = client.get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"


def test_auth_requires_valid_service_key(monkeypatch):
    monkeypatch.setattr(pipeline_mod, "get_detector", lambda: _FakeDetector())
    monkeypatch.setattr(pipeline_mod, "get_engine", lambda: _FakeEngine())
    with TestClient(app) as client:
        r_missing = client.get("/v1/ocr/jobs")
        r_wrong = client.get("/v1/ocr/jobs", headers={"X-Service-Key": "wrong"})
        r_ok = client.get("/v1/ocr/jobs", headers={"X-Service-Key": "test-secret-key"})
    assert r_missing.status_code == 401
    assert r_wrong.status_code == 401
    assert r_ok.status_code == 200


def test_json_job_requires_image_url_and_empty_upload_fails():
    headers = {"X-Service-Key": "test-secret-key"}
    with TestClient(app) as client:
        r_no_url = client.post(
            "/v1/ocr/jobs",
            headers=headers,
            json={"job_id": "j1", "event_id": "e1", "photo_id": "p1"},
        )
        r_empty = client.post(
            "/v1/ocr/jobs/upload",
            headers=headers,
            data={"event_id": "e1"},
            files={"file": ("empty.jpg", b"", "image/jpeg")},
        )
    assert r_no_url.status_code == 400
    assert r_empty.status_code == 400


def test_upload_pipeline_end_to_end_dedupe_and_config(monkeypatch):
    monkeypatch.setattr(pipeline_mod, "get_detector", lambda: _FakeDetector())
    monkeypatch.setattr(pipeline_mod, "get_engine", lambda: _FakeEngine())

    headers = {"X-Service-Key": "test-secret-key"}
    img_data = _png_bytes()

    with TestClient(app) as client:
        r1 = client.post(
            "/v1/ocr/jobs/upload",
            headers=headers,
            data={
                "event_id": "evt-api",
                "photo_id": "photo-1",
                "job_id": "job-1",
                "roster_bibs": json.dumps(["80183"]),
            },
            files={"file": ("runner.png", img_data, "image/png")},
        )
        assert r1.status_code == 200
        j1 = r1.json()
        assert j1["status"] == OcrJobStatus.auto_tagged.value
        assert j1["result"]["tags"][0]["bib"] == "80183"
        assert j1["result"]["tags"][0]["confidence"] <= 0.95

        # Duplicate upload of same bytes under different photo_id
        r2 = client.post(
            "/v1/ocr/jobs/upload",
            headers=headers,
            data={"event_id": "evt-api", "photo_id": "photo-2"},
            files={"file": ("runner.png", img_data, "image/png")},
        )
        assert r2.status_code == 200
        assert r2.json()["status"] == OcrJobStatus.duplicate.value
        assert r2.json()["result"]["duplicate_of"] == "photo-1"

        # Force re-OCR + per-event threshold config
        cfg = client.put(
            "/v1/events/evt-api/ocr-config",
            headers=headers,
            json={"threshold_auto": 0.99},
        )
        assert cfg.status_code == 200

        r3 = client.post(
            "/v1/ocr/jobs/upload",
            headers=headers,
            data={
                "event_id": "evt-api",
                "photo_id": "photo-3",
                "roster_bibs": json.dumps(["80183"]),
                "force": "true",
            },
            files={"file": ("runner.png", img_data, "image/png")},
        )
        assert r3.status_code == 200
        assert r3.json()["status"] == OcrJobStatus.needs_review.value

        # Corrupt image returns status=failed
        r_bad = client.post(
            "/v1/ocr/jobs/upload",
            headers=headers,
            data={"event_id": "evt-api", "photo_id": "photo-bad"},
            files={"file": ("bad.jpg", b"not-an-image", "image/jpeg")},
        )
        assert r_bad.status_code == 200
        assert r_bad.json()["status"] == OcrJobStatus.failed.value

        # Job lookup + dedupe clear
        r_get = client.get("/v1/ocr/jobs/job-1", headers=headers)
        assert r_get.status_code == 200
        assert r_get.json()["photo_id"] == "photo-1"

        r_404 = client.get("/v1/ocr/jobs/does-not-exist", headers=headers)
        assert r_404.status_code == 404

        r_clr = client.post("/v1/ocr/dedupe/clear?event_id=evt-api", headers=headers)
        assert r_clr.status_code == 200
        assert r_clr.json()["ok"] is True
