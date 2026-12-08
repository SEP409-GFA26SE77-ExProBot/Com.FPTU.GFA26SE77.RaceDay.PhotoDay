from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw

from app.services.dedupe import (
    check_and_register,
    clear_dedupe,
    hamming_hex,
    sha256_bytes,
)
from app.services.quality import assess_blur


def _sharp_image() -> Image.Image:
    img = Image.new("RGB", (256, 256), color=(240, 240, 240))
    draw = ImageDraw.Draw(img)
    for x in range(16, 240, 32):
        draw.rectangle([x, 40, x + 16, 200], fill=(10, 10, 10))
    return img


def _flat_blurry_image() -> Image.Image:
    arr = np.full((256, 256, 3), 128, dtype=np.uint8)
    return Image.fromarray(arr)


def test_sha256_and_exact_duplicate_isolated_per_event():
    img = _sharp_image()
    payload = b"same-photo-bytes"
    assert len(sha256_bytes(payload)) == 64

    first = check_and_register(
        "evt-1", "p-1", payload, img, near_dup_hamming_max=5, force=False
    )
    assert first.is_duplicate is False

    dup = check_and_register(
        "evt-1", "p-2", payload, img, near_dup_hamming_max=5, force=False
    )
    assert dup.is_duplicate is True
    assert dup.kind == "exact"
    assert dup.duplicate_of == "p-1"

    other_event = check_and_register(
        "evt-2", "p-2", payload, img, near_dup_hamming_max=5, force=False
    )
    assert other_event.is_duplicate is False


def test_force_bypasses_duplicate_and_clear_dedupe_resets():
    img = _sharp_image()
    payload = b"photo-bytes"
    check_and_register("evt-1", "p-1", payload, img, near_dup_hamming_max=5, force=False)

    forced = check_and_register(
        "evt-1", "p-2", payload, img, near_dup_hamming_max=5, force=True
    )
    assert forced.is_duplicate is False

    cleared = clear_dedupe("evt-1")
    assert cleared["events"] == 1

    after_clear = check_and_register(
        "evt-1", "p-3", payload, img, near_dup_hamming_max=5, force=False
    )
    assert after_clear.is_duplicate is False


def test_near_duplicate_dhash_detection():
    img1 = _sharp_image()
    # Copy with slight pixel change (different SHA, identical/near-identical dHash)
    img2 = img1.copy()
    img2.putpixel((0, 0), (200, 200, 200))

    d1 = check_and_register(
        "evt-near", "p-1", b"bytes-1", img1, near_dup_hamming_max=5, force=False
    )
    assert d1.is_duplicate is False

    d2 = check_and_register(
        "evt-near", "p-2", b"bytes-2", img2, near_dup_hamming_max=5, force=False
    )
    assert d2.is_duplicate is True
    assert d2.kind == "near"
    assert d2.duplicate_of == "p-1"
    assert hamming_hex("0000", "00ff") == 2


def test_blur_gate_accepts_sharp_and_rejects_flat_image():
    sharp_q = assess_blur(_sharp_image(), blur_min_variance=40.0)
    assert sharp_q.ok_for_ocr is True
    assert sharp_q.blur_variance >= 40.0

    blur_q = assess_blur(_flat_blurry_image(), blur_min_variance=40.0)
    assert blur_q.ok_for_ocr is False
    assert blur_q.reason == "blur_too_low"
