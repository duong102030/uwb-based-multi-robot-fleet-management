# Engineering review — 2026-11-02

## Rà soát rule 1–12 và chỉnh khoảng trắng

Bản trước có docstring nhưng vẫn dồn nhiều pha xử lý vào một block. Đợt này chỉnh trực tiếp khoảng trắng và line wrapping trên source ở commit nền `f3a909d`: giữa module header/imports/constants, class docstring/method, và các pha validation, state mutation, scheduling, actuation, publication. Các phép gán liên quan vẫn đi cùng nhóm. Dashboard tách rõ phần requests, render, refresh và initialization; HTML có khoảng trống giữa section/form groups, CSS có nhãn nhóm, Bash launcher tách argument qua line continuation.

Đối chiếu từng rule và bằng chứng máy đọc: [rules_layout_review_20261102.json](../results/rules_layout_review_20261102.json). Đây là review có phạm vi cụ thể, không phải phần trăm tuân thủ tự động mọi yêu cầu ngữ nghĩa.

| Rule | Đối chiếu trong đợt này |
| --- | --- |
| 1 — Naming | Giữ identifiers/API/callback/JSON keys; AST so sánh cả tên biến. Các alias public `c`, `s` vẫn được tài liệu hóa. |
| 2 — Documentation | Giữ nguyên nội dung docstrings; thêm dòng trống để tách tài liệu và implementation. Headers/JSDoc vẫn đầy đủ trong phạm vi inventory. |
| 3 — Comments | Làm rõ truth chỉ dùng cho synthetic fault injection và thứ tự atomic arbitration; không thêm comment mô tả từng phép gán. |
| 4 — Formatting | Tách nhóm logic, wrap call/condition/signature dài; một dòng trống trong block, hai giữa declaration cấp module. Không thêm dependency formatter. |
| 5 — Architecture | Giữ main-thread stepping, HTTP queue/drain, atomic/timed, truth boundary, clocks và frames. |
| 6 — Organization | Giữ HTML/CSS/JS riêng và whitelist asset routes; không chia module cơ học theo số dòng. |
| 7 — Constants | Không thay đổi literal/constant/config/safety thresholds; không thêm fallback hoặc numeric policy. |
| 8 — Decisions | Không phát sinh quyết định RPC/recovery/timing hoặc yêu cầu vật lý mới; phạm vi là readability đã được user yêu cầu. |
| 9 — Verification | Chạy pytest hiện tại, JavaScript fake DOM, AST/argv/HTML/CSS comparisons và syntax checks; phân biệt rõ bằng chứng lịch sử. |
| 10 — Language safeguards | Giữ cleanup, error handling, validation, process ownership và DOM/textContent; Bash argv, HTML attributes/text, CSS declarations được so sánh. |
| 11 — Imports | Giữ nguyên imports/order/path initialization/optional backend loading; không có import trong hàm hoặc dependency mới. |
| 12 — Delivery | Report và JUnit mới, không ghi đè lịch sử; ghi rõ lệnh chạy, kết quả và giới hạn. |

Kiểm chứng đã thực thi:

```bash
.venv/bin/python -m pytest -q --junitxml=results/rules_layout_unit_20261102.xml
.venv/bin/python -m compileall -q main.py adapters communication config fleet localization planning robot tools tests
bash -n setup.sh run_demo.sh open_project.sh
git diff --check
.venv/bin/python /tmp/check_layout.py
```

- **110 tests passed in 19.20s**, không failure/error/skip. [JUnit mới](../results/rules_layout_unit_20261102.xml).
- **51/51 Python file giữ nguyên AST**, gồm tên biến, giá trị, thứ tự biểu thức và docstrings; 44 file có layout thay đổi. Script kiểm so sánh bản trước/sau lưu tạm trong `/tmp/rules_layout_before.json`.
- **12 JavaScript fake-DOM checks đạt** qua `runDashboardLogicTests(appSource)` trên V8; selector order giữ nguyên.
- Bash tokenized argv, HTML tags/attributes/text và CSS declarations khớp bản trước. Compileall, Bash syntax, diff check exit 0.
- `AGENTS.md`, dependency files, config JSON, Lua bridge, saved scene và model giữ nguyên. Không chạy lại CoppeliaSim trong đợt whitespace này; kết quả native của các đợt trước là lịch sử. Chưa kiểm browser layout/click/keyboard thật trong lượt này; không có bằng chứng hardware/RF/braking mới.

