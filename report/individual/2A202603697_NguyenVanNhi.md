# Báo cáo cá nhân · Day26 Release gate — NguyenVanNhi-2A202603697

> Mọi nhận định bên dưới đều dẫn trực tiếp từ số liệu, `trace_id`, `release_id`, `digest`, `registry.json`, `audit_log.jsonl` và report JSON do CLI sinh ra cho MSSV `2A202603697`.

## 1. Thông tin

- **Họ tên:** Nguyễn Văn Nhi
- **MSSV (trùng `student.yaml`):** `2A202603697`
- **Email:** `nguyenvannhi224@gmail.com`
- **Link repository:** https://github.com/nguyenvannhi242/K5-Track2-DAY26-NguyenVanNhi-2A202603697-LLMOps-AgentOps-Release-Observability
- **Dataset version:** `ds-bbe1ce287e` (bộ `main`, `n=20`); `ds-89716b73c0` (bộ `peak`, `n=20`, Bonus B2)
- **Hệ điều hành / Python:** Windows 11 (`Windows-10-10.0.26300-SP0`) / Python `3.11.9`

---

## 2. CP1 — Trace agent ADK

Script [`src/part1_adk_tracing.py`](../../src/part1_adk_tracing.py) đã hoàn thiện đầy đủ TODO 2 → TODO 7, chạy bằng DeepSeek (`deepseek/deepseek-chat` qua `google.adk.models.lite_llm.LiteLlm`) và gửi trace thành công lên Langfuse Cloud (xác minh qua Langfuse v2 Observations API trong [`submission/evidence/cp1-traces-log.txt`](../../submission/evidence/cp1-traces-log.txt)):

- **Example 1 — Hello world agent có span tool (`demo-session`):**
  - `trace_id`: `e00bde383f390c530db54277a16d45a9`
  - Cây span (5 spans): `invocation [hello_app]` → `agent_run [hello_agent]` → `call_llm` (298 tokens) → `[TOOL] say_hello` (`call_00_VByNwpZMaOS3J7D0DdTb3609`) → `call_llm` (336 tokens). Output: `"Hello Langfuse 👋 — how can I help you today?"`.
  - Bằng chứng: [`submission/evidence/cp1-traces-log.txt`](../../submission/evidence/cp1-traces-log.txt) (mục 1).
- **Example 2 — Trace có tên, tag và metadata (`demo-session-2`):**
  - `trace_id`: `8dbb58dfdb6f962272ae60d63d1523e9`
  - `trace_name`: `hello-agent-request` | `tags`: `["google-adk", "cookbook"]` | `metadata`: `{"example": "named-trace"}` | `user_id`: `2A202603697`.
  - Bằng chứng: [`submission/evidence/cp1-traces-log.txt`](../../submission/evidence/cp1-traces-log.txt) (mục 2).
- **Example 3 — Multi-agent pipeline `researcher -> writer` (`pipeline-session`):**
  - `trace_id`: `588402bda0c866615bffd1dd291dfdc9`
  - `trace_name`: `research-pipeline` | `tags`: `["google-adk", "multi-agent"]`.
  - Cây span (6 spans) tách riêng 2 agent kèm token:
    - `agent_run [researcher]` → `call_llm` (`input=25, output=53, total=78`), lưu kết quả vào session state `output_key="research_notes"`.
    - `agent_run [writer]` → `call_llm` (`input=118, output=44, total=162`), đọc `{research_notes}` và tóm tắt thành 1 câu thân thiện đúng 2 ý của `researcher`.
  - Bằng chứng: [`submission/evidence/cp1-traces-log.txt`](../../submission/evidence/cp1-traces-log.txt) (mục 3).
- **Example 4 — Gắn score phản hồi người dùng (`scored-session`):**
  - `trace_id`: `8fd81d0268662a5e42325961dd2de475`
  - Root span `adk-request` bọc toàn bộ lượt chạy `hello_agent` + tool `say_hello` (6 spans), gắn score `name="user-feedback"`, `value=1`, `data_type="NUMERIC"`, `comment="The answer was helpful."` vào đúng `predefined_trace_id`.
  - Bằng chứng: [`submission/evidence/cp1-traces-log.txt`](../../submission/evidence/cp1-traces-log.txt) (mục 4).
