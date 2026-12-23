# Hồ sơ Nghiên cứu & Trích lục Tài liệu Gốc — AI Photo OCR, Blur Gate & Confidence Fusion

> Tài liệu này thay thế cách liệt kê link rời rạc bằng **trích lục trực tiếp nội dung từ tài liệu gốc**, chỉ rõ **link nguồn**, **vị trí cụ thể trong nguồn (Section / Table / Figure / Parameter)** và **vị trí áp dụng thực tế trong source code RaceDay (`file:line`)**. Người đọc có thể kiểm chứng ngay toàn bộ nội dung tại đây mà không bắt buộc phải mở từng đường dẫn bên ngoài.

---

## 1. Nguồn Gốc & Bảng Thông Số Gốc của 3 Mô Hình Pretrained

Hệ thống **không tự huấn luyện (train from scratch)** mô hình nhận diện thẻ BIB trên tập ảnh nhỏ (tránh overfit theo mẫu BIB từng giải), mà sử dụng **Pretrained Weights chính thức** kết hợp **Domain Pipeline Engineering** và **Closed-Set Roster Verification**.

### 1.1. Tầng Phát hiện Người: `yolov8n.pt` (Ultralytics YOLOv8 Nano)
- **Link tài liệu gốc:** `https://docs.ultralytics.com/models/yolov8/`
  - **Vị trí trong trang:** Mục **`Supported Tasks and Modes`** $\rightarrow$ Mục **`Performance`** $\rightarrow$ Bảng **`Detection (COCO)`** (dòng đầu tiên: **`YOLOv8n`**).
- **Link cấu hình tham số mặc định:** `https://docs.ultralytics.com/usage/cfg/`
  - **Vị trí trong trang:** Mục **`Predict Settings`** (Bảng tham số `conf`, `iou`, `imgsz`, `classes`).
- **Link dataset gốc:** Lin et al., *"Microsoft COCO: Common Objects in Context"*, ECCV 2014 (`https://arxiv.org/abs/1405.0312`, **Section 3 & Table 1**: 80 object categories, ~118k ảnh train2017 / 5k ảnh val2017, `class 0 = person`).
- **Nội dung số liệu trích lục trực tiếp từ Bảng `Detection (COCO)` của Ultralytics:**

| Model | Size (pixels) | $\text{mAP}^{\text{val}}_{50-95}$ | Speed CPU ONNX (ms) | Speed A100 TensorRT (ms) | Params (M) | FLOPs (B) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`YOLOv8n` (`yolov8n.pt`)** | **640** | **37.3** | **80.4** | **0.99** | **3.2** | **8.7** |
| `YOLOv8s` *(đối chiếu)* | 640 | 44.9 | 128.4 | 1.20 | 11.2 | 28.6 |
| `YOLOv8m` *(đối chiếu)* | 640 | 50.2 | 234.7 | 1.83 | 25.9 | 78.9 |

- **Nội dung trích lục từ Bảng `Predict Settings` của Ultralytics & đối chiếu RaceDay:**
  - `conf` (*float*, mặc định hãng = **`0.25`**): *"Minimum confidence threshold for detections. Objects detected with confidence below this threshold will be disregarded."* $\rightarrow$ RaceDay **giữ nguyên chuẩn hãng `0.25`** (`SEP_Service_Photo/src/app/core/config.py:51`) để không bỏ sót VĐV ở xa hoặc ngược sáng.
  - `iou` (*float*, mặc định hãng = **`0.70`**): *"Intersection Over Union (IoU) threshold for Non-Maximum Suppression (NMS). Lower values result in fewer detections by eliminating overlapping boxes."* $\rightarrow$ RaceDay **hiệu chỉnh lên `0.88`** (`config.py:53`, `detector.py:104`) vì VĐV marathon chạy thành đám đông chồng lấn khung hình; nếu giữ `0.70`, NMS sẽ xóa mất VĐV chạy ngay phía sau.
  - `classes` (*list[int]*, mặc định = `null`): RaceDay truyền **`classes=[0]`** (`detector.py:16, 105`) để chỉ giữ đúng lớp `person` của COCO.

---

