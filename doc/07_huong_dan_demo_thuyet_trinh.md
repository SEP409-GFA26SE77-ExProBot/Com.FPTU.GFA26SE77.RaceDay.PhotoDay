# Cẩm nang Thuyết trình & Phản biện Đồ án — Hệ thống RaceDay Photo OCR

> **Mục tiêu tài liệu này:** Giúp bạn **nhớ nhanh bằng ý chính**, hiểu **bản chất kỹ thuật thật trong source code** (BE .NET + Python OCR Service + FE Admin), nắm chắc **nguồn gốc model, công thức, con số, ưu/nhược điểm** để tự tin trả lời mọi câu hỏi phản biện của Hội đồng mà **không cần mở tài liệu lúc nói**.
>
> **Bản trình chiếu (PPTX & PDF — 33 slides đầy đủ kiến trúc, model, công thức & phản biện):**
> - PowerPoint: [`RaceDay_OCR_Demo_Thuyet_Trinh.pptx`](./RaceDay_OCR_Demo_Thuyet_Trinh.pptx)
> - PDF trình chiếu: [`RaceDay_OCR_Demo_Thuyet_Trinh.pdf`](./RaceDay_OCR_Demo_Thuyet_Trinh.pdf)

---

## 0. BẢNG "30 GIÂY THUỘC LÒNG" (NHỚ 6 CÂU NÀY LÀ KHÔNG BAO GIỜ BỊ ĐUỐI)

| Chủ đề Hội đồng hay hỏi | Câu chốt ngắn gọn, dễ nhớ |
|---|---|
| **1. Có chạy bất đồng bộ (background) không?** | **Có!** Upload ảnh & bấm Run OCR chỉ ghi DB (`Pending` → `Queued`) rồi trả HTTP `202`/`200` ngay. Mọi việc gọi AI do **`PhotoOcrWorker` (`BackgroundService` .NET)** chạy ngầm độc lập với request người dùng. |
| **2. Có dùng Redis hay RabbitMQ không? Tại sao?** | **Không dùng** ở runtime. Hệ thống dùng **PostgreSQL Persistent Queue (`SELECT ... FOR UPDATE SKIP LOCKED`)** vì: (1) ACID 1 transaction không lỗi dual-write, (2) không mất job khi restart, (3) bottleneck nằm ở AI (0.5–2s/ảnh) chứ không phải tốc độ lấy queue (~3ms), (4) gọn hạ tầng & đã để sẵn callback API + stub để nâng cấp Redis/RabbitMQ khi scale lớn. |
| **3. YOLO & OCR là tự train hay lấy pretrained?** | **Dùng Pretrained Weights chính thức** (`yolov8n.pt` train trên MS COCO + `PP-OCRv5_mobile` từ PaddleOCR 3.x), **KHÔNG tự train lại từ đầu**. Giá trị kỹ thuật của nhóm nằm ở **Domain Pipeline Engineering**: YOLO tìm người → cắt 3 dải áo/quần → lọc watermark → nén độ tin cậy chống overconfidence → **trộn điểm với danh sách BIB giải (Roster Fusion 0.7/0.3 + Levenshtein)** → Human-in-the-loop. |
| **4. Tại sao không OCR thẳng toàn ảnh?** | Ảnh marathon đầy watermark (`VNEXPRESS`, `QUY NHON 2026`), biển quảng cáo, số điện thoại. OCR toàn khung sẽ đọc nhầm chữ nền với độ tự tin 0.99. Dùng YOLO cắt vùng người trước giảm nhiễu mạnh và hỗ trợ nhiều VĐV trong cùng 1 khung hình. |
| **5. Tại sao điểm tin cậy bị chặn trần 0.95 (95%)?** | Mạng OCR hay **overconfident** (trả 0.99 dù số bị che). Nén đuôi cao về tối đa `0.95` + ép trộn với `matchScore` của Roster giúp hệ thống **không bao giờ tự tin ảo 100%** và không gắn nhầm ảnh cho VĐV khác. |
| **6. OCR sai thì sao?** | OCR định vị là **assistive (hỗ trợ)**, không thay con người 100%: ảnh mờ/không chắc → `NeedsReview` để Photographer sửa tay; ảnh `Matched` cũng **chưa tự lên công khai** (`IsPublished = false`); sau khi Publish, VĐV vẫn có luồng **khiếu nại sai BIB (`wrong-tag`) hoặc yêu cầu gỡ ảnh (`removal`)**. |

---

## 1. KIẾN TRÚC TỔNG THỂ & LUỒNG CHẠY BẤT ĐỒNG BỘ (END-TO-END)

### 1.1 Sơ đồ luồng xử lý thực tế xuyên 3 hệ thống

```text
[1] FE Admin (Next.js)
    │  • Validate JPG/PNG/WebP ≤ 25MB/file, ≤ 500 file/lần
    │  • Chia lô ≤ 20 file hoặc ≤ 40MB/request, chạy 2 lô song song
    │  • POST /api/v1/photo/photographer/events/{eventId}/photos/bulk-upload
    ▼
[2] WebAPI (.NET 10 Modular Monolith - Module Photo)
    │  • Đọc stream + tính SHA-256 → bỏ qua ảnh trùng ngay từ lúc upload
    │  • Upload song song lên Cloudflare R2 (SemaphoreSlim = 6)
    │  • Ghi PostgreSQL photo.photos với Status = 'Pending'
    │  • Trả HTTP 202 Accepted NGAY LẬP TỨC (KHÔNG chạy AI ở đây)
    ▼
[3] Photographer bấm "Bắt đầu OCR"
    │  • POST /api/v1/photo/photographer/events/{eventId}/photos/process
    │  • Chuyển tối đa 500 ảnh Pending/Failed → Status = 'Queued' trong DB
    │  • Trả HTTP 200 OK ngay; FE Admin bắt đầu poll GET /photos/queue mỗi 2.5s
    ▼
[4] Background Worker trong WebAPI (PhotoOcrWorker : BackgroundService)
    │  • Chạy vòng lặp nền độc lập; đầu mỗi wave tự reclaim ảnh bị kẹt Processing > 4 phút
    │  • Dùng SemaphoreSlim(WorkerMaxParallel = 3) kiểu "continuous fill"
    │    (1 ảnh xong là claim ngay ảnh mới, không chờ hết batch)
    │  • Claim nguyên tử bằng PostgreSQL:
    │      UPDATE photo.photos SET Status='Processing'
    │      WHERE Id = (SELECT Id FROM photo.photos WHERE Status='Queued'
    │                  ORDER BY CreatedAtUtc LIMIT 1 FOR UPDATE SKIP LOCKED)
    │  • Gửi POST /v1/ocr/jobs (header X-Service-Key, timeout 3 phút) kèm roster_bibs
    ▼
[5] Python Photo OCR Service (FastAPI + Uvicorn, port 8089)
    │  • Warm-up sẵn YOLOv8n + PaddleOCR lúc khởi động (lifespan)
    │  • Chặn đồng thời bằng asyncio.Semaphore(MAX_INFLIGHT = 3)
    │  • Đẩy tác vụ nặng CPU/GPU ra thread pool bằng asyncio.to_thread(...)
    │  • Pipeline: Decode → Dedupe (SHA-256 + dHash) → Preprocess (EXIF + Resize 1280px)
    │              → Blur Gate (Laplacian) → YOLOv8n Person (_yolo_lock)
    │              → Multi-band ROI (chest/waist/hips + early-exit + person_full_retry)
    │              → PaddleOCR (_paddle_lock) → Lọc watermark/regex → Trả candidate + confidence
    ▼
[6] WebAPI ApplyOcrResultCommandHandler (Roster-Aware Fusion)
    │  • Đối chiếu từng candidate với danh sách BIB đã xác nhận (Confirmed Roster)
    │  • Tính Similarity (Levenshtein / Suffix-Prefix) + phát hiện Ambiguous
    │  • Tính Final Confidence = 0.7 × model + 0.3 × match − penalty
    │  • Phân loại: Matched (IsPublished=false) | NeedsReview | Discarded
    │  • Lưu bảng photo.photos + photo.photo_tags (đã đánh index DB)
    ▼
[7] Photographer Review / Publish → Runner Search (< 2s)
    • Runner tìm ảnh theo eventId + BIB chỉ query trực tiếp DB index (KHÔNG gọi AI)
```

### 1.2 Trả lời câu hỏi: "Chạy bất đồng bộ hay inline dễ chết?"

> **Câu trả lời chuẩn xác khi bị hỏi sâu (tách rõ 2 chặng):**

1. **Chặng 1 — FE Admin ↔ WebAPI: 100% BẤT ĐỒNG BỘ (Async Background Worker).**
   - Photographer upload 500 ảnh hay bấm chạy OCR **không bao giờ bị treo trình duyệt hay timeout Gateway**.
   - Nếu F5 trình duyệt, tiến trình OCR **vẫn tiếp tục chạy trên server**; FE Admin lưu snapshot vào `sessionStorage` (`raceday.photographer.ocrJob.v1`) và tự động nối lại thanh tiến trình (`resumeOcrIfPending`).
   - Nếu WebAPI sập hoặc restart giữa chừng làm ảnh kẹt ở `Processing`, worker có cơ chế **tự động cứu hộ (Auto-Reclaim)** sau 4 phút (`ListStuckProcessingAsync`), và Photographer cũng có nút chủ động cứu hộ sau 2 phút (`reclaimStuck=true`).