- **Vì sao Example 2 phải dùng `run_async()` chứ không dùng `run()`:**
  - `propagate_attributes(...)` của Langfuse lưu `trace_name`, `tags`, `metadata` trong OpenTelemetry Baggage / Python `contextvars` của ngữ cảnh thực thi hiện tại.
  - Trong Google ADK, `runner.run()` là wrapper đồng bộ tạo **một thread phụ** và khởi chạy event loop riêng bên trong thread đó, nên OTel context (`contextvars`) từ khối `with propagate_attributes(...)` ở main thread **không tự truyền sang** các span tạo bên trong `run()`.
  - Ngược lại, `runner.run_async()` chạy trực tiếp trên cùng event loop / coroutine context hiện tại, nên mọi span con trong trace `8dbb58dfdb6f962272ae60d63d1523e9` đều nhận đủ `attributes.langfuse.trace.name = "hello-agent-request"`, `attributes.langfuse.trace.tags = ["google-adk", "cookbook"]`, và `metadata.example = "named-trace"`.

---

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (đăng ký trong [`release/registry.json`](../../release/registry.json) với `version: 1`, `langfuse_version: 1`, nhãn `production`).
- **Trường nào nằm trong digest, trường nào không, vì sao:**
  - **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params` (`temperature`, `max_tokens`, ...), `prompt`, `tools`. Đây là 4 nhóm cấu hình trực tiếp quyết định hành vi, độ chính xác, chi phí và độ trễ của trợ lý; được chuẩn hóa thành JSON với `sort_keys=True` trước khi băm SHA-256 để bất biến với thứ tự key ở mọi cấp lồng nhau.
  - **Không nằm trong digest:** các trường mô tả phục vụ con người như `name`, `description`, `commit_message`. Sửa mô tả hay ghi chú commit không làm thay đổi hành vi runtime, nên không được làm đổi digest (tránh tạo phiên bản giả hoặc vô hiệu cache/so sánh).
- **Metric baseline v1** (từ [`submission/reports/eval-v1-417e8368.json`](../../submission/reports/eval-v1-417e8368.json), `run_id=eval-main-64cc0701`, `traced=True`, version Langfuse `v1-417e8368`):
  - `n = 20`, `scored = 20`, `judge_coverage = 100.0%`
  - `score = 71.67%` (`0.716667`): `category_acc = 95.0%`, `priority_acc = 65.0%`, **`escalate_acc = 55.0%`**
  - `json_valid_rate = 100.0%`, `tool_error_rate = 0.0%`
  - `p95_latency_ms = 1084.5 ms`, `cost_per_item_usd = $0.000064`
- **Field yếu nhất và trace minh họa (lọc theo version `v1-417e8368`):**
  - Field yếu nhất là **`escalate` (55.0% — sai 9/20 ticket)**, kế đến là `priority` (65.0% — sai 7/20 ticket), vì prompt v1 chỉ liệt kê tên field mà không định nghĩa quy tắc phân mức `P1/P2/P3` hay điều kiện chuyển cấp (`escalate`).
  - **Trace 1:** `trace_id = 160249e9bfd6987e9dd2995344ebe0ec` (`ticket_id = T012`) — Khách báo màn hình 27 inch bị ướt hỏng mạch 1.200.000đ, cần xử lý gấp và dọa phản ánh lên báo chí (`gold`: `priority=P1, escalate=True`). Output v1 trả `priority="P3", escalate=false` → bỏ lọt sự cố nghiêm trọng.
  - **Trace 2:** `trace_id = f914c8321826a080e1f1837ddbbbc7b6` (`ticket_id = T046`) — Khách doanh nghiệp hạng VIP bị trễ đơn 7 ngày (`gold`: `priority=P1, escalate=True`). Output v1 đoán đúng `priority="P1"` nhưng vẫn trả `escalate=false`.
  - **Trace 3 (false positive):** `trace_id = 01aab70cd247d392261caef5f70ce35f` (`ticket_id = T006`) — Ticket hoàn tiền P2 bình thường (`gold`: `escalate=False`) nhưng v1 lại đặt `escalate=true`.
  - Bằng chứng chi tiết: [`submission/evidence/cp2-v1-traces-log.txt`](../../submission/evidence/cp2-v1-traces-log.txt).
- **Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:**
  - Khi thử đổi tạm `temperature: 0.2 -> 0.3` trong `release/bundles/v1.yaml` rồi chạy `python src/run.py eval --label production --no-trace`, hệ thống lập tức chặn và báo lỗi:
    `File release/bundles/v1.yaml đã bị sửa sau khi đăng ký: digest sha256:f749318531a3be89 khác sha256:417e8368e80dc27a trong registry. Version là bất biến — hoàn tác thay đổi và tạo bundle mới.` (sau đó đã hoàn tác `v1.yaml` về nguyên bản).
  - Cơ chế này đúng vì **version phải bất biến (immutable)** để mọi số liệu eval, trace trên Langfuse và audit log gắn với `v1` luôn đại diện cho đúng một cấu hình duy nhất. Nếu cho phép sửa tại chỗ thì rollback về `v1` không còn khôi phục được trạng thái cũ, lặp lại đúng sự cố "23h sửa temperature" ban đầu.

---

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE** (log tại [`submission/evidence/cp3-gate-inconclusive.txt`](../../submission/evidence/cp3-gate-inconclusive.txt)):
  - Lệnh:
    1. `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json`
    2. `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json`
  - Kết quả: **`GATE (gate-v1): INCONCLUSIVE`** (exit code `2`).
  - Lý do: `candidate có n=10 < min_samples=15` (chưa đủ cỡ mẫu tối thiểu theo `policy.yaml`).
- **Lần thử với bundle `scratch/v1-temp.yaml`** (copy v1, đổi `temperature: 0.2 -> 1.2`, digest `sha256:b33975849fe06000`, log tại [`submission/evidence/cp3-gate-scratch.txt`](../../submission/evidence/cp3-gate-scratch.txt)):
  - Lệnh:
    1. `python src/run.py eval --bundle scratch/v1-temp.yaml` → report [`submission/reports/eval-v1-temp-b3397584.json`](../../submission/reports/eval-v1-temp-b3397584.json) (`score=48.3%`, `json_valid=90.0%`).
    2. `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-b3397584.json`
  - Kết quả: **`GATE (gate-v1): FAIL`** (exit code `1`), tính đủ cả 5 check:
    - Hỏng (2): `json_valid_rate = 0.9000` (không đạt `>= 0.95`), `score_drop = 0.2333` (không đạt `<= 0.02`, điểm tụt 23.3 điểm % từ 71.7% xuống 48.3%).
    - Đạt (3): `tool_error_rate = 0.0000 <= 0.05`, `p95_latency_ratio = 1.0000 <= 1.3`, `cost_ratio = 1.0000 <= 2.0`.
- **INCONCLUSIVE khác FAIL thế nào, và vì sao không được coi là PASS:**
  - `FAIL` nghĩa là **đã có đủ bằng chứng** và candidate thật sự không đạt ít nhất một chỉ tiêu chất lượng/hiệu năng (hành động: `blocked`, cần sửa bundle).
  - `INCONCLUSIVE` nghĩa là **chưa đủ bằng chứng để kết luận** (thiếu mẫu `n < 15`, judge bị timeout khiến `judge_coverage < 0.9`, thiếu metric hoặc baseline latency/cost `<= 0` → hành động: `paused`, cần chạy lại eval/khắc phục hạ tầng đo).
  - Nếu coi `INCONCLUSIVE` là `PASS` (fail-open), bất kỳ lỗi hạ tầng chấm điểm hay tập test quá nhỏ nào cũng có thể vô tình đẩy bundle hỏng thẳng lên production.
- **Vì sao `score_drop` so với baseline thay vì chỉ đặt ngưỡng tuyệt đối:**
  - Ngưỡng tuyệt đối (ví dụ `score >= 0.70`) không bắt được hiện tượng **regression nhẹ nhưng thực chất**: khi production đã ở `95.0%` (như v2), một bản mới tụt xuống `88.3%` vẫn vượt xa ngưỡng tuyệt đối 70%–80%, nhưng thực tế đã làm chất lượng giảm `6.67` điểm %. So với baseline hiện hành (`baseline.score - candidate.score <= 0.02`) đảm bảo mỗi lần phát hành không làm thoái lui chất lượng đã đạt được.

---

## 5. CP4 — Candidate và phát hành

- **Thay đổi trong [`release/bundles/v2.yaml`](../../release/bundles/v2.yaml)** (digest `sha256:127f7441e92dd734`, giữ nguyên `model: logix-mini` và tool `lookup_order(order_id)`):
  - Bổ sung **luật `escalate`** có điều kiện tường minh (`khi` ticket ở mức P1, có khiếu nại báo chí/pháp lý hoặc khách VIP gặp sự cố nghiêm trọng thì `true`, ngược lại `false`) — đánh thẳng vào field yếu nhất `escalate` (55.0%) ở CP2.
  - Bổ sung **luật phân mức `P1 / P2 / P3`** rõ ràng theo từng dòng để khắc phục `priority` (65.0%).
  - Thêm 1 ví dụ ngắn gọn (`Ví dụ: ...`) và giảm `temperature: 0.2 -> 0.1` để ổn định đầu ra JSON.
- **Bảng so sánh metric `v1 -> v2`** (từ [`submission/reports/rel-d851b09d78-baseline.json`](../../submission/reports/rel-d851b09d78-baseline.json) và [`submission/reports/rel-d851b09d78-candidate.json`](../../submission/reports/rel-d851b09d78-candidate.json)):

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:127f7441e92dd734`) | Thay đổi |
|---|---:|---:|---|
| `score` | `71.7%` (`0.7167`) | **`95.0%`** (`0.9500`) | `+23.3%` (`score_drop = -0.2333 <= 0.02`) |
| `category / priority / escalate` | `95.0% / 65.0% / 55.0%` | **`100.0% / 100.0% / 85.0%`** | `+5% / +35% / +30%` |
| `json_valid / tool_error` | `100.0% / 0.0%` | `100.0% / 0.0%` | Đạt chuẩn tuyệt đối |
| `p95 latency` | `1084.5 ms` | `1153.7 ms` | Ratio `1.0638` (`+6.4%`, giới hạn `<= 1.3`) |
| `cost / item` | `$0.000064` | `$0.000090` | Ratio `1.4063` (`+40.6%`, giới hạn `<= 2.0`) |