### 1.2. Tầng Phát hiện Vùng Chữ: `PP-OCRv5_mobile_det` (PaddleOCR 3.x)
- **Link tài liệu & bảng model gốc:** `https://www.paddleocr.ai/latest/en/version3.x/module_usage/text_detection.html`
  - **Vị trí trong trang:** Mục **`1. Introduction`** / **`2. List of Supported Models`** (Bảng thông số dòng **`PP-OCRv5_mobile_det`**).
- **Link bài báo kỹ thuật:** Cheng Cui et al. (PaddlePaddle Team, Baidu Inc.), *"PaddleOCR 3.0 Technical Report"*, `https://arxiv.org/abs/2507.05595` (tháng 7/2025).
  - **Vị trí trong bài báo:** **Section 2.1 (`PP-OCRv5`)** — phần *Text Detection & Data Augmentation*.
- **Nội dung trích lục trực tiếp từ Tài liệu gốc & Bài báo:**
  - **Kích thước lưu trữ (Model Storage Size):** **`4.7 MB`** (kiến trúc DBNet++ với backbone nhẹ PP-LCNetV3 tối ưu cho CPU/Edge).
  - **Độ chính xác công bố (Hmean trên tập đánh giá đa kịch bản 2.677 ảnh của PaddleOCR):**
    - Hmean tổng thể: **`79.0%`**
    - Kịch bản chữ in tiếng Anh / Latin (`Printed English`): **`91.0%`**
    - Kịch bản biến dạng phối cảnh / nhăn (`Distortion / Perspective`): **`82.7%`**
    - Kịch bản chữ xoay nghiêng (`Rotation`): **`64.7%`**
  - **Trích lục chiến lược huấn luyện trong `arXiv:2507.05595` (Section 2.1):** Mô hình phát hiện của PP-OCRv5 được huấn luyện tăng cường dữ liệu bằng **tổng hợp ngẫu nhiên, xoay góc (`rotation`), làm mờ chuyển động/tiêu cự (`blurring`) và biến dạng hình học (`geometric transformations`)** kèm khai phá mẫu khó (*hard-case mining*), giúp bắt tốt vùng chữ trên áo/thẻ BIB bị nhăn hoặc nghiêng ngoài thực địa.
  - **Tham số `text_det_limit_side_len = 960`** (link: `https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/OCR.html`, bảng **`Parameter Explanation`**): Mặc định của pipeline PaddleOCR 3.x là **`960`** pixel; RaceDay cấu hình `ocr_det_limit_side_len = 960` kèm `text_det_limit_type = "max"` tại `config.py:43` và `ocr_engine.py:43-44`.

---

### 1.3. Tầng Nhận dạng Chuỗi Ký tự: `en_PP-OCRv5_mobile_rec` (PaddleOCR 3.x)
- **Link tài liệu & bảng model gốc:** `https://www.paddleocr.ai/latest/en/version3.x/module_usage/text_recognition.html`
  - **Vị trí trong trang:**
    1. Mục **`2. List of Supported Models`** $\rightarrow$ Bảng **`English Recognition Models`** (dòng **`en_PP-OCRv5_mobile_rec`** đối chiếu với `en_PP-OCRv4_mobile_rec`).
    2. Mục **`4.2 Python Script Integration`** $\rightarrow$ Cấu trúc đầu ra `rec_texts` và **`rec_scores`**.
- **Nội dung số liệu trích lục trực tiếp từ Bảng `English Recognition Models`:**

| Tên Model | Kích thước lưu trữ | Độ chính xác nhận dạng toàn dòng (Line Accuracy) | Ghi chú đánh giá từ hãng |
| :--- | :---: | :---: | :--- |
| **`en_PP-OCRv5_mobile_rec`** *(Đang dùng)* | **`~7.5 MB`** | **`85.25%`** | Đánh giá nghiêm ngặt: sai 1 ký tự tính là sai cả dòng; tăng **+14.86%** tuyệt đối so với v4. |
| `en_PP-OCRv4_mobile_rec` *(Thế hệ cũ)* | `~7.5 MB` | `70.39%` | Bản mobile tiếng Anh thế hệ PP-OCRv4. |
| `PP-OCRv5_mobile_rec` *(Đa ngôn ngữ CJK)* | `16.0 MB` | `81.29%` (Printed EN: `87.53%`) | Chứa bộ từ điển >6.600 chữ Hán/Nhật không cần thiết cho số BIB. |