2. **Chặng 2 — `PhotoOcrWorker` (nền) ↔ Python OCR Service (`POST /v1/ocr/jobs`): HTTP đồng bộ có kiểm soát (Controlled Sync-over-Async).**
   - Trong chặng nội bộ này, worker nền gọi `POST /v1/ocr/jobs` và chờ kết quả trả về trong response (với `HttpClient.Timeout = 3 phút`).
   - **Tại sao không làm chết hệ thống?**
     - Vì người chờ là **background worker thread**, không phải HTTP request của user.
     - Có **backpressure 2 đầu**: WebAPI kẹp `WorkerMaxParallel = 3` (`SemaphoreSlim`), Python kẹp `MAX_INFLIGHT = 3` (`asyncio.Semaphore`) + đẩy xử lý AI sang `asyncio.to_thread` để không nghẽn event loop FastAPI (`/healthz` vẫn phản hồi tức thì).
     - Nếu 1 ảnh bị timeout hoặc lỗi 500, `catch` chỉ đánh dấu riêng ảnh đó `Failed` (lưu lý do lỗi) rồi giải phóng slot cho ảnh tiếp theo — **không chết worker, không mất cả batch**.
   - **Điểm giới hạn thẳng thắn cần nắm (để trả lời trước khi Hội đồng bẻ):**
     - Nếu 1 ảnh quá đông người mất > 3 phút trên CPU yếu → `HttpClient` cắt timeout và đánh `Failed` (phải bấm retry hoặc dùng GPU).
     - Cache `dHash` near-duplicate bên Python (`dedupe.py`) hiện nằm **in-memory** (khởi động lại Python sẽ mất lịch sử near-dup; còn exact duplicate SHA-256 lúc upload đã lưu bền vững trong PostgreSQL nên không ảnh hưởng).
     - `_paddle_lock` là khóa theo process nên trong 1 process Python chỉ 1 luồng chạy Paddle tại một thời điểm (chỉ overlap được bước tải ảnh + YOLO GPU với Paddle CPU). Khi muốn song song nhiều luồng Paddle thật sự → chạy nhiều process/container OCR phía sau Reverse Proxy.

### 1.3 Tại sao KHÔNG dùng Redis / RabbitMQ cho OCR Queue? (Trả lời cực sắc bén)

| Tiêu chí | PostgreSQL `FOR UPDATE SKIP LOCKED` (Đang dùng) | Redis Queue / RabbitMQ |
|---|---|---|
| **Tính toàn vẹn dữ liệu (ACID)** | **Tuyệt đối** — ghi `PhotoAsset` + đổi trạng thái `Queued` trong cùng 1 transaction Postgres. Không bị lỗi *dual-write* (ghi DB xong nhưng push Redis/RabbitMQ bị lỗi mạng). | Phải cài thêm **Transactional Outbox Pattern** để tránh mất message hoặc lệch trạng thái. |
| **Độ bền khi mất điện / restart** | **Bền vững mặc định trên đĩa (WAL)**. Dễ query thống kê, đếm queue, tìm job kẹt (`Processing > 4 phút`) bằng SQL trực tiếp. | Redis mặc định trên RAM (phải cấu hình AOF/RDB); khó truy vấn trạng thái chi tiết theo `eventId`, `zone`, `failed`. |
| **An toàn khi chạy nhiều Worker** | `FOR UPDATE SKIP LOCKED` là chuẩn PostgreSQL cho hàng đợi đa consumer — 2 worker không bao giờ claim trùng 1 ảnh. | Tốt (native competing consumers). |
| **Điểm nghẽn hiệu năng thực tế** | Tốc độ claim 1 dòng Postgres chỉ mất **~2–5 ms**, trong khi AI xử lý 1 ảnh mất **500–2.000 ms** (gấp 200–500 lần). Postgres **không phải bottleneck** ở quy mô 1.000–20.000 ảnh/giải. | Tốc độ dequeue < 1 ms (nhanh hơn nhưng không giảm đáng kể tổng thời gian xử lý AI). |
| **Chi phí vận hành & độ phức tạp** | **Tối thiểu** — tái sử dụng chính PostgreSQL có sẵn, triển khai gọn trên 1 VPS. | Phải vận hành, giám sát, bảo mật thêm 1–2 dịch vụ broker độc lập. |
| **Khả năng mở rộng sau này** | WebAPI đã xây sẵn **Internal Callback API** (`POST /api/v1/photo/internal/photos/{photoId}/ocr-result`) và Python đã có sẵn `workers/runner.py` stub → khi cần scale lên >100.000 ảnh/giải với nhiều node GPU, chỉ cần cắm Redis/RabbitMQ vào lớp vận chuyển mà **không phải sửa logic AI hay Domain**. | Phù hợp khi lưu lượng hàng trăm nghìn job/giờ và cần fan-out tới cụm nhiều máy GPU. |

> **Chốt một câu với Hội đồng:** *"Chúng em cố tình chọn **PostgreSQL Persistent Queue (`FOR UPDATE SKIP LOCKED`)** thay vì thêm Redis/RabbitMQ theo nguyên tắc tránh over-engineering: nó cho ACID tuyệt đối, chịu lỗi tốt, đủ tải hàng chục nghìn ảnh vì nút thắt cổ chai thực sự là inference AI (~1s/ảnh) chứ không phải dequeue (~3ms), và kiến trúc đã tách sẵn contract callback để chuyển sang Message Broker khi cần scale ngang."*

---

## 2. CÔNG NGHỆ & MODEL AI — PRETRAINED HAY TỰ TRAIN? (PHẦN QUAN TRỌNG NHẤT ĐỂ TRÁNH BỊ PHẢN BIỆN)

### 2.1 Khẳng định rõ ràng về nguồn gốc Model

> **KHÔNG tự train model từ đầu.** Hệ thống sử dụng **2 mô hình Pretrained mã nguồn mở chính thức** kết hợp với **Pipeline xử lý chuyên biệt cho bài toán giải chạy (Domain Engineering)**:

| Thành phần | Tên model chính xác trong code | Pretrained hay Tự train? | Nguồn tải chính thức | Dataset gốc đã được train | Kích thước & Thông số tham chiếu |
|---|---|---|---|---|---|
| **1. Phát hiện người (Person Detection)** | **`yolov8n.pt`** (YOLOv8 Nano, chạy qua thư viện `ultralytics>=8.3.0`) | **Pretrained chính thức** (Ultralytics) | [Ultralytics YOLOv8 Docs — Performance](https://docs.ultralytics.com/models/yolov8/#supported-tasks-and-modes) & [Predict Settings (`conf`, `iou`)](https://docs.ultralytics.com/usage/cfg/#predict-settings) | **MS COCO 2017** (~118.287 ảnh train, 80 classes — [Lin et al. ECCV 2014 PDF, p.4, Sec 3](https://arxiv.org/pdf/1405.0312#page=4)). Code chỉ lọc `classes=[0]` (**person**) tại `detector.py:16, 105`. | **3.2M params**, **8.7 GFLOPs**, file ~**6.2 MB**, `mAP50-95 = 37.3%` (Bảng `Detection (COCO)`, dòng `YOLOv8n`). |
| **2. Nhận diện chữ & số (Scene Text OCR)** | **`PP-OCRv5_mobile_det`** (Detection) + **`en_PP-OCRv5_mobile_rec`** (Recognition), chạy qua `paddleocr>=3.0.0` | **Pretrained chính thức** (Baidu PaddlePaddle / PaddleX) | [PaddleOCR 3.x Text Detection](https://www.paddleocr.ai/latest/en/version3.x/module_usage/text_detection.html) (`Sec 2`) & [Text Recognition](https://www.paddleocr.ai/latest/en/version3.x/module_usage/text_recognition.html) (`Sec 2` & `Sec 4.2`) | Tập Scene Text đa kịch bản của PaddleOCR 3.0 ([PaddleOCR 3.0 Report PDF — `arXiv:2507.05595`, p.4, Sec 2.1](https://arxiv.org/pdf/2507.05595#page=4): augment blur, rotation, distortion). | Det `4.7 MB` (Hmean `79.0%`, Printed EN `91.0%`) + Rec `~7.5 MB` (Line Acc `85.25%`). Cấu hình tại `config.py:41-43`, `ocr_engine.py:32-53, 148-154`. |

*(Lưu ý tránh nhầm khi Hội đồng nhìn `ultralytics>=8.3`: phiên bản package Python là 8.x, nhưng trọng số nạp vào là **`yolov8n.pt`** — không phải YOLO11 hay YOLO26!)*

### 2.2 Tại sao KHÔNG tự train model detect "thẻ BIB" riêng? (Lý do + Ưu điểm)

1. **Tốn chi phí thu thập & gắn nhãn lớn:** Muốn train 1 detector "bib plate" đạt độ tổng quát cao (không overfit), cần ít nhất **3.000–10.000 ảnh marathon thật** phủ đủ nắng/mưa/đêm/ngược sáng/đám đông/nhiều kiểu thiết kế BIB khác nhau + gắn nhãn thủ công từng bounding box.
2. **Nguy cơ Overfit theo mẫu BIB của 1 giải:** Thẻ BIB của mỗi giải chạy có màu nền, logo nhà tài trợ, cỡ chữ, kiểu gắn (ngực/bụng/đùi) khác nhau. Model tự train trên tập nhỏ rất dễ nhận tốt ở giải A nhưng tụt độ chính xác mạnh ở giải B.
3. **Chiến lược Pretrained Person + Multi-band ROI thông minh hơn ở giai đoạn sản phẩm:**
   - Bài toán nhận diện **con người (`person`)** trên COCO đã cực kỳ trưởng thành và ổn định ở mọi góc chụp, ánh sáng, đám đông.
   - Từ khung người, vị trí đeo BIB của VĐV có tính quy luật hình học cao (ngực, bụng, đùi) → cắt 3 dải ROI kết hợp lọc watermark + đối chiếu Roster cho độ tổng quát cao **ngay lập tức trên mọi giải chạy** mà không phụ thuộc thiết kế thẻ BIB.
4. **Lộ trình nâng cấp rõ ràng (Active Learning):** Chính dữ liệu **Photographer Corrections** (khi photographer sửa tay BIB sai) tạo ra bộ nhãn thực tế miễn phí để phase sau fine-tune detector chuyên biệt cho thẻ BIB nếu cần.

### 2.3 So sánh công nghệ: Tại sao chọn Stack này thay vì các giải pháp phổ biến khác?

#### A. So sánh Engine OCR (`PP-OCRv5 Mobile` vs các đối thủ)

| Giải pháp | Ưu điểm | Nhược điểm khiến RaceDay KHÔNG chọn | Kết luận cho RaceDay |
|---|---|---|---|
| **PP-OCRv5 Mobile (Đang dùng)** | Mạnh về **Scene Text** (ảnh ngoài trời, chữ nghiêng, ánh sáng gắt, nén/mờ nhẹ), chạy **offline trên CPU** khá nhanh (~0.4–2s/ảnh sau warm-up), trả về `rec_score` + `bbox` chi tiết, **chi phí 0 đồng/ảnh**. | Cần warm-up RAM (~1–2GB), có xu hướng overconfident trên chữ bị che (đã xử lý bằng Soft-Cap + Roster Fusion). | **Tối ưu nhất** cho hệ thống cần xử lý hàng nghìn ảnh/giải với chi phí thấp. |
| **Tesseract OCR** | Rất nhẹ, phổ biến lâu đời. | Sinh ra cho **ảnh tài liệu scan phẳng nền trắng chữ đen**; tỷ lệ sai rất cao trên ảnh chạy bộ ngoài trời (nền áo màu, nghiêng, nhăn vải, nhiều chữ nền). | Loại. |
| **EasyOCR** | Dễ cài, dựa trên PyTorch (CRAFT + CRNN). | Chậm hơn đáng kể trên CPU và nặng RAM hơn PP-OCRv5 mobile khi xử lý hàng loạt. | Kém hiệu quả hơn trên VPS CPU/GPU phổ thông. |
| **Cloud Vision API (Google Vision / AWS Textract)** | Độ chính xác cao, không tốn server AI. | **Tốn chi phí theo ảnh** (~$1.5 / 1.000 ảnh → 1 giải 20.000 ảnh tốn ~$30/giải, chưa kể gửi ảnh ra bên ngoài gây lo ngại quyền riêng tư & phụ thuộc băng thông/mạng). | Không phù hợp bài toán tối ưu chi phí vận hành giải chạy. |
| **Multimodal LLM (GPT-4o / Gemini Vision)** | Hiểu ngữ cảnh rất tốt. | Độ trễ cao, **đắt gấp 10–50 lần** OCR chuyên dụng, dễ sinh ảo giác (hallucination) đoán số bị che — vi phạm nguyên tắc "không đoán bừa" của ngành race photo. | Không phù hợp xử lý batch lớn. |

#### B. So sánh Detector (`YOLOv8n` vs các lựa chọn khác)

| Giải pháp | Lý do KHÔNG chọn | Vì sao chọn **YOLOv8n** |
|---|---|---|
| **Không dùng Detector (OCR full-frame)** | Quét cả watermark, biển quảng cáo, đồng hồ, khán giả → nhiều rác, chậm. | Thu hẹp đúng vùng người trước khi OCR. |
| **YOLOv8m / YOLOv8l / Faster R-CNN** | Nặng hơn 5–15 lần, quá chậm trên CPU/VPS không GPU. | `yolov8n` chỉ 3.2M params (~6.2MB), chạy được cả **CPU lẫn GPU (auto-fallback)** mà không sập. |
| **OpenCV Haar Cascade / HOG** | Công nghệ cũ, cực yếu khi người bị che khuất một phần hoặc chạy nghiêng trong đám đông. | YOLOv8n (1-stage anchor-free) bắt tốt người bị che trong đám đông nhờ `YOLO_IOU = 0.88`. |

### 2.4 Hướng dẫn Setup & Kiểm chứng thực tế (tái lập được 100%)

1. **Yêu cầu môi trường:** Python **3.10–3.12** (khuyến nghị 3.11), RAM ≥ 8GB (khuyến nghị 16GB), ổ cứng trống ≥ 3GB, mạng internet **chỉ cần lần chạy đầu** để tải `yolov8n.pt` và model PP-OCRv5 về cache.
2. **Cài đặt & khởi chạy Photo Service (`D:\SEP\SEP_Service_Photo\src`):**
   ```powershell
   cd D:\SEP\SEP_Service_Photo\src
   .\setup.ps1              # Tạo .venv, cài requirements.txt, copy .env.example → .env
   .\run_demo.ps1           # Khởi chạy uvicorn app.main:app --port 8089 (tự warm-up model)
   ```
3. **Cơ chế GPU/CPU an toàn (`core/device.py` + `ocr_engine.py`):**
   - Mặc định `OCR_DEVICE=auto`: tự kiểm tra `torch.cuda.is_available()` và `paddle.is_compiled_with_cuda()`.
   - Nếu máy có GPU NVIDIA + PyTorch CUDA nhưng Paddle cài bản CPU wheel (`paddle_cpu_wheel`), hệ thống tự cho **YOLO chạy CUDA** và **ép Paddle chạy CPU** để tránh lỗi HTTP 500 lúc suy luận; nếu VPS không có GPU → tự fallback CPU, không bao giờ crash.
   - Kiểm tra trạng thái thật: `GET http://127.0.0.1:8089/healthz` (xác nhận `ocr_mock: false`, `yolo_enabled: true`, `engine: "paddleocr-mobile"`, và trường `device`).
4. **Dẫn chứng kiểm thử có sẵn trong repo (khi Hội đồng hỏi "đã test chứng minh chưa?"):**
   - **Benchmark batch thực tế (commit `ddae1cbd` trong `SEP_Service_Photo`):** Quét hoàn tất **285 ảnh thực tế trong 7–9 phút** (~**1.5–1.9 giây/ảnh** khi bật CUDA YOLO + Paddle, `WorkerMaxParallel = 3`, `MAX_INFLIGHT = 3`).
   - **Unit Test BE (.NET):** `tests/RaceDay.Modules.Photo.UnitTests/Application/OcrResultAndSearchTests.cs`, `PhotographerAuthAndUploadTests.cs`, `Domain/PhotoAssetWorkflowTests.cs` (**36/36 test cases pass** — kiểm chứng toàn bộ công thức Roster Fusion, partial match, ambiguous penalty, dispute workflow).
   - **Unit Filter Test Python:** `SEP_Service_Photo/src/scripts/test_bib_filter.py` (test chặn watermark `VNEXPRESS MARATHON`, `QUY NHON20`, `HIGHLA`, số điện thoại `098`, hỗ trợ BIB 3 số `318`, zero-padded `009`/`077`, đám đông 7 BIB/ảnh, và chuẩn hóa `FormatBib` `A0020`/`210020`).
   - **Smoke Test ảnh giải chạy VN thực tế:** `SEP_Service_Photo/src/scripts/smoke_test.py` + lịch sử đo đạc trong `SEP_Service_Photo/note/CHANGELOG.md` (ghi nhận rõ quá trình tối ưu: đổi sang PP-OCRv5 mobile + warm-up giảm latency local từ **~5s → ~0.4s/ảnh**; chuyển từ 1 crop ngực sang 3 dải `chest/waist/hips` tăng tỷ lệ nhận diện ảnh mẫu VnExpress Quy Nhơn từ **2/5 → đọc đúng các ca rõ `80074`, `80087`, `80183`**, ca mờ trả đúng `no_bib`, loại sạch watermark `QUYNHON2026`).
   - **Analytics đo thực tế trên Production/Demo DB:** Endpoint `GET /api/v1/photo/photographer/events/{eventId}/analytics` đo thời gian thực từ DB: tỷ lệ `Matched / NeedsReview / Discarded / Failed`, phân phối Confidence Histogram, độ trễ xử lý `avg / p50 / p95`, và top lý do loại ảnh.

---

## 3. CHI TIẾT THUẬT TOÁN, CÔNG THỨC TOÁN HỌC & NGUỒN GỐC CON SỐ

> Phần này trả lời trọn vẹn câu hỏi: **"Công thức này từ đâu ra? Tại sao chọn con số đó? Code nằm ở dòng nào?"**

### 3.1 Exact Duplicate — SHA-256 (Chống trùng file tuyệt đối)
- **Bản chất & Link nguồn gốc:** Băm mật mã toàn bộ mảng byte của file ảnh thành chuỗi hex 64 ký tự (256-bit) theo chuẩn **[NIST FIPS PUB 180-4 PDF (Page 25 — Section 6.2 SHA-256)](https://nvlpubs.nist.gov/nistpubs/FIPS/NIST.FIPS.180-4.pdf#page=25)**.
- **2 lớp bảo vệ:**
  1. **Lớp Upload (BE .NET — Persistent DB):** Tính `SHA256.HashData(bytes)` và kiểm tra `photos.ExistsShaAsync(eventId, sha)` trước khi đẩy lên Cloudflare R2 → tiết kiệm băng thông, dung lượng lưu trữ và không tạo bản ghi rác.
  2. **Lớp OCR (Python):** Kiểm tra lại trong `dedupe.py` trước khi chạy AI.
- **Vị trí code:**
  - BE: `SEP_WebAPI/src/Modules/Photo/RaceDay.Modules.Photo.Application/Photos/PhotographerPhotoCommands.cs` (**L72–78**)
  - Python: `SEP_Service_Photo/src/app/services/dedupe.py` (**L49–50, L72–77**)

### 3.2 Near-Duplicate — dHash (Difference Hash) + Khoảng cách Hamming
- **Bản chất & Link nguồn gốc:**
  - **Dr. Neal Krawetz (2013):** [The Hacker Factor Blog — *Kind of Like That* (Mục `dHash`)](https://www.hackerfactor.com/blog/index.php?/archives/529-Kind-of-Like-That.html) — thu nhỏ ảnh xám về $9 \times 8$ pixel, so sánh ngang $b_{x,y} = \mathbb{1}[I(x,y) > I(x+1,y)]$ tạo **64 bit** (16 ký tự hex qua [`imagehash.dhash`](https://github.com/JohannesBuchner/imagehash/blob/master/imagehash/__init__.py)); khoảng cách `1–5` là biến thể nén/resize nhẹ, `>= 10` là ảnh khác nhau.
  - **Ben Hoyt (2017):** [Duplicate image detection with perceptual hashing in Python (Mục `Testing dhash`)](https://benhoyt.com/writings/duplicate-image-detection/) — kiểm chứng thực nghiệm ngưỡng Hamming `<= 5`.
  - Khoảng cách Hamming:
    $$d_H(a, b) = \sum_{i=1}^{L} \mathbb{1}[a_i \neq b_i]$$
- **Con số & Nguồn gốc:**
  - `NEAR_DUP_HAMMING_MAX = 5` (`SEP_Service_Photo/src/app/core/config.py` **L29**).
  - **Giải thích chọn số 5:** Ảnh cùng khung hình bị re-compress JPEG hoặc resize nhẹ chỉ lệch `1–5`; còn 2 tấm ảnh chụp liên tiếp (burst mode) khác góc máy của cùng 1 VĐV có khoảng cách lớn hơn nên **không bị gom nhầm** (đúng nghiệp vụ: 1 VĐV có nhiều ảnh đẹp ở nhiều góc).
  - *Lưu ý kỹ thuật nhỏ trong code (`dedupe.py:59-60`):* hàm `hamming_hex` đang so khớp theo ký tự hex (16 ký tự) chứ không đổi về 64 bit nhị phân — nếu Hội đồng hỏi, nói rõ đây là cài đặt gọn MVP và có thể chuyển sang `bin(int(a,16) ^ int(b,16)).count('1')` để đo chuẩn bit-level.
- **Vị trí code:** `SEP_Service_Photo/src/app/services/dedupe.py` (**L53–60, L79–86**)

### 3.3 Blur Gate — Phương sai của Bộ lọc Laplacian (Variance of Laplacian)
- **Bản chất:** Ảnh sắc nét có nhiều cạnh chuyển độ sáng đột ngột → đạo hàm bậc 2 (Laplacian) có biên độ dao động lớn → **phương sai cao**. Ảnh bị rung tay / out-of-focus làm phẳng các cạnh → **phương sai rất thấp**.
- **Công thức:**
  $$K = \begin{bmatrix} 0 & 1 & 0 \\ 1 & -4 & 1 \\ 0 & 1 & 0 \end{bmatrix}, \quad L = I_{\text{gray}} * K, \quad \sigma^2_{\text{blur}} = \text{Var}(L)$$
- **Link nguồn học thuật & Lý do chọn số `40.0`:**
  - Nhân Laplacian rời rạc $3 \times 3$: [OpenCV Docs — `cv::Laplacian`](https://docs.opencv.org/4.x/d4/d86/group__imgproc__filter.html#gad78703e4c8fe703d479c1860d76429e6).
  - Bài báo gốc: **Pech-Pacheco et al. (ICPR 2000)** — [DOI: 10.1109/ICPR.2000.903548](https://doi.org/10.1109/ICPR.2000.903548) (**Section 2.2**) và hệ thống hóa toán học trong **Pertuz et al. (Pattern Recognition 2013)** — [DOI: 10.1016/j.patcog.2012.11.011](https://doi.org/10.1016/j.patcog.2012.11.011) (**Appendix A — `LAPV`**).
  - Ngưỡng tham chiếu `100.0` cho ảnh phẳng: [PyImageSearch — *Blur detection with OpenCV* (Mục `Implementing blur detection`, `--threshold 100.0`)](https://pyimagesearch.com/2015/09/07/blur-detection-with-opencv/).
  - **Tại sao `BLUR_MIN_VARIANCE = 40.0` (`config.py:30`) chứ không phải `100.0`?** Ảnh thể thao chụp ống kính tele khẩu lớn (`f/2.8 – f/4`) có **vùng xóa phông (bokeh) chiếm 60–75% khung hình**, kéo phương sai toàn ảnh xuống. Đặt **40.0** (kiểm chứng qua `scripts/smoke_test.py`) giúp chỉ loại sớm ảnh rung nhòe toàn khung mà không loại oan ảnh VĐV nét trên nền bokeh.
- **Vị trí code:** `SEP_Service_Photo/src/app/core/config.py` (**L30**), `SEP_Service_Photo/src/app/services/quality.py` (**L18–36**), gọi tại `SEP_Service_Photo/src/app/services/pipeline.py` (**L139–151**)

### 3.4 Tiền xử lý & Chiến lược Multi-band Torso ROI + Early-Exit
- **Preprocess (`preprocess.py:16–32`):**
  - Xoay đúng chiều theo **EXIF** (`ImageOps.exif_transpose`).
  - Thu nhỏ cạnh dài tối đa về `MAX_IMAGE_SIDE = 1280px` (bộ lọc **LANCZOS**) để tăng tốc độ CPU mà vẫn giữ rõ chữ số BIB sau khi crop.
  - **Cố tình KHÔNG dùng CLAHE mạnh / sharpen mạnh** vì thực nghiệm ảnh chạy đêm/đèn flash cho thấy kéo tương phản quá tay làm vỡ nét chữ số trắng trên thẻ BIB.
- **YOLO Person + 3 dải ROI (`detector.py:125–206`):**
  - Chạy `yolov8n.pt` với `conf = 0.25` (ngưỡng thấp để không bỏ sót người ở xa/thiếu sáng), `iou = 0.88` (NMS ngưỡng cao để **giữ được các box người đứng chồng lên nhau trong đám đông** thay vì bị xóa mất), lấy tối đa `YOLO_MAX_PEOPLE = 8` sắp theo diện tích giảm dần.
  - Với mỗi khung người $(x_1, y_1, x_2, y_2)$ kích thước $(bw, bh)$, cắt 3 dải theo tỷ lệ giải phẫu cơ thể người chạy bộ:
    - **`chest` (ngực):** $10\% \rightarrow 66\%$ chiều cao
    - **`waist` (bụng):** $35\% \rightarrow 82\%$ chiều cao
    - **`hips` (hông/đùi):** $55\% \rightarrow 95\%$ chiều cao *(rất nhiều VĐV VN ghim BIB lên quần đùi)*
    - Mở rộng lề ngang/dọc thêm `YOLO_TORSO_PAD = 8%` (`0.08`) tránh cắt mất rìa số.
- **3 kỹ thuật tối ưu thực chiến trong `pipeline.py:197–338`:**
  1. **Upscale crop nhỏ (`_upscale_min_side`):** Nếu crop torso có cạnh lớn `< 320px`, phóng lên `320px` (LANCZOS) trước khi đưa vào PaddleOCR để không mất chữ nhỏ.
  2. **Early-Exit theo từng người (`L290–296`):** Duyệt thứ tự `chest → waist → hips`. Nếu ngay dải `chest` đã đọc được chuỗi giống BIB với `conf >= 0.50` → **thoát vòng lặp ngay**, bỏ qua `waist` và `hips` → **giảm ~2–3× số lần gọi PaddleOCR/người**.
  3. **Fallback `person_full_retry` (`L302–331`):** Nếu cả 3 dải không đọc ra BIB (VD người bị khuất/nghiêng mạnh), thử OCR thêm 1 lần trên toàn khung người đó (upscale `400px`) nhưng **phạt mạnh độ tin cậy** (`min(0.88, conf * 0.90)`). Tuyệt đối tắt `OCR_FULLFRAME_FALLBACK = false` để không bao giờ quét nhầm toàn khung chứa watermark.
  4. **Hard-ROI Penalty (`L268–280`):** Người quá nhỏ chiếm `< 4%` diện tích ảnh → phạt `-0.06`; độ tự tin YOLO `< 0.45` → phạt `-0.05`.

### 3.5 Lọc Watermark & Nén độ tin cậy chống Overconfidence (Python)
- **Chặn nhiễu ảnh giải chạy VN (`confidence.py:19–98, 132–224`):**
  - **Vùng Watermark:** Loại chữ nằm ở dải mép trên cùng ($y_c < 14\%$ chiều cao) hoặc góc trên-trái ($x_c < 22\%$ và $y_c < 22\%$).
  - **Blocklist slogan:** Chặn `VNEXPRESS`, `MARATHON`, `QUYNHON`, `HIGHLAND`, `BMAI`, năm `2020–2029`, số điện thoại `09xxxxxxxx`.
  - **Regex BIB linh hoạt:** `^([A-Z])?(\d{3,6})([MF])?$` (`BIB_MIN_DIGITS = 3`, `BIB_MAX_DIGITS = 6`) + hỗ trợ chuẩn `FormatBib` của WebAPI (`A0020`, `210020`, `009`, `077`).
  - **Chuẩn hóa ký tự dễ nhầm (`_DIGIT_FIX`):** Chỉ áp dụng `O→0, I/L→1, S→5, Z→2` khi chuỗi chủ yếu là chữ số (`digit_count >= letter_count`) để không biến slogan chữ thành số ảo.
- **Công thức Nén độ tin cậy (`_report_confidence`, `confidence.py:100–130, 261–265`):**
  $$c_{\text{raw}} = \text{rec\_score} + \text{torso\_bonus}_{\le 0.04} + 0.015 \cdot \mathbb{1}_{\text{looks\_like\_bib}}$$
  $$c_{\text{model}} = \begin{cases} \min(0.95,\; 0.90 + 0.5 \times (c_{\text{raw}} - 0.90)) & \text{nếu } c_{\text{raw}} \ge 0.90 \\ c_{\text{raw}} & \text{ngược lại} \end{cases}$$
  - **Link nguồn lý thuyết & tách bạch công thức nhóm:**
    - Bằng chứng mạng sâu bị **overconfidence** ở bin `0.90–1.00`: **Guo et al. (ICML 2017)** — [arXiv:1706.04599 PDF, Page 1 (`Figure 1` cột phải)](https://arxiv.org/pdf/1706.04599#page=1), nguyên nhân do NLL tại [Page 3 (`Section 3`, `Figure 2`)](https://arxiv.org/pdf/1706.04599#page=3), và điều kiện Temperature Scaling cần *raw logits* $\mathbf{z}_i$ + tập validation tại [Page 6 (`Section 4.2`, `Eq. 9`)](https://arxiv.org/pdf/1706.04599#page=6).
    - Vì `PaddleOCR` chỉ trả `rec_scores` sau Softmax/CTC (`ocr_engine.py:149, 153`), nhóm tự thiết kế hàm nén tuyến tính `[0.90, 1.00] → [0.90, 0.95]` tại `confidence.py:100-110` và đồng bộ `ReportSoftCap = 0.95` tại `PhotoOcrConfig.cs:24` + `BibConfidenceFusion.cs:43, 67`.

### 3.6 Công thức Roster-Aware Confidence Fusion (WebAPI — Điểm sáng học thuật!)

> **Link chuẩn ngành & học thuật:** [C. K. Chow (IEEE TIT 1970, Sec II)](https://doi.org/10.1109/TIT.1970.1054406) · [AWS Textract Best Practices](https://docs.aws.amazon.com/textract/latest/dg/textract-best-practices.html) · [Amazon A2I Conditions](https://docs.aws.amazon.com/sagemaker/latest/dg/a2i-textract-task-type.html) · [ChronoTrack OCR](https://director.chronotrack.com/hc/en-us/articles/360038745651) · [RaceTagger Guide](https://racetagger.cloud/guides/problem-solution/bib-detection-in-marathon-photography).

- **Bước 1 — Tính điểm khớp Roster (`BibConfidenceFusion.Similarity`, `BibConfidenceFusion.cs:163–226`):**
  - Khoảng cách biên tập **[Levenshtein (1966, Sec 1)](https://nymity.ch/sybilhunting/pdf/Levenshtein1966a.pdf)** chuẩn hóa về $[0, 1]$ theo **[Yujian & Bo (IEEE TPAMI 2007, Sec 2)](https://doi.org/10.1109/TPAMI.2007.1078)** (`BibConfidenceFusion.cs:175–176, 196–226`):
    $$\text{levScore}(a, b) = 1 - \frac{\text{Levenshtein}(a, b)}{\max(|a|, |b|)}$$
  - Điểm khớp một phần (**Partial / Suffix-Prefix**, `BibConfidenceFusion.cs:179–191`, chặn auto-match nhờ `IsFullStrengthToken` tại `L142–161`):
    $$\text{fragScore}(a, b) = \begin{cases} |a|/|b| & \text{nếu } |a| \ge 3 \text{ và là hậu tố (suffix)} \\ 0.95 \times |a|/|b| & \text{nếu } |a| \ge 3 \text{ và là tiền tố (prefix)} \\ 0 & \text{ngược lại} \end{cases}$$
  - Lấy $\text{matchScore} = \max(\text{levScore}, \text{fragScore})$. Nếu khớp chính xác hoặc full-strength theo chuẩn `FormatBib` (`A0020`, `210020`) → $\text{matchScore} = 1.0$ (`L128–134`).

- **Bước 2 — Phát hiện Xung đột / Mơ hồ (`Ambiguous`, `BibConfidenceFusion.cs:118–125`):**
  - Cơ sở **Margin Sampling** — [Burr Settles (2009) PDF, Page 13, Sec 2.1, Eq. (2.3)](https://burrsettles.com/pub/settles.activelearning.pdf#page=13): Nếu có 2 BIB khác nhau trong Roster cùng đạt $\text{matchScore} \ge 0.70$ và chênh lệch `best.Score - scored[1].Score < 0.05` (`AmbiguousDelta = 0.05`) → bật cờ `ambiguous = true` (phạt `-0.08` và **cấm tự động khớp**).

- **Bước 3 — Công thức Trộn điểm Tuyến tính có Kẹp trần (`BibConfidenceFusion.Fuse`, `BibConfidenceFusion.cs:27–68`):**
  - Cơ sở **Weighted Sum Rule** — [Kittler et al. (IEEE TPAMI 1998, Sec 3.3)](https://doi.org/10.1109/34.667881):
  $$\text{final} = \min\!\Big(0.95,\;\text{model} + 0.04,\;0.7 \times \text{model} + 0.3 \times \text{match} - 0.08 \cdot \mathbb{1}_{\text{ambiguous}}\Big)$$
  *(Nếu $\text{model} \ge 0.999$ thì chuẩn hóa về $0.95$ trước khi tính — `L57–60`; kẹp `model + 0.04` tại `L66`; kẹp trần `0.95` tại `L67`).*
  - **Giải thích từng con số nếu Hội đồng hỏi:**
    - **Trọng số `0.7 / 0.3` (`PhotoOcrConfig.cs:17–18`):** Ưu tiên bằng chứng thị giác từ ảnh (`70%`), dùng Roster (`30%`) như lớp xác thực nghiệp vụ.
    - **Trần boost `+0.04` (`MatchBoostMax`, `PhotoOcrConfig.cs:21`):** Khớp roster chỉ nâng tối đa 4 điểm phần trăm so với điểm thị giác — `model` phải đạt tối thiểu **`0.81`** mới qua được cửa `Matched` (`0.85`).
    - **Phạt mơ hồ `-0.08` (`AmbiguousPenalty`, `PhotoOcrConfig.cs:22`):** Đủ kéo ứng viên rơi từ vùng `Matched (≥0.85)` xuống `NeedsReview`.
    - **Trần hiển thị `0.95` (`ReportSoftCap`, `PhotoOcrConfig.cs:24`):** Nhất quán với Python để UI không bao giờ hiển thị "100% chắc chắn".

- **Bước 4 — Luật phân luồng 3 nhánh (`OcrResultCommand.cs:97–137`):**

| Nhánh trạng thái | Điều kiện toán học chính xác | Ý nghĩa nghiệp vụ |
|---|---|---|
| **`Matched`** *(tự động gắn tag)* | `!ambiguous` **AND** `matchScore >= 0.95` **AND** `final >= 0.85` (`ThresholdAuto`) | Độ tin cậy cao + khớp chắc chắn BIB của giải. Lưu tag nhưng **`IsPublished = false`** (chờ Photographer duyệt/Publish). |
| **`NeedsReview`** *(Human-in-the-loop)* | `matchScore >= 0.70` **AND** (`final >= 0.50` **OR** `ambiguous` **OR** `matchScore < 0.95`) | Ảnh hơi mờ, bị che 1 phần (`0001` ↔ `50001`), hoặc trùng lặp 2 BIB gần giống → đưa vào màn **Corrections** để Photographer kiểm tra & sửa tay. |
| **`Discarded`** *(loại)* | Không có ứng viên nào đạt `matchScore >= 0.70` (hoặc `duplicate` / `blur_too_low` / `no_bib`) | Không tạo tag rác. Photographer vẫn xem được ở tab *Đã loại* và bấm **Khôi phục (`Restore`)** nếu AI loại nhầm. |

### 3.7 Thuật toán Ước lượng Thời gian còn lại (ETA) trên FE Admin
- **Vị trí code:** `SEP_FronteEnd_Admin/.../src/context/PhotographerJobContext.tsx` (**L180–227**)
- **Bản chất:** Poll `GET /photos/queue` mỗi **2.5 giây**, giữ cửa sổ trượt **45 giây** (`ocrSamples`) để tính tốc độ thực tế $r = \frac{\Delta \text{done}}{\Delta t}$ (chỉ kích hoạt khi đã xong ≥ 3 ảnh, $\Delta \text{done} \ge 2$, $\Delta t \ge 8\text{s}$).
- **Công thức làm mượt EMA có chặn sốc tăng đột ngột:**
  $$\text{ETA}_t = \min\!\Big(1.15 \times \text{ETA}_{t-1},\; 0.65 \times \text{ETA}_{t-1} + 0.35 \times \frac{\text{left}}{r}\Big)$$
  - Hệ số `0.65 / 0.35` (EMA $\alpha = 0.35$) giúp phản ứng kịp tiến độ mà không giật mạnh; kẹp biên `1.15×` ngăn hiện tượng 1 tấm ảnh đám đông xử lý chậm làm ETA nhảy vọt gấp 2–3 lần.
  - Nếu hàng đợi đứng yên `> 25 giây` (`stalled = true`) → tự động hiện cảnh báo và nút **Đồng bộ BE**.

---

## 4. BẢN ĐỒ SOURCE CODE CHI TIẾT (ĐỂ CHỈ NGAY KHI HỘI ĐỒNG YÊU CẦU MỞ CODE)

### 4.1 Backend .NET (`D:\SEP\SEP_WebAPI\src\Modules\Photo\`)

| File | Vị trí dòng | Chức năng chính |
|---|---|---|
| `RaceDay.Modules.Photo.Api/PhotoModule.cs` | L100, L213, L371 | Endpoint `bulk-upload` (giới hạn 64MB/request, trả `202 Accepted`), `process` (enqueue), và internal callback `/internal/photos/{photoId}/ocr-result` (`X-Service-Key`). |
| `RaceDay.Modules.Photo.Application/Photos/PhotographerPhotoCommands.cs` | L45–128, L144–223 | `BulkUploadPhotosCommandHandler` (SHA-256 chống trùng L72–78 + upload R2 song song `SemaphoreSlim(6)` → `Pending`); `ProcessPendingPhotosCommandHandler` (chuyển tối đa 500 ảnh sang `Queued` + `reclaimStuck`). |
| `RaceDay.Modules.Photo.Infrastructure/Ocr/PhotoOcrWorker.cs` | L18–234 | **`BackgroundService`** chạy nền: tự reclaim ảnh kẹt >4 phút (L71–88), `SemaphoreSlim(WorkerMaxParallel=3)` continuous-fill (L91–130), gọi `OcrClient` và áp kết quả qua MediatR `ApplyOcrResultCommand` (L186). |
| `RaceDay.Modules.Photo.Infrastructure/Repositories/PhotoRepositories.cs` | L100–146, L354–632, L778–803 | `ClaimNextQueuedAsync` (`FOR UPDATE SKIP LOCKED`), `GetEventAnalyticsAsync` + `Percentile` (Hyndman & Fan Def. 7, L624–632), `ReloadForOcrApplyAsync` (idempotent L778). |
| `RaceDay.Modules.Photo.Infrastructure/Ocr/OcrClient.cs` | L24–99 | Gửi HTTP `POST v1/ocr/jobs` kèm `X-Service-Key`, `threshold_auto`, `threshold_review_min`, `roster_bibs`. |
| `RaceDay.Modules.Photo.Infrastructure/DependencyInjection.cs` | L31–49 | Cấu hình `HttpClient.Timeout = 3 phút` cho OCR, đăng ký `AddHostedService<PhotoOcrWorker>()`. |
| `RaceDay.Modules.Photo.Domain/PhotoOcrConfig.cs` | L15–26 | Singleton cấu hình động toàn hệ thống của Admin (`0.85`, `0.50`, `0.70/0.30`, `+0.04`, `-0.08`, `0.05`, `0.95`, `WorkerMaxParallel = 3`). |
| `RaceDay.Modules.Photo.Application/Photos/BibConfidenceFusion.cs` | L25–226 | Toàn bộ công thức `Fuse` (L49–68), `FindBest` + `Ambiguous` (L76–137), `IsFullStrengthToken` (L142–161), `Similarity` & `Levenshtein` (L163–226). |
| `RaceDay.Modules.Photo.Application/Photos/OcrResultCommand.cs` | L30–141 | `ApplyOcrResultCommandHandler`: phân luồng `Matched` (L97–110) / `NeedsReview` (L112–133) / `Discarded` (L134–137). |
| `RaceDay.Modules.Photo.Domain/PhotoAsset.cs` | L33–296 | State machine của ảnh (`Pending → Queued → Processing → Matched / NeedsReview / Discarded / Failed → ManualCorrected / RunnerReported`) + `IsPublished`. |

### 4.2 Python OCR Service (`D:\SEP\SEP_Service_Photo\src\`)

| File | Vị trí dòng | Chức năng chính |
|---|---|---|
| `app/main.py` | L17–83 | `lifespan` warm-up YOLOv8n + PaddleOCR 1 lần lúc khởi động; endpoint `/healthz` báo trạng thái model & device. |
| `app/api/jobs.py` | L44–97 | `POST /v1/ocr/jobs` (JSON + `image_url` cho WebAPI) & `POST /v1/ocr/jobs/upload` (demo upload trực tiếp). |
| `app/core/config.py` | L11–71 | Toàn bộ tham số ngưỡng (`THRESHOLD_AUTO=0.85`, `THRESHOLD_REVIEW_MIN=0.50`, `BLUR_MIN_VARIANCE=40`, `MAX_INFLIGHT=3`, `YOLO_MODEL=yolov8n.pt`, `PP-OCRv5_mobile_*`). |
| `app/core/concurrency.py` | L12–16 | `asyncio.Semaphore(MAX_INFLIGHT)` bảo vệ RAM/VRAM. |
| `app/core/device.py` | L37–99 | Auto-detect CUDA/CPU cho PyTorch và Paddle, fallback CPU không crash. |
| `app/services/pipeline.py` | L63–351 | Orchestrator đầy đủ: `asyncio.to_thread` tách khỏi event loop, dedupe → preprocess → blur → YOLO ROI → early-exit → `person_full_retry` → classify. |
| `app/services/detector.py` | L38–214 | Load `yolov8n.pt`, `_yolo_lock`, lọc class COCO `person=0`, cắt 3 dải `_bib_bands` (`chest`/`waist`/`hips`). |
| `app/services/ocr_engine.py` | L32–189 | Load `PP-OCRv5_mobile_det` + `en_PP-OCRv5_mobile_rec`, `_paddle_lock`, ép CPU nếu là `paddle_cpu_wheel`, tắt `mkldnn` tránh crash Windows. |
| `app/services/confidence.py` | L19–401 | Blocklist watermark, vùng top-left, regex BIB 3–6 số, `_report_confidence` soft-cap `0.95`, phân loại sơ bộ và forward candidate lên WebAPI. |
| `app/services/dedupe.py` | L49–92 | SHA-256 + dHash + Hamming distance. |
| `app/services/quality.py` | L18–36 | `laplacian_variance` dùng NumPy 3×3 kernel (không cần OpenCV). |
| `app/workers/runner.py` | L1–24 | Stub Redis consumer để dành cho giai đoạn scale phân tán. |

### 4.3 Admin Frontend (`D:\SEP\SEP_FronteEnd_Admin\Com.FPTU.GFA26SE77.RaceDay.AdminWeb\src\`)

| File | Vị trí dòng | Chức năng chính |
|---|---|---|
| `api/photo.ts` | L362–415, L553, L623–644 | Chia lô upload `≤ 20 file / ~40MB`, chạy 2 lô song song, lỗi 1 lô tự tách lẻ từng file cứu ảnh hợp lệ; gọi `processPendingPhotos`; công thức `formatConfidence` & `ocrBatchRates`. |
| `context/PhotographerJobContext.tsx` | L151–314 | Thanh tiến trình nổi toàn cục (Portal), lưu `sessionStorage` sống sót qua F5, poll `/photos/queue` mỗi 2.5s, tính ETA bằng sliding-window + EMA, phát hiện stalled >25s. |
| `app/photographer/upload/page.tsx` | L100–165 | Chặn chuyển trang / cảnh báo `beforeunload` khi đang upload, lọc định dạng JPG/PNG/WebP ≤ 25MB. |
| `app/photographer/ocr/page.tsx` | L94–160 | Màn hình vận hành OCR (Pending / Failed / Matched / Discarded), xem Analytics thật & nút Khôi phục ảnh bị loại. |

---

## 5. BỘ 12 CÂU HỎI PHẢN BIỆN "XOÁY" NHẤT & CÂU TRẢ LỜI MẪU

| # | Câu hỏi Hội đồng có thể "chất vấn" | Cách trả lời ngắn gọn, sắc bén, ghi điểm |
|---|---|---|
| **1** | *"Tại sao các em không tự train model YOLO nhận diện BIB mà đi lấy pretrained?"* | Dạ vì tự train detector BIB cần 3.000–10.000 ảnh marathon đa dạng điều kiện và dễ overfit theo mẫu thẻ BIB của một vài giải. Trong khi `yolov8n.pt` pretrained trên MS COCO nhận diện người (`person`) đã rất ổn định; kết hợp cắt 3 dải `chest/waist/hips` + lọc watermark + đối chiếu Roster BIB giúp đạt độ tổng quát ngay cho mọi giải chạy. Về dài hạn, chính dữ liệu sửa tay ở màn *Corrections* sẽ làm tập nhãn để fine-tune ở giai đoạn sau. |
| **2** | *"Tại sao không dùng RabbitMQ hay Redis làm hàng đợi mà lại query PostgreSQL?"* | Dạ vì nút thắt cổ chai thực tế nằm ở thời gian suy luận AI (~0.5–2 giây/ảnh), còn thao tác claim 1 dòng trong PostgreSQL bằng `FOR UPDATE SKIP LOCKED` chỉ tốn ~3 ms. Dùng Postgres Queue đảm bảo ACID trong cùng 1 transaction (không lỗi dual-write), không mất job khi restart, dễ thống kê/cứu hộ job kẹt sau 4 phút và giảm gánh nặng vận hành thêm broker. Em cũng đã tách sẵn Internal Callback API và stub worker để gắn Redis/RabbitMQ nếu scale lên hàng trăm nghìn ảnh. |
| **3** | *"Thế gọi HTTP từ WebAPI sang Python OCR có bị treo web khi 500 ảnh đổ vào không?"* | Dạ **không** ạ. Request upload của Photographer chỉ lưu ảnh lên R2, ghi DB `Pending` rồi trả `202 Accepted` ngay. Nút chạy OCR cũng chỉ đổi trạng thái sang `Queued` rồi trả về ngay. Việc gọi HTTP sang Python do **`PhotoOcrWorker` (`BackgroundService`)** chạy ngầm với `SemaphoreSlim(3)` giới hạn tối đa 3 job song song; bên Python cũng bọc `asyncio.Semaphore(3)` và `asyncio.to_thread` nên web và API không bao giờ bị treo. |
| **4** | *"Nếu đang OCR dở 100 ảnh mà server WebAPI hoặc Python bị tắt đột ngột thì sao?"* | Dạ những ảnh chưa chạy vẫn còn nguyên trạng thái `Queued` trong PostgreSQL. Riêng tối đa 3 ảnh đang chạy dở ở trạng thái `Processing` sẽ được `PhotoOcrWorker` **tự động thu hồi (reclaim)** về lại `Queued` sau 4 phút (`ListStuckProcessingAsync`), hoặc Photographer bấm nút *Chạy lại kèm thu hồi kẹt* (`reclaimStuck=true` sau 2 phút). Không mất ảnh nào cả. |
| **5** | *"Công thức `0.7 × model + 0.3 × match − 0.08` các em lấy ở đâu ra? Sao không phải `0.5 / 0.5`?"* | Dạ đây là mô hình kết hợp tín hiệu đa nguồn (weighted linear fusion) do nhóm thiết kế theo nguyên tắc **Precision-first** (tham chiếu AWS Textract + ChronoTrack). Em đặt trọng số thị giác `0.7` cao hơn roster `0.3` và kẹp trần boost tối đa `+0.04` vì nếu để `0.5 / 0.5` thì một ảnh mờ chỉ đọc được `0.60` nhưng trùng roster `1.0` sẽ bị đẩy lên `0.80`, dễ gây gắn nhầm. Còn `-0.08` khi hai BIB trong roster có độ tương đồng lệch nhau `< 0.05` là để ép chắc chắn rơi khỏi ngưỡng auto `0.85` vào hàng `NeedsReview`. |
| **6** | *"Tại sao ảnh mờ vẫn lọc ngưỡng Laplacian = 40? Các bài báo hay dùng 100 cơ mà?"* | Dạ ngưỡng `100` thường dùng cho ảnh chụp tài liệu phẳng toàn khung đều nét. Ảnh chạy bộ chụp bằng ống kính tele khẩu lớn có phông nền xóa mờ (bokeh) chiếm phần lớn khung hình nên phương sai Laplacian toàn ảnh thấp hơn nhiều. Chọn `40` để chỉ loại các ảnh mờ nhòe hoàn toàn không cứu được, tránh loại nhầm ảnh VĐV nét nhưng hậu cảnh mờ; đồng thời ngưỡng này cho phép tinh chỉnh theo từng giải qua API config. |
| **7** | *"Ảnh có 5 VĐV chạy cùng nhau thì OCR có bị lấy nhầm 1 người bỏ 4 người không?"* | Dạ không ạ. YOLOv8n dùng ngưỡng NMS `YOLO_IOU = 0.88` (cao hơn mặc định `0.70`) để không xóa mất người đứng chồng trong đám đông, cắt ROI tối đa `8 người/ảnh`, mỗi người chạy OCR độc lập và lưu tối đa `8 tags/ảnh` (`BIB_MAX_TAGS = 8`). Khi bất kỳ VĐV nào trong 5 người đó tìm theo số BIB của mình, hệ thống đều trả ra tấm ảnh đó. |
| **8** | *"Nếu VĐV bị che mất 1 chữ số trên BIB (VD `50001` chỉ đọc được `0001`), hệ thống xử lý sao?"* | Dạ hệ thống **tuyệt đối không đoán bừa để auto-tag**. Hàm `BibConfidenceFusion.Similarity` tính điểm khớp hậu tố (`fragScore = 4/5 = 0.80`), nằm trong khoảng `[0.70, 0.95)` nên không đạt điều kiện auto (`matchScore >= 0.95`). Ảnh sẽ được đưa vào **`NeedsReview`** kèm gợi ý `50001` để Photographer nhìn ảnh gốc (có công cụ zoom) xác nhận 1 click. |
| **9** | *"Tại sao runner tìm ảnh mà không chậm khi có hàng chục nghìn ảnh?"* | Dạ vì runner tìm ảnh **không bao giờ gọi lại OCR Service**. Tìm kiếm chỉ thực hiện truy vấn SQL trên bảng `photo.photos` JOIN `photo.photo_tags` đã được đánh index theo `(EventId, BibNormalized)` và điều kiện `IsPublished = true`, nên độ trễ đáp ứng luôn dưới 2 giây theo NFR. |
| **10** | *"Khi nhiều người dùng hoặc nhiều photographer upload cùng lúc, hệ thống có bị quá tải RAM/VPS không?"* | Dạ em đã kiểm soát tài nguyên ở cả 3 tầng: (1) FE Admin chia nhỏ chunk tối đa 20 file / 40MB, chỉ chạy 2 chunk song song; (2) WebAPI giới hạn 64MB/request, upload R2 song song tối đa 6 file (`SemaphoreSlim(6)`), worker OCR tối đa 3 job song song; (3) Python nén ảnh về `1280px`, có `asyncio.Semaphore(3)` và warm-up model 1 lần duy nhất thay vì load theo request. |
| **11** | *"Hệ thống hiện tại có điểm yếu / hạn chế nào các em biết rõ không?"* | Dạ em nhìn nhận thẳng 3 giới hạn thực tế: (1) Cache `dHash` near-duplicate bên Python hiện nằm in-memory (restart service sẽ mất, cần đẩy sang Redis/Postgres khi chạy đa instance — còn SHA-256 exact dup đã lưu bền vững ở Postgres); (2) Trong 1 process Python, PaddleOCR dùng `_paddle_lock` tuần tự nên muốn tăng tốc độ lớn trên nhiều CPU/GPU cần chạy nhiều replica phía sau Load Balancer; (3) Ảnh BIB bị gập đôi hoặc quay lưng hoàn toàn thì OCR chịu thua, phải dựa vào màn Review hoặc VĐV báo sai (`Dispute`). |
| **12** | *"Làm sao đảm bảo bảo mật giữa WebAPI và Python OCR Service? Người ngoài gọi thẳng vào port 8089 thì sao?"* | Dạ mọi endpoint `/v1/ocr/*` và callback `/internal/*` đều yêu cầu header **`X-Service-Key`** (xác thực machine-to-machine, tách biệt hoàn toàn với JWT của runner/photographer). Khi triển khai production, port `8089` của OCR Service chỉ bind nội bộ (localhost / private network Docker), không mở public ra ngoài Internet. |

---

## 7. EXTRA CAUTIONS — GÓC NHÌN "SOI CODE" CỦA GIÁM KHẢO CHUYÊN NGÀNH (RED-TEAM)

> **Tại sao mục này cực quan trọng?** Nếu Hội đồng có thầy/cô chuyên sâu về **Computer Vision / AI**, **Distributed Systems**, hoặc **Security**, họ sẽ **không hỏi câu chung chung** mà sẽ xoáy thẳng vào **lỗ hổng thực sự trong code & lập luận**. Nắm trước 8 cái bẫy dưới đây để **không bao giờ nói hớ** và **lật ngược thế cờ thành điểm cộng**.

### 7.1 Những điều TUYỆT ĐỐI CẤM NÓI (nói ra là bị bẻ gãy ngay!)

| ❌ Cấm nói câu này | Vì sao Giám khảo sẽ bẻ ngay lập tức | ✅ Cách nói chuẩn kỹ sư (không ai bẻ được) |
|---|---|---|
| *"Độ chính xác (Precision) của AI trên dashboard đang là 90%+"* | Hàm `ocrBatchRates` ở FE Admin (`src/api/photo.ts:631-644`) tính `estPrecision = matched / (matched + review)` — đó **KHÔNG PHẢI Precision** ($\frac{TP}{TP+FP}$), vì ảnh `Matched` bị nhận nhầm vẫn nằm ở tử số! | Gọi đúng tên là **"Tỷ lệ tự động gắn tag (Auto-Tag Rate)"**. Precision thật ($\frac{TP}{TP+FP}$) đo bằng tập Ground Truth có nhãn hoặc theo dõi hậu kiểm qua tỷ lệ khiếu nại `wrong-tag` được duyệt sau giải. |
| *"Các ngưỡng `0.85`, `0.50`, `40.0`, `0.7/0.3` là tối ưu nhất"* | Giám khảo ML sẽ hỏi ngay: *"Đâu là bảng Grid Search / ROC Curve / Confusion Matrix trên bao nhiêu nghìn ảnh Ground Truth?"* | Nói thẳng: đây là **ngưỡng khởi điểm bảo thủ theo thực tiễn ngành** (AWS Textract / ChronoTrack / RaceTagger), đã kiểm chứng định tính trên mẫu ảnh giải VN, và hệ thống cho phép **tinh chỉnh động theo từng giải** qua config mà không sửa code. |
| *"Hệ thống dùng AI tự train / nhận diện được 100%"* | Code dùng pretrained `yolov8n.pt` + `PP-OCRv5_mobile`, và không có OCR nào đạt 100% trên ảnh bị che/gập. | Khẳng định dùng **Pretrained Weights chính thức** + **Domain Pipeline Engineering + Roster Fusion + Human-in-the-loop** (hỗ trợ photographer, giảm 70–85% công gắn tay). |
| *(Khi demo chọn nhầm ảnh có BIB bắt đầu bằng `20xxxx`, VD `20001`, `2055`)* | Dòng 216 `confidence.py` (`if digits.startswith("20") and len(digits) in {4,5,6}: return True`) đang chặn để tránh năm `2020–2029` ghép watermark → **vô tình chặn luôn BIB thật dạng `20xxxx`**! | Khi demo chọn ảnh BIB không bắt đầu bằng `20` (VD `A0020`, `80183`, `318`, `50001`). Nếu bị soi vào dòng 216, thừa nhận đây là heuristic rule chống watermark năm 202x và cách fix chuẩn là chỉ chặn tập năm `2020–2029` khi **không có trong Roster**. |

---

### 7.2 Bốn cái bẫy "chuyên sâu Computer Vision & Toán học"

1. **Bẫy `model = 0.80, match = 1.0` tính nhẩm (Toán học Roster Fusion):**
   - Giám khảo có thể nhẩm ngay: $0.7 \times 0.80 + 0.3 \times 1.0 = 0.86 \ge 0.85 \Rightarrow$ *"Vậy ảnh này thành `Matched` đúng không?"*
   - **Đáp án chính xác: KHÔNG! Vẫn rơi vào `NeedsReview`!** Vì dòng 66 `BibConfidenceFusion.cs` có chốt chặn `Math.Min(final, model + p.MatchBoostMax)` (`+0.04`) → kết quả bị kẹp ở `0.84 < 0.85`. Muốn đạt `Matched`, điểm thị giác `model` bắt buộc tối thiểu phải từ **`0.81`** trở lên! *(Trả lời đúng điểm này cực kỳ ghi điểm!)*.
2. **Bẫy Laplacian toàn ảnh vs ảnh xóa phông / hậu cảnh nhiều chi tiết (`quality.py:18-36`):**
   - **Câu xoáy:** *"VĐV chạy bị mờ hoàn toàn nhưng hàng cây phía sau sắc nét thì Laplacian toàn ảnh vẫn cao; ngược lại VĐV nét nhưng nền trời trơn/bokeh thì Laplacian thấp — sao lại tính trên toàn ảnh?"*
   - **Phản hồi chuẩn:** Thừa nhận đúng bản chất toán học của variance toàn ảnh. Vì thế nhóm cố tình đặt ngưỡng **rất thấp (`40.0`)** thay vì `100+` để chỉ loại ca **mờ toàn khung không cứu được**, tránh loại oan ảnh bokeh; và nêu rõ hướng nâng cấp chuẩn là **chuyển phép đo Laplacian vào trong từng crop ROI sau bước YOLO**.
3. **Bẫy `hamming_hex` đếm ký tự hex thay vì 64-bit (`dedupe.py:59-60`) & duyệt tuyến tính $O(N)$:**
   - **Câu xoáy:** *"dHash chuẩn là 64 bit, sao code lại so từng ký tự hex (`c1 != c2`)? 1 ký tự hex khác nhau có thể lệch tới 4 bit (`0` vs `f`)!"* + *"100.000 ảnh thì vòng `for` kiểm tra dHash có chậm không?"*
   - **Phản hồi chuẩn:** Thừa nhận bản MVP dùng so chuỗi hex cho gọn (`≤ 5/16` ký tự) và duyệt tuyến tính $O(N)$ trong RAM (với < 10.000 ảnh/giải chỉ tốn < 1ms). Khi nâng lên production quy mô lớn: đổi sang **bitwise XOR popcount** (`bin(int(a,16) ^ int(b,16)).count("1")`) và dùng **BK-Tree / Multi-Index Hashing** trên Redis/Postgres.
4. **Bẫy Ảnh đám đông: 1 người rõ + 1 người mờ (`OcrResultCommand.cs:105-110`):**
   - **Câu xoáy:** *"Ảnh có 2 VĐV, người 1 `Matched`, người 2 `NeedsReview` — code dòng 105 trả thẳng `Matched` với mình người 1, vậy mất luôn người 2 à?"*
   - **Phản hồi chuẩn:** Đúng, đây là **trade-off có chủ đích theo hướng Precision-first** (ưu tiên không để 1 mảng chữ nhiễu/người mờ ở nền kéo cả ảnh chuẩn vào hàng đợi review). Hướng cải tiến ở phase sau là tách trạng thái review theo **từng tag** thay vì gộp ở cấp độ cả ảnh.

---

### 7.3 Năm cái bẫy "chuyên sâu Backend / Distributed Systems / Performance"

1. **Bẫy Memory Leak tiềm ẩn ở `_JOBS` trong Python (`api/jobs.py:19, 56`):**
   - Dictionary `_JOBS[body.job_id] = result` lưu kết quả trong RAM **mà chưa có cơ chế dọn (TTL / LRU)** → nếu chạy dài ngày hàng chục nghìn ảnh không restart sẽ tăng RAM liên tục.
   - **Cách nói nếu bị soi:** Đây là dict phục vụ endpoint debug `GET /v1/ocr/jobs` của phase standalone; trong production WebAPI đã persist vào PostgreSQL nên chỉ cần đổi `_JOBS` thành **Bounded LRU Cache (VD tối đa 500 phần tử)** hoặc tắt lưu in-memory.
2. **Bẫy Thiếu Partial Index cho hàng đợi Postgres (`PhotoDbContext.cs:31-33`):**
   - Bảng `photo.photos` mới có index `(EventId, Status)`, trong khi `PhotoOcrWorker` truy vấn `WHERE Status = 'Queued' ORDER BY CreatedAtUtc` (không lọc `EventId`) → khi bảng lên hàng trăm nghìn dòng có thể bị Seq Scan.
   - **Cách nói chuẩn kiến trúc sư:** Nắm rõ và đề xuất ngay **PostgreSQL Partial Index**: `CREATE INDEX ix_photos_queued ON photo.photos ("CreatedAtUtc") WHERE "Status" = 'Queued'` (chỉ đánh index đúng các dòng đang chờ, kích thước siêu nhỏ).
3. **Bẫy RAM Spike khi nhiều Photographer upload cùng lúc (`BulkUploadPhotosCommandHandler.cs:52-84`):**
   - Hiện tại 1 chunk tối đa ~40MB được đọc vào `byte[]` trên RAM WebAPI trước khi đẩy R2. Với 1–3 photographer thì ổn (~120MB), nhưng nếu 20 photographer upload đồng thời sẽ gây áp lực Large Object Heap (LOH).
   - **Hướng nâng cấp chuẩn production:** Chuyển sang **Direct-to-R2 bằng Presigned Upload URL** (FE upload thẳng file ảnh lên Cloudflare R2, WebAPI chỉ nhận metadata + URL → giảm 95% RAM & băng thông cho WebAPI). Tương tự cho `DownloadPhotoQueryHandler` (hiện proxy `byte[]` qua WebAPI để tránh CORS → production đổi sang cấu hình CORS R2 hoặc Presigned Download URL).
4. **Bẫy `reclaimStuck` (2 phút) vs `HttpClient.Timeout` (3 phút) & Idempotency:**
   - Tự động reclaim của Worker là **4 phút** (`> 3 phút` timeout — an toàn), còn nút reclaim thủ công của Photographer là **2 phút** (`< 3 phút` — có thể kích hoạt chạy lại 1 ảnh đang xử lý chậm).
   - **Điểm cứu gỡ cực hay trong code:** `ApplyOcrResultCommandHandler` gọi `ReloadForOcrApplyAsync` (`PhotoRepositories.cs:778-803`) thực hiện `ExecuteDeleteAsync` xóa tag cũ trước khi chèn tag mới → **đảm bảo Idempotent** (không bao giờ bị nhân đôi tag rác dù bị chạy trùng 2 lần!).
5. **Bẫy Roster Cache trong 1 Wave (`PhotoOcrWorker.cs:90`):**
   - Trong 1 wave dài, `rosterCache` gửi sang Python chỉ làm **hint**, còn bước quyết định cuối cùng tại `ApplyOcrResultCommandHandler.cs:54` **luôn query lại Roster mới nhất từ DB** → VĐV mới được cấp BIB giữa wave vẫn được nhận diện chuẩn xác!

---

### 7.4 Ba cái bẫy "chuyên sâu Security & Quyền riêng tư (Privacy)"

1. **Nguy cơ SSRF ở `POST /v1/ocr/jobs` (`pipeline.py:57-60`):**
   - Python nhận `image_url` bất kỳ và gọi `httpx.get(url)`. Nếu để lộ `X-Service-Key` hoặc quên tắt `OCR_AUTH_DISABLED=true`, kẻ tấn công có thể ép OCR service gọi vào IP nội bộ (SSRF).
   - **Cách phòng thủ cần nhấn mạnh:** Production bắt buộc `OCR_AUTH_DISABLED=false`, chỉ bind port `8089` ở mạng nội bộ (không mở public), và bổ sung **allowlist domain CDN/R2** trước khi fetch.
2. **So sánh Service Key bằng `string.Equals` (`PhotoModule.cs:370`):**
   - Nếu giám khảo bảo mật soi sâu: thừa nhận `string.Equals` có rủi ro timing side-channel về mặt lý thuyết → production nâng lên `CryptographicOperations.FixedTimeEquals`.
3. **Quyền riêng tư VĐV (PDPD — Nghị định 13/2023/NĐ-CP) & trạng thái `RunnerReported`:**
   - Ảnh sau OCR **không tự công khai** (`IsPublished = false`).
   - Khi VĐV gửi yêu cầu gỡ ảnh (`kind = "removal"`), ảnh chuyển `RunnerReported` → **biến mất ngay khỏi tìm kiếm công khai** (`IsSearchable` = false); khi Photographer duyệt gỡ → xóa sạch tags và **khóa cứng không cho `RestoreFromDiscarded()` khôi phục lại** (`PhotoAsset.cs:202-205`).
   - *(Lưu ý nhỏ nếu bị hỏi cực sâu: `GetPhotoDetailQuery` & `DownloadPhotoQuery` đang mở `AllowAnonymous` và vẫn cho truy cập khi `Status == RunnerReported` để VĐV xem lại ảnh mình báo cáo; nếu siết chặt quyền riêng tư tuyệt đối sẽ chỉ cho chính `ReporterUserId` hoặc Photographer xem ảnh đang ở trạng thái `RunnerReported`).*

---

### 7.5 Checklist 5 phút "Cứu sinh" trước khi bước vào phòng bảo vệ

1. **Khuyên làm trước 1 bảng đo nhỏ (nếu còn thời gian):** Chạy thử `30–50 ảnh` thật (có ghi sẵn BIB đúng của từng ảnh ra bảng) qua hệ thống → tính ra 4 con số thật: **`Precision@AUTO`**, **`Recall`**, **`% NeedsReview`**, **`Latency trung bình (ms/ảnh)`**. Có bảng đo thực nghiệm thật trên 50 ảnh + thừa nhận quy mô mẫu nhỏ ăn đứt việc nói suông không có số!
2. **Kiểm tra `.env` trước giờ demo:** `OCR_MOCK=0`, `YOLO_ENABLED=true`, `OCR_AUTH_DISABLED=false` (khi chạy với WebAPI).
3. **Test `GET /healthz` trước khi share màn hình:** Chắc chắn `ocr_mock: false`, `yolo_enabled: true`, `engine: "paddleocr-mobile"`.
4. **Chọn bộ ảnh demo thông minh (4 ảnh):**
   - 1 ảnh **rõ BIB** (tránh số bắt đầu bằng `20xxxx`) → chứng minh `Matched` + `confidence ≤ 95%`.
   - 1 ảnh **đông người (2–4 VĐV)** → chứng minh YOLO multi-person + multi-tag.
   - 1 ảnh **trùng file** → chứng minh SHA-256 loại ngay không tốn OCR.
   - 1 ảnh **mờ / chỉ có watermark** → chứng minh `Discarded / no_bib` không gắn rác.
5. **Tâm thế trả lời:** Bình tĩnh, ngắn gọn 2–3 câu/ý, **không chém gió vượt quá code thật**, chủ động nói rõ *"Đây là trade-off em cân nhắc cho quy mô hiện tại, và hướng nâng cấp cho production là..."* — đó là ngôn ngữ mà mọi Hội đồng chuyên ngành đều đánh giá rất cao.

---

## 8. LỆNH KIỂM TRA NHANH TRƯỚC GIỜ DEMO (2 PHÚT)

```powershell
# 1) Khởi động Python OCR Service
cd D:\SEP\SEP_Service_Photo\src
.\.venv\Scripts\Activate.ps1
# Kiểm tra src\.env: OCR_MOCK=0, YOLO_ENABLED=true, OCR_DEVICE=auto
uvicorn app.main:app --host 127.0.0.1 --port 8089

# 2) Kiểm tra health + chạy test (terminal khác)
Invoke-RestMethod http://127.0.0.1:8089/healthz
.\.venv\Scripts\python.exe scripts\test_bib_filter.py
.\.venv\Scripts\python.exe scripts\smoke_test.py

# 3) Kiểm tra Unit Test BE (36 tests)
cd D:\SEP\SEP_WebAPI
dotnet test tests\RaceDay.Modules.Photo.UnitTests\RaceDay.Modules.Photo.UnitTests.csproj
```