## Follow-up: documentation, naming và readability

Sau audit chi tiết của user, đã sửa các thiếu sót được ghi tại [source_rules_audit_20261102.json](../results/source_rules_audit_20261102.json). Kết quả kiểm tra sau sửa: [source_rules_followup_20261102.json](../results/source_rules_followup_20261102.json). Phần bên dưới mục follow-up này giữ lại bằng chứng của đợt trước; **104 test ở đợt trước không phải số test mới nhất**.

- Python ứng dụng hiện có 39 module có nội dung, 27 class và 159 hàm/method gồm helper lồng nhau: không còn thiếu docstring/header theo inventory AST. Bảy package initializer rỗng được giữ nguyên. Năm module test cũng có header/class/helper/test docstrings. Không còn statement separator `;`, body nén cùng dòng hoặc function-local import trong Python source được kiểm tra.
- Class mô tả trách nhiệm, state và tài nguyên sở hữu. Interface adapter/fleet/planner/localization/dashboard ghi rõ Args/Returns/Raises/Yields phù hợp, vector order, SI units, clocks và truth boundary. Dùng PEP 257/JSDoc và comment Lua/Bash theo rules; không thêm Doxygen/toolchain và không sửa `AGENTS.md`.
- Đổi tên biến nội bộ khó hiểu và mở rộng block/literal; giữ public parameter/API, JSON fields, callback simulator và alias state `c`/`s` đã được tài liệu hóa. Đặt tên/giải thích observer gain, planning lead, duplicate delay, quintic bounds, navigation gain và watchdog startup sentinel; không đổi giá trị policy.
- `tools/simulator_client.py` sở hữu/cleanup client cho build/capture. Capture từ chối simulation đang chạy trước khi load scene. Build dùng `robot_config.dt_s`. Sáu test mới xác minh cleanup, primary-error preservation, stopped-state guards và PNG row order/CRC.

Lệnh kiểm thử mới nhất đã chạy:

```bash
.venv/bin/python -m pytest -q --junitxml=results/rules_docs_final_unit_20261102.xml
.venv/bin/python -m compileall -q main.py adapters communication config fleet localization planning robot tools tests
bash -n setup.sh run_demo.sh open_project.sh
git diff --check
```

Kết quả: **110 passed in 19.01s**, không failure/error; compileall, Bash syntax và diff check exit 0. [JUnit mới](../results/rules_docs_final_unit_20261102.xml). Các thay đổi documentation/literal layout cuối được kiểm parse/AST; literal layout giữ AST tương đương. Logic frontend được chạy lại qua `runDashboardLogicTests(appSource)` bằng V8 runtime: **12 checks đạt**, không phải kiểm thử layout browser.

So sánh deterministic trace bằng `.venv/bin/python /tmp/trace_rules.py` ở bản trước/sau refactor cho demo, demo_legacy, tc04_head_on, tc05_obstacle, tc07_transport, seed 42: SHA-256 của mọi tick (commands/truth/status/zones/estimates/phase) và toàn bộ event stream **khớp ở cả năm scenario**. Bản source trước refactor được giữ tạm trong `/tmp/fleet_rules_before`.

Native workflow đã chạy bằng `.venv/bin/python tools/with_sim.py --port 23020 --gui -- .venv/bin/python /tmp/rules_docs_workflows.py`. Wrapper chạy tuần tự update_scene, validate_scene, run_suite và validate_interactive với các đối số sau:

```bash
.venv/bin/python tools/update_scene.py --port 23020
.venv/bin/python tools/validate_scene.py --port 23020 --report results/rules_docs_scene_20261102.json
.venv/bin/python tools/run_suite.py --backend coppelia --port 23020 --scenarios demo demo_legacy tc08_heartbeat --seeds 42 --report results/rules_docs_coppelia_20261102.json
.venv/bin/python tools/validate_interactive.py --backend coppelia --port 23020 --dashboard 18081 --report results/rules_docs_interactive_20261102.json
```