- **Lý do kỹ thuật chọn `en_PP-OCRv5_mobile_rec` (`config.py:42`) thay vì bản đa ngôn ngữ `16 MB`:**
  - Số BIB tại các giải chạy Việt Nam chỉ gồm chữ số `0–9` và tiền tố cự ly Latin `A–Z` (ví dụ `30021`, `A0020`, `210020`). Dùng bản chuyên biệt tiếng Anh/Latin nhẹ hơn một nửa (`7.5 MB` vs `16 MB`), chạy CPU nhanh hơn và **loại bỏ hoàn toàn hiện tượng nhận nhầm nét nhăn áo thành ký tự tượng hình Trung/Nhật**.
- **Định nghĩa `rec_score` trong tài liệu gốc (Mục `4.2`):** Với mỗi dòng văn bản trong `rec_texts`, mô hình SVTR/CTC trả về điểm tin cậy tương ứng trong mảng `rec_scores` thuộc đoạn **`[0.0, 1.0]`** (trung bình xác suất softmax sau giải mã CTC của các ký tự trên dòng). RaceDay đọc trực tiếp trường này tại `SEP_Service_Photo/src/app/services/ocr_engine.py:148-154`.

---

## 2. Trích Lục Cơ Sở Học Thuật & Công Nghiệp Cho Từng Công Thức & Ngưỡng Số

### 2.1. Cổng lọc ảnh mờ: Phương sai Laplacian (`BLUR_MIN_VARIANCE = 40.0`)
- **Nguồn học thuật gốc:** J. L. Pech-Pacheco, G. Cristóbal, J. Chamorro-Martínez, J. Fernández-Valdivia, *"Diatom autofocusing in brightfield microscopy: a comparative study"*, **Proceedings of the 15th International Conference on Pattern Recognition (ICPR 2000), Vol. 3, pp. 314–317** (DOI: `10.1109/ICPR.2000.903548`); hệ thống hóa toán học trong S. Pertuz et al., *"Analysis of focus measure operators for shape-from-focus"*, **Pattern Recognition, Vol. 46, Issue 5, 2013, pp. 1415–1432, Appendix A (`LAPV` - Variance of Laplacian)**.
- **Nội dung công thức trong nguồn (Pertuz et al. 2013, mục `LAPV` / Pech-Pacheco 2000, Section 2.2):**
  - Tích chập ảnh xám $I$ với nhân đạo hàm bậc hai rời rạc $3 \times 3$:
    $$K = \begin{bmatrix} 0 & 1 & 0 \\ 1 & -4 & 1 \\ 0 & 1 & 0 \end{bmatrix}, \quad L(x,y) = (I * K)(x,y)$$
  - Độ đo độ nét bằng phương sai toàn ảnh của đáp ứng Laplacian:
    $$\text{LAPV}(I) = \frac{1}{W \cdot H}\sum_{x=1}^{W}\sum_{y=1}^{H}\big(L(x,y) - \bar{L}\big)^2$$
- **Giải trình con số `40.0` (Hiệu chỉnh thực nghiệm so với ngưỡng `100.0` của ảnh văn bản):**
  - Trong hướng dẫn kinh điển của Adrian Rosebrock (*"Blur detection with OpenCV"*, PyImageSearch, 07/09/2015 — mục *Implementing blur detection with OpenCV*), ngưỡng mặc định cho ảnh chụp tĩnh toàn khung là `100.0`.
  - Tuy nhiên, ảnh giải chạy chụp bằng ống kính tele khẩu lớn (`f/2.8 – f/4`) có **vùng xóa phông hậu cảnh (bokeh) chiếm 60–75% diện tích khung hình**, làm phương sai trung bình toàn ảnh giảm mạnh dù thân VĐV vẫn nét. Thực nghiệm trên bộ ảnh mẫu VnExpress Marathon (`smoke_test.py`) cho thấy ngưỡng `100.0` loại nhầm ảnh xóa phông đẹp, trong khi **`40.0`** chỉ loại đúng các ảnh rung nhòe toàn khung trước khi tốn CPU chạy YOLO + OCR.
- **Vị trí trong code:** `SEP_Service_Photo/src/app/services/quality.py:18-36` và `config.py:30`.

---