- **Đánh đổi cost/latency so với giới hạn policy:**
  - Do prompt dài hơn (thêm luật `P1/P2/P3`, luật `escalate` và 1 ví dụ), `cost/item` tăng `40.6%` (`ratio = 1.4063`, vẫn còn dư biên lớn so với trần `2.0`), còn `p95 latency` chỉ tăng `6.4%` (`ratio = 1.0638`, thấp hơn nhiều so với trần `1.3`). Đổi lại `score` tăng vọt `+23.3` điểm % (`priority` đạt 100%, `escalate` tăng từ 55% lên 85%) mà không cần nâng lên `logix-pro`.
- **Release `paused` và `promoted`:**
  - **PAUSED (`--judge-timeout 0.3`):** `release_id = rel-b0ceffb4d2`, `decision = INCONCLUSIVE` (`baseline` và `candidate` đều chỉ chấm được 16/20 ticket → `judge_coverage = 0.80 < 0.90`), `action = paused`, `production_version_after = 1`. Evidence: `submission/reports/rel-b0ceffb4d2-{baseline,candidate,gate}.json`.
  - **PROMOTED:** `release_id = rel-d851b09d78`, `decision = PASS` (5/5 checks OK), `action = promoted`, `production_version_after = 2`. Evidence: `submission/reports/rel-d851b09d78-{baseline,candidate,gate}.json`.