Cả ba scenario đạt, zero geometric/native collision và reservation violation; interactive hoàn thành 3/3 task, HTTP apply và pause/resume đạt. Scene source/configure 3→10→3/idle/watchdog đạt. [Native suite](../results/rules_docs_coppelia_20261102.json), [interactive](../results/rules_docs_interactive_20261102.json), [scene](../results/rules_docs_scene_20261102.json). Scene SHA-256 sau cập nhật comment/reset sentinel Lua: `42834b10610b44750a7cbbddfded9e10e074d8aa0f893939c2d03b6ddbe1f39b`.

Đã chạy thêm `.venv/bin/python tools/with_sim.py --port 23020 --gui -- .venv/bin/python /tmp/rules_scene_tools_native.py`: build scene/model và capture PNG thật vào `/tmp/rules_scene_tools_nnuj05k4`, kiểm bridge identity và xem ảnh 1280×800. [Scene tools report](../results/rules_docs_scene_tools_20261102.json). Model và ảnh trong repository không bị thay thế bởi lượt này.

Inventory sạch không phải chứng minh tự động mọi rule ngữ nghĩa. Chưa kiểm layout/click/keyboard bằng browser thật, chưa có hardware/RF/braking validation; native matrix đợt này chỉ gồm ba scenario seed 42 và interactive. Các báo cáo cũ được giữ nguyên.

## Bằng chứng đợt cập nhật ban đầu

Đợt cập nhật theo `AGENTS.md` tập trung vào kiểm tra dữ liệu, ownership, cleanup, dashboard và khả năng truy vết bằng chứng. Không thay ngưỡng clearance, uncertainty, tracking, watchdog hoặc tiêu chí nghiệm thu để làm test đạt. Atomic giữ bundle/token-fenced release; timed giữ trajectory reservations và phase clock. Robot vẫn kinematic.

## Các thay đổi

- `config/validation.py`: strict JSON và preflight cấu hình hiệu lực trước simulator/output; graph, anchors, routes, payload, timing và probability. Override vẫn shallow; nested `motion` phải đầy đủ, không có force/mass fallback.
- `localization/validation.py`, fleet và adapters: kiểm finite pose/command, timestamp và simulator snapshot. Estimate invalid gây fault; display fallback không sửa navigation bằng ground truth.
- `planning/timed_trajectory.py`, `fleet/parallel_fleet.py`: search tăng dần với ngân sách 4 ứng viên/robot/tick từ config; commit trên main thread, restart khi lịch thay đổi; giảm phase scale khi còn search. Đây không phải cam kết thời gian thực.
- `dashboard/index.html`, `styles.css`, `app.js`: tách trách nhiệm, DOM an toàn, xử lý HTTP/network error, chống polling chồng, hiển thị stale và khóa thao tác. API giữ QUEUED/APPLIED/REJECTED; APPLIED không phải task completion.
- `tools/dashboard.py`: whitelist asset/MIME, validation body, queue/receipt bounded; thread HTTP chỉ enqueue và đọc synchronized snapshot.
- Runner/logger/adapter/launcher: cleanup khi startup/runtime/finalization lỗi, giữ lỗi chính, đóng tài nguyên sở hữu; không kill listener lạ. Backend mock không import simulator client.
- Lua bridge: lifecycle tài nguyên collection/drawing rõ ràng, finite command guard, trail theo robot count; giữ RPC layouts, world/body conversion, simulation-time watchdog. Scene đã lưu được cập nhật Lua; model `.ttm` không thay đổi.
- Suite/report tools: đích mới, không ghi đè báo cáo; từ chối suite rỗng/thiếu/trùng case, child exit lỗi, source mismatch và JUnit không thực thi test. Check nghiệm thu không phụ thuộc `assert` và vẫn hoạt động dưới `python -O`.
- README và `algorithm/algorithms.md` cập nhật hợp đồng vận hành, giá trị cấu hình và giới hạn.

## Lệnh đã chạy và kết quả

Các đường dẫn dưới đây là bằng chứng mới của đợt này. Lệnh có đích tường minh cần đổi tên report trước khi chạy lại.

```bash
.venv/bin/python -m pytest -q --junitxml=results/rules_review_final_unit_20261102.xml
.venv/bin/python -m compileall -q main.py adapters communication config fleet localization planning robot tools tests
bash -n setup.sh run_demo.sh open_project.sh
git diff --check
```

