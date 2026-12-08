# Hướng dẫn Chấm điểm Thực nghiệm (Benchmark & Ablation Study)

Mục đích: tạo bảng số liệu **Precision@AUTO**, **Recall**, **False Positive trên ảnh no_bib/watermark**, và **Latency (ms/ảnh)** trên **30–50 ảnh giải chạy thật** để đưa thẳng vào slide / trả lời hội đồng phản biện (không cần dataset train lại model).

## 1. Chuẩn bị tập ảnh & file CSV
1. Copy 30–50 ảnh vào thư mục `src/benchmark/photos/` (nên chia đều 5 nhóm):
   - `clear`: ảnh ban ngày rõ nét, 1–2 VĐV
   - `dark`: thiếu sáng / ngược sáng / đèn flash
   - `crowd`: đông người (nhiều BIB trong 1 khung hình)
   - `occluded`: bị che tay / gập áo nhẹ / hơi mờ
   - `no_bib`: ảnh chỉ có cảnh / watermark (`VNEXPRESS`, `QUY NHON`) / biển quảng cáo không có BIB
2. Tạo file `src/benchmark/ground_truth.csv` theo mẫu `ground_truth.sample.csv`:
   ```csv
   filename,expected_bibs,bucket,roster_bibs
   photos/img01.jpg,"80183",clear,"80183;80184;A0020"
   photos/img02.jpg,"318;80184",crowd,"318;80183;80184"
   photos/img03.jpg,"",no_bib,"80183;80184"
   ```
   - Nhiều BIB trong cùng 1 ảnh ngăn cách bằng dấu `;`.
   - Có thể truyền roster chung cả giải qua `--roster benchmark/roster.txt` (mỗi dòng 1 mã BIB) thay vì lặp ở cột `roster_bibs`.

## 2. Chạy đánh giá

### Cách A — Chạy so sánh Ablation 3 tầng (đẹp nhất để đưa vào slide)
So sánh trực tiếp trên cùng tập ảnh:
1. `1_fullframe_no_yolo`: Tắt YOLO, OCR toàn ảnh (Baseline)
2. `2_yolo_pipeline_no_roster`: Bật YOLO ROI + lọc watermark
3. `3_yolo_plus_roster`: Đầy đủ Pipeline + Roster

```powershell
cd D:\SEP\SEP_Service_Photo\src
.\.venv\Scripts\python.exe scripts\eval_benchmark.py --csv benchmark\ground_truth.csv --ablation --out benchmark\report.md
```

### Cách B — Đo trực tiếp trên container Docker / VPS đang chạy (đo Latency thực tế)
```powershell
cd D:\SEP\SEP_Service_Photo\src
.\.venv\Scripts\python.exe scripts\eval_benchmark.py --csv benchmark\ground_truth.csv --base-url http://127.0.0.1:8089 --service-key dev-ocr-key-change-me --out benchmark\report_docker.md
```