- **Link PR thêm `v2.yaml`:** https://github.com/nguyenvannhi242/K5-Track2-DAY26-NguyenVanNhi-2A202603697-LLMOps-AgentOps-Release-Observability/pull/1 (đã merge vào `main`; xem chi tiết log CI local PASS exit 0 và lưu ý billing lock của GitHub Actions tại mục 8 và [`submission/evidence/cp4-ci-and-pr-log.txt`](../../submission/evidence/cp4-ci-and-pr-log.txt)).
- **So sánh trace v1 và v2 trên cùng ticket (Langfuse):**
  - **Ticket `T046` (VIP trễ 7 ngày):**
    - v1 (`v1-417e8368`): `trace_id = 7636c21b55ea4ab848b1648ba1655079` → `priority="P1", escalate=false` (sai `escalate`).
    - v2 (`cand-127f7441`): `trace_id = 44745e2650c66cb2228b67cb658c87c1` → `priority="P1", escalate=true` (đúng cả 3 field).
  - **Ticket `T006` (Hoàn tiền P2 thông thường):**
    - v1 (`v1-417e8368`): `trace_id = c04cd374b7baf4f77cdf530bf0d241d6` → `escalate=true` (false positive).
    - v2 (`cand-127f7441`): `trace_id = b19c889a5d8ca508c6f849e9276a6a2c` → `escalate=false` (đúng cả 3 field).

---

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline sự cố (UTC, trích từ [`release/audit_log.jsonl`](../../release/audit_log.jsonl)):**
  1. `2026-12-12T17:48:23Z` — Đồng nghiệp tạo [`release/bundles/v3-hotfix.yaml`](../../release/bundles/v3-hotfix.yaml) (`sha256:0001deeb83fcd73c`) và mở PR #2. Chạy gate + `release` (`rel-5d16e064a7`) → **`FAIL` / `blocked`** (`production` giữ nguyên `v2`).
  2. `2026-12-12T17:48:29Z` — Sales ép phát hành gấp: chạy `release` với `--override emergency-promotion-v1` + `--ticket INC-2026-2601` (`rel-2c7088565c`) → **`FAIL` / `override-promoted`** (`production` chuyển sang `v3`).
  3. `2026-12-12T17:48:31Z` — Chạy `eval --label production` ([`submission/reports/eval-v3-hotfix-0001deeb.json`](../../submission/reports/eval-v3-hotfix-0001deeb.json), version `v3-0001deeb`) xác nhận regression thực tế trên production: 100% tool call lỗi, `priority_acc` rơi xuống `80.0%`, `p95` tăng lên `2174 ms`.
  4. `2026-12-12T17:48:34Z` — Chạy `rollback --to-version 2 --ticket INC-2026-2601` (`rel-61a4732d5c`) → **`ROLLBACK` / `rolled-back`** (`production` khôi phục về `v2` chỉ trong `1848.6 ms`).
