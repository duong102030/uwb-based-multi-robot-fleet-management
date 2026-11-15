# Kiểm chứng phân loại test và Python coverage

Ngày ghi nhận: **2026-11-15, Asia/Bangkok**. Bằng chứng tóm tắt: [test_coverage_baseline_20261115.json](../results/test_coverage_baseline_20261115.json). Kết quả chỉ áp dụng cho các lần chạy được ghi nhận, không xác nhận tự động các thay đổi về sau.

## Lệnh và kết quả thực thi

```bash
.venv/bin/python tools/run_tests.py --level all --scenarios \
  tc01_single tc02_x1 tc03_fifo tc04_head_on tc05_obstacle \
  tc06_uwb_l1 tc06_uwb_l2 tc06_uwb_l3 tc06_uwb_bad tc07_transport \
  tc08_heartbeat tc10_exit_blocked tc12_aging fleet10 demo demo_legacy --seeds 42
```

Kết quả: **82 unit test, 52 integration test và 16 scenario mock đạt**. Không có marker thiếu hoặc trùng cấp. Báo cáo HTML/XML/JSON và phép hợp dữ liệu coverage đều được tạo thành công.

| Chỉ số Python tổng hợp | Giá trị |
| --- | --- |
| Line coverage | 1977 / 2648 = **74.66%** |
| Branch coverage | 615 / 902 = **68.18%** |
| Statement + branch, cột `Cover` | **73.01%** |
| Phạm vi | Unit + integration + system-mock, seed 42 |

Test subprocess xác minh scenario con đóng góp các dòng đã thực thi của `main.py` và `adapters/mock_adapter.py`; source chưa thực thi vẫn xuất hiện trong báo cáo. Các file test không thuộc mẫu số coverage.

```bash
.venv/bin/python tools/run_tests.py --level system-coppelia \
  --scenarios demo tc01_single tc04_head_on tc08_heartbeat --seeds 42 --port 23020

.venv/bin/python tools/run_tests.py --level scene --port 23020

.venv/bin/python tools/run_tests.py --level interactive-mock

.venv/bin/python tools/run_tests.py --level interactive-coppelia \
  --port 23020 --dashboard 18080
```

Kết quả: **4 scenario CoppeliaSim đạt**; scene khớp source bridge, configure 3/10/3, idle và watchdog đạt. Workflow HTTP trên cả mock/CoppeliaSim áp dụng lệnh, hoàn thành 3 nhiệm vụ và xác minh pause/resume. Các cấp đều xuất Python coverage riêng; chưa hợp vào tỷ lệ mock ở bảng trên.

Frontend được thực thi bằng Node.js v22.21.1 tạm tại `/tmp`, không thay đổi cấu hình máy:

```bash
PATH="/tmp/fleet-test-node-rb804ein/node-v22.21.1-linux-x64/bin:$PATH" \
  .venv/bin/python tools/run_tests.py --level frontend
```

Kết quả: **12 assertion đạt**, `layout_verified=false`. Đường dẫn `/tmp` là artifact của phiên kiểm chứng; lệnh vận hành thông thường yêu cầu `node` trong `PATH`.

Kiểm tra bổ sung đã thực thi:

```bash
.venv/bin/python -m compileall -q tools/run_tests.py tests/conftest.py tests/test_test_runner.py
.venv/bin/python -m pip check
git diff --check
```

Các lệnh trên thành công; dependency không có xung đột. Cú pháp Bash của 11 khối lệnh trong `TEST_COMMANDS.md`, code fence và liên kết README cũng đã được kiểm tra bằng script Python.

## Giới hạn

Chưa đo JavaScript/Lua/Bash code coverage; chưa kiểm tra layout, click hoặc keyboard bằng trình duyệt thật. Chưa kiểm thử phần cứng. Không áp dụng ngưỡng coverage bắt buộc hoặc tuyên bố coverage 100%. Báo cáo chi tiết theo timestamp là output cục bộ; file JSON tóm tắt giữ lại số liệu và phạm vi của các lần chạy.