### 2.2. Lọc ảnh trùng & gần trùng: `SHA-256` + `dHash` (`NEAR_DUP_HAMMING_MAX = 5`)
- **Nguồn gốc `SHA-256`:** **NIST FIPS PUB 180-4** (*Secure Hash Standard*, Section 6.2) — băm 256-bit chống trùng byte-for-byte tuyệt đối ngay lúc upload (`SEP_WebAPI/.../PhotographerPhotoCommands.cs:72-78`).
- **Nguồn gốc `dHash` (Difference Hash):**
  1. **Dr. Neal Krawetz**, *"Kind of Like That"*, The Hacker Factor Blog, **12/01/2013** (`https://www.hackerfactor.com/blog/index.php?/archives/529-Kind-of-Like-That.html`, mục **`dHash`**).
     - **Nội dung thuật toán trích từ bài gốc của Krawetz:** Thu nhỏ ảnh về **`9 × 8` pixel** (72 pixel xám), so sánh mỗi pixel với pixel liền kề bên phải trên từng hàng ($8 \text{ hàng} \times 8 \text{ phép so sánh ngang} = \mathbf{64\text{ bit}}$). Khoảng cách Hamming `0` là trùng hệt; **`1–5`** là biến thể nén JPEG / resize nhẹ của cùng một bức ảnh; **`>= 10`** là hai bức ảnh khác nhau.
  2. **Ben Hoyt**, *"Duplicate image detection with perceptual hashing in Python"*, **2017** (`https://benhoyt.com/writings/duplicate-image-detection/`, mục **`Perceptual hashing`** & **`Testing dhash`**): Kiểm chứng thư viện Python `imagehash.dhash` (Johannes Buchner) trên tập ảnh gia đình, chỉ ra ngưỡng Hamming nhỏ (`<= 5`) gom đúng ảnh lưu trùng kích thước khác nhau mà không gom nhầm các bức chụp liên tiếp khác tư thế.
- **Vị trí trong code:** `SEP_Service_Photo/src/app/services/dedupe.py:49-87` và `config.py:29`.

---

### 2.3. Nén đuôi xác suất & Trần `ReportSoftCap = 0.95`: Chống Overconfidence của Mạng Sâu
- **Nguồn học thuật gốc:** Chuan Guo, Geoff Pleiss, Yu Sun, Kilian Q. Weinberger, *"On Calibration of Modern Neural Networks"*, **Proceedings of the 34th International Conference on Machine Learning (ICML 2017), PMLR 70:1321–1330** (`https://arxiv.org/abs/1706.04599`).
- **Vị trí cụ thể trong bài báo:**
  - **Section 1 (*Introduction*) & Figure 1 (Trang 1):** Biểu đồ *Confidence Histograms* (trên) và *Reliability Diagrams* (dưới) so sánh LeNet 5 lớp với ResNet 110 lớp trên CIFAR-100.
  - **Section 3 (*Observing Miscalibration*, Trang 3–4):** Phân tích nguyên nhân mạng hiện đại tập trung xác suất đầu ra sát `0.95 – 1.00`.
  - **Section 4.2 (*Temperature Scaling*, Trang 5):** Hiệu chuẩn hậu nghiệm (post-hoc calibration) khi có tập validation và raw logits $z_i$.
- **Nội dung trích lục cốt lõi từ Guo et al. (2017):**
  - Tại **Figure 1**, ResNet đẩy phần lớn mẫu dự đoán vào bin xác suất `0.95–1.00` (average confidence $\approx 0.90+$) trong khi độ chính xác thực tế thấp hơn nhiều, tạo ra *Expected Calibration Error (ECE)* lớn.
- ** Minh bạch hóa cách áp dụng trong RaceDay (tách rõ Lý thuyết gốc vs Công thức kỹ thuật của nhóm):**
  - Vì thư viện `PaddleOCR` đóng gói sẵn chỉ trả về điểm `rec_score` sau Softmax/CTC (không phơi bày vector *raw logits* trước softmax và không có tập BIB gán nhãn riêng của từng giải mới để fit tham số nhiệt độ $T$), nhóm thiết kế hàm **nén tuyến tính từng đoạn (Piecewise Linear Tail Compression)** kèm trần **`ReportSoftCap = 0.95`** (cấu hình động được bởi Admin):
    $$c_{\text{model}} = \begin{cases} \min\!\big(0.95,\; 0.90 + 0.5 \times (c_{\text{raw}} - 0.90)\big) & \text{nếu } c_{\text{raw}} \ge 0.90 \\ c_{\text{raw}} & \text{nếu } c_{\text{raw}} < 0.90 \end{cases}$$
  - **Hiệu quả:** Đoạn `[0.90, 1.00]` được ánh xạ đơn điệu vào `[0.90, 0.95]` (`0.90 -> 0.90`, `0.95 -> 0.925`, `1.00 -> 0.95`), vừa giữ thứ tự xếp hạng giữa các ứng viên vừa triệt tiêu con số `100%` ảo trên giao diện.