- **Thay đổi trong hotfix (`python src/run.py diff --a release/bundles/v2.yaml --b release/bundles/v3-hotfix.yaml`):**
  - Commit message của đồng nghiệp: `"Đồng bộ naming camelCase theo Order API v2"`.
  - Trường pinned thay đổi duy nhất: **`tools`** — đổi tên tham số bắt buộc của tool `lookup_order` từ `{"order_id": "string"}` thành `{"orderId": "string"}`.
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - **Trường bị đổi:** `tools[0].parameters` (`order_id` → `orderId`), trong khi backend `lookup_order` vẫn yêu cầu tham số `order_id`.
  - **Biểu hiện trong trace trên Langfuse** (toàn bộ 11/11 ticket `needs_lookup=true` đều lỗi `400 Bad Request: missing required parameter 'order_id'`, span tool có `level=ERROR`, độ trễ nhảy > 2000ms và mất thông tin đơn hàng nên đoán sai `priority`):
    - **Trace 1 (`cand-0001deeb`, `rel-5d16e064a7`):** `trace_id = 777b12379efef422346e192399c98f65` (`ticket_id = T002`) — `tool_error=True`, `latency=2096.8 ms`, dự đoán `priority="P3"` (gold `P2`). Trên production sau override (`v3-0001deeb`): `trace_id = abbc383b5a7e058559488e571674fcd9`.
    - **Trace 2 (`cand-0001deeb`, `rel-5d16e064a7`):** `trace_id = 753cf1cc1d33813770f48dc2ba6d48be` (`ticket_id = T005`) — `tool_error=True`, `latency=2177.7 ms`, dự đoán `priority="P3"` (gold `P2`). Trên production sau override (`v3-0001deeb`): `trace_id = 2ed344f52cfb16833de7d4352e385558`.
    - **Trace 3 (`cand-0001deeb`, `rel-5d16e064a7`):** `trace_id = 1d77587f631cbb41127b3a85a2e18047` (`ticket_id = T010`) — `tool_error=True`, `latency=2173.7 ms`, dự đoán `priority="P1"` (gold `P2`).
  - **3 check gate hỏng (`rel-5d16e064a7-gate.json`):**
    - `tool_error_rate = 1.0000` (vượt ngưỡng `<= 0.05`)
    - `score_drop = 0.0667` (vượt ngưỡng `<= 0.02`: `score` tụt từ `95.0%` xuống `88.3%`, `priority_acc` từ `100.0%` xuống `80.0%`)
    - `p95_latency_ratio = 1.8841` (vượt ngưỡng `<= 1.3`: `p95` vọt từ `1153.7 ms` lên `2173.7 ms`)
- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không? (dẫn số):**
  - Với `policy.yaml` hiện tại, vì có ngưỡng tuyệt đối `tool_error_rate_max = 0.05` mà hotfix gây `tool_error_rate = 1.0000 (100%)`, nên **vẫn bị bắt** bởi check `tool_error_rate`.
  - **Tuy nhiên**, nếu policy chỉ có ngưỡng tuyệt đối cho chất lượng đầu ra (`json_valid_rate >= 0.95` và một ngưỡng score cố định kiểu `score >= 0.80`) mà không có check `tool_error_rate` hoặc không có check tương đối theo baseline: hotfix vẫn đạt `json_valid_rate = 100.0%` và `score = 88.3%` (cao hơn cả baseline v1 `71.7%`!), nên cú tụt `priority_acc` từ `100% -> 80%` và cú tăng độ trễ `+88.4%` (`1154 ms -> 2174 ms`) sẽ **bị bỏ lọt hoàn toàn**. Điều này chứng minh phải kết hợp cả ngưỡng tuyệt đối lẫn tương đối.
