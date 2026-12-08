"""Ground-truth benchmark & ablation evaluator for RaceDay Photo OCR.

Measures real Accuracy / Precision@AUTO / Recall / Watermark False-Positive / Latency
across scene buckets (clear, dark, crowd, occluded, no_bib) and optionally compares
3 ablation modes in-process:
  1) fullframe_no_yolo : PaddleOCR full-frame (YOLO disabled, no roster)
  2) yolo_pipeline     : YOLOv8n torso ROI + watermark filter (no roster)
  3) yolo_plus_roster  : Full pipeline + event roster fusion

Usage:
  cd src
  # Live HTTP against running service (local or Docker/VPS):
  .\\.venv\\Scripts\\python.exe scripts\\eval_benchmark.py --csv benchmark\\ground_truth.sample.csv --base-url http://127.0.0.1:8089

  # In-process Ablation Study (3 modes side-by-side + Markdown report):
  .\\.venv\\Scripts\\python.exe scripts\\eval_benchmark.py --csv benchmark\\ground_truth.sample.csv --ablation --out benchmark\\report.md
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import math
import statistics
import sys
import uuid
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


@dataclass
class SampleRow:
    image_path: Path
    expected_bibs: set[str]
    bucket: str
    roster_bibs: list[str]


@dataclass
class EvalOutcome:
    row: SampleRow
    status: str
    predicted_bibs: set[str]
    latency_ms: int


def _parse_bib_list(raw: str) -> list[str]:
    if not raw or not raw.strip():
        return []
    parts = [p.strip().upper() for p in raw.replace(",", ";").split(";")]
    return [p for p in parts if p]


def load_ground_truth(csv_path: Path, photos_dir: Path | None, default_roster: list[str]) -> list[SampleRow]:
    rows: list[SampleRow] = []
    base_dir = photos_dir if photos_dir else csv_path.parent
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for idx, rec in enumerate(reader, start=2):
            rel = (rec.get("filename") or "").strip()
            if not rel:
                continue
            p = Path(rel)
            if not p.is_absolute():
                candidate = (base_dir / p).resolve()
                if not candidate.exists():
                    candidate = (ROOT / p).resolve()
                p = candidate
            if not p.exists():
                raise FileNotFoundError(f"Row {idx}: image not found: {rel} (looked in {base_dir} and {ROOT})")
            expected = set(_parse_bib_list(rec.get("expected_bibs") or ""))
            bucket = (rec.get("bucket") or "general").strip() or "general"
            row_roster = _parse_bib_list(rec.get("roster_bibs") or "")
            rows.append(
                SampleRow(
                    image_path=p,
                    expected_bibs=expected,
                    bucket=bucket,
                    roster_bibs=row_roster if row_roster else list(default_roster),
                )
            )
    if not rows:
        raise ValueError(f"No rows loaded from {csv_path}")
    return rows


def _evaluate_http(
    rows: list[SampleRow],
    *,
    base_url: str,
    service_key: str,
    use_roster: bool,
) -> list[EvalOutcome]:
    import json
    import httpx

    headers = {"X-Service-Key": service_key} if service_key else {}
    outcomes: list[EvalOutcome] = []
    with httpx.Client(timeout=180.0) as client:
        for row in rows:
            roster = row.roster_bibs if use_roster else []
            with row.image_path.open("rb") as fh:
                resp = client.post(
                    f"{base_url.rstrip('/')}/v1/ocr/jobs/upload",
                    headers=headers,
                    data={
                        "event_id": f"bench-{uuid.uuid4()}",
                        "photo_id": str(uuid.uuid4()),
                        "roster_bibs": json.dumps(roster),
                        "force": "true",
                        "skip_blur_gate": "false",
                    },
                    files={"file": (row.image_path.name, fh, "image/jpeg")},
                )
            resp.raise_for_status()
            res = resp.json().get("result", resp.json())
            preds = {str(t["bib"]).strip().upper() for t in res.get("tags", []) if t.get("bib")}
            outcomes.append(
                EvalOutcome(
                    row=row,
                    status=str(res.get("status", "unknown")),
                    predicted_bibs=preds,
                    latency_ms=int(res.get("latency_ms", 0)),
                )
            )
    return outcomes


async def _evaluate_in_process_async(
    rows: list[SampleRow],
    *,
    yolo_enabled: bool,
    fullframe_fallback: bool,
    use_roster: bool,
) -> list[EvalOutcome]:
    from app.core.config import get_settings
    from app.schemas.jobs import CreateOcrJobRequest, OcrJobOptions
    from app.services import pipeline as pipeline_mod
    from app.services.dedupe import clear_dedupe

    clear_dedupe(None)
    settings = get_settings().model_copy(
        update={
            "yolo_enabled": yolo_enabled,
            "ocr_fullframe_fallback": fullframe_fallback,
        }
    )

    class _DisabledDetector:
        enabled = False
        device = "cpu"

    orig_get_detector = pipeline_mod.get_detector
    if not yolo_enabled:
        pipeline_mod.get_detector = lambda: _DisabledDetector()  # type: ignore[assignment]

    try:
        outcomes: list[EvalOutcome] = []
        for row in rows:
            data = row.image_path.read_bytes()
            req = CreateOcrJobRequest(
                job_id=str(uuid.uuid4()),
                event_id=f"bench-{uuid.uuid4()}",
                photo_id=str(uuid.uuid4()),
                roster_bibs=row.roster_bibs if use_roster else [],
                options=OcrJobOptions(force=True, skip_blur_gate=False),
            )
            res = await pipeline_mod.run_pipeline(req, settings, image_bytes=data)
            preds = {str(t.bib).strip().upper() for t in res.tags if t.bib}
            outcomes.append(
                EvalOutcome(
                    row=row,
                    status=res.status.value,
                    predicted_bibs=preds,
                    latency_ms=int(res.latency_ms),
                )
            )
        return outcomes
    finally:
        pipeline_mod.get_detector = orig_get_detector


def summarize(outcomes: list[EvalOutcome]) -> dict:
    tp_auto = fp_auto = 0
    tp_usable = fp_usable = 0
    total_gt = 0
    no_bib_imgs = 0
    no_bib_fp_imgs = 0
    status_counts: dict[str, int] = defaultdict(int)
    latencies: list[int] = []

    for o in outcomes:
        status_counts[o.status] += 1
        latencies.append(o.latency_ms)
        gt = o.row.expected_bibs
        total_gt += len(gt)

        if not gt:
            no_bib_imgs += 1
            if o.predicted_bibs:
                no_bib_fp_imgs += 1

        if o.status == "auto_tagged":
            tp_auto += len(o.predicted_bibs & gt)
            fp_auto += len(o.predicted_bibs - gt)

        if o.status in ("auto_tagged", "needs_review"):
            tp_usable += len(o.predicted_bibs & gt)
            fp_usable += len(o.predicted_bibs - gt)

    def _pct(num: int, den: int) -> float | None:
        return round((num / den) * 100.0, 2) if den > 0 else None

    sorted_lat = sorted(latencies)
    p95 = sorted_lat[min(len(sorted_lat) - 1, math.ceil(0.95 * len(sorted_lat)) - 1)] if sorted_lat else 0

    return {
        "images": len(outcomes),
        "total_gt_bibs": total_gt,
        "status_counts": dict(status_counts),
        "tp_auto": tp_auto,
        "fp_auto": fp_auto,
        "precision_auto_pct": _pct(tp_auto, tp_auto + fp_auto),
        "recall_auto_pct": _pct(tp_auto, total_gt),
        "recall_usable_pct": _pct(tp_usable, total_gt),
        "no_bib_images": no_bib_imgs,
        "no_bib_fp_images": no_bib_fp_imgs,
        "no_bib_fp_rate_pct": _pct(no_bib_fp_imgs, no_bib_imgs),
        "latency_mean_ms": round(statistics.mean(latencies), 1) if latencies else 0.0,
        "latency_p50_ms": round(statistics.median(latencies), 1) if latencies else 0.0,
        "latency_p95_ms": p95,
    }


def _fmt_pct(val: float | None) -> str:
    return f"{val:.1f}%" if val is not None else "n/a"


def render_markdown(mode_results: list[tuple[str, list[EvalOutcome]]]) -> str:
    lines: list[str] = [
        "# RaceDay Photo OCR — Ground-Truth Benchmark Report",
        "",
        "## 1. Summary Comparison",
        "",
        "| Mode | Images | GT BIBs | Precision@AUTO | Recall@AUTO | Recall@(AUTO+Review) | No-BIB FP Rate | Mean Latency | P95 Latency |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for mode_name, outcomes in mode_results:
        s = summarize(outcomes)
        lines.append(
            f"| `{mode_name}` | {s['images']} | {s['total_gt_bibs']} | "
            f"{_fmt_pct(s['precision_auto_pct'])} | {_fmt_pct(s['recall_auto_pct'])} | "
            f"{_fmt_pct(s['recall_usable_pct'])} | {_fmt_pct(s['no_bib_fp_rate_pct'])} | "
            f"{s['latency_mean_ms']} ms | {s['latency_p95_ms']} ms |"
        )

    final_name, final_outcomes = mode_results[-1]
    by_bucket: dict[str, list[EvalOutcome]] = defaultdict(list)
    for o in final_outcomes:
        by_bucket[o.row.bucket].append(o)

    lines.extend(
        [
            "",
            f"## 2. Per-Bucket Breakdown (`{final_name}`)",
            "",
            "| Bucket | Images | GT BIBs | Precision@AUTO | Recall@AUTO | Recall@(AUTO+Review) | Mean Latency |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for bucket in sorted(by_bucket.keys()):
        s = summarize(by_bucket[bucket])
        lines.append(
            f"| `{bucket}` | {s['images']} | {s['total_gt_bibs']} | "
            f"{_fmt_pct(s['precision_auto_pct'])} | {_fmt_pct(s['recall_auto_pct'])} | "
            f"{_fmt_pct(s['recall_usable_pct'])} | {s['latency_mean_ms']} ms |"
        )
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate Photo OCR on a labeled ground-truth CSV.")
    parser.add_argument("--csv", required=True, type=Path, help="Ground truth CSV (filename,expected_bibs,bucket[,roster_bibs])")
    parser.add_argument("--photos-dir", type=Path, default=None, help="Base folder for relative filenames in CSV")
    parser.add_argument("--roster", type=Path, default=None, help="Optional txt file with one roster BIB per line")
    parser.add_argument("--base-url", type=str, default=None, help="Live HTTP OCR URL (e.g. http://127.0.0.1:8089)")
    parser.add_argument("--service-key", type=str, default="dev-ocr-key-change-me", help="X-Service-Key header for HTTP mode")
    parser.add_argument("--no-roster", action="store_true", help="Ignore roster in single-mode run")
    parser.add_argument("--ablation", action="store_true", help="Run 3-stage in-process ablation (fullframe vs YOLO vs YOLO+Roster)")
    parser.add_argument("--out", type=Path, default=None, help="Optional Markdown report output path")
    args = parser.parse_args()

    default_roster: list[str] = []
    if args.roster and args.roster.exists():
        default_roster = [line.strip().upper() for line in args.roster.read_text(encoding="utf-8").splitlines() if line.strip()]

    rows = load_ground_truth(args.csv, args.photos_dir, default_roster)

    mode_results: list[tuple[str, list[EvalOutcome]]] = []
    if args.base_url:
        outcomes = _evaluate_http(
            rows,
            base_url=args.base_url,
            service_key=args.service_key,
            use_roster=not args.no_roster,
        )
        mode_results.append(("http_live", outcomes))
    elif args.ablation:
        from app.services.pipeline import get_detector, get_engine

        # Warm up both engines once so cold-start model loading does not skew mode 1/2 latency.
        get_engine().warmup()
        get_detector().warmup()
        for name, yolo_on, full_fb, roster_on in (
            ("1_fullframe_no_yolo", False, True, False),
            ("2_yolo_pipeline_no_roster", True, False, False),
            ("3_yolo_plus_roster", True, False, True),
        ):
            outcomes = asyncio.run(
                _evaluate_in_process_async(
                    rows,
                    yolo_enabled=yolo_on,
                    fullframe_fallback=full_fb,
                    use_roster=roster_on,
                )
            )
            mode_results.append((name, outcomes))
    else:
        outcomes = asyncio.run(
            _evaluate_in_process_async(
                rows,
                yolo_enabled=True,
                fullframe_fallback=False,
                use_roster=not args.no_roster,
            )
        )
        mode_results.append(("yolo_plus_roster" if not args.no_roster else "yolo_no_roster", outcomes))

    report = render_markdown(mode_results)
    print(report)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(report, encoding="utf-8")
        print(f"Saved report -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