- **Vị trí trong code:** `SEP_Service_Photo/src/app/services/confidence.py:100-110` và `SEP_WebAPI/.../PhotoOcrConfig.cs:24` + `BibConfidenceFusion.cs:34-45`.

---

### 2.4. Phân tầng 3 Nhánh Human-in-the-Loop (`ThresholdAuto = 0.85`, `ThresholdReviewMin = 0.50`)
- **Nguồn học thuật & tài liệu công nghiệp gốc:**
  1. **C. K. Chow**, *"On optimum recognition error and reject tradeoff"*, **IEEE Transactions on Information Theory, Vol. 16, No. 1, pp. 41–46, Jan 1970** (DOI: `10.1109/TIT.1970.1054406`, **Section II — Optimum Rejection Rule**): Chứng minh toán học quy tắc quyết định tối ưu có vùng từ chối/trì hoãn (*reject/abstain option*) khi xác suất hậu nghiệm nằm dưới ngưỡng an toàn để chuyển cho con người xử lý thay vì đoán sai.
  2. **AWS Textract Developer Guide**, *"Best Practices for Amazon Textract"* (`https://docs.aws.amazon.com/textract/latest/dg/textract-best-practices.html`, mục **`Use confidence scores`** & **`Consider adding human review`**) + **Amazon A2I** (`https://docs.aws.amazon.com/sagemaker/latest/dg/a2i-textract-task-type.html`, mục **`Condition types for triggering human review`**):
     - **Nội dung trích lục từ tài liệu AWS:** Khuyến nghị thiết lập ngưỡng độ tin cậy tối thiểu theo mức độ nhạy cảm sai số của nghiệp vụ (ví dụ `80%–90%+` để chấp nhận tự động); mọi kết quả rơi dưới ngưỡng tự động nhưng còn tín hiệu hợp lệ được kích hoạt luồng *Human Loop* để nhân sự hậu kiểm.
  3. **ChronoTrack Live Documentation**, *"How to Use the On-Demand OCR Bib Tagging Service in CT Live"* (`https://director.chronotrack.com/hc/en-us/articles/360038745651`, mục **`Best Practices / Photo Requirements`**) & **RaceTagger Guide** (`https://racetagger.cloud/guides/problem-solution/bib-detection-in-marathon-photography`):
     - **Nội dung trích lục từ chuẩn ngành ảnh giải chạy:** Chỉ tự động gắn tag khi thẻ BIB nhìn thấy rõ ràng, đầy đủ (*clearly visible and unobstructed*); với BIB bị gấp nếp, tay che khuất một phần hoặc đám đông mờ nhòe (*folded, covered, blurry*), hệ thống **không được đoán mò (*never force a best guess*)** mà phải giữ ở trạng thái chưa gắn / cờ cần duyệt tay (*flagged for manual review*).
- **Ánh xạ vào RaceDay (Cấu hình động bởi Admin tại `/settings`):**
  - `Matched` (Tự động khớp, nhưng `IsPublished = false`): $C_{\text{final}} \ge \mathbf{0.85}$, $S_{\text{match}} \ge \mathbf{0.95}$, không `Ambiguous`.
  - `NeedsReview` (Đưa vào màn `/photographer/corrections`): $S_{\text{match}} \ge \mathbf{0.70}$ và ($C_{\text{final}} \in [\mathbf{0.50}, \mathbf{0.85})$ hoặc `Ambiguous` hoặc khớp một phần).
  - `Discarded` (Loại nhiễu): $S_{\text{match}} < \mathbf{0.70}$ hoặc $C_{\text{final}} < \mathbf{0.50}$.
- **Vị trí trong code:** `SEP_WebAPI/.../OcrResultCommand.cs:93-135` và `PhotoOcrConfig.cs:15-16`.

---

