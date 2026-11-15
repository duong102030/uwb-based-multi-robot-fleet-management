# Lệnh kiểm thử và coverage

## Điều kiện thực thi

Thực thi tại thư mục gốc repository. Cài dependency runtime và kiểm thử:

```bash
./setup.sh
```

`coverage==7.10.7` được pin trong `requirements-dev.txt`. CoppeliaSim yêu cầu GUI và đường dẫn cài đặt hợp lệ; launcher hỏi đường dẫn khi chưa có cấu hình. Cổng RPC phải chưa được sử dụng khi launcher tạo simulator.

## 1. Các cấp kiểm thử

| Cấp | Phạm vi |
| --- | --- |
| `unit` | Thành phần riêng lẻ với đầu vào kiểm soát hoặc dependency giả |
| `integration` | Phối hợp module, HTTP, filesystem và subprocess |
| `python` | Toàn bộ pytest: unit và integration |
| `system-mock` | Scenario qua runner và tiến trình con với backend mock |
| `system-coppelia` | Scenario với simulator CoppeliaSim do launcher tạo |
| `interactive-mock`, `interactive-coppelia` | HTTP → controller → fleet: giao nhiệm vụ, receipt, pause/resume và hoàn thành task |
| `scene` | Source bridge đã lưu, configure 3/10/3, idle và watchdog |
| `frontend` | Logic JavaScript với DOM giả; yêu cầu Node.js, không xác minh layout |
| `all` | Unit + integration + system-mock; có thêm coverage Python tổng hợp |

Mỗi hàm pytest phải có đúng một marker `unit` hoặc `integration`. Collection báo lỗi nếu thiếu hoặc có cả hai. Marker không xác định cũng gây lỗi. System test sử dụng scenario runner, không được tính thành pytest unit test.

## 2. Pytest và coverage

```bash
.venv/bin/python tools/run_tests.py --level unit
.venv/bin/python tools/run_tests.py --level integration
.venv/bin/python tools/run_tests.py --level python
```

Chỉ chạy pytest, không đo coverage:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q -m unit
.venv/bin/python -m pytest -q -m integration
```

## 3. System test và coverage

Suite mặc định gồm 14 scenario: `tc01_single`, `tc02_x1`, `tc03_fifo`, `tc04_head_on`, `tc05_obstacle`, `tc06_uwb_l1`, `tc06_uwb_l2`, `tc06_uwb_l3`, `tc06_uwb_bad`, `tc07_transport`, `tc08_heartbeat`, `tc10_exit_blocked`, `tc12_aging`, `fleet10`. Ba seed tạo 42 lượt chạy.

```bash
.venv/bin/python tools/run_tests.py --level system-mock --seeds 42 43 44
.venv/bin/python tools/run_tests.py --level system-coppelia --seeds 42 43 44
```

`demo` và `demo_legacy` không thuộc suite mặc định; chạy bổ sung:

```bash
.venv/bin/python tools/run_tests.py --level system-mock \
  --scenarios demo demo_legacy --seeds 42 43 44

.venv/bin/python tools/run_tests.py --level system-coppelia \
  --scenarios demo demo_legacy --seeds 42 43 44
