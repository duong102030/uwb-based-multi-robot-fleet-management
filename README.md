# UWB-Based Multi-Robot Fleet Management

Hệ thống mô phỏng quản lý đội robot di động tự hành (AMR) trong kho bằng CoppeliaSim Edu. Fleet Manager triển khai lập tuyến, điều phối tài nguyên, điều khiển chuyển động, định vị UWB mô phỏng và giám sát qua dashboard HTTP.

Môi trường kho có kích thước 18 × 12 m, gồm 4 cụm kệ, 5 trạm, các giao lộ X1/X2 và 4 UWB anchor. Scene chứa 10 robot; scenario mặc định kích hoạt 3 robot. Hệ thống hỗ trợ hai chế độ điều phối: **atomic reservation** và **timed trajectory reservation**.

![Tổng quan môi trường kho trong CoppeliaSim](docs/warehouse_overview.png)

## Mục lục

- [1. Yêu cầu môi trường](#1-yêu-cầu-môi-trường)
- [2. Cài đặt và cấu hình](#2-cài-đặt-và-cấu-hình)
- [3. Vận hành](#3-vận-hành)
- [4. Scenario và cấu hình mô phỏng](#4-scenario-và-cấu-hình-mô-phỏng)
- [5. Kiến trúc và hợp đồng kỹ thuật](#5-kiến-trúc-và-hợp-đồng-kỹ-thuật)
- [6. Kiểm thử và dữ liệu kết quả](#6-kiểm-thử-và-dữ-liệu-kết-quả)
- [7. Cập nhật scene và model](#7-cập-nhật-scene-và-model)
- [8. Xử lý lỗi](#8-xử-lý-lỗi)
- [9. Giới hạn triển khai](#9-giới-hạn-triển-khai)
- [10. Tài liệu tham chiếu](#10-tài-liệu-tham-chiếu)

## 1. Yêu cầu môi trường

| Thành phần | Phiên bản hoặc yêu cầu |
| --- | --- |
| Hệ điều hành | Windows 11 hoặc Ubuntu 24.04 |
| Python | CPython 3.12 hoặc 3.13 với `venv` và `pip`. Trên Ubuntu 24.04 cần gói `python3-venv` |
| Simulator | CoppeliaSim Edu 4.10.0 rev0 dành cho hệ điều hành đang chạy controller |
| Giao diện đồ họa | Môi trường desktop để chạy GUI CoppeliaSim |
| Shell cho các file `.sh` | Bash trên Linux, Git Bash trên Windows |
| Dependency runtime | Khai báo và pin phiên bản trong [requirements.txt](requirements.txt) |
| Dependency kiểm thử | Khai báo trong [requirements-dev.txt](requirements-dev.txt) |

`setup.sh` tạo môi trường Python và cài dependency; script không cài đặt CoppeliaSim. Các lệnh dưới đây được thực thi tại thư mục gốc của repository, trừ khi có chỉ dẫn khác. `/duong/dan/toi/uwb-based-multi-robot-fleet-management` là đường dẫn mẫu, cần thay bằng vị trí bản clone cục bộ.

## 2. Cài đặt và cấu hình

### 2.1. Khởi tạo môi trường Python

```bash
cd /uwb-based-multi-robot-fleet-management
./setup.sh
```

Script dùng `python3` trên Linux và `python` trên Git Bash để tạo `.venv`, sau đó cài `requirements-dev.txt`. Có thể đặt `PYTHON` thành đường dẫn interpreter khi tạo venv mới. Các lệnh Python bên dưới dùng `.venv/bin/python` trên Linux. Trong Git Bash trên Windows dùng `.venv/Scripts/python.exe`. Mỗi hệ điều hành cần checkout và venv riêng.

**Windows 11 với Git Bash.** Tại thư mục repo, các lệnh sau mở warehouse trong GUI ở trạng thái Stopped. Khi dùng đường dẫn cài khác, sửa giá trị `COPPELIASIM_ROOT`.

```bash
./setup.sh
export COPPELIASIM_ROOT='C:/Program Files/CoppeliaRobotics/CoppeliaSimEdu'
./open_project.sh
```

Giữ GUI mở, dùng terminal thứ hai để chạy controller:

```bash
.venv/Scripts/python.exe main.py --backend coppelia --scenario demo --realtime --dashboard 8080
```

Để chạy bằng **một terminal**, đóng phiên simulator riêng rồi chạy `./run_demo.sh demo`. Dashboard ưu tiên cổng 8080. Nếu cổng này đang bận hoặc bị hệ điều hành chặn, launcher dùng cổng trống và in URL thực tế ở dòng `Dashboard:`. Để chọn cổng cố định, chạy `./run_demo.sh demo 18080`, rồi mở `http://127.0.0.1:18080`.

**Windows PowerShell.** Có thể dùng trực tiếp entry point Python từ thư mục repo:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:COPPELIASIM_ROOT = 'C:\Program Files\CoppeliaRobotics\CoppeliaSimEdu'
.\.venv\Scripts\python.exe tools/with_sim.py --open-project
```

**Ubuntu 24.04.** Sau `./setup.sh`, đặt `COPPELIASIM_ROOT` thành thư mục chứa bản Linux của simulator, rồi chạy `./open_project.sh` hoặc `./run_demo.sh demo`. Nếu tạo venv báo thiếu `ensurepip`, cài gói `python3-venv` của Ubuntu trước khi tạo lại môi trường.

Trên Windows, với thư mục dự án chứa dấu, launcher và các công cụ scene dùng junction trong `%TEMP%/uwb-coppeliasim-paths`. Junction trỏ đến thư mục thật nên thao tác Save trong GUI lưu vào asset của checkout. Thư mục TEMP dành cho CoppeliaSim 4.10 cần có đường dẫn ASCII và hỗ trợ junction.

### 2.2. Cấu hình đường dẫn CoppeliaSim lần đầu

```bash
./run_demo.sh
```

Mỗi lần chạy `open_project.sh` hoặc `run_demo.sh` trong terminal tương tác, launcher hỏi đường dẫn. Ví dụ trên Windows khi đã có cấu hình:

```text
Enter CoppeliaSim installation folder or coppeliaSim.exe path [Enter = C:\Program Files\CoppeliaRobotics\CoppeliaSimEdu]:
```

Nhấn **Enter** để dùng đường dẫn gợi ý, hoặc dán thư mục cài đặt hay đường dẫn đầy đủ đến file chạy. Windows nhận `C:\Program Files\CoppeliaRobotics\CoppeliaSimEdu\coppeliaSim.exe`, kể cả dấu nháy khi dùng **Copy as path**. Linux nhận đường dẫn đến `coppeliaSim.sh`. Lần đầu chưa có gợi ý thì cần nhập đường dẫn.

Launcher kiểm tra đường dẫn trước khi lưu thư mục cài đặt vào `.local/coppeliasim.json`. Khi nhập sai, terminal hỏi lại. Tham số `--sim-dir` chọn trực tiếp một thư mục. Khi chạy tự động, launcher dùng thứ tự CLI, `COPPELIASIM_ROOT`, rồi cấu hình đã lưu.

Thư mục `.local/` được Git bỏ qua. Mỗi bản clone lưu cấu hình riêng, không sử dụng đường dẫn cá nhân của thành viên khác.

### 2.3. Tra cứu thư mục cài đặt

Nếu chưa xác định được vị trí CoppeliaSim, thực thi lệnh sau tại một terminal khác:

```bash
sudo find / -type d -name "CoppeliaSim_Edu_V4_10_0_rev0_Ubuntu24_04" 2>/dev/null
```

Lệnh tìm thư mục theo tên trên toàn hệ thống, có thể yêu cầu mật khẩu `sudo` và cần thời gian thực thi. `2>/dev/null` ẩn thông báo lỗi của quá trình tìm kiếm. Sử dụng đường dẫn kết quả làm giá trị đầu vào tại lời nhắc cấu hình.

Tên tìm kiếm phải khớp với thư mục đã giải nén. Kết quả rỗng có thể do thư mục có tên khác hoặc CoppeliaSim chưa được cài đặt/giải nén. Việc tìm thấy phiên bản khác không xác nhận khả năng tương thích với dự án.

### 2.4. Thay đổi cấu hình và ghi đè đường dẫn

Để nhập lại đường dẫn và thay thế cấu hình đã lưu:

```bash
.venv/bin/python tools/with_sim.py --reconfigure --configure-only
```

Lệnh này chỉ cấu hình, không khởi chạy simulator. `--reconfigure` yêu cầu nhập tương tác, bỏ qua đường dẫn đã lưu và các giá trị ghi đè.

Trong chế độ chạy thông thường, thứ tự lựa chọn đường dẫn như sau:

| Ưu tiên | Nguồn cấu hình | Phạm vi |
| --- | --- | --- |
| 1 | Tham số `--sim-dir` của `tools/with_sim.py` | Lần gọi launcher hiện tại |
| 2 | Biến môi trường `COPPELIASIM_ROOT` | Các tiến trình nhận biến môi trường này |
| 3 | `.local/coppeliasim.json` | Bản clone cục bộ |
| 4 | Đầu vào terminal | Được kiểm tra và lưu vào cấu hình cục bộ |

`--sim-dir` và `COPPELIASIM_ROOT` không thay đổi file đã lưu. Ví dụ ghi đè cho một lần chạy:

```bash
COPPELIASIM_ROOT="/duong/dan/CoppeliaSim" ./run_demo.sh
```

Ví dụ kiểm tra và in đường dẫn được chỉ định, không khởi chạy simulator:

```bash
.venv/bin/python tools/with_sim.py --sim-dir "/duong/dan/CoppeliaSim" --configure-only
```

Với CI hoặc stdin không tương tác, cần cung cấp cấu hình đã lưu hoặc giá trị ghi đè. Launcher báo lỗi nếu thiếu cấu hình; không chờ nhập. Cấu hình đã lưu bị hỏng hoặc trỏ đến thư mục không còn hợp lệ cũng gây lỗi; sử dụng lệnh `--reconfigure --configure-only` để thiết lập lại.

## 3. Vận hành

### 3.1. Chạy scenario mặc định

```bash
./run_demo.sh
```

Launcher khởi chạy CoppeliaSim và Fleet Manager. Controller nạp scene, bắt đầu mô phỏng và điều khiển từng bước. Mở URL được in ở dòng `Dashboard:` trong terminal.

Scenario `demo` sử dụng timed coordination và định vị L2 có trễ. Ba robot nhận nhiệm vụ với tải lần lượt 1000, 600 và 0 kg, thực hiện các điểm dừng và trở về vị trí đỗ. Robot di chuyển đồng thời khi lịch cho phép. Phiên kết thúc khi các nhiệm vụ hoàn tất hoặc đạt điều kiện kết thúc của runner.

`Ctrl+C` yêu cầu dừng phiên. Launcher thu hồi simulator thuộc process group do chính launcher tạo; không dừng các phiên simulator có sẵn.

### 3.2. Vận hành bằng hai terminal

Chế độ này tách vòng đời simulator khỏi Fleet Manager, cho phép giữ GUI sau khi controller kết thúc.

**Terminal 1 — mở scene:**

```bash
./open_project.sh
```

**Terminal 2 — khởi chạy Fleet Manager tại thư mục gốc repository:**

```bash
.venv/bin/python main.py --backend coppelia --scenario demo --realtime --dashboard 8080
```

Điều kiện vận hành:

- Simulation phải ở trạng thái **Stopped** trước khi khởi chạy controller.
- Controller nạp lại scene trên đĩa, thực hiện Start, điều khiển bước mô phỏng và Stop.
- Chỉ một Fleet Manager được phép điều khiển một simulator.
- Nút Play của CoppeliaSim chỉ bắt đầu simulation; thao tác này không tự phân công nhiệm vụ.

Scene cũng có thể được mở bằng **File → Open scene…** với file `simulation/warehouse.ttt`. Trong scene hierarchy, nhóm `Warehouse` chứa Environment, Racks, Stations, Traffic, Navigation, UWB, Robots, Cameras và FleetBridge.

### 3.3. Giao nhiệm vụ qua dashboard

```bash
./run_demo.sh interactive
```

Tại dashboard, chọn robot, trạm đích và tải trọng trong khoảng 0–1500 kg, sau đó chọn **Giao nhiệm vụ**. Mỗi robot thực hiện nhiệm vụ và trở về vị trí đỗ; nhiệm vụ tiếp theo của cùng robot được xếp hàng.

Dashboard hiển thị vận tốc, tải trọng, khoảng cách an toàn, khoảng trống phía trước, nguồn/tuổi/sai số vị trí, tuyến và hàng đợi. Lớp ground truth tùy chọn phục vụ đối chiếu với vị trí ước lượng.

| Phản hồi hoặc thao tác | Ý nghĩa |
| --- | --- |
| HTTP 202 / `QUEUED` | Lệnh đã được đưa vào hàng đợi |
| `APPLIED` | Lệnh đã được áp dụng trên simulation thread; chưa xác nhận hoàn thành nhiệm vụ |
| `REJECTED` | Lệnh bị từ chối tại bước áp dụng |
| **Tạm dừng** | Giảm nhịp phase chung của đội robot trong timed mode |
| **Tiếp tục** | Khôi phục nhịp khi không có FAULT; không xóa lỗi đã chốt |

Scenario `interactive` có thời lượng tối đa 3600 s simulation. `Ctrl+C` kết thúc phiên. Với simulator được mở riêng qua `open_project.sh`, sử dụng:

```bash
.venv/bin/python main.py --backend coppelia --scenario interactive --realtime --dashboard 8080
```

### 3.4. Lựa chọn scenario và tham số runner

```bash
./run_demo.sh tc02_x1
./run_demo.sh tc05_obstacle
./run_demo.sh tc06_uwb_l2
./run_demo.sh tc08_heartbeat
./run_demo.sh fleet10
```

`run_demo.sh` nhận tên scenario ở đối số thứ nhất. Các tham số bổ sung được truyền trực tiếp cho `main.py` khi simulator đã mở:

```bash
.venv/bin/python main.py --backend coppelia --scenario demo --seed 43 --duration 300 --realtime --dashboard 8080
```

| Tham số `main.py` | Chức năng |
| --- | --- |
| `--scenario` | Tên scenario trong `config/scenarios/` |
| `--seed` | Seed cho lần chạy |
| `--duration` | Giới hạn thời lượng theo giây simulation |
| `--port` | Cổng ZeroMQ RPC; mặc định 23000 |
| `--dashboard` | Cổng HTTP dashboard; ví dụ 8080 |
| `--realtime` | Điều tiết tốc độ chạy theo thời gian thực |
| `--render` | Bật viewport khi chạy không có `--realtime` |

Bỏ `--realtime` để chạy không điều tiết theo thời gian thực; viewport được tắt nếu không có `--render`. Simulation time, phase time và wall-clock time là các đồng hồ khác nhau.

## 4. Scenario và cấu hình mô phỏng

### 4.1. Các file cấu hình

| Đường dẫn | Nội dung |
| --- | --- |
| [config/warehouse.json](config/warehouse.json) | Hình học kho, graph, anchor, trạm và vị trí đỗ |
| [config/robots.json](config/robots.json) | Footprint, tốc độ, gia tốc, tolerance, timeout và động học bánh |
| [config/scenarios/](config/scenarios/) | Số robot, nhiệm vụ, thời gian phục vụ, định vị, suy giảm truyền thông và ghi đè cấu hình |

Cấu hình robot hiệu lực được tạo từ `config/robots.json`, sau đó cập nhật bằng `scenario.robot_overrides` ở cấp khóa trên cùng. Nếu ghi đè `motion`, toàn bộ trường bắt buộc của object này phải được cung cấp; không có deep merge ngầm. Manifest ghi lại cấu hình hiệu lực.

Cấu hình được kiểm tra trước khi tạo adapter hoặc mở output: số robot, tọa độ hữu hạn, graph, tuyến, anchor, tải trọng, giới hạn chuyển động, thời gian và xác suất. JSON chứa NaN, Infinity hoặc giá trị số tràn bị từ chối.

### 4.2. Chế độ điều phối

| Chế độ | Scenario | Cơ chế |
| --- | --- | --- |
| Timed | `demo`, `interactive` | Đặt chỗ quỹ đạo theo không gian–thời gian, sử dụng phase clock chung |
| Atomic | `demo_legacy`, `fleet10`, các testcase TC | Cấp toàn bộ bundle tài nguyên của hành trình, bao gồm tuyến trở về vị trí đỗ |

`tc06_uwb_bad` và `tc08_heartbeat` là các testcase lỗi có kết quả mong đợi FAULT/BLOCKED theo tiêu chí nghiệm thu tương ứng.

### 4.3. Mô hình định vị

| Mức | Mô hình |
| --- | --- |
| L0 | Sử dụng ground truth được chọn tường minh |
| L1 | Nhiễu Gaussian trên vị trí |
| L2 | Khoảng cách 3D và multilateration 2D với độ cao tag đã biết |
| L3 | Bổ sung NLOS bias và outlier |

Yaw được lấy từ simulator ở mọi mức; mô hình UWB không đo hướng. Ground truth có thể được sử dụng để sinh cảm biến, hiển thị đối chiếu và đánh giá độc lập; không dùng để hiệu chỉnh estimate trong các mức định vị có nhiễu.

## 5. Kiến trúc và hợp đồng kỹ thuật

### 5.1. Phân chia trách nhiệm

| Thành phần | Trách nhiệm |
| --- | --- |
| `main.py` | Vòng đời runner và quyền điều khiển bước simulation |
| `planning/` | Graph, lập tuyến, kiểm tra xung đột và quỹ đạo |
| `fleet/` | Phân công nhiệm vụ, điều phối và reservation |
| `robot/` | Điều khiển chuyển động, ACC và profile tải/phanh |
| `localization/` | Mô hình đo, ước lượng và kiểm tra dữ liệu định vị |
| `communication/` | Transport mô phỏng trễ, mất và trùng thông điệp |
| `adapters/` | Giao tiếp backend mock hoặc CoppeliaSim |
| `simulation/scripts/fleet_bridge.lua` | Bridge RPC và actuation trong simulator |
| `tools/dashboard.py`, `dashboard/` | HTTP backend và giao diện giám sát/điều khiển |

HTTP thread chỉ đưa lệnh vào hàng đợi và đọc snapshot/receipt được đồng bộ. Simulation thread áp dụng lệnh tại ranh giới tick; HTTP thread không sửa fleet và không gọi `sim.step()`.

Dashboard tách HTML, CSS và JavaScript; backend chỉ phục vụ các asset được liệt kê. Polling có chu kỳ 500 ms, không chồng request. Khi mất kết nối, giao diện đánh dấu dữ liệu cũ và khóa thao tác đến khi nhận cập nhật hợp lệ.

### 5.2. Atomic reservation

Reservation cấp nguyên bundle khi toàn bộ node, edge vô hướng và zone cần thiết đều rảnh. FIFO ưu tiên yêu cầu cũ có tài nguyên giao nhau. Tuyến không giao nhau có thể chạy đồng thời; tuyến giao nhau thường được thực hiện lần lượt.

ENTER/EXIT sử dụng footprint và uncertainty. Sau EXIT, zone trở lại `RESERVED`; bundle chỉ được giải phóng khi robot trở về vị trí đỗ và RELEASE hợp lệ. Token cũ hoặc trùng không giải phóng quyền khác. Heartbeat timeout giữ trạng thái `BLOCKED` và tài nguyên liên quan.

Phục hồi được thực hiện bằng dừng simulator, kiểm tra sự cố và khởi chạy lại scene ban đầu. Hệ thống không tự xóa khóa trong phiên đang chạy.

### 5.3. Timed trajectory reservation

Các segment được đặt chỗ theo thời gian trên quỹ đạo quintic. Planner dịch thời điểm khởi hành để tránh xung đột; chưa triển khai chờ giữa đường hoặc rolling replan. ACC giảm nhịp phase chung để giữ lịch tương đối, do đó một robot bị hạn chế có thể làm chậm toàn đội.

`planning_candidates_per_tick` giới hạn số ứng viên bị từ chối được xét cho mỗi robot mỗi tick, mặc định 4. Đây là ngân sách công việc, không phải bảo đảm thời gian thực. Search tiếp tục ở tick sau; trong thời gian này, phase scale giảm về 0 theo giới hạn slew. Kết quả chỉ được commit trên simulation thread sau khi kiểm tra phiên bản lịch.

`PLANNING` biểu thị search đang tiếp diễn; `PLANNING_WAIT` biểu thị chưa tìm được lịch trong horizon. Nhiễu lớn, lỗi tracking hoặc mất heartbeat chốt FAULT và kích hoạt phanh theo profile. Resume không xóa FAULT.

### 5.4. Định vị, cảm biến và lỗi dữ liệu

Local Safety sử dụng proximity sensor CoppeliaSim kết hợp cảm biến hình học lý tưởng theo hướng chuyển động; backend mock chỉ sử dụng cảm biến hình học. Ground truth dùng để sinh các phép đo này không trở thành phản hồi hiệu chỉnh định vị. Navigation và kiểm tra RELEASE sử dụng nguồn localization đã chọn. Evaluator đọc ground truth riêng để tính clearance, collision và reservation violation.

Vật cản scenario là hình trụ đứng. Khi kích hoạt, bridge đặt bán kính XY bằng `obstacle.radius_m` và giữ nguyên chiều cao. Mock, cảm biến hình học và evaluator dùng cùng bán kính trong mặt phẳng kho. Trong atomic mode, vật cản đóng các cạnh liên quan đối với yêu cầu mới. Robot đã có quyền dùng cảm biến cục bộ để dừng. Clearance sử dụng đường tròn bao footprint robot bán kính 0,40 m. Simulator còn kiểm tra collision chassis với vật cản.

Estimate không hữu hạn hoặc timestamp không hợp lệ gây `INVALID_LOCALIZATION`. Giao diện có thể giữ estimate hữu hạn gần nhất hoặc vị trí home để hiển thị trạng thái invalid; dữ liệu này không được sử dụng như localization hợp lệ. Atomic mode dừng robot và giữ tài nguyên bị chặn; timed mode chốt lỗi và phanh theo profile.

Lua watchdog kiểm tra tuổi lệnh theo simulation time. Khi mất controller, watchdog dừng chuyển động kinematic tại timestep áp dụng; hành vi này không chứng minh khả năng phanh vật lý.

## 6. Kiểm thử và dữ liệu kết quả

### 6.1. Các lệnh kiểm thử

Phân loại unit/integration, lệnh chạy system test và xuất Python coverage: [docs/TEST_COMMANDS.md](docs/TEST_COMMANDS.md). Công cụ `tools/run_tests.py` lưu riêng bằng chứng từng cấp và hỗ trợ tổng hợp coverage; các lệnh trực tiếp dưới đây không tự đo coverage.

Kiểm thử tự động bằng pytest:

```bash
.venv/bin/python -m pytest -q
```

Chạy suite bằng backend mock với nhiều seed:

```bash
.venv/bin/python tools/run_suite.py --backend mock --seeds 42 43 44
```

Chạy suite bằng CoppeliaSim, với simulator do launcher quản lý:

```bash
.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/run_suite.py --backend coppelia
```

Chạy riêng scenario timed `demo`:

```bash
.venv/bin/python tools/run_suite.py --backend mock --scenarios demo --seeds 42 43 44
```

Các lệnh trên là hướng dẫn thực thi, không phải kết quả kiểm thử hiện tại. Backend mock kiểm tra logic độc lập; kết quả mock không thay thế bằng chứng CoppeliaSim, kiểm tra trình duyệt hoặc phần cứng.

### 6.2. Output và tiêu chí bằng chứng

Mỗi lần chạy ghi dữ liệu vào `results/`, gồm manifest cấu hình/phiên bản, `telemetry.csv`, `events.jsonl`, `tasks.csv` và `metrics.json`.

Suite mặc định tạo report có timestamp. Tham số `--report` cho phép chỉ định đích khác; đường dẫn đã tồn tại bị từ chối trước khi chạy. Cần sử dụng đích mới để bảo toàn bằng chứng lịch sử. Suite trả exit code 0 khi đạt nghiệm thu, 2 khi không đạt.

| Tài liệu hoặc artifact | Phạm vi |
| --- | --- |
| [docs/VALIDATION.md](docs/VALIDATION.md) | Bằng chứng nghiệm thu atomic baseline |
| [docs/PARALLEL_VALIDATION.md](docs/PARALLEL_VALIDATION.md) | Bằng chứng kiểm chứng timed mode |
| [docs/ENGINEERING_REVIEW.md](docs/ENGINEERING_REVIEW.md) | Bằng chứng rà soát engineering rules và các đợt cập nhật được ghi nhận |
| [results/suite_coppelia_final.json](results/suite_coppelia_final.json) | Report lịch sử của baseline |
| [results/source_rules_followup_20261102.json](results/source_rules_followup_20261102.json) | Inventory source của đợt follow-up được ghi nhận |

Các báo cáo chỉ chứng minh trạng thái và phạm vi của lần chạy được ghi nhận; không xác nhận tự động các thay đổi về sau hoặc chế độ điều phối khác.

## 7. Cập nhật scene và model

### 7.1. Cập nhật Lua bridge

Sau khi sửa Lua bridge, cập nhật source được nhúng trong scene đã lưu:

```bash
.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/update_scene.py
```

Công cụ này giữ nguyên hình học, camera và model. Kiểm tra scene sau cập nhật:

```bash
.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/validate_scene.py
```

Validation kiểm tra source bridge được nhúng, configure lặp với số robot 3/10/3, trạng thái idle và watchdog. Chỉnh sửa file Lua riêng không tự cập nhật source trong `.ttt`.

### 7.2. Dựng lại hình học

Sau khi thay đổi cấu hình hình học, dựng lại scene/model tương ứng:

```bash
.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/build_scene.py
```

Thao tác này thay thế các asset được sinh. Cần rà soát các chỉnh sửa GUI có chủ đích trước khi dựng lại. Runner nạp scene trên đĩa; scene phải nhất quán với cấu hình và source bridge.

Model `simulation/models/amr.ttm` được mở qua **File → Load model…**. Fleet controller phụ thuộc naming và graph của scene warehouse; việc nạp model vào scene khác không tự tạo nhiệm vụ hoặc graph điều hướng.

## 8. Xử lý lỗi

| Hiện tượng | Kiểm tra và xử lý |
| --- | --- |
| Không tìm thấy `coppeliaSim.sh` hoặc file không thực thi được | Xác định thư mục cài đặt và quyền thực thi; chạy lại `--reconfigure --configure-only` nếu cần thay cấu hình đã lưu |
| Thiếu cấu hình trong phiên không tương tác | Cung cấp `COPPELIASIM_ROOT`, `--sim-dir` hoặc file cấu hình hợp lệ |
| Port 23000 đang được sử dụng | Sử dụng simulator hiện có theo quy trình hai terminal, hoặc kết thúc phiên cũ nếu không còn sử dụng; launcher không dừng tiến trình khác |
| ZeroMQ timeout | Kiểm tra simulator, addon **Connectivity → ZMQ remote API server** và cổng RPC của controller/simulator |
| Simulation đã chạy trước khi khởi động controller | Chuyển về **Stopped**, chờ dừng hoàn toàn rồi chạy controller |
| Python wrapper thiếu `zmq` hoặc `cbor2` | Kiểm tra dependency trong `.venv`; sử dụng launcher để chọn Python của dự án và sandbox Lua |
| Robot ở trạng thái `WAITING` | Timed mode có thể đang chờ thời điểm khởi hành; atomic mode có thể chờ bundle được giữ đến khi robot khác trở về vị trí đỗ |
| `PLANNING_WAIT` | Kiểm tra horizon lập lịch, xung đột quỹ đạo và tuyến bị robot đang đỗ cản trở |
| `ACC_LIMIT` | Bộ điều khiển đang giảm nhịp do khoảng trống; trạng thái này không đồng nghĩa FAULT |
| `TRACKING_ENVELOPE`, `LOCALIZATION_UNCERTAIN` hoặc FAULT/BLOCKED | Kiểm tra `events.jsonl`, cấu hình và điều kiện testcase; không tăng ngưỡng để bỏ qua lỗi. Sau kiểm tra, kết thúc phiên và khởi chạy lại từ scene ban đầu |
| Hình học mô phỏng không khớp cấu hình | Dựng lại scene/model và kiểm tra asset đã lưu |

## 9. Giới hạn triển khai

Robot sử dụng mô hình **kinematic**, cập nhật pose qua vận tốc và hoạt họa 4 joint theo động học mecanum. Mô hình có chassis, roller, proximity sensor và tag; chưa kiểm chứng torque, ma sát roller, trượt hoặc phanh động lực học.

Footprint robot có kích thước 0.6 × 0.5 m. Giá trị payload không làm thay đổi hình học robot thành xe công nghiệp tải tấn. Trần tốc độ demo là 2 m/s khi không tải và 1.5 m/s khi có tải; chiều dài tuyến, giới hạn gia tốc và ACC có thể làm vận tốc thực thi thấp hơn.

Phạm vi chưa triển khai gồm điều phối phân tán, ROS 2, firmware STM32/ESP32, phần cứng UWB, mô hình RF UWB thực và mecanum động lực học chính xác. Hệ thống chưa chứng minh emergency braking tubes, worst-case communication latency hoặc an toàn vận hành phần cứng. Các nút điều khiển trên dashboard không thay thế chức năng dừng khẩn cấp phần cứng.

## 10. Tài liệu tham chiếu

| Tài liệu | Nội dung |
| --- | --- |
| [algorithm/algorithms.md](algorithm/algorithms.md) | Thuật toán, công thức, đơn vị, hệ tọa độ và đồng hồ |
| [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md) | Phạm vi và quyết định kỹ thuật của atomic baseline |
| [docs/VALIDATION.md](docs/VALIDATION.md) | Kiểm chứng atomic baseline |
| [docs/PARALLEL_VALIDATION.md](docs/PARALLEL_VALIDATION.md) | Kiểm chứng timed coordination |
| [REFERENCE.md](REFERENCE.md) | Tài liệu yêu cầu tham chiếu |
| [ZeroMQ Remote API](https://manual.coppeliarobotics.com/en/zmqRemoteApiOverview.htm) | Tài liệu chính thức CoppeliaSim |
| [Scenes and Models](https://manual.coppeliarobotics.com/en/scenesAndModels.htm) | Tổ chức scene/model trong CoppeliaSim |