- **Override và cách kiểm soát:**
  - Override đã dùng: `name = "emergency-promotion-v1"`, `ticket = "INC-2026-2601"`, `reason = "Sales yeu cau phat hanh gap hotfix trong dem de dong bo Order API v2 truoc dot chot don"`.
  - Kiểm soát thực tế: (1) Bắt buộc nằm trong danh sách `allowed_overrides` có phiên bản, kèm `reason` + `ticket` sự cố hợp lệ và ghi `audit_log.jsonl` append-only; (2) Yêu cầu phê duyệt 2 người (on-call + tech lead/incident commander) và tự động gửi cảnh báo lên kênh on-call; (3) Gắn TTL cho override (ví dụ tự động cảnh báo hoặc auto-rollback nếu sau 15 phút `tool_error_rate > 5%`); (4) Cấm override đối với lỗi vi phạm hợp đồng schema cứng (`tool_error_rate == 100%`).
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Phat hien 100% tool_error_rate, priority_acc giam 100%->80% va p95 tang 88.4% sau override v3; khoi phuc ve v2" --ticket INC-2026-2601`.
  - Thời gian thực hiện đo thực tế: **`1848.6 ms` (~1.85 giây)** (chủ yếu là thời gian khởi động Python + đồng bộ nhãn sang Langfuse Cloud; phần dời nhãn trong `registry.json` chỉ mất vài mili-giây).
  - Nhanh hơn rollback code vì **không cần rebuild image, không chạy lại CI/CD pipeline hay redeploy ứng dụng**, chỉ cần **dời con trỏ nhãn `production` từ `v3` về bản `v2` bất biến đã được lưu sẵn trong registry** (kèm bản ghi audit `rel-61a4732d5c`).
- **Phòng ngừa:**
  - Thêm **contract test / schema validation** cho `tools` trong CI để đối chiếu trực tiếp tên tham số trong bundle (`order_id`) với OpenAPI/JSON Schema thật của Order API trước khi chạy eval.
  - Bật branch protection trên `main` yêu cầu check `eval-gate` bắt buộc xanh mới được merge; thiết lập **auto-rollback** khi `tool_error_rate` production vượt 5% trong 5 phút đầu sau khi phát hành hoặc override.
- **Link PR có hotfix lỗi (KHÔNG merge):** https://github.com/nguyenvannhi242/K5-Track2-DAY26-NguyenVanNhi-2A202603697-LLMOps-AgentOps-Release-Observability/pull/2 (chi tiết log CI local `FAIL` exit 1 và evidence tại [`submission/evidence/cp5-incident-and-pr-log.txt`](../../submission/evidence/cp5-incident-and-pr-log.txt)).

---

## 7. Bonus

- **B1 — Canary sticky theo session ([`src/lab/canary.py`](../../src/lab/canary.py), [`tests/test_my_canary.py`](../../tests/test_my_canary.py)):**
  - Đã cài `StickyRouter.assign` (lưu `assignments[session_id]` ngay lần đầu và luôn trả lại cohort cũ kể cả khi thay đổi tỉ lệ hay sau `abort`) và `StickyRouter.abort` (đặt `aborted=True`, `canary_percent=0`, trả về danh sách `session_id` đang ở `"canary"` sắp xếp tăng dần để drain).
  - Các test tự viết trong `tests/test_my_canary.py` (3 test, pass 100%):
    1. `test_ramp_up_does_not_flip_open_sessions`: tạo session có `bucket` nằm trong `[5, 25)` và `[25, 50)` lúc `canary_percent = 5` (được gán `"stable"`), sau đó tăng lên `25%` và `50%` — kiểm chứng các session đang mở vẫn giữ nguyên `"stable"`, trong khi session mở mới ở `50%` mới vào `"canary"`. Test này **chắc chắn fail** nếu `assign` tính lại `bucket(session_id) < canary_percent` ở mỗi lượt.
    2. `test_abort_stops_new_canary_and_returns_sorted_drain_list`: kiểm chứng `abort()` đưa `canary_percent` về 0, trả danh sách session canary tăng dần, session mới vào `"stable"`, session canary đang mở vẫn sticky cho tới khi `end_session()`.
    3. `test_psi_identity_and_missing_keys`: kiểm chứng `psi(e, e) == 0` và xử lý đúng category bị thiếu trong một dict.
  - **Vì sao hash ổn định theo `session_id` vẫn chưa đủ:** `bucket(session_id)` đúng là không đổi giữa các lượt, nhưng nếu mỗi lượt router đều kiểm tra lại điều kiện `bucket(session_id) < current_canary_percent`, thì khi tăng tỉ lệ `5% -> 25%`, mọi ticket đang mở có `bucket` từ `5` đến `24` sẽ đột ngột bị đổi từ `stable` sang `canary` giữa hội thoại (hoặc ngược lại khi hạ tỉ lệ). Phải kết hợp hash ổn định với **bảng lưu assignment cho session đang mở** thì hội thoại mới nhất quán 100%.

