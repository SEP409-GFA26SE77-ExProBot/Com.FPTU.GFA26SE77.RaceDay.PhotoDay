# Hồ sơ Nghiên cứu & Trích lục Tài liệu Gốc — AI Photo OCR, Blur Gate & Confidence Fusion

> **Quy ước kiểm chứng trực tiếp:** Mọi nguồn học thuật và tài liệu kỹ thuật trong hồ sơ này đều gắn **link bấm mở trực tiếp tới đúng trang PDF / mục tài liệu (`#page=N` hoặc `#anchor`)**, ghi rõ **Page / Section / Figure / Table / Equation**, và trỏ chính xác tới **đường dẫn file + dòng code thực tế (`file:line`)** trong 3 repository của RaceDay.

---

## 0. Bảng Tra Cứu Nhanh Toàn Bộ Nguồn Gốc & Vị Trí Code (`1 Click Kiểm Chứng`)

| Hạng mục / Công thức | Link Tài liệu gốc (Bấm mở thẳng trang/mục) | Vị trí bằng chứng trong nguồn | Vị trí áp dụng trong Code (`file:line`) |
| :--- | :--- | :--- | :--- |
| **YOLOv8n (`yolov8n.pt`)** `conf=0.25`, `iou=0.88`, `class=0` | • [Ultralytics YOLOv8 Docs — Performance](https://docs.ultralytics.com/models/yolov8/#supported-tasks-and-modes)<br>• [Ultralytics Predict Settings (`conf`, `iou`)](https://docs.ultralytics.com/usage/cfg/#predict-settings)<br>• [MS COCO Paper PDF (`arXiv:1405.0312`, p.4)](https://arxiv.org/pdf/1405.0312#page=4) | • Bảng `Detection (COCO)`, dòng `YOLOv8n` (`3.2M`, `8.7B FLOPs`, `mAP 37.3`)<br>• Bảng `Predict Settings` (`conf=0.25`, `iou=0.70`)<br>• Section 3 (80 classes, `person = 0`) | • `SEP_Service_Photo/src/app/core/config.py` (**L50–56**)<br>• `SEP_Service_Photo/src/app/services/detector.py` (**L16, L53, L102–108, L173–206**) |
| **PaddleOCR 3.x (`PP-OCRv5_mobile_det` + `en_PP-OCRv5_mobile_rec`)** | • [PaddleOCR 3.x Text Detection Docs](https://www.paddleocr.ai/latest/en/version3.x/module_usage/text_detection.html)<br>• [PaddleOCR 3.x Text Recognition Docs](https://www.paddleocr.ai/latest/en/version3.x/module_usage/text_recognition.html)<br>• [PaddleOCR 3.x Pipeline Params (`960`)](https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/OCR.html)<br>• [PaddleOCR 3.0 Report PDF (`arXiv:2507.05595`, p.4)](https://arxiv.org/pdf/2507.05595#page=4) | • Bảng `Supported Models`: `4.7 MB`, Hmean `79.0%` (Printed EN `91.0%`)<br>• Bảng `English Recognition`: `~7.5 MB`, Line Acc `85.25%`; Mục `4.2` (`rec_scores`)<br>• Section `2.1 PP-OCRv5` (augment blur/rotation) | • `SEP_Service_Photo/src/app/core/config.py` (**L41–43**)<br>• `SEP_Service_Photo/src/app/services/ocr_engine.py` (**L32–53, L136–175**) |
| **Chống trùng Exact (`SHA-256`) & Near (`dHash <= 5`)** | • [NIST FIPS 180-4 PDF (p.25 / Sec 6.2)](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.180-4.pdf#page=25)<br>• [Dr. Neal Krawetz — *Kind of Like That* (`dHash`)](https://www.hackerfactor.com/blog/index.php?/archives/529-Kind-of-Like-That.html)<br>• [Ben Hoyt — *Duplicate image detection*](https://benhoyt.com/writings/duplicate-image-detection/)<br>• [`imagehash.dhash` Source Code](https://github.com/JohannesBuchner/imagehash/blob/master/imagehash/__init__.py) | • Section `6.2 SHA-256` (256-bit digest)<br>• Mục `dHash`: lưới `9×8` → `64-bit`, Hamming `1–5` là biến thể nén/resize<br>• Mục `Testing dhash` (kiểm chứng ngưỡng `<= 5`) | • `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/PhotographerPhotoCommands.cs` (**L72–78**)<br>• `SEP_Service_Photo/src/app/core/config.py` (**L29**)<br>• `SEP_Service_Photo/src/app/services/dedupe.py` (**L49–92**) |
| **Blur Gate — Variance of Laplacian (`40.0`)** | • [OpenCV Laplacian Operator Formula](https://docs.opencv.org/4.x/d4/d86/group__imgproc__filter.html#gad78703e4c8fe703d479c1860d76429e6)<br>• [Pech-Pacheco et al. (ICPR 2000 DOI)](https://doi.org/10.1109/ICPR.2000.903548)<br>• [Pertuz et al. (Pattern Recognition 2013 DOI)](https://doi.org/10.1016/j.patcog.2012.11.011)<br>• [PyImageSearch Blur Detection (`100.0`)](https://pyimagesearch.com/2015/09/07/blur-detection-with-opencv/) | • Kernel rời rạc `3×3`: `[[0,1,0],[1,-4,1],[0,1,0]]`<br>• Section `2.2` (Pech-Pacheco) & `Appendix A: LAPV` (Pertuz)<br>• Mục `Implementing blur detection` (mặc định `100.0` cho ảnh phẳng; hạ `40.0` cho bokeh tele) | • `SEP_Service_Photo/src/app/core/config.py` (**L30**)<br>• `SEP_Service_Photo/src/app/services/quality.py` (**L18–36**)<br>• `SEP_Service_Photo/src/app/services/pipeline.py` (**L139–151**) |
| **Nén đuôi Overconfidence & `ReportSoftCap = 0.95`** | • [Guo et al. (ICML 2017) PDF — Page 1 (`Figure 1`)](https://arxiv.org/pdf/1706.04599#page=1)<br>• [Guo et al. PDF — Page 3 (`Section 3`, `Figure 2`)](https://arxiv.org/pdf/1706.04599#page=3)<br>• [Guo et al. PDF — Page 6 (`Table 1`, `Eq. 9`)](https://arxiv.org/pdf/1706.04599#page=6) | • `Figure 1` (trên-phải & dưới-phải): ResNet dồn xác suất vào `0.90–1.00`<br>• `Section 3`: NLL đẩy confidence sát `1.0`<br>• `Section 4` (p.4) & `Eq. (9)` (p.6): Temp. Scaling cần *raw logits* $\mathbf{z}_i$ + validation set | • `SEP_Service_Photo/src/app/services/confidence.py` (**L100–110**)<br>• `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Domain/PhotoOcrConfig.cs` (**L24**)<br>• `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/BibConfidenceFusion.cs` (**L43, L57–60, L67**) |
| **Phân tầng 3 nhánh Human-in-the-Loop (`0.85` / `0.50`)** | • [C. K. Chow (IEEE TIT 1970 DOI)](https://doi.org/10.1109/TIT.1970.1054406)<br>• [AWS Textract Best Practices](https://docs.aws.amazon.com/textract/latest/dg/textract-best-practices.html)<br>• [Amazon A2I Human Review Conditions](https://docs.aws.amazon.com/sagemaker/latest/dg/a2i-textract-task-type.html)<br>• [RaceTagger Marathon BIB Guide](https://racetagger.cloud/guides/problem-solution/bib-detection-in-marathon-photography) | • `Section II`: Optimum Rejection Rule<br>• Mục `Use confidence scores` & `Consider adding human review`<br>• Chuẩn ngành ảnh giải chạy: *never force a best guess* khi BIB che/mờ | • `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Domain/PhotoOcrConfig.cs` (**L15–16**)<br>• `SEP_Service_Photo/src/app/core/config.py` (**L27–28**)<br>• `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/OcrResultCommand.cs` (**L97–137**) |
| **Roster-Aware Confidence Fusion (`0.7/0.3`, `+0.04`, `-0.08`)** | • [Levenshtein (1966) PDF](https://nymity.ch/sybilhunting/pdf/Levenshtein1966a.pdf)<br>• [Yujian & Bo (IEEE TPAMI 2007 DOI)](https://doi.org/10.1109/TPAMI.2007.1078)<br>• [Kittler et al. (IEEE TPAMI 1998 DOI)](https://doi.org/10.1109/34.667881)<br>• [Burr Settles Active Learning PDF (p.13, Eq. 2.3)](https://burrsettles.com/pub/settles.activelearning.pdf#page=13) | • Edit distance $d_{\text{lev}}(a,b)$ (Sec 1)<br>• Chuẩn hóa $[0, 1]$ (Sec 2)<br>• `Section 3.3`: Weighted Sum Rule<br>• `Section 2.1` (p.13): Margin Sampling $\Delta = P(\hat{y}_1) - P(\hat{y}_2)$ | • `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Domain/PhotoOcrConfig.cs` (**L17–23**)<br>• `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/BibConfidenceFusion.cs` (**L27–68, L76–137, L142–226**) |
| **Queue `SKIP LOCKED`, `P50/P95`, `EMA ETA` & Analytics** | • [PostgreSQL `FOR UPDATE SKIP LOCKED` Docs](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE)<br>• [Hyndman & Fan (1996 DOI — Def. 7)](https://doi.org/10.1080/00031305.1996.10473566)<br>• [NumPy `percentile` (`method='linear'`)](https://numpy.org/doc/stable/reference/generated/numpy.percentile.html) | • Mục `The Locking Clause` (`SKIP LOCKED`)<br>• `Definition 7`: $\text{pos} = (N-1)q$ nội suy tuyến tính | • `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Infrastructure/Repositories/PhotoRepositories.cs` (**L100–146, L354–632, L778–803**)<br>• `SEP_FronteEnd_Admin/Com.FPTU.GFA26SE77.RaceDay.AdminWeb/src/api/photo.ts` (**L623–644**)<br>• `SEP_FronteEnd_Admin/Com.FPTU.GFA26SE77.RaceDay.AdminWeb/src/context/PhotographerJobContext.tsx` (**L202–227**) |

---

## 1. Nguồn Gốc & Bảng Thông Số Gốc của 3 Mô Hình Pretrained

Hệ thống **không tự huấn luyện (train from scratch)** mô hình nhận diện thẻ BIB trên tập ảnh nhỏ (tránh overfit theo mẫu BIB từng giải), mà sử dụng **Pretrained Weights chính thức** kết hợp **Domain Pipeline Engineering** và **Closed-Set Roster Verification**.

### 1.1. Tầng Phát hiện Người: `yolov8n.pt` (Ultralytics YOLOv8 Nano)
- **Link tài liệu gốc (bấm mở thẳng bảng):** [Ultralytics YOLOv8 — Supported Tasks and Performance](https://docs.ultralytics.com/models/yolov8/#supported-tasks-and-modes)
  - **Vị trí trong trang:** Mục **`Performance`** $\rightarrow$ Bảng **`Detection (COCO)`** (dòng đầu tiên: **`YOLOv8n`**).
- **Link cấu hình tham số mặc định:** [Ultralytics Configuration — Predict Settings](https://docs.ultralytics.com/usage/cfg/#predict-settings)
  - **Vị trí trong trang:** Bảng **`Predict Settings`** (các dòng `conf`, `iou`, `imgsz`, `classes`).
- **Link dataset gốc (bấm mở thẳng PDF trang 4):** Lin et al., *"Microsoft COCO: Common Objects in Context"*, ECCV 2014 — [arXiv:1405.0312 PDF (Page 4, Section 3)](https://arxiv.org/pdf/1405.0312#page=4) (80 object categories, ~118k ảnh `train2017` / 5k ảnh `val2017`, `class 0 = person`).
- **Số liệu trích lục trực tiếp từ Bảng `Detection (COCO)` của Ultralytics:**

| Model | Size (pixels) | $\text{mAP}^{\text{val}}_{50-95}$ | Speed CPU ONNX (ms) | Speed A100 TensorRT (ms) | Params (M) | FLOPs (B) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`YOLOv8n` (`yolov8n.pt`)** | **640** | **37.3** | **80.4** | **0.99** | **3.2** | **8.7** |
| `YOLOv8s` *(đối chiếu)* | 640 | 44.9 | 128.4 | 1.20 | 11.2 | 28.6 |
| `YOLOv8m` *(đối chiếu)* | 640 | 50.2 | 234.7 | 1.83 | 25.9 | 78.9 |

- **Đối chiếu tham số gốc Ultralytics vs code RaceDay:**
  - `conf` (mặc định hãng = **`0.25`**): RaceDay **giữ nguyên `0.25`** tại `SEP_Service_Photo/src/app/core/config.py:51` và `SEP_Service_Photo/src/app/services/detector.py:103` để không bỏ sót VĐV ở xa hoặc ngược sáng.
  - `iou` (mặc định hãng = **`0.70`**): RaceDay **hiệu chỉnh lên `0.88`** tại `SEP_Service_Photo/src/app/core/config.py:53` và `SEP_Service_Photo/src/app/services/detector.py:104` vì VĐV marathon chạy thành đám đông chồng lấn khung hình; giữ `0.70` sẽ bị NMS xóa mất VĐV chạy ngay phía sau.
  - `classes` (mặc định = `None`): RaceDay truyền **`classes=[0]`** (`_PERSON_CLASS_ID = 0`) tại `SEP_Service_Photo/src/app/services/detector.py:16, 105`.
  - **Cắt 3 dải ROI hình học (`chest` 10–66%, `waist` 35–82%, `hips` 55–95%, pad `8%`):** cài đặt tại `SEP_Service_Photo/src/app/services/detector.py:173-206`.

---

### 1.2. Tầng Phát hiện Vùng Chữ: `PP-OCRv5_mobile_det` (PaddleOCR 3.x)
- **Link bảng model gốc:** [PaddleOCR 3.x — Text Detection Module](https://www.paddleocr.ai/latest/en/version3.x/module_usage/text_detection.html)
  - **Vị trí trong trang:** Mục **`2. List of Supported Models`** (dòng **`PP-OCRv5_mobile_det`**).
- **Link bài báo kỹ thuật (bấm mở thẳng PDF trang 4):** Cheng Cui et al., *"PaddleOCR 3.0 Technical Report"* (07/2025) — [arXiv:2507.05595 PDF (Page 4, Section 2.1 PP-OCRv5)](https://arxiv.org/pdf/2507.05595#page=4).
- **Link tham số `text_det_limit_side_len = 960`:** [PaddleOCR 3.x — General OCR Pipeline](https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/OCR.html) (bảng **`Parameter Explanation`**).
- **Số liệu trích lục từ Tài liệu gốc & Bài báo:**
  - **Kích thước lưu trữ:** **`4.7 MB`** (DBNet++ với backbone nhẹ PP-LCNetV3 tối ưu CPU/Edge).
  - **Độ chính xác Hmean (trên 2.677 ảnh đa kịch bản của PaddleOCR):** Tổng thể **`79.0%`** · Chữ in Latin (`Printed English`): **`91.0%`** · Biến dạng/nhăn (`Distortion`): **`82.7%`** · Xoay nghiêng (`Rotation`): **`64.7%`**.
  - **Chiến lược huấn luyện (`arXiv:2507.05595`, Page 4, Section 2.1):** Tăng cường dữ liệu với xoay góc (*rotation*), làm mờ (*blurring*) và biến dạng hình học (*geometric transformations*) kèm *hard-case mining*.
- **Vị trí trong code RaceDay:** `SEP_Service_Photo/src/app/core/config.py:41, 43` và `SEP_Service_Photo/src/app/services/ocr_engine.py:41, 43-44`.

---

### 1.3. Tầng Nhận dạng Chuỗi Ký tự: `en_PP-OCRv5_mobile_rec` (PaddleOCR 3.x)
- **Link bảng model & cấu trúc `rec_scores`:** [PaddleOCR 3.x — Text Recognition Module](https://www.paddleocr.ai/latest/en/version3.x/module_usage/text_recognition.html)
  - **Vị trí trong trang:** Mục **`2. List of Supported Models`** $\rightarrow$ Bảng **`English Recognition Models`** (dòng **`en_PP-OCRv5_mobile_rec`**) và Mục **`4.2 Python Script Integration`** (`rec_texts`, `rec_scores`).

| Tên Model | Kích thước lưu trữ | Độ chính xác toàn dòng (Line Accuracy) | Ghi chú từ tài liệu hãng |
| :--- | :---: | :---: | :--- |
| **`en_PP-OCRv5_mobile_rec`** *(Đang dùng)* | **`~7.5 MB`** | **`85.25%`** | Sai 1 ký tự tính là sai cả dòng; tăng **+14.86%** tuyệt đối so với v4. |
| `en_PP-OCRv4_mobile_rec` *(Thế hệ cũ)* | `~7.5 MB` | `70.39%` | Bản mobile tiếng Anh thế hệ PP-OCRv4. |
| `PP-OCRv5_mobile_rec` *(Đa ngôn ngữ CJK)* | `16.0 MB` | `81.29%` | Chứa từ điển >6.600 chữ Hán/Nhật không cần thiết cho BIB. |

- **Vị trí trong code RaceDay:**
  - Khai báo model `en_PP-OCRv5_mobile_rec`: `SEP_Service_Photo/src/app/core/config.py:42` và `SEP_Service_Photo/src/app/services/ocr_engine.py:42`.
  - Đọc trực tiếp mảng `rec_texts` & `rec_scores` $\in [0.0, 1.0]$: `SEP_Service_Photo/src/app/services/ocr_engine.py:148-154`.

---

## 2. Cơ Sở Học Thuật, Link Trực Tiếp & Vị Trí Code Cho Từng Công Thức & Ngưỡng Số

### 2.1. Cổng lọc ảnh mờ: Phương sai Laplacian (`BLUR_MIN_VARIANCE = 40.0`)
- **Link tài liệu gốc:**
  1. **Công thức nhân Laplacian rời rạc 3×3 (truy cập mở):** [OpenCV Documentation — `cv::Laplacian`](https://docs.opencv.org/4.x/d4/d86/group__imgproc__filter.html#gad78703e4c8fe703d479c1860d76429e6) (khi `ksize == 1`, nhân đạo hàm bậc hai $3 \times 3$ là `[[0, 1, 0], [1, -4, 1], [0, 1, 0]]`).
  2. **Bài báo gốc đề xuất độ đo phương sai Laplacian:** J. L. Pech-Pacheco et al., *"Diatom autofocusing in brightfield microscopy: a comparative study"*, ICPR 2000, Vol. 3, pp. 314–317 — [IEEE DOI: 10.1109/ICPR.2000.903548](https://doi.org/10.1109/ICPR.2000.903548) (**Section 2.2**).
  3. **Hệ thống hóa toán học `LAPV`:** S. Pertuz et al., *"Analysis of focus measure operators for shape-from-focus"*, Pattern Recognition, Vol. 46, Issue 5, 2013, pp. 1415–1432 — [Elsevier DOI: 10.1016/j.patcog.2012.11.011](https://doi.org/10.1016/j.patcog.2012.11.011) (**Appendix A — `LAPV`**).
  4. **Ngưỡng tham chiếu `100.0` cho ảnh chụp tĩnh phẳng (truy cập mở):** Adrian Rosebrock, [PyImageSearch — *Blur detection with OpenCV*](https://pyimagesearch.com/2015/09/07/blur-detection-with-opencv/) (mục **`Implementing blur detection with OpenCV`**, tham số `--threshold`, `default=100.0`).
- **Công thức toán học:**
  $$K = \begin{bmatrix} 0 & 1 & 0 \\ 1 & -4 & 1 \\ 0 & 1 & 0 \end{bmatrix}, \quad L(x,y) = (I * K)(x,y), \quad \text{LAPV}(I) = \frac{1}{W \cdot H}\sum_{x,y}\big(L(x,y) - \bar{L}\big)^2$$
- **Giải trình con số `40.0` (Hiệu chỉnh thực nghiệm của nhóm):** Ảnh marathon chụp bằng ống tele khẩu lớn (`f/2.8 – f/4`) có **vùng xóa phông (bokeh) chiếm 60–75% diện tích ảnh**, kéo phương sai trung bình toàn khung xuống thấp dù VĐV sắc nét. Kiểm thử trên tập ảnh giải chạy VN (`SEP_Service_Photo/src/scripts/smoke_test.py`) cho thấy `100.0` loại nhầm ảnh xóa phông đẹp, còn **`40.0`** chỉ loại đúng ảnh rung nhòe toàn khung.
- **Vị trí code chính xác:**
  - Cấu hình ngưỡng `blur_min_variance: float = 40.0`: `SEP_Service_Photo/src/app/core/config.py:30`
  - Hàm `laplacian_variance` & `assess_blur`: `SEP_Service_Photo/src/app/services/quality.py:18-36`
  - Gọi cổng lọc trước YOLO/OCR: `SEP_Service_Photo/src/app/services/pipeline.py:139-151`

---

### 2.2. Lọc ảnh trùng & gần trùng: `SHA-256` + `dHash` (`NEAR_DUP_HAMMING_MAX = 5`)
- **Link tài liệu gốc:**
  1. **`SHA-256`:** [NIST FIPS PUB 180-4 PDF (Page 25 — Section 6.2 SHA-256)](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.180-4.pdf#page=25).
  2. **`dHash` (Difference Hash):** Dr. Neal Krawetz (12/01/2013), [The Hacker Factor Blog — *Kind of Like That*](https://www.hackerfactor.com/blog/index.php?/archives/529-Kind-of-Like-That.html) (mục **`dHash`**: thu nhỏ ảnh về **`9 × 8` pixel**, so sánh ngang tạo **64 bit**; khoảng cách `0` = trùng hệt, **`1–5`** = biến thể nén/resize nhẹ, `>= 10` = ảnh khác nhau).
  3. **Thực nghiệm ngưỡng `<= 5` với `imagehash.dhash`:** Ben Hoyt (2017), [Duplicate image detection with perceptual hashing in Python](https://benhoyt.com/writings/duplicate-image-detection/) (mục **`Perceptual hashing`** & **`Testing dhash`**) và mã nguồn [`imagehash.dhash`](https://github.com/JohannesBuchner/imagehash/blob/master/imagehash/__init__.py).
- **Vị trí code chính xác:**
  - Tầng 1 (Upload BE .NET, chặn trước khi lên R2): `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/PhotographerPhotoCommands.cs:72-78`
  - Ngưỡng `near_dup_hamming_max: int = 5`: `SEP_Service_Photo/src/app/core/config.py:29`
  - Tầng 2 (Python `sha256_bytes`, `dhash_hex`, `hamming_hex`, `check_and_register`): `SEP_Service_Photo/src/app/services/dedupe.py:49-92`

---

### 2.3. Nén đuôi xác suất & Trần `ReportSoftCap = 0.95`: Chống Overconfidence của Mạng Sâu
- **Link bài báo gốc (bấm mở thẳng đúng trang PDF chứa bằng chứng):**
  Chuan Guo, Geoff Pleiss, Yu Sun, Kilian Q. Weinberger, *"On Calibration of Modern Neural Networks"*, ICML 2017, PMLR 70:1321–1330:
  1. **Bằng chứng mạng sâu bị Overconfidence ở vùng `0.90–1.00`:** [arXiv:1706.04599 PDF — Page 1 (`Figure 1`, cột phải ResNet)](https://arxiv.org/pdf/1706.04599#page=1) + giải thích chi tiết tại [Page 2, cột trái, đoạn 2](https://arxiv.org/pdf/1706.04599#page=2) và số liệu `ECE = 16.53%` tại [Page 6, `Table 1`](https://arxiv.org/pdf/1706.04599#page=6).
  2. **Bằng chứng nguyên nhân (tối ưu NLL đẩy xác suất dự đoán sát `1.0`):** [arXiv:1706.04599 PDF — Page 3 (`Section 3: Observing Miscalibration` & `Figure 2`)](https://arxiv.org/pdf/1706.04599#page=3) và [Page 4 (`Figure 3`)](https://arxiv.org/pdf/1706.04599#page=4).
  3. **Điều kiện của Temperature Scaling (`Eq. 9`):** [arXiv:1706.04599 PDF — Page 6 (`Section 4.2`, Phương trình `(9)`)](https://arxiv.org/pdf/1706.04599#page=6) kết hợp [Page 4 (`Section 4`)](https://arxiv.org/pdf/1706.04599#page=4) — bắt buộc phải có **vector raw logits $\mathbf{z}_i$ trước tầng softmax** và **tập hold-out validation có nhãn** để tối ưu nhiệt độ $T$.
- **Tách bạch rõ Lý thuyết gốc vs Công thức kỹ thuật của nhóm:**
  - Vì `PaddleOCR` đóng gói sẵn chỉ trả về `rec_scores` sau Softmax/CTC (`ocr_engine.py:149, 153`) — **không phơi bày raw logits $\mathbf{z}_i$** và mỗi giải chạy mới **không có tập BIB gán nhãn trước** để fit $T$ — nhóm thiết kế hàm **nén tuyến tính từng đoạn (Piecewise Linear Tail Compression)** kèm trần **`ReportSoftCap = 0.95`**:
    $$c_{\text{model}} = \begin{cases} \min\!\big(0.95,\; 0.90 + 0.5 \times (c_{\text{raw}} - 0.90)\big) & \text{nếu } c_{\text{raw}} \ge 0.90 \\ c_{\text{raw}} & \text{nếu } c_{\text{raw}} < 0.90 \end{cases}$$
  - Ánh xạ đơn điệu `[0.90, 1.00] -> [0.90, 0.95]` (`0.90 -> 0.90`, `0.95 -> 0.925`, `1.00 -> 0.95`), bảo toàn thứ tự xếp hạng ứng viên nhưng loại bỏ hoàn toàn `100%` ảo.
- **Vị trí code chính xác:**
  - Python `_report_confidence`: `SEP_Service_Photo/src/app/services/confidence.py:100-110`
  - BE cấu hình động `DefaultReportSoftCap = 0.95`: `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Domain/PhotoOcrConfig.cs:24`
  - BE kẹp trần `ReportSoftCap` trong `BibConfidenceFusion.Fuse`: `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/BibConfidenceFusion.cs:43, 57-60, 67`

---

### 2.4. Phân tầng 3 Nhánh Human-in-the-Loop (`ThresholdAuto = 0.85`, `ThresholdReviewMin = 0.50`)
- **Link tài liệu học thuật & chuẩn công nghiệp:**
  1. **Quy tắc từ chối tối ưu (Optimum Rejection Rule):** C. K. Chow, *"On optimum recognition error and reject tradeoff"*, IEEE Trans. Information Theory, Vol. 16, No. 1, pp. 41–46, 1970 — [IEEE DOI: 10.1109/TIT.1970.1054406](https://doi.org/10.1109/TIT.1970.1054406) (**Section II**); củng cố ở trang 1 bài báo [Guo et al. (2017) PDF — Page 1, cột phải](https://arxiv.org/pdf/1706.04599#page=1) (*chuyển quyết định cho con người khi confidence thấp*).
  2. **AWS Textract & Amazon A2I (truy cập mở):** [AWS Textract — Best Practices](https://docs.aws.amazon.com/textract/latest/dg/textract-best-practices.html) (mục **`Use confidence scores`** & **`Consider adding human review`**) và [Amazon A2I — Textract Task Type](https://docs.aws.amazon.com/sagemaker/latest/dg/a2i-textract-task-type.html) (mục **`Condition types for triggering human review`**).
  3. **Chuẩn ngành ảnh giải chạy (truy cập mở):** [RaceTagger — *BIB Detection in Marathon Photography*](https://racetagger.cloud/guides/problem-solution/bib-detection-in-marathon-photography) và [ChronoTrack Live — *On-Demand OCR Bib Tagging*](https://director.chronotrack.com/hc/en-us/articles/360038745651) (*không bao giờ đoán mò khi BIB bị che/gập/mờ mà phải đưa vào hàng duyệt tay*).
- **Luật phân nhánh trong RaceDay:**
  - `Matched` (`IsPublished = false`): `!Ambiguous` **và** $S_{\text{match}} \ge \mathbf{0.95}$ **và** $C_{\text{final}} \ge \mathbf{0.85}$.
  - `NeedsReview` (màn `/photographer/corrections`): $S_{\text{match}} \ge \mathbf{0.70}$ **và** ($C_{\text{final}} \in [\mathbf{0.50}, \mathbf{0.85})$ hoặc `Ambiguous` hoặc $S_{\text{match}} < 0.95$).
  - `Discarded`: $S_{\text{match}} < \mathbf{0.70}$ hoặc $C_{\text{final}} < \mathbf{0.50}$.
- **Vị trí code chính xác:**
  - Cấu hình ngưỡng mặc định & chỉnh động bởi Admin: `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Domain/PhotoOcrConfig.cs:15-16` và `SEP_Service_Photo/src/app/core/config.py:27-28`
  - Phân luồng 3 nhánh `ApplyOcrResultCommandHandler`: `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/OcrResultCommand.cs:97-137`

---

### 2.5. Đối soát Từ điển BIB Giải & Hợp nhất Độ tin cậy (`Roster-Aware Confidence Fusion`)
- **Link tài liệu gốc cho từng thành phần toán học:**
  1. **Khoảng cách chỉnh sửa Levenshtein:** V. I. Levenshtein (1966), *"Binary codes capable of correcting deletions, insertions, and reversals"*, Soviet Physics Doklady, Vol. 10, No. 8, pp. 707–710 — [Bản PDF bản dịch tiếng Anh](https://nymity.ch/sybilhunting/pdf/Levenshtein1966a.pdf) (**Section 1**).
  2. **Chuẩn hóa Levenshtein về $[0, 1]$:** Li Yujian & Liu Bo (2007), *"A Normalized Levenshtein Distance Metric"*, IEEE TPAMI, Vol. 29, No. 6, pp. 1091–1095 — [IEEE DOI: 10.1109/TPAMI.2007.1078](https://doi.org/10.1109/TPAMI.2007.1078) (**Section 2**):
     $$S_{\text{lev}}(a,b) = 1 - \frac{d_{\text{lev}}(a,b)}{\max(|a|, |b|)}$$
  3. **Tổ hợp tuyến tính có trọng số (Weighted Sum Rule):** J. Kittler, M. Hatef, R. P. W. Duin, J. Matas (1998), *"On Combining Classifiers"*, IEEE TPAMI, Vol. 20, No. 3, pp. 226–239 — [IEEE DOI: 10.1109/34.667881](https://doi.org/10.1109/34.667881) (**Section 3.3 — Sum Rule / Weighted Combination**, $w_{\text{model}} + w_{\text{match}} = 1$).
  4. **Phát hiện nhập nhằng bằng biên độ Top-1 vs Top-2 (Margin Sampling):** T. Scheffer et al. (IDA 2001), tổng hợp trong Burr Settles (2009), *"Active Learning Literature Survey"*, Univ. of Wisconsin–Madison CS Tech Report 1648 — [Bản PDF mở — Page 13, Section 2.1, Eq. (2.3)](https://burrsettles.com/pub/settles.activelearning.pdf#page=13): $\Delta = P(\hat{y}_1|x) - P(\hat{y}_2|x) < \delta_{\text{amb}}$.
- **Công thức đầy đủ trong RaceDay (hệ số kỹ thuật cấu hình động tại Admin `/settings`):**
  $$C_{\text{raw}} = w_{\text{model}} \cdot C_{\text{model}} + (1 - w_{\text{model}}) \cdot S_{\text{match}} - P_{\text{amb}} \cdot \mathbb{1}\big[S_{(1)} - S_{(2)} < \delta_{\text{amb}}\big]$$
  $$C_{\text{final}} = \text{clamp}\!\Big(\min\big(C_{\text{raw}},\; C_{\text{model}} + B_{\max}\big),\; 0,\; C_{\text{soft\_cap}}\Big)$$
  - Tham số mặc định: $w_{\text{model}} = 0.70$, $w_{\text{match}} = 0.30$, $B_{\max} = +0.04$ (yêu cầu $C_{\text{model}} \ge 0.81$ mới đạt `Matched` $0.85$), $\delta_{\text{amb}} = 0.05$, $P_{\text{amb}} = 0.08$, $C_{\text{soft\_cap}} = 0.95$.
- **Vị trí code chính xác:**
  - Khai báo hằng số mặc định Admin: `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Domain/PhotoOcrConfig.cs:17-24`
  - Hằng số & hàm `Fuse(...)`: `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/BibConfidenceFusion.cs:27-68`
  - Hàm `FindBest(...)` & kiểm tra `ambiguous`: `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/BibConfidenceFusion.cs:76-137` (`ambiguous` tại **L118–125**)
  - Chốt chặn `IsFullStrengthToken(...)` (chặn mảnh ngắn `0001` không cho auto-match): `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/BibConfidenceFusion.cs:142-161`
  - Hàm `Similarity(...)` (`levScore` + `fragScore`) & `Levenshtein(...)`: `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/BibConfidenceFusion.cs:163-226`

---

## 3. Bảng Truy Vết Nguồn Dữ Liệu, Công Thức & Code Của Mọi Chỉ Số Trên Dashboard (`/photographer/analytics`)

| Chỉ số hiển thị trên UI | Bảng & Cột PostgreSQL gốc | Công thức tính & Nguồn tham chiếu | Vị trí Code BE / FE chính xác (`file:line`) |
| :--- | :--- | :--- | :--- |
| **Hàng đợi OCR nguyên tử (`ClaimNextQueued`)** | `photo.photos.Status`, `CreatedAtUtc` | Chuẩn hàng đợi đa worker [PostgreSQL `FOR UPDATE SKIP LOCKED`](https://www.postgresql.org/docs/current/sql-select.html#SQL-FOR-UPDATE-SHARE); tự thu hồi ảnh kẹt `Processing > 4 phút`. | • `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Infrastructure/Repositories/PhotoRepositories.cs` (**L100–146, L643–651**)<br>• `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Infrastructure/Ocr/PhotoOcrWorker.cs` (**L71–95**) |
| **8 Thẻ Trạng thái & Thanh `%`** | `photo.photos.Status`, `IsPublished`, `UpdatedAtUtc` | Đếm dòng theo `EventId` (và bộ lọc ngày/cửa sổ); `% thẻ = Round(value / TotalPhotos × 100)`. | • `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Infrastructure/Repositories/PhotoRepositories.cs` (**L354–367, L549–567**)<br>• `SEP_FronteEnd_Admin/Com.FPTU.GFA26SE77.RaceDay.AdminWeb/src/app/photographer/analytics/page.tsx` (**L150–237**) |
| **Thời gian xử lý OCR TB (`Avg`)** | `photo.photos.OcrDurationMs` *(từ `latency_ms` của Python `pipeline.py:377`)* | $\text{Avg} = \text{Round}\!\left(\frac{\sum_{i=1}^{N} t_i}{N},\; 2\right)$ với $t_i = \frac{\text{OcrDurationMs}_i}{1000}$. Không bị lệch khi Publish/sửa BIB. | • `SEP_Service_Photo/src/app/services/pipeline.py` (**L377**)<br>• `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Infrastructure/Repositories/PhotoRepositories.cs` (**L398–434, L526–530**) |
| **Độ trễ `Median P50` & `P95`** | Mảng $t_{(0)} \le \dots \le t_{(N-1)}$ đã sắp xếp tăng dần | Nội suy tuyến tính **Definition 7** — [Hyndman & Fan (1996)](https://doi.org/10.1080/00031305.1996.10473566) / [NumPy `percentile` (`linear`)](https://numpy.org/doc/stable/reference/generated/numpy.percentile.html): $\text{pos} = (N-1)q,\; P_q = t_{\lfloor\text{pos}\rfloor} + (t_{\lceil\text{pos}\rceil} - t_{\lfloor\text{pos}\rfloor})(\text{pos} - \lfloor\text{pos}\rfloor)$. | • `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Infrastructure/Repositories/PhotoRepositories.cs` (**L531–532, L624–632**) |
| **Độ tin cậy OCR TB (`AvgOcrConfidence`)** | `photo.photo_tags.Confidence` **chỉ lọc `Source = 'Ocr'`** | $\text{AvgConf} = \text{Round}\!\left(\frac{\sum_{j=1}^{M} C_{\text{final}, j}}{M},\; 4\right)$. Tách riêng tag `Manual` (`100%`) để không thổi phồng điểm AI. | • `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Infrastructure/Repositories/PhotoRepositories.cs` (**L539–543**) |
| **Phân bố Độ tin cậy (`Histogram`)** | `photo.photo_tags.Confidence` (`Source = 'Ocr'`) | Đếm số tag OCR thuộc 4 khoảng rời nhau: `≥ 0.95`, `[0.85, 0.95)`, `[0.70, 0.85)`, `< 0.70`. | • `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Infrastructure/Repositories/PhotoRepositories.cs` (**L544–548, L578–584**) |
| **Tỉ lệ `Match% / Review% / Reject%` & `Auto-Tag Rate` (`estPrecision`)** | Tổng hợp từ `Matched`, `ManualCorrected`, `NeedsReview`, `RunnerReported`, `Discarded` | Đặt $P = M + R + D$ và $L = M + R$. Khi đó `Match%` $= \text{Round}(\frac{M}{P}\times 100, 1)$; `estPrecision` *(Auto-Tag Rate)* $= \text{Round}(\frac{M}{L}\times 100, 1)$. | • `SEP_FronteEnd_Admin/Com.FPTU.GFA26SE77.RaceDay.AdminWeb/src/api/photo.ts` (**L631–644**) |
| **ETA Thanh tiến trình OCR** | Poll `GET /photos/queue` mỗi `2.5s` (cửa sổ trượt `45s`) | $r = \frac{\Delta \text{done}}{\Delta t}$; EMA ($\alpha = 0.35$) có kẹp chống nhảy vọt `1.15×`: $\text{ETA}_t = \min\!\big(1.15\,\text{ETA}_{t-1},\; 0.65\,\text{ETA}_{t-1} + 0.35\,\frac{\text{left}}{r}\big)$. | • `SEP_FronteEnd_Admin/Com.FPTU.GFA26SE77.RaceDay.AdminWeb/src/context/PhotographerJobContext.tsx` (**L202–227**) |