### 2.5. Đối soát Từ điển BIB Giải & Hợp nhất Độ tin cậy (`Roster-Aware Confidence Fusion`)
- **Nguồn học thuật cho Độ tương đồng chuỗi:**
  1. **V. I. Levenshtein**, *"Binary codes capable of correcting deletions, insertions, and reversals"*, **Soviet Physics Doklady, Vol. 10, No. 8, pp. 707–710, 1966**: Quy hoạch động tính số phép chèn/xóa/thay ký tự tối thiểu $d_{\text{lev}}(a,b)$.
  2. **Li Yujian & Liu Bo**, *"A Normalized Levenshtein Distance Metric"*, **IEEE Transactions on Pattern Analysis and Machine Intelligence (TPAMI), Vol. 29, No. 6, pp. 1091–1095, 2007** (Section 2 — chuẩn hóa khoảng cách chỉnh sửa về đoạn $[0, 1]$ theo độ dài chuỗi). Trong code RaceDay (`BibConfidenceFusion.cs:146-147`):
     $$S_{\text{lev}}(a,b) = 1 - \frac{d_{\text{lev}}(a,b)}{\max(|a|, |b|)}$$
     Kết hợp hàm khớp mảnh bị che $S_{\text{frag}}(a,b)$ (`BibConfidenceFusion.cs:150-164`) cho chuỗi con hậu tố/tiền tố có độ dài $\ge 3$ ký tự (chỉ dùng để cứu ảnh vào hàng `NeedsReview`, không bao giờ tự động `Matched` nhờ chốt chặn `IsFullStrengthToken` ở dòng `113–132`).
- **Nguồn học thuật cho Tổ hợp Tuyến tính & Phạt Nhập nhằng:**
  1. **J. Kittler, M. Hatef, R. P. W. Duin, J. Matas**, *"On Combining Classifiers"*, **IEEE TPAMI, Vol. 20, No. 3, pp. 226–239, 1998** (**Section 3.3 — Weighted Sum Rule**): Kết hợp hậu nghiệm từ nhiều nguồn quan sát độc lập theo trọng số lồi $w_1 + w_2 = 1$.
  2. **T. Scheffer, C. Decomain, S. Wrobel**, *"Active Hidden Markov Models for Information Extraction"*, **IDA 2001** (tổng hợp trong **Burr Settles**, *"Active Learning Literature Survey"*, Univ. of Wisconsin–Madison CS Tech Report 1648, 2009, **Section 2.1 — Margin Sampling**, Eq. 2.3: $\Delta = P(\hat{y}_1|x) - P(\hat{y}_2|x)$): Khi biên độ chênh lệch giữa ứng viên số 1 và ứng viên số 2 quá nhỏ ($\Delta < \delta$), mẫu nằm sát biên quyết định và phải được chuyển cho con người gán nhãn.
- **Công thức đầy đủ trong RaceDay (`BibConfidenceFusion.cs:32-56`, toàn bộ hệ số cấu hình động tại Admin `/settings`):**
  $$C_{\text{raw}} = w_{\text{model}} \cdot C_{\text{model}} + (1 - w_{\text{model}}) \cdot S_{\text{match}} - P_{\text{amb}} \cdot \mathbb{1}\big[S_{(1)} - S_{(2)} < \delta_{\text{amb}}\big]$$
  $$C_{\text{final}} = \text{ clamp}\!\Big(\min\big(C_{\text{raw}},\; C_{\text{model}} + B_{\max}\big),\; 0,\; C_{\text{soft\_cap}}\Big)$$
  - Mặc định đã hiệu chỉnh thực nghiệm: $w_{\text{model}} = 0.70$, $w_{\text{match}} = 0.30$, $B_{\max} = +0.04$, $\delta_{\text{amb}} = 0.05$, $P_{\text{amb}} = 0.08$, $C_{\text{soft\_cap}} = 0.95$.

---

## 3. Bảng Truy Vết Nguồn Dữ Liệu & Công Thức Của Mọi Chỉ Số Trên Dashboard (`/photographer/analytics`)