- **B2 — Drift đầu vào ([`src/lab/drift.py`](../../src/lab/drift.py), [`submission/evidence/bonus-b2-drift.txt`](../../submission/evidence/bonus-b2-drift.txt), [`submission/reports/eval-v2-peak-127f7441.json`](../../submission/reports/eval-v2-peak-127f7441.json)):**
  - Phân phối `category` giữa tập `main` của `2A202603697` và tập mùa cao điểm `peak`:
    - `giao_tre`: `35.0% -> 57.5%` (`+22.5%`)
    - `hang_hong`: `25.0% -> 5.0%` (`-20.0%`)
    - `sai_dia_chi`: `20.0% -> 17.5%` | `hoan_tien`: `10.0% -> 10.0%` | `khac`: `10.0% -> 10.0%`
  - **`PSI = 0.4369` → mức cảnh báo: `drift`** (`> 0.2`, lệch phân phối rất mạnh).
  - **Ảnh hưởng tới metric production dù bundle `v2` (`sha256:127f7441e92dd734`) hoàn toàn KHÔNG đổi:**
    - Trên `main` (`ds-bbe1ce287e`): `score = 95.0%` (`cat 100.0%, pri 100.0%, esc 85.0%`, `p95 1154 ms`).
    - Trên `peak` (`ds-89716b73c0`): `score = 90.0%` (`cat 90.0%, pri 90.0%, esc 90.0%`, `p95 1150 ms`).
    - Drift đầu vào làm `score` tụt **5.0 điểm %** (`category_acc` giảm 10 điểm %, `priority_acc` giảm 10 điểm %) mà không hề có deploy nào mới.
  - **Đề xuất ngưỡng cảnh báo tránh báo động giả:**
    - Chỉ tính PSI trên cửa sổ trượt đủ lớn (ví dụ tối thiểu `n >= 200` ticket/ngày hoặc cửa sổ 24 giờ) để tránh nhiễu mẫu nhỏ theo giờ.
    - Áp dụng 2 tầng cảnh báo kết hợp độ bền (persistence): `0.10 <= PSI <= 0.20` (`watch`) chỉ ghi dashboard / nhắc kiểm tra; `PSI > 0.20` (`drift`) duy trì trong **2 cửa sổ liên tiếp** (hoặc kèm sụt giảm metric chất lượng / tăng `tool_error_rate`) mới bắn pager cho on-call, đồng thời cho phép cấu hình lịch ngoại lệ (seasonal baseline) cho các đợt sale/lễ đã biết trước.

---

## 8. Khó khăn và cách xử lý