Pytest: **104 passed in 19.16s**, không skip/failure/error; [JUnit](../results/rules_review_final_unit_20261102.xml). Compileall, Bash syntax và diff whitespace đều exit 0. Shellcheck không được cài; không có kết quả shellcheck.

```bash
.venv/bin/python tools/run_suite.py --backend mock --scenarios demo demo_legacy tc04_head_on tc05_obstacle tc07_transport --seeds 42 --report results/rules_mock_20261102.json
```

Mock: **5/5 scenario đạt**, zero collision/reservation violation. [Report](../results/rules_mock_20261102.json).

Ba lệnh dưới chạy tuần tự trong một phiên CoppeliaSim GUI riêng bằng `tools/with_sim.py --port 23020 --gui -- .venv/bin/python /tmp/rules_review_workflows.py`; wrapper tạm gọi đúng các lệnh sau và dừng nếu child exit khác 0:

```bash
.venv/bin/python tools/validate_scene.py --port 23020 --report results/rules_scene_20261102.json
.venv/bin/python tools/run_suite.py --backend coppelia --port 23020 --scenarios demo demo_legacy tc08_heartbeat --seeds 42 --report results/rules_coppelia_20261102.json
.venv/bin/python tools/validate_interactive.py --backend coppelia --port 23020 --dashboard 18081 --report results/rules_interactive_20261102.json
```

CoppeliaSim 4.10.0 rev0: **3/3 scenario đạt**. Timed demo hoàn tất 3/3 task, có tối đa 3 robot cùng di chuyển, 71.35 s simulation có ít nhất hai lệnh chuyển động; zero geometric/native collision và reservation violation. Atomic demo hoàn tất 3/3 task. Heartbeat testcase đạt tiêu chí expected fault: FAULT/BLOCKED giữ khóa, không collision/violation. [Suite](../results/rules_coppelia_20261102.json).

Interactive HTTP: task submission/apply, pause/resume và 3/3 task hoàn tất đạt; zero collision/violation. Đây là kiểm thử API và simulation, không phải thao tác click trên trình duyệt. [Interactive report](../results/rules_interactive_20261102.json).

Sau khi bổ sung kiểm configure lặp, đã chạy thêm:

```bash
.venv/bin/python tools/with_sim.py --port 23020 --gui -- .venv/bin/python tools/validate_scene.py --port 23020 --report results/rules_scene_reconfigure_20261102.json
```

Đạt source identity, configure **3→10→3**, idle và watchdog. Travel trước watchdog stop là 0.1625 m với lệnh 0.65 m/s, timeout 0.3 s và timestep 0.05 s. SHA-256 scene: `96228f4b3d7a7b30a56a8af5230c27d61865e28766feff746008a5faf40deb42`. [Scene report](../results/rules_scene_reconfigure_20261102.json).

JavaScript: gọi `runDashboardLogicTests(appSource)` từ `tests/dashboard_logic_test.js` bằng V8 runtime, **12 checks đạt** với DOM giả: render, error/stale, polling không chồng, receipt, phục hồi kết nối và khóa khi fault. [Logic report](../results/rules_dashboard_logic_20261102.json). Không thêm framework/build dependency.

Hai lệnh `tools/report_parallel_results.py` và `tools/report_results.py` cũng chạy thành công với input mặc định lịch sử, sinh output mới có timestamp; đây chỉ kiểm đường tổng hợp báo cáo. Số test/run trong các báo cáo lịch sử đó không phải số test hiện tại.

## Giới hạn bằng chứng

Browser host không khả dụng trong phiên này: chưa xác minh layout responsive, keyboard navigation hoặc click bằng trình duyệt thật. HTTP asset/MIME routes được kiểm bằng pytest; logic JavaScript được kiểm bằng DOM giả. Chưa có kiểm thử hardware, RF UWB thực, traction, torque hoặc phanh tải tấn. Không suy diễn an toàn công nghiệp từ kết quả kinematic. Bộ suite CoppeliaSim đợt này có 3 scenario/seed 42 và interactive; không thay thế toàn bộ matrix lịch sử hoặc chứng minh mọi cấu hình.