| Chỉ số hiển thị trên UI | Bảng & Cột PostgreSQL gốc | Công thức tính chính xác | Vị trí Code BE / FE |
| :--- | :--- | :--- | :--- |
| **8 Thẻ Trạng thái & Thanh `%`** | `photo.photos.Status`, `IsPublished`, `UpdatedAtUtc` | Đếm số dòng theo `EventId` (và bộ lọc ngày/cửa sổ thời gian); `% thẻ = Round(value / TotalPhotos × 100)`. Ảnh kẹt `StuckProcessing`: `Status = 'Processing' AND UpdatedAtUtc < now - 4 phút`. | `PhotoRepositories.cs:357-376`, `analytics/page.tsx:150-237` |
| **Thời gian xử lý OCR TB (`Avg`)** | `photo.photos.OcrDurationMs` *(tính từ `latency_ms` của Python `pipeline.py:368`)* | $\text{Avg} = \text{Round}\!\left(\frac{\sum_{i=1}^{N} t_i}{N},\; 2\right)$ với $t_i = \frac{\text{OcrDurationMs}_i}{1000}$. Bất biến khi `Publish` hoặc sửa BIB. | `PhotoRepositories.cs:406-511` |
| **Độ trễ `Median P50` & `P95`** | Mảng $t_{(0)} \le t_{(1)} \le \dots \le t_{(N-1)}$ đã sắp xếp tăng dần | Nội suy tuyến tính **Hyndman & Fan (1996) Definition 7** (trùng `Excel PERCENTILE.INC`): $\text{pos} = (N-1)q,\; P_q = t_{(\lfloor\text{pos}\rfloor)} + (t_{(\lceil\text{pos}\rceil)} - t_{(\lfloor\text{pos}\rfloor)})(\text{pos} - \lfloor\text{pos}\rfloor)$ với $q = 0.50$ và $q = 0.95$. | `PhotoRepositories.cs:509-510, 620-628` |
| **Độ tin cậy OCR TB (`AvgOcrConfidence`)** | `photo.photo_tags.Confidence` **chỉ lọc `Source = 'Ocr'`** | $\text{AvgConf} = \text{Round}\!\left(\frac{\sum_{j=1}^{M} C_{\text{final}, j}}{M},\; 4\right)$. **Không cộng** các tag `Source = 'Manual'` (`100%`) để không thổi phồng điểm AI. | `PhotoRepositories.cs:518-521` |
| **Phân bố Độ tin cậy (`Histogram`)** | `photo.photo_tags.Confidence` (`Source = 'Ocr'`) | Đếm số tag OCR thuộc 4 khoảng rời nhau: `≥ 0.95`, `[0.85, 0.95)`, `[0.70, 0.85)`, `< 0.70`. Tỉ trọng mỗi cột $= \text{Round}(\text{count} / M \times 100)$. | `PhotoRepositories.cs:523-527` |
| **Tỉ lệ `Match% / Review% / Reject%`** | Tổng hợp từ `Matched`, `ManualCorrected`, `NeedsReview`, `RunnerReported`, `Discarded` | Đặt $P = (\text{Matched}+\text{ManualCorrected}) + (\text{NeedsReview}+\text{RunnerReported}) + \text{Discarded}$. Khi đó `Match%` $= \text{Round}(\frac{\text{Matched}+\text{ManualCorrected}}{P}\times 100, 1)$, tương tự cho `Review%` và `Reject%`. | `AdminWeb/src/api/photo.ts:602-615` |
| **`Precision auto` ước lượng (`EstPrecision%`)** | Tập ảnh có ứng viên BIB $L = (\text{Matched}+\text{ManualCorrected}) + (\text{NeedsReview}+\text{RunnerReported})$ | $\text{EstPrecision\%} = \text{Round}\!\left(\frac{\text{Matched}+\text{ManualCorrected}}{L} \times 100,\; 1\right)$ *(Tỉ lệ khớp dùng được ngay trên tổng số ảnh có gắn/nghi ngờ BIB, không tính ảnh phong cảnh `no_bib`)*. | `AdminWeb/src/api/photo.ts:610-614` |
| **ETA Thanh tiến trình OCR** | Poll `GET /photos/queue` mỗi `2.5s` (cửa sổ trượt `45s`) | $r = \frac{\Delta \text{done}}{\Delta t}$; làm mượt Exponential Moving Average có kẹp trần chống giật: $\text{ETA}_t = \min\!\big(1.15\,\text{ETA}_{t-1},\; 0.65\,\text{ETA}_{t-1} + 0.35\,\frac{\text{left}}{r}\big)$. | `PhotographerJobContext.tsx:203-227` |