1. **Tài khoản GitHub bị khóa runner GitHub Actions do billing issue (`CP4` & `CP5`):**
   - **Thời điểm:** `2026-12-12T17:46:13Z` (workflow run `49005784743`, job `150732928352` trên PR #1).
   - **Log lỗi từ GitHub API (`check-runs/150732928352/annotations`):**
     `"The job was not started because your account is locked due to a billing issue."`
   - **Nguyên nhân:** Tài khoản GitHub cá nhân bị giới hạn billing nên GitHub-hosted runner `ubuntu-latest` từ chối khởi động job (`steps: []`, `runner_id: 0`), dù workflow `.github/workflows/eval-gate.yml` đã ở trạng thái `active` và PR #1, PR #2 đều đã mở đúng nhánh.
   - **Cách xử lý:** Đã kiểm chứng toàn bộ đúng 2 lệnh của workflow (`pytest -q` và `python src/run.py ci --candidate ...`) ở máy cục bộ với đầy đủ exit code (`0` cho PR #1 `v2.yaml`, `1` cho PR #2 `v3-hotfix.yaml`), mở đầy đủ PR #1 (đã merge) và PR #2 (không merge), và lưu toàn bộ log kèm annotation lỗi vào `submission/evidence/cp4-ci-and-pr-log.txt` và `submission/evidence/cp5-incident-and-pr-log.txt` theo đúng quy định "Lỗi kỹ thuật" trong `RULES.md`.
2. **Dùng DeepSeek API thay Gemini free tier ở CP1 (`src/part1_adk_tracing.py`):**
   - **Nguyên nhân:** Không có `GOOGLE_API_KEY` khả dụng nên sử dụng `DEEPSEEK_API_KEY`.
   - **Cách xử lý:** Cấu hình `google.adk.models.lite_llm.LiteLlm(model="deepseek/deepseek-chat")` làm fallback tự động khi thiếu `GOOGLE_API_KEY` (vẫn ưu tiên `GOOGLE_API_KEY` nếu được cung cấp). Cả 4 example ở CP1 đều chạy thành công, gọi tool `say_hello` chuẩn và đẩy đầy đủ 4 trace + score lên Langfuse Cloud.
3. **Langfuse Cloud gỡ API v3 `/api/public/traces` (HTTP 410):**
   - **Cách xử lý:** Dùng endpoint mới Langfuse v2 `GET /api/public/v2/observations?fields=core,basic,usage,metadata,io` để đối chiếu toàn bộ cây span, `trace_id`, tags, metadata và token usage của CP1.

---

## 9. Tự đánh giá

- **Điểm tự chấm theo `RUBRIC.md`:**
  - **C1 — Trace agent ADK (CP1):** `9/10` (hoàn thiện 100% TODO 2–7, 4 trace đủ span/tag/metadata/score lên Langfuse thật + giải thích `run_async`; cần bổ sung ảnh chụp UI PNG từ trình duyệt Langfuse Cloud nếu chấm thủ công yêu cầu ảnh giao diện).
  - **C2 — Release unit & baseline (CP2):** `14/15` (`compute_digest` đạt chuẩn, registry + report v1 traced khớp 100%, chỉ đúng field yếu nhất `escalate 55%` kèm 3 `trace_id` và kiểm chứng bất biến; cần bổ sung ảnh chụp UI Langfuse lọc version).
  - **C3 — Eval gate (CP3):** `25/25` (`decide` xử lý đủ 3 decision, 5 check và các trường hợp biên; có đầy đủ log `INCONCLUSIVE` và `FAIL` khớp report JSON).
  - **C4 — Candidate & phát hành (CP4):** `18/20` (`decide_and_record` đúng chuẩn, `v2.yaml` tăng score `71.7% -> 95.0%` trong giới hạn latency/cost, audit có `paused` + `promoted` khớp report, mở & merge PR #1; bị ảnh hưởng billing lock ở GitHub Actions runner nên cần xem xét theo mục Lỗi kỹ thuật).
  - **C5 — Sự cố hotfix (CP5):** `19/20` (hotfix đúng của MSSV `2A202603697`, audit đủ `blocked`, `override-promoted`, `rolled-back`, production về `v2`, phân tích gốc + diff + ≥ 2 trace + trả lời câu hỏi ngưỡng tuyệt đối sắc nét, PR #2 mở không merge).
  - **C6 — Báo cáo & nộp bài:** `10/10` (repo đúng tên, báo cáo đúng tên `2A202603697_NguyenVanNhi.md`, không sửa tay JSON, không sửa file cấm, không lộ `.env` hay secret key).
  - **Tổng chính dự kiến:** `~95/100`.
  - **Bonus:** B1 (`5/5`) + B2 (`5/5`) = **`10/10`**.
- **Điều học được nhiều nhất:**
  - Hiểu rõ tại sao trong LLMOps/AgentOps, đơn vị phát hành phải là một **config bundle bất biến có digest** (gom cả `model`, `params`, `prompt`, `tools`) kết hợp với nhãn di động `production`: chỉ đổi 1 chữ trong tên tham số tool (`order_id -> orderId`) cũng đủ làm 100% tool call lỗi, `priority_acc` tụt 20% và latency tăng 88%, nhưng nhờ version bất biến mà rollback chỉ mất chưa tới 2 giây.
  - Phân biệt rạch ròi giữa `FAIL` và `INCONCLUSIVE` trong eval gate, cũng như lý do phải theo dõi cả **drift đầu vào (PSI)** ngay cả khi không có lần release nào mới.

---

## 10. Tài liệu tham khảo

- **Tài liệu đã dùng:**
  - Tài liệu bài giảng & đề bài Day26 (`README.md`, `CHECKPOINTS.md`, `RULES.md`, `RUBRIC.md`, `SUBMISSION.md`).
  - Langfuse Docs — OpenTelemetry & Google ADK Integration (`https://langfuse.com/integrations/frameworks/google-adk`).
  - Google ADK Documentation — Workflow & LiteLLM integration (`google.adk.workflow`, `google.adk.models.lite_llm`).
- **Công cụ AI đã dùng:**
  - Trợ lý AI coding trong T3 Code (Antigravity / Gemini) hỗ trợ tra cứu API `google.adk.workflow` / `LiteLlm`, kiểm tra các trường hợp biên của `compute_digest`, `decide`, `decide_and_record`, `StickyRouter`, `psi`, chạy chuỗi lệnh CLI, đối chiếu trace từ Langfuse v2 API và biên tập cấu trúc báo cáo dựa trên dữ liệu chạy thực tế của MSSV `2A202603697`.