```

Kiểm tra scene và Lua watchdog qua RPC:

```bash
.venv/bin/python tools/run_tests.py --level scene
```

Thêm `--port 23020` để chọn cổng khác; launcher và controller nhận cùng cổng. `tc06_uwb_bad` và `tc08_heartbeat` được đánh giá theo tiêu chí FAULT/BLOCKED tương ứng.

## 4. Chạy tổng hợp không yêu cầu simulator

```bash
.venv/bin/python tools/run_tests.py --level all --seeds 42 43 44
```

Các cấp chạy tuần tự và có báo cáo riêng. Báo cáo coverage tại thư mục gốc lần chạy là hợp của unit, integration và system-mock; không phải trung bình các tỷ lệ. `all` không chạy CoppeliaSim, frontend hoặc kiểm thử trình duyệt.

## 5. Frontend và thao tác dashboard

Kiểm thử workflow HTTP tự động bằng công cụ `validate_interactive.py` hiện có:

```bash
.venv/bin/python tools/run_tests.py --level interactive-mock
.venv/bin/python tools/run_tests.py --level interactive-coppelia
```

Hai cấp này xuất Python coverage và `interactive.json`; không thực thi JavaScript trong trình duyệt. Cổng HTTP mặc định 18080, thay đổi bằng `--dashboard`; cổng phải chưa được sử dụng. Chúng không thuộc cấp `all`.

Với Node.js có trong `PATH`, chạy các assertion JavaScript hiện có:

```bash
.venv/bin/python tools/run_tests.py --level frontend
```

Không có Node.js gây lỗi, không được ghi nhận là kiểm thử đạt. Lệnh này không đo JavaScript coverage hoặc kiểm tra trình duyệt thật.

Kiểm tra dashboard tương tác:

```bash
./run_demo.sh interactive
```

Truy cập `http://127.0.0.1:8080`; kiểm tra giao nhiệm vụ, receipt, hàng đợi, pause/resume và trạng thái mất kết nối. Lệnh khởi chạy không tự xác nhận các thao tác đạt yêu cầu.

## 6. Báo cáo và giới hạn đo

Mặc định mỗi lần chạy tạo thư mục mới `results/<timestamp>_tests_<level>/`. Có thể chỉ định đích mới:

```bash
.venv/bin/python tools/run_tests.py --level python --output results/test_review_001
```

Đích đã tồn tại bị từ chối trước khi chạy. Mỗi cấp đo Python có các artifact sau:

| Artifact | Nội dung |
| --- | --- |
| `summary.json` | Lệnh, mã thoát test, mã thoát xuất coverage và trạng thái đạt |
| `coverage.txt` | Báo cáo terminal, dòng/nhánh chưa được thực thi |
| `coverage.json`, `coverage.xml` | Dữ liệu máy đọc; JSON chứa số dòng/nhánh đã phủ và tổng số |
| `html/index.html` | Coverage theo file và vị trí source |
| `junit.xml` | Kết quả pytest; chỉ có ở cấp unit/integration/python |
| `suite.json` | Kết quả từng scenario/seed; chỉ có ở cấp system |
| `scene.json` | Kết quả kiểm chứng scene; chỉ có ở cấp scene |

Coverage đo Python application code, gồm các file chưa được thực thi và các tiến trình Python con. Test, virtual environment và `.local/` không thuộc phạm vi đo. JavaScript, Lua, Bash và scene binary không có tỷ lệ code coverage từ công cụ này.

`Cover` trong báo cáo terminal là tỷ lệ kết hợp statement và branch. Để tính riêng từ `coverage.json`: line coverage = `covered_lines / num_statements`; branch coverage = `covered_branches / num_branches`. Nhân 100 để đổi sang phần trăm; mẫu số 0 tương ứng không có dòng/nhánh để đo.

Runner trả `0` khi tất cả cấp được yêu cầu và bước xuất báo cáo đều đạt; trả `1` khi có lỗi test/coverage, `2` khi CLI không hợp lệ. Mã thoát gốc của test được giữ trong summary. Lệnh suite trực tiếp `tools/run_suite.py` vẫn dùng `0` khi đạt và `2` khi không đạt.

Các cấp `unit`, `integration`, `python` yêu cầu JUnit hợp lệ, có ít nhất một test thực thi (không tính skipped) và không có failure/error. Chế độ `--collect-only`, toàn bộ test skipped, hoặc JUnit thiếu/hỏng đều bị từ chối dù pytest trả `0`. Summary ghi `junit_valid`, `executed_tests` khi hợp lệ hoặc `junit_error` khi không hợp lệ.

Chưa áp dụng ngưỡng coverage bắt buộc. Báo cáo đạt chỉ xác nhận test và xuất dữ liệu thành công; không khẳng định coverage 100%, an toàn phần cứng hoặc đầy đủ workflow trình duyệt. Các lệnh trong tài liệu là hướng dẫn; kết quả đã ghi nhận nằm tại [TEST_VALIDATION.md](TEST_VALIDATION.md). Chi tiết kiến trúc và cấu hình: [README.md](../README.md).
