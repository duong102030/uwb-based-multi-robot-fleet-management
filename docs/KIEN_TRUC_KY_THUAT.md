# Kiến trúc kỹ thuật hệ thống điều phối AMR trong kho

**Phạm vi** — Kiến trúc, vận hành, cấu hình, thuật toán, giao diện tích hợp và kiểm chứng của mô phỏng đội robot trong CoppeliaSim.

**Phiên bản khảo sát** — Mã nguồn tại commit `7aef186`. Kết quả thực thi trong tài liệu được ghi nhận ngày 20/11/2026, múi giờ Asia/Ho_Chi_Minh.

## Mục lục

1. [Bài toán và mô hình kho](#1-bài-toán-và-mô-hình-kho)
2. [Kiến trúc và tổ chức mã nguồn](#2-kiến-trúc-và-tổ-chức-mã-nguồn)
3. [Môi trường và quy trình vận hành](#3-môi-trường-và-quy-trình-vận-hành)
4. [Cấu hình và mô hình dữ liệu](#4-cấu-hình-và-mô-hình-dữ-liệu)
5. [Vòng đời thực thi và hợp đồng tích hợp](#5-vòng-đời-thực-thi-và-hợp-đồng-tích-hợp)
6. [Lập tuyến và điều phối giao thông](#6-lập-tuyến-và-điều-phối-giao-thông)
7. [Định vị và điều khiển chuyển động](#7-định-vị-và-điều-khiển-chuyển-động)
8. [Dashboard và truyền thông](#8-dashboard-và-truyền-thông)
9. [Phân tích một lượt demo](#9-phân-tích-một-lượt-demo)
10. [Bằng chứng và kiểm thử](#10-bằng-chứng-và-kiểm-thử)
11. [Quy trình cập nhật và chẩn đoán](#11-quy-trình-cập-nhật-và-chẩn-đoán)
12. [Giới hạn và tài liệu tham chiếu](#12-giới-hạn-và-tài-liệu-tham-chiếu)

## 1. Bài toán và mô hình kho

Hệ thống mô phỏng một bộ điều phối tập trung cho đội AMR (*Autonomous Mobile Robot*). Mỗi nhiệm vụ gồm một hoặc nhiều điểm dừng. Robot khởi hành từ vị trí đỗ, phục vụ tại các điểm theo thứ tự quy định và quay về vị trí đỗ của mình. Bộ điều phối phải phân bổ quyền di chuyển, xử lý đường đi có khả năng xung đột và phát lệnh vận tốc trong khi dữ liệu định vị hoặc thông điệp có thể bị trễ, nhiễu hoặc mất.

Kho có kích thước **18 × 12 m**. Graph gồm **19 nút** (9 nút lưu thông và 10 nút đỗ) và **22 cạnh** trong cấu hình. Scene chứa 10 robot, bốn cụm kệ, năm trạm, hai vùng giao cắt và bốn UWB anchor. `AMR_01` đến `AMR_10` tương ứng với `Home_01` đến `Home_10`. Kịch bản mặc định kích hoạt ba robot đầu tiên. [Cấu hình kho](../config/warehouse.json) · [Ảnh tổng quan scene](warehouse_overview.png)

```text
NW ───────────────── NC (Pickup_B) ────── NE
│                    │                    │
MW (Pickup_A) ─────── MC (X1) ──────────── ME (Drop_A)
│                    │                    │
SW (Station_C) ────── SC (X2) ──────────── SE (Drop_B)
```

Sơ đồ biểu diễn các nút lưu thông, lược bỏ nhánh đỗ. Ví dụ, `Home_01` nối với `MW`. Tất cả cạnh trong cấu hình hiện hành đi được hai chiều. X1 và X2 là các vùng hình vuông cạnh 2 m, lần lượt có tâm tại `(0, 0)` và `(0, −4,5)` m. Thân robot có footprint 0,60 × 0,50 m. Kiểm tra hình học dùng đường tròn bao bán kính 0,40 m.

Ba lớp xử lý bổ sung cho nhau. **Lập tuyến** xác định các nút phải đi qua. **Điều phối** xác định quyền đi theo tài nguyên hoặc quỹ đạo theo thời gian. **Điều khiển** quyết định vận tốc ở từng bước theo mục tiêu, vị trí ước lượng và dữ liệu cảm biến.

**Thuật ngữ dùng trong tài liệu**

| Thuật ngữ | Ý nghĩa trong hệ thống |
| --- | --- |
| Pose, ground truth | Pose gồm vị trí và góc hướng. Ground truth là pose do backend cung cấp, dùng làm mốc khi đánh giá |
| Anchor, tag, range | Anchor là mốc UWB cố định. Tag gắn trên robot. Range là khoảng cách đo giữa tag và một anchor |
| Waypoint, route, trajectory | Waypoint là điểm cần tới. Route là chuỗi nút. Trajectory bổ sung vị trí tham chiếu tại từng thời điểm phase |
| Bundle, token, grant | Bundle là tập tài nguyên xin cấp cùng lúc. Token nhận diện quyền của một lần cấp. Grant thông báo quyền đã cấp |
| Tick, heartbeat, watchdog | Tick là một lần xử lý vòng điều khiển. Heartbeat báo hoạt động của robot. Watchdog kiểm tra độ mới của lệnh tại bridge |
| Clearance, uncertainty | Clearance là khoảng trống tính từ biên thân. Uncertainty là độ bất định gắn với estimate vị trí |
| ACC, jerk, RMSE | ACC giới hạn vận tốc theo khoảng trống. Jerk là đạo hàm gia tốc theo thời gian. RMSE là căn của trung bình bình phương sai số |

## 2. Kiến trúc và tổ chức mã nguồn

### 2.1. Luồng dữ liệu và quyền sở hữu

Sơ đồ mô tả một tick còn trong giới hạn thời lượng. Đường liền biểu diễn thứ tự thực thi trên từng luồng. Đường nét đứt biểu diễn dữ liệu trao đổi giữa HTTP và luồng mô phỏng.

```mermaid
flowchart TB
    read(["Bắt đầu tick"]) --> sense["Đọc snapshot từ adapter"]
    sense --> drain["Áp dụng các lệnh đang chờ"]
    post["Trình duyệt gửi lệnh qua POST"] --> queue["HTTP server xếp lệnh vào hàng đợi"]
    queue -.-> drain
    drain --> fleet["Fleet tính vận tốc cho từng robot"]
    fleet --> publish["Ghi telemetry và công bố snapshot"]
    publish -.-> view["Trình duyệt đọc qua GET /api/state<br/>và cập nhật bản đồ"]
    publish --> done{"Đã hoàn tất mọi nhiệm vụ<br/>trong chế độ tự kết thúc?"}
    done -->|Có| stop(["Kết thúc lượt chạy"])
    done -->|Chưa hoặc đang chạy tương tác| step["Adapter gửi lệnh và tiến một bước"]
    step --> nextTick(["Bắt đầu tick kế tiếp"])
```

Luồng chính trong `main.py` sở hữu trạng thái fleet và quyền tiến mô phỏng. Ở đầu tick, runner kiểm tra thời gian trong snapshot và kết thúc nếu đã đạt `duration_s`. Trong các tick còn lại, `Dashboard.drain()` lấy những lệnh đã có trong hàng đợi trước khi fleet tính vận tốc. Khi dashboard được bật, trình duyệt có thể đọc snapshot đã công bố gần nhất theo chu kỳ riêng. [Vòng lặp mô phỏng](../main.py) · [Hàng đợi và snapshot HTTP](../tools/dashboard.py)

Hai backend sử dụng cùng runner và cùng thuật toán fleet. Mock tích phân pose trong Python và dùng cảm biến hình học lý tưởng. Backend CoppeliaSim thực thi chuyển động trong scene, kết hợp cảm biến hình học với proximity của scene và cung cấp thêm kết quả kiểm tra va chạm native. [Mock adapter](../adapters/mock_adapter.py) · [CoppeliaSim adapter](../adapters/coppeliasim_adapter.py)

### 2.2. Bản đồ mã nguồn

| Thành phần | Trách nhiệm và điểm vào |
| --- | --- |
| [main.py](../main.py) | `run()` đọc cấu hình, tạo backend, chọn lớp fleet, quản lý vòng lặp và cleanup |
| [config/](../config/) | `warehouse.json` mô tả layout. `robots.json` định nghĩa tham số robot. `scenarios/` định nghĩa thí nghiệm. `validation.py` kiểm tra cấu hình hiệu lực |
| [planning/](../planning/) | `Graph` biểu diễn đường đi và tài nguyên. `astar()` tìm tuyến. `TimedReservations` cấp lịch theo quỹ đạo. `wait_cycles()` phát hiện chu trình chờ |
| [fleet/](../fleet/) | `TaskScheduler` giữ hàng đợi. `FleetManager` xử lý atomic với `TrafficManager` và `ReservationTable`. `ParallelFleet` xử lý timed |
| [robot/](../robot/) | `RobotAgent` giữ trạng thái task, tuyến, waypoint và token. `Navigation` và `SafetyController` phục vụ atomic. `motion_profile.py` và `AdaptiveCruise` phục vụ timed. `MecanumController` biểu diễn động học bánh |
| [localization/](../localization/) | `Pose`, nguồn L0, mô hình UWB L1–L3 và kiểm tra hợp lệ của pose, snapshot, lệnh |
| [communication/](../communication/) | `Message` và `Transport` mô phỏng phát, giao, mất và nhân bản thông điệp |
| [adapters/](../adapters/) | Vòng đời backend, snapshot, tích phân hoặc RPC, cảm biến và khoảng trống hình học |
| [simulation/](../simulation/) | Scene `warehouse.ttt`, model `models/amr.ttm` và script `scripts/fleet_bridge.lua` |
| [dashboard/](../dashboard/) | HTML, CSS, JavaScript và bản đồ SVG. HTTP server trong [tools/dashboard.py](../tools/dashboard.py) |
| [tools/](../tools/) | Launcher, dựng và kiểm tra scene, chạy thử nghiệm, ghi telemetry, tạo báo cáo và coverage |
| [tests/](../tests/) và [results/](../results/) | Kiểm thử theo lớp và kết quả từng lượt, gồm bằng chứng ngắn gọn theo dõi trong Git |

Các đoạn mã ở mục 6–10 được trích từ thân hàm và sử dụng biến cục bộ trong hàm tương ứng. Mỗi ví dụ ghi đầu vào và giá trị trả về hoặc thay đổi trạng thái mong đợi. Các liên kết dòng trỏ đến phiên bản mã nguồn khảo sát.

Đường đọc từ nhiệm vụ đến tác động trong scene đi qua `main.run()` → `FleetManager.tick()` hoặc `ParallelFleet.tick()` → `RobotAgent.assign()` → `astar()` → adapter `step()` → Lua `sysCall_actuation()`. Trong timed mode, nhánh lập lịch đi qua `ParallelFleet._assign()` và `TimedReservations.search()` trước khi tracker tạo lệnh.

## 3. Môi trường và quy trình vận hành

### 3.1. Môi trường

Môi trường mục tiêu là Ubuntu 24.04, Python 3.12, Bash và CoppeliaSim Edu 4.10.0 rev0. Các gói runtime được pin trong `requirements.txt`, gồm ZeroMQ remote API client, `pyzmq`, `cbor2` và `numpy`. `requirements-dev.txt` mở rộng danh sách với `pytest` và `coverage`. `setup.sh` tạo `.venv` và cài các gói Python. CoppeliaSim được giải nén và cài riêng. [Yêu cầu môi trường](../README.md#1-yêu-cầu-môi-trường) · [Script cài đặt](../setup.sh)

```bash
cd /home/rsc/Documents/Work_for_self/coppeliarobotics_simulation
./setup.sh
.venv/bin/python tools/with_sim.py --configure-only
```

Launcher chọn thư mục simulator theo thứ tự `--sim-dir` → `COPPELIASIM_ROOT` → `.local/coppeliasim.json` → nhập tương tác. Thư mục hợp lệ chứa `coppeliaSim.sh` có quyền thực thi. `--reconfigure --configure-only` yêu cầu nhập và lưu lại đường dẫn. Cấu hình cục bộ được Git bỏ qua. [Trình khởi chạy](../tools/with_sim.py)

### 3.2. Chế độ vận hành

| Mục đích | Lệnh từ thư mục gốc | Đặc điểm |
| --- | --- | --- |
| Kiểm tra một robot bằng mock | `.venv/bin/python main.py --backend mock --scenario tc01_single` | Có log đầy đủ. Không cần mở CoppeliaSim |
| Chạy demo có GUI | `./run_demo.sh` | Chạy `demo` với timed, L2 và ba robot. Dashboard ở `127.0.0.1:8080` |
| Giao nhiệm vụ trực tiếp | `./run_demo.sh interactive` | Chạy timed với hàng đợi ban đầu rỗng. Giới hạn 3600 s simulation theo scenario |
| Quan sát bằng hai terminal | Terminal 1: `./open_project.sh`. Terminal 2: `.venv/bin/python main.py --backend coppelia --scenario demo --realtime --dashboard 8080` | Vòng đời GUI tách khỏi controller. Simulation phải ở trạng thái **Stopped** trước khi chạy lệnh thứ hai |

`run_demo.sh` gọi `tools/with_sim.py` để mở simulator, đợi RPC sẵn sàng rồi chạy `main.py`. Launcher thu hồi nhóm tiến trình simulator do nó tạo. `open_project.sh` chỉ mở GUI và scene. Hoạt động lập tuyến và phát lệnh bắt đầu từ controller Python. Runner tải lại scene đã lưu từ đĩa, bật stepping, khởi động mô phỏng và dừng khi kết thúc.

| Tham số runner | Ý nghĩa |
| --- | --- |
| `--backend coppelia` hoặc `mock` | Chọn backend. Mặc định là `coppelia` |
| `--scenario` | Tên JSON trong `config/scenarios/` hoặc đường dẫn file hiện hữu |
| `--seed`, `--duration` | Ghi đè seed và giới hạn thời lượng theo giây simulation |
| `--port`, `--dashboard` | Cổng RPC mặc định 23000. Dashboard tắt khi tham số bằng 0, launcher demo bật ở 8080 |
| `--realtime`, `--render` | `--realtime` tạo khoảng chờ theo timestep và bật viewport CoppeliaSim. `--render` bật viewport trong chế độ chạy không thêm khoảng chờ |
| `--output` | Chỉ định thư mục kết quả mới. Mặc định dùng thư mục có timestamp trong `results/` |

## 4. Cấu hình và mô hình dữ liệu

### 4.1. Nguồn cấu hình

| Nguồn | Nhóm thông tin |
| --- | --- |
| [warehouse.json](../config/warehouse.json) | `size`, `nodes`, `edges`, `stations`, `zones`, `racks`, `anchors`, `homes` |
| [robots.json](../config/robots.json) | Footprint, bán kính bao, tag height, timestep, các timeout, vận tốc, gia tốc, thông số mecanum, profile tải/phanh và tham số timed |
| [scenarios/](../config/scenarios/) | `name`, `robots`, `seed`, `duration_s`, `coordination`, `tasks`, `service_s`, `localization`, `transport` và điều kiện thí nghiệm bổ sung |

Cấu hình robot hiệu lực được tạo bằng cách cập nhật `robots.json` với `scenario.robot_overrides` ở cấp khóa trên cùng. Nếu ghi đè `motion`, scenario phải khai báo đầy đủ các trường bắt buộc trong object đó. `--seed` và `--duration` áp dụng lên scenario trước khi kiểm tra. Bước tiền kiểm từ chối giá trị số không hữu hạn, cấu hình tham chiếu sai, cạnh không hợp lệ, anchor suy biến, tải vượt giới hạn và tuyến đi–về không khả thi. Nó chạy trước khi khởi tạo adapter và thư mục kết quả. [Kiểm tra cấu hình](../config/validation.py)

### 4.2. Nhiệm vụ và kịch bản

Ví dụ sau là nhiệm vụ `T01` của scenario `demo`.

```json
{
  "id": "T01",
  "robot": "AMR_01",
  "stops": ["Pickup_A", "Drop_A"],
  "payload_kg": 1000.0
}
```

`id` phải duy nhất trong lượt chạy. `stops` có từ 1 đến 12 phần tử. Scenario tĩnh có thể khai báo tên trạm hoặc ID nút. Nếu thiếu `robot`, scheduler có thể giao nhiệm vụ cho một robot đủ điều kiện, theo thứ tự duyệt hiện hành. Giao việc qua HTTP yêu cầu robot cụ thể và tên trạm. Giới hạn tải trong cấu hình mặc định là 0–1500 kg. Trạm trả về home được agent tự bổ sung khi lập tuyến. [TaskScheduler](../fleet/task_scheduler.py) · [RobotAgent](../robot/robot_agent.py) · [ParallelFleet.submit](../fleet/parallel_fleet.py)

| Kịch bản | Chế độ | Mục đích |
| --- | --- | --- |
| [demo](../config/scenarios/demo.json) | Timed, L2 | Ba nhiệm vụ với tải 1000, 600 và 0 kg |
| [interactive](../config/scenarios/interactive.json) | Timed, L2 | Nhận nhiệm vụ và pause/resume qua dashboard |
| [demo_legacy](../config/scenarios/demo_legacy.json) | Atomic, L0 | Ba tuyến tương ứng với demo, theo cấu hình baseline |
| `tc01_single`, `tc02_x1`, `tc03_fifo`, `tc04_head_on` | Atomic | Một robot, giao lộ, thứ tự chờ, hai chiều trên cùng cạnh |
| `tc05_obstacle`, `tc10_exit_blocked` | Atomic | Dừng khi có vật cản, giữ yêu cầu chờ khi tuyến có cạnh bị đóng |
| `tc06_uwb_l1/l2/l3`, `tc06_uwb_bad` | Atomic | Các mô hình UWB và phản ứng khi dữ liệu định vị suy giảm |
| `tc07_transport`, `tc08_heartbeat` | Atomic | Trễ/mất/trùng thông điệp và mất heartbeat |
| `tc12_aging`, `fleet10` | Atomic | Tải hàng đợi hữu hạn và quy mô 10 robot |

`expected_fault` chọn tiêu chí nghiệm thu lỗi dự kiến. `obstacle` xác định vật cản và khoảng thời gian hoạt động. `heartbeat_fault` xác định robot và vùng dùng để kích hoạt mất heartbeat trong kịch bản thử lỗi. `edge_speed_mps` thay giới hạn tốc độ cạnh khi timed planner dựng quỹ đạo, đồng thời vẫn chịu trần của profile robot. [Thư mục scenario](../config/scenarios/)

## 5. Vòng đời thực thi và hợp đồng tích hợp

### 5.1. Trình tự thực thi

1. Runner đọc và kiểm tra cấu hình, tạo graph và chọn adapter. `coordination: timed` chọn `ParallelFleet`. Giá trị mặc định là atomic.
2. Với backend CoppeliaSim, adapter kết nối localhost, kiểm tra simulator đã dừng, nạp `warehouse.ttt`, đối chiếu cấu hình kho đã nhúng và gọi RPC `configure`. Runner tạo logger, fleet và HTTP server nếu được bật, sau đó bắt đầu simulation.
3. Ở mỗi tick, runner đọc và kiểm tra thời gian, pose, ID robot. Nếu đã tới giới hạn thời lượng, vòng lặp kết thúc. Nếu tiếp tục, runner cập nhật vật cản theo scenario và áp dụng lệnh đang chờ từ dashboard.
4. Controller cập nhật định vị, nhận hoặc cấp quyền và tính batch vận tốc. Runner kiểm tra tính hữu hạn của lệnh, ghi đánh giá theo snapshot hiện tại và công bố trạng thái dashboard.
5. Nếu chưa kết thúc, adapter áp dụng batch và tiến đúng một bước. Với scenario tương tác, vòng lặp tiếp tục sau khi hàng đợi và robot đã hoàn thành các nhiệm vụ hiện có.
6. Khi kết thúc hoặc gặp lỗi, runner dừng adapter, hoàn tất hoặc đóng bằng chứng, rồi đóng HTTP server. Mã thoát 0 biểu thị lượt được chấp nhận, 2 biểu thị lượt hoàn tất nhưng không đạt tiêu chí. Lỗi vận hành được phát lại sau cleanup. [Luồng runner](../main.py)

### 5.2. Thời gian và hệ tọa độ

| Đồng hồ | Hợp đồng sử dụng |
| --- | --- |
| **Simulation time** | Tăng theo timestep, mặc định 0,05 s mỗi bước. Dùng cho timestamp đo/nhận, heartbeat, watchdog, chèn vật cản và thời lượng nhiệm vụ |
| **Phase time** | Đồng hồ ảo chung của timed mode. Dùng cho lịch khởi hành, vị trí tham chiếu và thời gian phục vụ trong quỹ đạo |
| **Wall-clock time** | Dùng cho timeout I/O, thời gian chờ launcher và pacing `--realtime` |

Pose và lệnh vận tốc sử dụng hệ tọa độ kho. Pose có dạng `[x_m, y_m, yaw_rad]`, lệnh có dạng `[vx_mps, vy_mps, yaw_rate_radps]`. Lua sử dụng mảng bắt đầu từ chỉ số 1. Python đọc mảng theo chỉ số từ 0. Dashboard đổi dấu Y khi vẽ SVG để hướng Y dương trong kho đi lên trên màn hình. [Quy ước thuật toán](../algorithm/algorithms.md#02-quy-ước-toán-học-và-hệ-tọa-độ) · [SVG dashboard](../dashboard/app.js)

### 5.3. Hợp đồng Python–Lua

| RPC | Chiều trao đổi và tác dụng |
| --- | --- |
| `configure(count, config)` | Python truyền số robot và cấu hình hiệu lực. Bridge đặt timestep, cập nhật hiển thị robot và dấu vị trí ước lượng, liên kết cảm biến và tạo collection va chạm |
| `snapshot()` | Bridge trả `time`, pose world theo robot, bốn khoảng cách proximity theo thứ tự cảm biến và danh sách cặp va chạm native |
| `apply(commands, status, zones, estimates)` | Bridge kiểm tra lệnh hữu hạn, thay batch vận tốc, ghi timestamp nhận và cập nhật hiển thị. Lệnh được thực thi ở bước simulator tiếp theo |
| `obstacle(spec)` | Bridge đặt vật cản hiện có vào scene hoặc ẩn nó khi spec rỗng |

Cặp `apply()` → `sim.step()` chạy một lần cho mỗi batch do runner phát. Bridge đặt vận tốc bằng 0 khi lệnh bị thiếu hoặc quá tuổi `command_timeout_s`, mặc định 0,30 s simulation. Lệnh và timestamp được làm mới khi cấu hình hoặc bắt đầu simulation. Việc dọn collection, drawing và panel thuộc vòng đời bridge. [Source FleetBridge](../simulation/scripts/fleet_bridge.lua)

## 6. Lập tuyến và điều phối giao thông

### 6.1. A* và vòng đời nhiệm vụ

Với nút đang xét, A* chọn ứng viên theo `f(n) = g(n) + h(n)`. `g(n)` là chiều dài đã đi theo các cạnh. `h(n)` là khoảng cách Euclid từ nút hiện tại đến đích. Sự phụ thuộc vào tọa độ và cạnh giữ module lập tuyến độc lập với simulator. Giới hạn tốc độ cạnh đi vào controller hoặc quỹ đạo ở tầng sau.

`RobotAgent.assign()` phân giải tên trạm, gọi A* cho từng cặp điểm liên tiếp, ghi vị trí phải phục vụ trong tuyến và nối từ điểm dừng cuối về home. `TaskScheduler.take()` cấp nhiệm vụ cũ nhất phù hợp với robot đang xét. Mỗi agent giữ một nhiệm vụ đang thực hiện. Các nhiệm vụ còn lại nằm trong hàng đợi. [A*](../planning/astar.py) · [Graph](../planning/graph.py) · [RobotAgent.assign](../robot/robot_agent.py)

**Chọn nhiệm vụ đủ điều kiện** · [fleet/task_scheduler.py, dòng 36–41](../fleet/task_scheduler.py#L36)

- **Đầu vào.** Hàng đợi có T01 cho AMR_01, tiếp đến T02 cho AMR_02. AMR_02 gọi take().
- **Đầu ra mong đợi.** Trả T02 và xóa T02 khỏi hàng đợi. T01 tiếp tục chờ.

```python
for task in list(self.queue):
    if task.get('robot', robot) == robot:
        self.queue.remove(task)
        return task

return None
```

**A\* và cập nhật chi phí đường đi** · [planning/astar.py, dòng 45–57](../planning/astar.py#L45)

- **Đầu vào.** Graph kho, điểm đầu MW, đích Drop_A, tập nút cấm rỗng.
- **Đầu ra mong đợi.** Danh sách [MW, MC, ME], chiều dài 14 m. Nếu đích mất kết nối, hàm phát sinh ValueError.

```python
for next_node_id, (edge_length_m, _) in graph.adj[node_id].items():
    if next_node_id in blocked:
        continue

    next_cost_m = route_cost_m + edge_length_m

    if next_cost_m < costs.get(next_node_id, float('inf')):
        costs[next_node_id] = next_cost_m
        parents[next_node_id] = node_id
        heapq.heappush(
            frontier,
            (next_cost_m + graph.distance(next_node_id, goal), next_cost_m, next_node_id),
        )
```

**Nối các chặng và đánh dấu điểm phục vụ** · [robot/robot_agent.py, dòng 65–77](../robot/robot_agent.py#L65)

- **Đầu vào.** Home_01, các điểm Pickup_A và Drop_A của T01.
- **Đầu ra mong đợi.** Route [Home_01, MW, MC, ME, MC, MW, Home_01]. Chỉ số phục vụ là 1 và 3, theo vị trí xuất hiện trong route.

```python
route = [self.status.home]
services = {}

for stop in task['stops']:
    route_part = astar(self.graph, route[-1], stop)
    route.extend(route_part[1:])
    services[len(route) - 1] = True

# Reserve the return path as part of the atomic bundle, not only the outbound delivery.
route.extend(astar(self.graph, route[-1], self.status.home)[1:])
self.task = task
self.route = route
self.services = services
```

### 6.2. Atomic reservation

1. `Graph.resources()` tạo bundle gồm node không phải parking, cạnh chuẩn hóa theo cặp đầu mút và vùng X1/X2 nằm trên tuyến. Một cạnh đi và về chỉ tạo một khóa tài nguyên.
2. Agent phát `RESERVE_REQUEST`. `TrafficManager` xét yêu cầu theo thời điểm nhận rồi theo ID robot khi trùng thời điểm. Yêu cầu cũ giữ ưu tiên trên tài nguyên giao nhau. Các bundle rời nhau có thể được cấp đồng thời.
3. Bundle được cấp nguyên tử khi mọi tài nguyên hợp lệ và khả dụng. Agent nhận `RESERVE_GRANT` cùng token. Cấp trọn bộ loại bỏ cơ chế giữ một phần tuyến rồi chờ phần còn lại. Chu trình trong đồ thị chờ được ghi để chẩn đoán.
4. Robot bám waypoint. Khi phần thân được mở rộng theo độ bất định giao với vùng, trạng thái có thể chuyển `RESERVED` → `OCCUPIED`. Sau `EXIT`, vùng trở lại `RESERVED` và tiếp tục thuộc bundle.
5. Khi robot về home, fleet kiểm tra pose hợp lệ và đủ mới, sai lệch đến home trong dung sai và thân robot đã ra khỏi các nút dùng chung. `RELEASE` cần đúng token hiện hành. Chỉ sau khi release thành công, task mới được ghi hoàn thành.
6. Khi heartbeat của chủ bundle quá hạn, `TrafficManager` khóa bundle ở `BLOCKED`. Một vật cản đang hoạt động có thể khiến yêu cầu mới bị chờ do cạnh đóng. Robot đã được cấp quyền dùng kiểm tra dừng cục bộ.

Ở chế độ này, thời gian phục vụ tính theo simulation time. Quá trình đưa lệnh về 0 giữ nguyên quyền tài nguyên hiện hành. [TrafficManager](../fleet/traffic_manager.py) · [ReservationTable](../fleet/reservation_table.py) · [Cơ chế atomic](IMPLEMENTATION.md)

**Tạo khóa tài nguyên** · [planning/graph.py, dòng 119–126](../planning/graph.py#L119)

- **Đầu vào.** Tuyến hai nút MW → MC hoặc MC → MW.
- **Đầu ra mong đợi.** Cả hai tạo cùng khóa edge:MC:MW, các khóa node:MW, node:MC và zone:X1.

```python
result = {f'node:{node_id}' for node_id in route if self.nodes[node_id].type != 'parking'}
result.update(('edge:' + ':'.join(sorted((a, b))) for a, b in zip(route, route[1:])))
result.update(
    'zone:' + zone_id
    for (zone_id, zone_config) in self.zones.items()
    if zone_config['node'] in route
)
return frozenset(result)
```

**Cấp nguyên tử** · [fleet/reservation_table.py, dòng 41–50](../fleet/reservation_table.py#L41)

- **Đầu vào.** Bảng mới, AMR_01 xin {zone:X1}, sau đó AMR_02 xin {zone:X1, zone:X2}.
- **Đầu ra mong đợi.** Lần đầu trả token AMR_01:1. Lần sau trả None và X2 vẫn rảnh.

```python
if any(resource in self.resources for resource in resources):
    return None

self.generation += 1
token = f'{robot}:{self.generation}'

for resource in resources:
    self.resources[resource] = Reservation(robot, token)

return token
```

**Ưu tiên FIFO khi giao nhau** · [fleet/traffic_manager.py, dòng 87–97](../fleet/traffic_manager.py#L87)

- **Đầu vào.** Hai yêu cầu cùng cần X1. Yêu cầu cũ đang chờ một tài nguyên khác.
- **Đầu ra mong đợi.** Yêu cầu mới tiếp tục chờ với lý do OLDER_REQUEST khi phần tài nguyên giao nhau đã được ghi vào earlier_resources.

```python
for robot, (request_id, resources, requested_sim_s) in sorted(list(self.pending.items()), key=lambda p: (p[1][2], p[0])):
    self.max_wait = max(self.max_wait, now - requested_sim_s)

    if resources & (earlier_resources | self.disabled):
        self.notify_wait(
            robot,
            request_id,
            'CLOSED_EXIT' if resources & self.disabled else 'OLDER_REQUEST',
        )
        earlier_resources.update(resources)
        continue
```

**Giải phóng theo token và clearance** · [fleet/reservation_table.py, dòng 90–103](../fleet/reservation_table.py#L90)

- **Đầu vào.** Robot có bundle đang RESERVED. Gọi release với token cũ hoặc clear=False.
- **Đầu ra mong đợi.** Trả False, giữ quyền. Với token hiện hành và clear=True, trả True và xóa các khóa phù hợp.

```python
owned_resources = [resource for resource, reservation in self.resources.items()
                   if (reservation.owner, reservation.token) == (robot, token)]

if (
    not owned_resources
    or not clear
    or any((self.resources[resource].state == 'BLOCKED' for resource in owned_resources))
):
    return False

for resource in owned_resources:
    del self.resources[resource]

return True
```

**Phát hiện chu trình chờ bằng DFS** · [planning/conflict_detector.py, dòng 20–29](../planning/conflict_detector.py#L20)

- **Đầu vào.** Đồ thị chờ A → B, B → A. Mỗi cạnh chỉ robot đang giữ tài nguyên cần dùng.
- **Đầu ra mong đợi.** Trả [(A, B)] với ID là chuỗi. Chu trình được chuẩn hóa theo phép quay để hai điểm xuất phát chỉ sinh một kết quả.

```python
if node_id in path:
    cycle = path[path.index(node_id):]
    found_cycles.add(
        min((tuple(cycle[index:] + cycle[:index]) for index in range(len(cycle)))),
    )
    return

for next_node_id in wait_for.get(node_id, ()):
    visit(next_node_id, path + [node_id])
```

**Đóng cạnh có vật cản** · [fleet/fleet_manager.py, dòng 310–317](../fleet/fleet_manager.py#L310)

- **Đầu vào.** Vật cản đang hoạt động có tâm nằm trên đoạn MW–MC, bán kính dương.
- **Đầu ra mong đợi.** Cạnh edge:MC:MW được thêm vào tập disabled trước khi xét yêu cầu. Các bundle mới chứa cạnh này phải chờ.

```python
if (
    math.hypot(
        obstacle['x'] - (source_node.x + projection_fraction * edge_dx_m),
        obstacle['y'] - (source_node.y + projection_fraction * edge_dy_m),
    )
    < self.c['radius_m'] + obstacle['radius_m'] + self.c['safety_margin_m']
):
    self.traffic.disabled.add('edge:' + ':'.join(sorted((edge['from'], edge['to']))))
```

**Giữ khóa khi mất heartbeat** · [fleet/traffic_manager.py, dòng 74–81](../fleet/traffic_manager.py#L74)

- **Đầu vào.** Chủ bundle có heartbeat cuối lúc 2,0 s, timeout 0,7 s, cập nhật ở 2,8 s.
- **Đầu ra mong đợi.** Các khóa của robot chuyển BLOCKED. Fleet nhận sự kiện HEARTBEAT_TIMEOUT.

```python
for robot in list(self.active):
    if now - self.last_heartbeat.get(robot, now) > self.timeout:
        if any(
            reservation.owner == robot and reservation.state != 'BLOCKED'
            for reservation in self.table.resources.values()
        ):
            self.table.block(robot)
            self.emit('HEARTBEAT_TIMEOUT', robot)
```

**Xác định ENTER và EXIT** · [fleet/fleet_manager.py, dòng 379–389](../fleet/fleet_manager.py#L379)

- **Đầu vào.** X1 có tâm (0, 0), half_size 1 m, bán kính 0,4 m, uncertainty 0,02 m. Robot có quyền đang tiếp cận từ x = 1,41 m, y = 0.
- **Đầu ra mong đợi.** inside=True vì 1,41 < 1,42. Lần đầu vào vùng với token này ghi ENTER. Khi rời vùng, reservation chuyển về RESERVED.

```python
margin = self.c['radius_m'] + robot_pose.uncertainty_m
inside = (
    abs(robot_pose.x - v['x']) < v['half_size'] + margin
    and abs(robot_pose.y - v['y']) < v['half_size'] + margin
)
key = (robot_id, zone_id, agent.token)

if inside and key not in self.entered:
    if self.traffic.table.enter(robot_id, agent.token, 'zone:' + zone_id):
        self.entered.add(key)
        self.log.event(now, 'ENTER', robot_id, resource='zone:' + zone_id, token=agent.token)
```

**Kiểm tra vị trí trước RELEASE** · [fleet/fleet_manager.py, dòng 138–152](../fleet/fleet_manager.py#L138)

- **Đầu vào.** Robot dừng đúng Home_01 với pose L0 mới. Nút MW cách 1,1 m, bán kính bao và margin tổng cộng 0,58 m.
- **Đầu ra mong đợi.** clear_to_release trả True vì mọi nút lưu thông đều ngoài biên. Pose quá tuổi khiến hàm trả False ngay cả khi tọa độ vẫn ở home.

```python
if not robot_pose.valid or self.now - robot_pose.measured_s > self.c['localization_timeout_s']:
    return False
if (
    math.hypot(robot_pose.x - home_node.x, robot_pose.y - home_node.y)
    > self.c['arrival_tolerance_m'] + robot_pose.uncertainty_m
):
    return False

clearance_margin_m = self.c['radius_m'] + self.c['safety_margin_m'] + robot_pose.uncertainty_m

return all(
    math.hypot(robot_pose.x - node.x, robot_pose.y - node.y) > clearance_margin_m
    for node in self.graph.nodes.values()
    if node.type != 'parking'
)
```

### 6.3. Timed trajectory reservation

**Dựng quỹ đạo.** Một đoạn di chuyển giữa hai nút dùng nội suy bậc năm với tiến độ chuẩn hóa `u = (phase − phase_start) / T`, chặn trong đoạn từ 0 đến 1.

```text
s(u) = 10u³ − 15u⁴ + 6u⁵
p(u) = p_start + (p_end − p_start) × s(u)
```

Vận tốc và gia tốc tham chiếu tại hai đầu đoạn bằng 0. Với chiều dài đoạn `D`, các giới hạn tốc độ `v`, gia tốc `a` và jerk `j`, mã nguồn lấy thời lượng lớn nhất trong ba ràng buộc `1,875 × D/v`, `sqrt((10/sqrt(3)) × D/(0,5 × a))` và `cbrt(60 × D/(0,5 × j))`. Hệ số 0,5 dành biên cho gia tốc và jerk của quỹ đạo tham chiếu. Lịch chèn một khoảng đứng yên tại mỗi nút phục vụ đã đánh dấu. Ngoài khoảng thực hiện hành trình, vị trí tham chiếu nằm tại home. [Trajectory](../planning/timed_trajectory.py)

**Tìm khe khởi hành.** Planner thử thời điểm khởi hành theo bước 0,5 s phase trong horizon cấu hình, mặc định 900 s phase. Với từng ứng viên, nó lấy mẫu trên lưới thời gian chung, với bước tối đa 0,1 s phase theo cấu hình mặc định. Robot chưa có kế hoạch được coi là đứng tại home. Với hai quỹ đạo đã lấy mẫu, thuật toán tìm điểm tiếp cận gần nhất trên mỗi đoạn chuyển động tương đối tuyến tính giữa hai mẫu. Ngưỡng kiểm tra gồm hai bán kính đã nới rộng bằng `tracking_envelope_m` và phần bù nội suy. Kiểm tra giữa các mẫu giúp bắt được trường hợp hai robot cắt nhau trong khoảng giữa hai mốc lấy mẫu. [Kiểm tra xung đột](../planning/timed_trajectory.py) · [Đặc tả swept discs](../algorithm/algorithms.md#52-kiểm-tra-swept-discs)

**Chia công việc theo tick.** Bộ tìm kiếm trả quyền cho runner sau mỗi ứng viên xung đột. Mỗi robot có ngân sách mặc định 4 ứng viên bị loại mỗi tick. `PLANNING` biểu thị công việc còn tiếp diễn. `PLANNING_WAIT` biểu thị lần tìm hiện hành không tìm được lịch khả thi, chẳng hạn do tuyến bị robot đang đỗ chặn. Lượt tìm được bắt đầu lại nếu tập plan thay đổi hoặc mốc xuất phát yêu cầu đã quá hạn. Khi commit, controller ghi `TIMED_GRANT` và truyền `TRAJECTORY_GRANT`. Robot bắt đầu bám lịch khi nhận grant đúng task/token và tới phase được phép đi. [ParallelFleet._assign](../fleet/parallel_fleet.py)

**Tiến lịch chung.** Bộ điều khiển cập nhật `phase_next = phase + scale × dt`, với `scale` trong khoảng 0–1. ACC, pause, chờ grant hoặc tìm lịch có thể làm giảm `scale`. Sự thay đổi nhịp thường bị chặn bởi `phase_slew_per_s`. Khi lỗi toàn đội được chốt, phase về trạng thái đứng yên ngay và lệnh vận tốc giảm theo profile phanh khẩn cấp. Task hoàn thành khi phase đã hết quỹ đạo, robot ở gần home và độ lớn vận tốc lệnh dưới 0,03 m/s. Việc phục vụ trong timed mode được định thời bằng phase. [Phase clock và điều khiển](../fleet/parallel_fleet.py)

**Nội suy một đoạn quintic** · [planning/timed_trajectory.py, dòng 42–45](../planning/timed_trajectory.py#L42)

- **Đầu vào.** Đoạn từ (0, 0) tới (4, 0) m, bắt đầu ở phase 0 s, kết thúc ở 8 s.
- **Đầu ra mong đợi.** Tại phase 4 s, u = 0,5 và vị trí tham chiếu là (2, 0) m.

```python
u = max(0.0, min(1.0, (t - self.start) / (self.end - self.start)))
s = 10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5

return tuple((x + (y - x) * s for x, y in zip(self.a, self.b)))
```

**Chọn thời lượng khả thi** · [planning/timed_trajectory.py, dòng 83–95](../planning/timed_trajectory.py#L83)

- **Đầu vào.** Độ dài D, trần tốc độ cạnh sau khi xét tải, gia tốc và jerk dương của profile.
- **Đầu ra mong đợi.** Thời lượng T tính bằng giây phase thỏa cả ba cận. Riêng cạnh 4 m với trần 1 m/s đã yêu cầu T ≥ 7,5 s từ cận vận tốc.

```python
duration = max(
    QUINTIC_PEAK_SPEED_FACTOR * distance / v,
    math.sqrt(
        (
            QUINTIC_PEAK_ACCELERATION_FACTOR * distance
            / (PROFILE_LIMIT_FRACTION * limits['acceleration'])
        ),
    ),
    (
        (QUINTIC_PEAK_JERK_FACTOR * distance / (PROFILE_LIMIT_FRACTION * limits['jerk']))
        ** (1 / 3)
    ),
)
```

**Khoảng cách nhỏ nhất giữa hai mẫu** · [planning/timed_trajectory.py, dòng 155–163](../planning/timed_trajectory.py#L155)

- **Đầu vào.** Hai đường tâm trên cùng khoảng thời gian, lần lượt (−1,0) → (1,0) và (0,−1) → (0,1), đơn vị m.
- **Đầu ra mong đợi.** swept_minimum trả 0 m vì hai tâm trùng nhau tại giữa khoảng.

```python
r = a - b
delta = np.diff(r, axis=0)
fraction = np.clip(
    -np.sum(r[:-1] * delta, axis=1) / np.maximum(np.sum(delta * delta, axis=1), 1e-15),
    0,
    1,
)

return float(np.min(np.linalg.norm(r[:-1] + fraction[:, None] * delta, axis=1)))
```

**Tìm và chấp nhận lịch** · [planning/timed_trajectory.py, dòng 263–282](../planning/timed_trajectory.py#L263)

- **Đầu vào.** Một quỹ đạo ứng viên và các plan hiện hành trên cùng lưới phase.
- **Đầu ra mong đợi.** Trả plan đầu tiên đủ clearance. Với xung đột, generator yield để controller tiếp tục thử khe khác ở lần gọi sau.

```python
for other, home in self.homes.items():
    if other == robot:
        continue

    existing = self.plans.get(other)
    points = existing.samples(times) if existing else np.tile(home, (len(times), 1))
    # Inflate separation for curvature between samples in addition to the tracking
    # envelope.
    chord_error = self.config['acceleration_mps2'] * self.sample_s ** 2 / 4

    if swept_minimum(candidate, points) < 2 * self.radius + chord_error:
        conflict = True
        break

if not conflict:
    return plan

# Return control after a rejected candidate so the simulation thread can enforce its
# work budget.
yield None
```

**Thay đổi nhịp phase** · [fleet/parallel_fleet.py, dòng 473–482](../fleet/parallel_fleet.py#L473)

- **Đầu vào.** scale hiện tại 0,5, mục tiêu 0, dt = 0,05 s, slew = 0,15/s, không có FAULT.
- **Đầu ra mong đợi.** scale mới 0,4925. Phase tiến thêm 0,024625 s trong tick. Khi fault đã chốt, scale bằng 0.

```python
desired_scale = max(0.0, min(1.0, desired_scale))
slew = self.c.get('phase_slew_per_s', 0.15) * dt
# A common scale preserves the relative schedule; this is not independent ACC.
self.scale += max(-slew, min(slew, desired_scale - self.scale))

if self.fault_reason:
    self.scale = 0.0

next_phase = self.phase + self.scale * dt
commands = {}
```

**Ngân sách tìm kiếm mỗi tick** · [fleet/parallel_fleet.py, dòng 282–287](../fleet/parallel_fleet.py#L282)

- **Đầu vào.** Ngân sách 4, generator gặp 4 ứng viên xung đột liên tiếp trong tick.
- **Đầu ra mong đợi.** Lượt tìm vẫn đang PLANNING. Generator lưu vị trí để tiếp tục ở tick sau nếu phiên bản lịch và thời điểm khởi hành còn phù hợp.

```python
for _ in range(self.c.get('planning_candidates_per_tick', 4)):
    try:
        next(search_state['search'])
    except StopIteration as completed:
        trajectory = completed.value
        break
```

**Xác nhận kết thúc nhiệm vụ timed** · [fleet/parallel_fleet.py, dòng 519–527](../fleet/parallel_fleet.py#L519)

- **Đầu vào.** Phase đã tới cuối lịch, sai lệch home 0,02 m, dung sai 0,12 m, tốc độ lệnh 0,01 m/s.
- **Đầu ra mong đợi.** Gọi finish(), ghi TASK_COMPLETED, xóa trạng thái sẵn sàng của nhiệm vụ vừa hoàn thành.

```python
if (
    self.phase >= plan.end
    and math.dist(predicted, plan.home) < self.c['arrival_tolerance_m']
    and math.hypot(*self.velocities[robot_id]) < 0.03
):
    self.finish(agent)
    agent.status.safety_stop = None
    agent.planned_task = None
    self.ready.discard(robot_id)
```

### 6.4. So sánh chế độ

| Thuộc tính | Atomic | Timed |
| --- | --- | --- |
| Đối tượng cấp quyền | Bundle node, cạnh và vùng cho toàn bộ chuyến | Hành trình với vị trí theo đồng hồ phase chung |
| Điều kiện đồng thời | Bundle rời nhau | Khoảng cách giữa các quỹ đạo đáp ứng ngưỡng theo thời điểm |
| Điều khiển chính | Bám waypoint, giới hạn tốc độ cạnh, dừng cục bộ | Bám quỹ đạo, profile tải/phanh, ACC giảm nhịp cả đội |
| Điều kiện hoàn thành | Về home và release đúng token, đủ clearance | Hết lịch, về gần home và vận tốc đủ thấp |
| Phản ứng lỗi | Robot lỗi dừng, giữ quyền tài nguyên đã block | Chốt lỗi toàn fleet, giữ lịch để chẩn đoán và giảm vận tốc lệnh |
| Dashboard điều khiển | Theo dõi | Theo dõi, giao việc và pause/resume |

## 7. Định vị và điều khiển chuyển động

### 7.1. Mô hình định vị UWB

| Mức | Mô hình đo và ước lượng XY |
| --- | --- |
| **L0** | Dùng ground truth do backend cung cấp |
| **L1** | Cộng nhiễu Gaussian vào X/Y. Độ bất định danh định là ba lần sigma vị trí |
| **L2** | Sinh range 3D có nhiễu đến anchor. Dùng độ cao tag đã biết để khởi tạo nghiệm XY bằng least squares, rồi tinh chỉnh bằng năm bước Gauss–Newton trên residual range |
| **L3** | Dùng mô hình L2, bổ sung NLOS bias lên anchor đầu tiên và outlier ngẫu nhiên theo từng anchor |

Các anchor được lưu dưới dạng XYZ trong hệ kho. Tag có độ cao danh định 0,36 m. Phép giải L2/L3 dùng tối thiểu ba anchor có hình học XY hạng hai. Độ bất định kết hợp ảnh hưởng của hình học anchor, sigma range và residual. Trường `valid` phụ thuộc vào ngưỡng của localizer. Góc yaw lấy từ simulator ở cả bốn mức.

Trong `demo`, chu kỳ tạo phép đo L2 là 0,10 s simulation, trễ giao 0,10 s và sigma range 0,005 m. Mẫu giữ thời điểm đo `measured_s` và thời điểm nhận `received_s`. Tuổi mẫu tính từ thời điểm đo. Trong timed mode, bộ dự đoán tích phân vận tốc lệnh trước đó để cập nhật XY, dùng vận tốc lệnh nhân với tuổi mẫu để bù trễ, rồi kết hợp mẫu mới với dự đoán. Trọng số của mẫu UWB bằng 0,2 khi đã có trạng thái dự đoán. Việc bám tuyến dùng pose đã chọn. Ground truth có vai trò sinh cảm biến, cung cấp phản hồi L0, hiển thị đối chiếu và đánh giá độc lập. [Bộ mô phỏng UWB](../localization/uwb_simulator.py) · [Bộ dự đoán trong timed](../fleet/parallel_fleet.py)

**Phản hồi L0** · [localization/ground_truth.py, dòng 47–47](../localization/ground_truth.py#L47)

- **Đầu vào.** truth = [1, 2, 0], thời gian 3 s.
- **Đầu ra mong đợi.** Pose L0 có XY (1, 2) m, yaw 0 rad, thời điểm đo và nhận cùng bằng 3 s, uncertainty 0 m.

```python
return Pose(*truth, now, now, 'L0', truth_x=truth[0], truth_y=truth[1])
```

**Nhiễu tọa độ L1** · [localization/uwb_simulator.py, dòng 129–132](../localization/uwb_simulator.py#L129)

- **Đầu vào.** Pose (1, 2) m, sigma = 0,03 m.
- **Đầu ra mong đợi.** X và Y là hai tọa độ có nhiễu Gaussian theo seed, uncertainty = 0,09 m.

```python
if mode == 'L1':
    x = truth[0] + self.rng.gauss(0, range_sigma_m)
    y = truth[1] + self.rng.gauss(0, range_sigma_m)
    uncertainty_m = 3 * range_sigma_m
```

**Ước lượng L2 bằng least squares và Gauss–Newton** · [localization/uwb_simulator.py, dòng 84–93](../localization/uwb_simulator.py#L84)

- **Đầu vào.** Bốn range chính xác từ tag tại (0, 0, 0,36) m tới bốn anchor cấu hình, sigma bằng 0.
- **Đầu ra mong đợi.** XY xấp xỉ (0, 0) m và uncertainty xấp xỉ 0 m trong sai số dấu phẩy động.

```python
xy = np.linalg.lstsq(linear_system, rhs, rcond=None)[0]

# Refine the planar solution against measured 3D ranges, without evaluator position
# corrections.
for _ in range(5):
    delta = xy - anchor_positions[:, :2]
    predicted_ranges_m = np.sqrt(np.sum(delta ** 2, axis=1) + (anchor_positions[:, 2] - self.height) ** 2)
    range_jacobian = delta / predicted_ranges_m[:, None]
    position_step_m = np.linalg.lstsq(range_jacobian, np.asarray(ranges) - predicted_ranges_m, rcond=None)[0]
    xy += position_step_m
```

**Bias NLOS và outlier L3** · [localization/uwb_simulator.py, dòng 150–157](../localization/uwb_simulator.py#L150)

- **Đầu vào.** Bật L3, bias 0,04 m, xác suất outlier bằng 0.
- **Đầu ra mong đợi.** Range của anchor chỉ số 0 tăng 0,04 m trước bước giải XY. Các anchor còn lại giữ giá trị sau nhiễu Gaussian.

```python
if mode == 'L3':
    if index == 0:
        range_m += self.c.get('nlos_bias_m', 0)

    if self.rng.random() < self.c.get('outlier_probability', 0):
        range_m += self.c.get('outlier_m', 0)

ranges.append(range_m)
```

**Giao mẫu trễ và dropout** · [localization/uwb_simulator.py, dòng 179–182](../localization/uwb_simulator.py#L179)

- **Đầu vào.** Mẫu đo tại 1,00 s, delay = 0,10 s.
- **Đầu ra mong đợi.** Mẫu tới hạn ở 1,10 s và vẫn mang measured_s = 1,00. Khi mất mẫu, đầu ra giữ mẫu gần nhất đã giao hoặc placeholder invalid trước lần giao đầu.

```python
while self.queue and self.queue[0][0] <= now + 1e-08:
    self.last = heapq.heappop(self.queue)[2]

return self.last or Pose(0, 0, truth[2], 0, now, self.c['mode'], valid=False)
```

**Bù trễ và hiệu chỉnh dự đoán** · [fleet/parallel_fleet.py, dòng 184–189](../fleet/parallel_fleet.py#L184)

- **Đầu vào.** Estimate mới L2 có x = 1 m, tuổi 0,1 s, vx = 1 m/s, x dự đoán trước hiệu chỉnh bằng 1 m.
- **Đầu ra mong đợi.** Tọa độ đo sau bù trễ là 1,1 m. Với gain 0,2, x sau hiệu chỉnh bằng 1,02 m.

```python
if pose.valid and self.seen.get(robot_id) != pose.measured_s:
    measurement_age_s = max(0.0, now - pose.measured_s)
    measured = (pose.x + vx * measurement_age_s, pose.y + vy * measurement_age_s)
    gain = 1.0 if pose.source == 'L0' or previous_xy is None else MEASUREMENT_BLEND_GAIN
    predicted = tuple((predicted[i] + gain * (measured[i] - predicted[i]) for i in range(2)))
    self.seen[robot_id] = pose.measured_s
```

**Ước lượng độ bất định của phép giải range** · [localization/uwb_simulator.py, dòng 95–107](../localization/uwb_simulator.py#L95)

- **Đầu vào.** Jacobian tại nghiệm XY, sigma range và residual giữa khoảng cách đo với dự đoán.
- **Đầu ra mong đợi.** Trả bộ (x_m, y_m, uncertainty_m). Thành phần hình học khuếch đại sigma khi các hướng đo kém độc lập, residual lớn làm tăng uncertainty.

```python
residual = float(np.sqrt(np.mean((predicted_ranges_m - np.asarray(ranges)) ** 2)))
range_sigma_m = self.c.get('sigma_m', 0.03)
uncertainty_m = (
    float(
        (
            3 * range_sigma_m
            * np.sqrt(np.trace(np.linalg.pinv(range_jacobian.T @ range_jacobian)))
        ),
    )
    + residual
)

return (float(xy[0]), float(xy[1]), uncertainty_m)
```

### 7.2. Profile tải trọng và ACC

Khối lượng hiệu lực của robot là khối lượng rỗng 250 kg cộng tải khai báo. Giới hạn gia tốc lấy giá trị nhỏ nhất từ giới hạn cấu hình, lực kéo chia khối lượng và `μg`. Giới hạn giảm tốc phục vụ và khẩn cấp dùng lực phanh tương ứng chia khối lượng cùng các trần cấu hình. Với `T01` tải 1000 kg, lực kéo 800 N tương ứng `800 / 1250 = 0,64 m/s²`. Profile timed áp dụng tải khai báo cho cả tuyến. [Motion profile](../robot/motion_profile.py)

ACC giới hạn vận tốc dựa trên khoảng trống theo hướng di chuyển. Công thức dùng để suy ra tốc độ cho phép có dạng:

```text
d_stop = margin + v × t_reaction + v² / (2 × b)
```

`margin` gồm mức dự phòng cấu hình và bất định của robot đang điều khiển. Khi xét robot phía trước, thuật toán kiểm tra vị trí tương đối có nằm trong hành lang chuyển động, tính clearance có biên bất định, trừ phần khoảng trống có thể tiêu hao trong tuổi mẫu của robot phía trước và áp thêm giới hạn time headway. Timed fleet dùng `coordination_deceleration_mps2` trong phép tính ACC, mặc định 0,12 m/s². Tracker và nhánh lỗi dùng profile giảm tốc phục vụ hoặc khẩn cấp tương ứng với tải. [ACC](../robot/adaptive_cruise.py) · [Thuật toán khoảng cách dừng](../algorithm/algorithms.md#7-acc-và-khoảng-cách-dừng)

Tracker kết hợp độ dịch chuyển tham chiếu của bước kế tiếp và hiệu chỉnh theo sai lệch XY. Lệnh được giới hạn theo tốc độ và mức thay đổi vận tốc. Jerk được ràng buộc khi dựng quỹ đạo tham chiếu. Tính chất jerk của lệnh sau hiệu chỉnh bám, đổi phase hoặc phanh lỗi nằm ngoài bảo đảm của ràng buộc đó. [Quỹ đạo và tracker](../algorithm/algorithms.md#4-quỹ-đạo-quintic-rest-to-rest)

**Giới hạn chuyển động theo tải** · [robot/motion_profile.py, dòng 33–51](../robot/motion_profile.py#L33)

- **Đầu vào.** Cấu hình demo, tải 1000 kg.
- **Đầu ra mong đợi.** Khối lượng 1250 kg, trần tốc độ 1,5 m/s, gia tốc 0,64 m/s² và giảm tốc phục vụ 0,56 m/s².

```python
mass_kg = motion["empty_mass_kg"] + payload_kg
traction_mps2 = motion["friction_coefficient"] * GRAVITY_MPS2

return {
    "mass_kg": mass_kg,
    "speed": (
        min(config['max_speed_mps'], motion['loaded_max_speed_mps'])
        if payload_kg
        else config['max_speed_mps']
    ),
    "acceleration": min(config["acceleration_mps2"], motion["drive_force_n"] / mass_kg, traction_mps2),
    "brake": min(motion["service_deceleration_mps2"], motion["brake_force_n"] / mass_kg, traction_mps2),
    "emergency_brake": min(
        motion['emergency_deceleration_mps2'],
        motion['emergency_brake_force_n'] / mass_kg,
        traction_mps2,
    ),
    "jerk": motion["max_jerk_mps3"],
}
```

**Khoảng dừng và vận tốc an toàn** · [robot/motion_profile.py, dòng 97–100](../robot/motion_profile.py#L97)

- **Đầu vào.** v = 1 m/s, b = 0,5 m/s², thời gian phản ứng 0,25 s, margin = 0,1 m.
- **Đầu ra mong đợi.** stopping_distance trả 1,35 m. safe_speed với khoảng trống 1,35 m trả xấp xỉ 1 m/s.

```python
return max(
    0.0,
    math.sqrt((brake * reaction) ** 2 + 2 * brake * max(0.0, gap - margin)) - brake * reaction,
)
```

**ACC với robot phía trước** · [robot/adaptive_cruise.py, dòng 91–105](../robot/adaptive_cruise.py#L91)

- **Đầu vào.** Khoảng trống đã hiệu chỉnh 0,5 m, margin tổng 0,1 m, headway 0,8 s và có leader.
- **Đầu ra mong đợi.** Cận headway là 0,5 m/s. speed_limit_mps lấy giá trị nhỏ hơn giữa cận này và cận theo khoảng dừng.

```python
clearance_margin_m += robot_pose.uncertainty_m
speed_limit_mps = safe_speed(forward_gap_m, limits['brake'], reaction_time_s, clearance_margin_m)

time_headway_s = self.c.get('time_headway_s', 0.8)

if leader_id:
    speed_limit_mps = min(speed_limit_mps, max(0.0, (forward_gap_m - clearance_margin_m) / time_headway_s))

return {
    'speed_limit_mps': speed_limit_mps,
    'gap_m': forward_gap_m,
    'leader': leader_id,
    'closing_speed_mps': closing_speed_mps,
    'd_safety_m': stopping_distance(robot_speed_mps, limits['brake'], reaction_time_s, clearance_margin_m),
}
```

**Bám waypoint trong atomic** · [robot/navigation.py, dòng 40–47](../robot/navigation.py#L40)

- **Đầu vào.** Robot đứng yên tại (0, 0), waypoint (1, 0) m, trần cạnh 0,65 m/s, dt = 0,05 s, gia tốc 0,8 m/s².
- **Đầu ra mong đợi.** Lệnh đầu tiên là (0,04, 0, 0) theo hệ kho, arrived=False. Khi vào dung sai, trả lệnh 0 và arrived=True.

```python
delta_x_m, delta_y_m = target[0] - pose.x, target[1] - pose.y
distance_m = math.hypot(delta_x_m, delta_y_m)

if distance_m <= self.config['arrival_tolerance_m']:
    return self.stop(), True

speed_limit_mps = min(speed, self.config['max_speed_mps'], APPROACH_GAIN_PER_S * distance_m)
desired_velocity = (speed_limit_mps * delta_x_m / distance_m, speed_limit_mps * delta_y_m / distance_m)
```

**Bám quỹ đạo trong timed** · [fleet/parallel_fleet.py, dòng 510–515](../fleet/parallel_fleet.py#L510)

- **Đầu vào.** Hai vị trí tham chiếu liên tiếp, vị trí dự đoán, gain bám và dt.
- **Đầu ra mong đợi.** Tạo tracking_target rồi giới hạn vận tốc bằng _track(). Khi mục tiêu trùng vị trí dự đoán và vận tốc trước bằng 0, lệnh là (0, 0, 0).

```python
tracking_target = tuple(
    predicted[i] + (target[i] - current[i]) + gain * (current[i] - predicted[i]) * dt
    for i in range(2)
)
commands[robot_id] = self._track(robot_id, tracking_target, dt)
segment = plan.segment(self.phase)
```

### 7.3. Cảm biến cục bộ và động học mecanum

Cảm biến hình học tính khoảng trống thân robot theo hướng lệnh, xét biên kho, kệ, vật cản và robot khác. CoppeliaSim bổ sung số đo proximity native khi cảm biến hướng phù hợp với hướng di chuyển. Ground truth của adapter cung cấp đầu vào để sinh số đo lý tưởng. Bộ đánh giá đọc pose thực riêng để tính clearance và vi phạm. [Hình học cảm biến](../adapters/geometry.py) · [Tích hợp proximity](../adapters/coppeliasim_adapter.py)

Bridge tích phân vận tốc world vào pose mỗi timestep. Với yaw là `ψ`, nó quay vector vận tốc sang hệ thân bằng phép quay `−ψ` để tính tốc độ bánh. Với `k` là tổng nửa chiều dài và nửa chiều rộng của cụm bánh, `r` là bán kính bánh, thứ tự góc quay theo rad/s là:

```text
FL = (vx_body − vy_body − k × yaw_rate) / r
FR = (vx_body + vy_body + k × yaw_rate) / r
RL = (vx_body + vy_body − k × yaw_rate) / r
RR = (vx_body − vy_body + k × yaw_rate) / r
```

Bốn joint được cập nhật để biểu diễn chuyển động bánh. Pose của chassis do tích phân vận tốc lệnh quyết định. [Mecanum controller](../robot/mecanum_controller.py) · [Actuation trong Lua](../simulation/scripts/fleet_bridge.lua)

**Quét clearance theo hướng lệnh** · [adapters/geometry.py, dòng 74–83](../adapters/geometry.py#L74)

- **Đầu vào.** Hướng chuyển động world, bán kính thân, hình học kho và các robot khác.
- **Đầu ra mong đợi.** Nếu mẫu đầu có tiếp xúc ở 0,80 m, kết quả là 0,76 m sau khi lùi một bước lấy mẫu 0,04 m. Tầm quét tối đa là 8 m.

```python
# Sweep the enclosing circle, not a point ray, to account for the full robot footprint.
for index in range(round(SENSOR_HORIZON_M / SENSOR_STEP_M) + 1):
    distance_m = index * SENSOR_STEP_M
    sample = (pose[0] + unit_x * distance_m, pose[1] + unit_y * distance_m)

    if clearance(sample, radius, world, others, obstacle) <= 0:
        # Back off one sample so the first overlap is never reported as free travel.
        return max(0., distance_m - SENSOR_STEP_M)

return SENSOR_HORIZON_M
```

**Đổi vận tốc thân sang vận tốc bánh** · [robot/mecanum_controller.py, dòng 33–38](../robot/mecanum_controller.py#L33)

- **Đầu vào.** vx_body = 0,75 m/s, vy_body = 0, yaw_rate = 0, bán kính bánh 0,075 m.
- **Đầu ra mong đợi.** Bốn bánh FL, FR, RL, RR đều có tốc độ 10 rad/s. Ánh xạ ngược body() khôi phục (0,75, 0, 0).

```python
return [
    (vx - vy - self.k * wz) / self.r,
    (vx + vy + self.k * wz) / self.r,
    (vx + vy - self.k * wz) / self.r,
    (vx - vy + self.k * wz) / self.r,
]
```

**Tích phân pose và phép quay world–body** · [simulation/scripts/fleet_bridge.lua, dòng 168–178](../simulation/scripts/fleet_bridge.lua#L168)

- **Đầu vào.** Robot ở (1, 2) m, yaw = π/2, vận tốc world (1, 0) m/s, yaw_rate = 0, timestep 0,05 s.
- **Đầu ra mong đợi.** Pose mới (1,05, 2, π/2). Vận tốc trong hệ thân xấp xỉ (0, −1) m/s trước khi ánh xạ sang bốn bánh.

```lua
local position = sim.getObjectPosition(robot.handle, sim.handle_world)
local orientation = sim.getObjectOrientation(robot.handle, sim.handle_world)
local next_position = {
    position[1] + command[1] * step_s,
    position[2] + command[2] * step_s, position[3]
}
sim.setObjectPosition(robot.handle, sim.handle_world, next_position)
sim.setObjectOrientation(robot.handle, sim.handle_world, {0, 0, orientation[3] + command[3] * step_s})
-- World→body rotation, X-roller mecanum order FL, FR, RL, RR.
local body_vx = math.cos(orientation[3]) * command[1] + math.sin(orientation[3]) * command[2]
local body_vy = -math.sin(orientation[3]) * command[1] + math.cos(orientation[3]) * command[2]
```

**Kết hợp proximity và clearance hình học** · [adapters/coppeliasim_adapter.py, dòng 196–214](../adapters/coppeliasim_adapter.py#L196)

- **Đầu vào.** Khoảng trống hình học 1,2 m, cảm biến cùng hướng lệnh trả 0,8 m, các cảm biến khác ngoài hướng chọn.
- **Đầu ra mong đợi.** sensing trả 0,8 m. Góc yaw đổi hướng từng cảm biến từ hệ thân sang hệ kho trước khi so với hướng chuyển động.

```python
if robot_speed_mps:
    for sensor_index, sensor_distance_m in enumerate(self.sensors[robot]):
        # Sensor_1..4 are spaced by pi/2 in the body frame; rotate them into world yaw.
        sensor_yaw_rad = yaw_rad + sensor_index * math.pi / 2

        # Fuse only native sensors aligned with the world travel direction.
        if (
            (
                (
                    command[0] * math.cos(sensor_yaw_rad)
                    + command[1] * math.sin(sensor_yaw_rad)
                )
                / robot_speed_mps
            )
            > PROXIMITY_ALIGNMENT_COSINE
        ):
            clearance_m = min(clearance_m, sensor_distance_m)

return clearance_m
```

### 7.4. Phát hiện lỗi trong vòng điều khiển

| Điều kiện | Phản ứng theo chế độ |
| --- | --- |
| Estimate chứa dữ liệu không hữu hạn hoặc timestamp bất hợp lệ | `INVALID_LOCALIZATION`. Pose thay thế hữu hạn chỉ phục vụ hiển thị và mang cờ invalid. Atomic dừng robot và block tài nguyên của nó. Timed chốt lỗi toàn đội |
| Pose không hợp lệ hoặc quá tuổi `localization_timeout_s` (0,65 s simulation mặc định) | Atomic dừng khi phát hiện và block nếu tình trạng kéo dài quá khoảng timeout tiếp theo. Timed dừng tiến phase khi pose invalid, đồng thời chốt lỗi khi vượt điều kiện timeout |
| Pose còn hợp lệ nhưng vượt `max_parallel_uncertainty_m` trong timed (0,08 m mặc định) | Chốt `LOCALIZATION_UNCERTAIN`. Mẫu đã bị localizer đánh invalid đi qua nhánh xử lý pose invalid |
| Mất heartbeat quá `heartbeat_timeout_s` (0,70 s simulation mặc định) | Atomic áp dụng với chủ bundle đang hoạt động. Timed theo dõi toàn đội và chốt `HEARTBEAT_TIMEOUT` |
| Vị trí dự đoán vượt biên bám so với quỹ đạo tại phase hiện hành | Timed chốt `TRACKING_ENVELOPE`. Biên mặc định là 0,12 m, còn `demo` đặt 0,08 m |

Pause thông thường yêu cầu giảm phase theo giới hạn thay đổi nhịp. Resume thay đổi yêu cầu pause, còn trạng thái FAULT vẫn được giữ đến khi khởi động lượt mới. [Xử lý lỗi atomic](../fleet/fleet_manager.py) · [Xử lý lỗi timed](../fleet/parallel_fleet.py) · [Kiểm tra dữ liệu định vị](../localization/validation.py)

**Dừng cục bộ theo khoảng trống** · [robot/safety_controller.py, dòng 64–75](../robot/safety_controller.py#L64)

- **Đầu vào.** Atomic, pose mới và hợp lệ, có token, vận tốc 0,4 m/s, gia tốc 0,8 m/s², dt 0,05 s, margin 0,18 m.
- **Đầu ra mong đợi.** Ngưỡng dừng là 0,30 m. Clearance 0,20 m trả lý do OBSTACLE, controller đưa lệnh về 0.

```python
stopping_distance_m = (
    (
        robot_speed_mps * robot_speed_mps / (2 * self.c['acceleration_mps2'])
        + robot_speed_mps * self.c['dt_s']
    )
    + self.c['safety_margin_m']
)

if robot_speed_mps > 0 and clearance < stopping_distance_m:
    return 'OBSTACLE'

return None
```

**Phanh khi lỗi timed** · [fleet/parallel_fleet.py, dòng 490–498](../fleet/parallel_fleet.py#L490)

- **Đầu vào.** Fleet đã chốt lỗi, vận tốc trước (1, 0) m/s, mức giảm tốc khẩn cấp 1 m/s², dt 0,05 s.
- **Đầu ra mong đợi.** Lệnh mới (0,95, 0, 0). Độ lớn giảm dần về 0, hướng chuyển động giữ đến khi dừng.

```python
robot_speed_mps = math.hypot(*previous_velocity)
# A latched fault ramps commands down with the payload profile while retaining
# reservations.
speed_drop_mps = self.motion[robot_id]['emergency_brake'] * dt
self.velocities[robot_id] = tuple(
    x * max(0.0, 1 - speed_drop_mps / max(robot_speed_mps, 1e-12))
    for x in previous_velocity
)
commands[robot_id] = (*self.velocities[robot_id], 0.0)
```

**Watchdog theo simulation time** · [simulation/scripts/fleet_bridge.lua, dòng 162–167](../simulation/scripts/fleet_bridge.lua#L162)

- **Đầu vào.** Batch cuối nhận tại 1,00 s, command_timeout_s = 0,30 s, callback actuation chạy ở 1,35 s.
- **Đầu ra mong đợi.** Lệnh hết hạn. Bridge dùng vector 0 cho bước tích phân kế tiếp.

```lua
local step_s = sim.getSimulationTimeStep()
-- Simulation age follows actuation even when wall-clock execution is paused.
local is_fresh = sim.getSimulationTime() - received <= settings.command_timeout_s
for robot_id, robot in pairs(robots) do
    local command = is_fresh and commands[robot_id] or {0, 0, 0}
    command = command or {0, 0, 0}
```

**Kiểm tra giá trị pose và thứ tự thời gian** · [localization/validation.py, dòng 24–31](../localization/validation.py#L24)

- **Đầu vào.** Pose có measured_s = 1,1, received_s = 1,0 và now_s = 1,2.
- **Đầu ra mong đợi.** Trả False do thứ tự đo/nhận không hợp lệ. Pose hữu hạn với valid=False vẫn được kiểm tra riêng về tính hợp lệ của phép đo.

```python
values = [getattr(pose, field) for field in POSE_NUMERIC_FIELDS]

return (
    all(type(value) in (int, float) and math.isfinite(value) for value in values)
    and type(pose.valid) is bool
    and 0 <= pose.measured_s <= pose.received_s <= now_s + 1e-8
    and pose.uncertainty_m >= 0
)
```

## 8. Dashboard và truyền thông

### 8.1. API HTTP

| Endpoint | Nội dung và tác dụng |
| --- | --- |
| `GET /`, `GET /styles.css`, `GET /app.js` | Tài nguyên giao diện theo danh sách route cố định |
| `GET /api/state` | Thời gian, phase, scale, fleet fault, pose, ground truth đối chiếu, route, tốc độ, tải, ACC, vùng, hàng đợi và receipt |
| `POST /api/tasks` | Nhận JSON gồm `id`, `robot`, `stops` và tùy chọn `payload_kg`. Bước áp dụng kiểm tra mã nhiệm vụ, robot, trạm, tải và tuyến |
| `POST /api/pause` | Nhận `{"paused": true}` hoặc `{"paused": false}`, điều chỉnh mục tiêu phase scale trong timed mode |

Server chỉ lắng nghe trên localhost, giới hạn thân request ở 8192 byte, hàng đợi 128 lệnh và tối đa 256 receipt. HTTP `202 / QUEUED` xác nhận lệnh đã được xếp hàng. `APPLIED` xác nhận luồng mô phỏng đã áp dụng lệnh. `REJECTED` ghi lỗi ở bước áp dụng. Nhiệm vụ được ghi hoàn thành qua event `TASK_COMPLETED` và số đếm `completed`. Trình duyệt truy vấn trạng thái theo chu kỳ 500 ms, tránh request chồng nhau, đánh dấu dữ liệu cũ và khóa thao tác khi mất trạng thái hợp lệ. [HTTP backend](../tools/dashboard.py) · [Giao diện dashboard](../dashboard/app.js)

### 8.2. Transport mô phỏng

`Transport` mô phỏng thông điệp nghiệp vụ trong tiến trình Python. Cấu hình `delay_s`, `loss` và `duplicate` điều khiển độ trễ và xác suất biến đổi gói, với nguồn ngẫu nhiên có seed. Hàng đợi giao gói theo thời điểm giao, sequence và thứ tự enqueue. Bản sao giữ sequence cùng timestamp gốc. Retry và kiểm tra token thuộc controller.

Atomic sử dụng `HEARTBEAT`, `RESERVE_REQUEST`, `RESERVE_GRANT`, `RESERVE_WAIT` và `RELEASE`. Timed nhận heartbeat và `TRAJECTORY_GRANT`. Transport giả lập, độ trễ mẫu UWB và kết nối ZeroMQ là ba đường dữ liệu riêng. Chẳng hạn, tăng trễ transport của scenario tác động lên sự kiện điều phối. Độ trễ mẫu định vị vẫn do `localization.delay_s` quy định. [Transport](../communication/transport.py) · [Thông điệp](../communication/message.py)

**Giao thông điệp theo thứ tự thời gian** · [communication/transport.py, dòng 90–95](../communication/transport.py#L90)

- **Đầu vào.** Gửi message lúc 1,00 s với delay 0,20 s, loss = 0 và duplicate = 1.
- **Đầu ra mong đợi.** Gói gốc đến hạn ở 1,20 s simulation, bản sao ở 1,30 s, giữ cùng sequence. receive() lấy các gói đã tới hạn.

```python
result = []

while self.heap and self.heap[0][0] <= now + 1e-08:
    result.append(heapq.heappop(self.heap)[3])

return result
```

**Mất gói và nhân bản** · [communication/transport.py, dòng 60–67](../communication/transport.py#L60)

- **Đầu vào.** Gói có sequence hiện hành, loss = 1. Trong phép thử thứ hai đặt loss = 0 và duplicate = 1.
- **Đầu ra mong đợi.** Lần đầu hàng đợi không nhận gói. Lần sau nhận gói gốc và bản sao dùng chung sequence.

```python
if self.rng.random() < self.loss:
    return

self._enqueue(message, now + self.delay)

if self.rng.random() < self.duplicate:
    # Reuse the original sequence; receiver logic handles duplicate/stale delivery.
    self._enqueue(message, now + self.delay + DUPLICATE_DELAY_S)
```

## 9. Phân tích một lượt demo

Ba nhiệm vụ được gán ở tick đầu tiên. Tại seed 42 trên CoppeliaSim, `AMR_01` được lập tuyến `Home_01 → MW → MC → ME → MC → MW → Home_01`. Robot dừng phục vụ tại `MW` và `ME`. Robot qua X1 trên đường đi và đường về. Hai robot còn lại có những phần tuyến dùng chung, nên planner cấp các mốc khởi hành khác nhau.

| Robot | Tuyến nghiệp vụ | Tải (kg) | Thời điểm ghi `TIMED_GRANT` (s simulation) | Khởi hành theo lịch (s phase) | Hoàn thành (s simulation) |
| --- | --- | ---: | ---: | ---: | ---: |
| `AMR_01` | Pickup_A → Drop_A → Home_01 | 1000 | 0,00 | 0,50 | 74,20 |
| `AMR_02` | Pickup_B → Drop_B → Home_02 | 600 | 0,30 | 9,00 | 94,30 |
| `AMR_03` | Station_C → Drop_A → Home_03 | 0 | 0,05 | 2,50 | 89,10 |

Lượt CoppeliaSim hoàn thành 3/3 nhiệm vụ trong 94,30 s simulation, có tối đa ba robot cùng chuyển động theo lệnh và có 71,35 s với ít nhất hai robot có tốc độ lệnh trên 0,05 m/s. Tốc độ lệnh lớn nhất là 1,306 m/s. Khoảng trống robot–robot nhỏ nhất là 0,203 m, còn khoảng trống nhỏ nhất khi tính cả môi trường là 0,099 m. RMSE định vị XY là 5,55 mm. Số va chạm hình học, va chạm native và vi phạm reservation đều bằng 0.

Cùng seed trên mock, `demo` hoàn thành trong 94,05 s và `demo_legacy` hoàn thành trong 183,50 s. Lượt `demo_legacy` có tối đa một robot chuyển động. Hai cấu hình khác cả chế độ điều phối, trần tốc độ, mô hình định vị và tải khai báo. Chênh lệch thời lượng phản ánh tổ hợp các biến đó. [Kịch bản demo](../config/scenarios/demo.json) · [Kịch bản baseline](../config/scenarios/demo_legacy.json) · [Phương pháp nghiệm thu timed](PARALLEL_VALIDATION.md)

## 10. Bằng chứng và kiểm thử

### 10.1. Đầu ra và tiêu chí nghiệm thu

| Artifact | Nội dung |
| --- | --- |
| `manifest.json` | Scenario, warehouse, tham số robot hiệu lực, seed, timestep, phiên bản và thông tin backend. CoppeliaSim ghi thêm hash scene |
| `events.jsonl` | Các mốc có timestamp simulation, gồm gán nhiệm vụ, cấp quyền, vào/ra vùng, pause/resume, lỗi và hoàn thành |
| `telemetry.csv` | Bản ghi theo tick/robot, gồm pose thực, estimate, thời điểm đo/nhận, độ bất định, vận tốc lệnh, khoảng trống và phase |
| `tasks.csv` | Mỗi task đã hoàn thành với robot, lúc gán, lúc kết thúc, thời lượng và thời gian chờ |
| `metrics.json` | Kết quả nghiệm thu, số task, thời lượng, throughput, lỗi, va chạm, khoảng trống và RMSE |

Nghiệm thu danh định yêu cầu đủ số task và có 0 va chạm hình học, 0 va chạm native, 0 vi phạm reservation. Với `expected_fault`, tiêu chí task thay bằng tồn tại robot `FAULT` và tài nguyên `BLOCKED`. Vi phạm atomic được đánh giá từ quyền sở hữu vùng tại pose thực. Vi phạm timed kiểm tra pose thực so với biên bám của lịch tại phase đang được quan sát. Hai loại vi phạm có định nghĩa khác nhau.

Va chạm được ghi theo lúc bắt đầu tiếp xúc của từng cặp. Khoảng trống robot–robot lấy khoảng cách tâm trừ hai bán kính. RMSE định vị so estimate với truth cùng thời điểm đo và chỉ tính một lần trên mỗi mẫu của mỗi robot. Số robot cùng chuyển động lấy từ chuẩn vận tốc lệnh trên 0,05 m/s. `max_reservation_wait_s` biểu thị thời gian chờ arbitration theo simulation trong atomic, còn timed dùng độ dời thời điểm khởi hành theo phase. [Bộ ghi và đánh giá](../tools/run_logger.py)

**Tính sai số theo thời điểm đo** · [tools/run_logger.py, dòng 175–183](../tools/run_logger.py#L175)

- **Đầu vào.** Hai mẫu độc lập có sai số vị trí 0,03 và 0,04 m. Nhiều tick có thể đọc lại cùng mẫu.
- **Đầu ra mong đợi.** Mỗi cặp robot và measured_s chỉ đóng góp một lần. RMSE bằng sqrt((0,03² + 0,04²)/2), xấp xỉ 0,03536 m.

```python
error = None
key = (r, est.measured_s)

if est.truth_x is not None:
    error = math.hypot(est.x - est.truth_x, est.y - est.truth_y)

    if key not in self.samples:
        self.samples.add(key)
        self.errors.append(error)
```

**Nghiệm thu theo loại scenario** · [tools/run_logger.py, dòng 232–237](../tools/run_logger.py#L232)

- **Đầu vào.** Ca danh định có 3/3 task hoàn thành, 0 va chạm và 0 vi phạm.
- **Đầu ra mong đợi.** accepted=True. Với expected_fault=True, cần có FAULT và tài nguyên BLOCKED cùng điều kiện an toàn.

```python
completed = len(fleet.completed)
total = len(fleet.s['tasks'])
safe = self.collisions == 0 and self.native_collisions == 0 and (self.violations == 0)
faults = [r for r, a in fleet.agents.items() if a.status.state == 'FAULT']
fault_ok = bool(faults) and any((v.state == 'BLOCKED' for v in fleet.traffic.table.resources.values()))
accepted = safe and (fault_ok if expected_fault else completed == total)
```

**Đếm chuyển động đồng thời** · [tools/run_logger.py, dòng 120–124](../tools/run_logger.py#L120)

- **Đầu vào.** Ba tốc độ lệnh có độ lớn 0,10, 0,06 và 0,05 m/s, dt = 0,05 s.
- **Đầu ra mong đợi.** Hai robot vượt ngưỡng nghiêm ngặt 0,05 m/s. concurrent_s tăng 0,05 s.

```python
moving = sum((math.hypot(*cmd[:2]) > 0.05 for cmd in commands.values()))
self.max_moving = max(self.max_moving, moving)

if moving >= 2:
    self.concurrent_s += self.c['dt_s']
```

**Đánh giá va chạm giữa robot** · [tools/run_logger.py, dòng 154–159](../tools/run_logger.py#L154)

- **Đầu vào.** Hai tâm robot cách nhau 0,75 m, mỗi bán kính 0,40 m.
- **Đầu ra mong đợi.** Khoảng trống bằng −0,05 m, cặp robot được đưa vào tập tiếp xúc. Bộ đếm tăng tại đầu đợt tiếp xúc.

```python
for other in ids[i + 1:]:
    q = truth[other]
    self.min_robot_gap = min(self.min_robot_gap, math.hypot(p[0] - q[0], p[1] - q[1]) - 2 * radius)

    if math.hypot(p[0] - q[0], p[1] - q[1]) < 2 * radius:
        contacts.add((r, other))
```

**Kiểm tra sai lệch timed bằng pose thực** · [fleet/parallel_fleet.py, dòng 576–579](../fleet/parallel_fleet.py#L576)

- **Đầu vào.** Tại observation_phase, vị trí thực lệch quỹ đạo 0,09 m. Scenario demo đặt tracking_envelope_m = 0,08 m.
- **Đầu ra mong đợi.** reservation_valid trả False cho evaluator. Chỉ số được ghi độc lập với estimate sử dụng trong tracker.

```python
plan = self.reservations.plans.get(robot)
expected = plan.at(self.observation_phase) if plan else self.reservations.homes[robot]

return math.dist(truth[:2], expected) <= self.c.get('tracking_envelope_m', 0.12)
```

### 10.2. Kết quả thực thi ngày 20/11/2026

| Phạm vi | Kết quả trên checkout được khảo sát |
| --- | --- |
| Pytest | 159 test đạt khi được phép mở socket localhost |
| System mock | 16/16 kịch bản đạt, seed 42. Hai ca lỗi dự kiến `tc06_uwb_bad` và `tc08_heartbeat` có `AMR_01` vào `FAULT`, 7 tài nguyên `BLOCKED` mỗi ca |
| System CoppeliaSim | `demo` seed 42 đạt, hoàn thành 3/3 nhiệm vụ |
| Scene | Source bridge nhúng khớp, configure 3/10/3 robot, idle khi chưa có lệnh và watchdog đều đạt |
| HTTP với CoppeliaSim | Ba lệnh giao việc được áp dụng, 3/3 nhiệm vụ hoàn thành, xác minh phase dừng và tiếp tục sau pause/resume |
| Môi trường Python | `pip check` xác nhận dependency nhất quán |

Lượt khảo sát kiểm tra logic Python, backend mock, scene và API HTTP trên CoppeliaSim. Bố cục, thao tác chuột và bàn phím trên trình duyệt, RF thực tế và phần cứng nằm ngoài phạm vi lượt chạy. Báo cáo ngày 06/10, 28/10 và 15/11 mô tả các lần kiểm chứng riêng. [Atomic](VALIDATION.md) · [Timed](PARALLEL_VALIDATION.md) · [Kiểm thử và coverage](TEST_VALIDATION.md)

Các lệnh tái lập dưới đây dùng một thư mục đầu ra mới. Cổng 23021 và 18081 phải khả dụng khi chạy các bước tương ứng. Suite mock và công cụ tương tác cũng tạo thư mục run theo timestamp trong `results/`.

```bash
evidence_dir="$(mktemp -d /tmp/fleet-technical.XXXXXX)"

.venv/bin/python -m pytest -q --tb=short
.venv/bin/python -m pip check

.venv/bin/python tools/run_suite.py --backend mock \
  --scenarios demo demo_legacy fleet10 tc01_single tc02_x1 tc03_fifo \
  tc04_head_on tc05_obstacle tc06_uwb_l1 tc06_uwb_l2 tc06_uwb_l3 \
  tc06_uwb_bad tc07_transport tc08_heartbeat tc10_exit_blocked tc12_aging \
  --seeds 42 --report "$evidence_dir/mock.json"

.venv/bin/python tools/with_sim.py --gui --port 23021 -- \
  .venv/bin/python main.py --backend coppelia --port 23021 --scenario demo \
  --seed 42 --output "$evidence_dir/coppelia_demo"

.venv/bin/python tools/with_sim.py --gui --port 23021 -- bash -c '
set -e
.venv/bin/python tools/validate_scene.py --port 23021 --report "$1/scene.json"
.venv/bin/python tools/validate_interactive.py --backend coppelia --port 23021 \
  --dashboard 18081 --report "$1/interactive.json"
' bash "$evidence_dir"
```

`tools/run_tests.py` điều phối unit, integration, system mock, system CoppeliaSim, scene, interactive và logic frontend. Cấp `all` gộp unit, integration và system mock cùng Python coverage. Số liệu coverage và kết quả hệ thống cần được đọc theo phạm vi của từng lượt. [Lệnh kiểm thử và coverage](TEST_COMMANDS.md)

## 11. Quy trình cập nhật và chẩn đoán

| Thay đổi hoặc hiện tượng | Quy trình và vị trí kiểm tra |
| --- | --- |
| Tạo thí nghiệm mới | Thêm JSON vào `config/scenarios/`, khai báo robot, chế độ, task, định vị và transport. Xác minh đầu vào bằng mock rồi chọn backend CoppeliaSim khi cần bằng chứng scene |
| Sửa Lua bridge | Sửa source `simulation/scripts/fleet_bridge.lua`, dùng `tools/update_scene.py` để cập nhật bản nhúng trong `warehouse.ttt`, sau đó chạy `tools/validate_scene.py` |
| Sửa hình học kho | Sửa `config/warehouse.json`. Rà soát các chỉnh sửa thủ công trong scene, dùng `tools/build_scene.py` để dựng lại scene/model, rồi kiểm tra asset đã lưu |
| Chỉnh HTML/CSS/JS | Các asset nằm trong `dashboard/`. Nếu đổi đường dẫn asset, kiểm tra danh sách route và kiểu nội dung trong `tools/dashboard.py`. Kiểm tra snapshot, xử lý yêu cầu và tương tác trình duyệt theo phạm vi sửa |
| Launcher báo cổng bận hoặc bridge chưa kết nối | Xác minh cổng của launcher và runner trùng nhau. Kiểm tra simulator hiện có, trạng thái Stopped và log ZeroMQ trước khi mở phiên khác |
| `WAITING` trong atomic | Tìm `RESERVE_REQUEST`, `RESERVE_WAIT`, chủ bundle và cạnh bị đóng. Kiểm tra token/clearance nếu robot đã về home mà release vẫn chờ |
| `PLANNING` hoặc `PLANNING_WAIT` trong timed | Xem tuyến, đối chiếu home của robot đỗ, lịch đã cấp, độ dời khởi hành và horizon |
| `ACC_LIMIT` hoặc `PAUSED` | Đối chiếu `time_scale`, `phase_s`, khoảng trống và receipt. Mức giảm nhịp có thể lan tới toàn đội |
| `FAULT` hoặc `BLOCKED` | Đọc lý do trong `events.jsonl` và pose/tuổi mẫu trong telemetry. Khắc phục nguyên nhân rồi khởi động lại lượt từ scene ban đầu |

Scene lưu riêng phần hình học và source bridge nhúng. Adapter kiểm tra cấu hình kho đã nhúng bằng cấu hình JSON của runner. Công cụ cập nhật Lua giữ hình học, camera và model hiện có. Công cụ dựng lại có thể thay các asset sinh tự động, vì vậy cần rà soát những chỉnh sửa GUI có chủ đích trước khi dựng. [Quản lý scene và model](../README.md#7-cập-nhật-scene-và-model) · [Validate scene](../tools/validate_scene.py)

## 12. Giới hạn và tài liệu tham chiếu

Phạm vi điều phối hiện tại là một controller tập trung trên graph kho cố định. Atomic cấp bundle cho toàn bộ hành trình và ghi chu trình chờ để chẩn đoán. Timed dịch mốc xuất phát trên tuyến đã chọn, với kiểm tra khoảng cách theo quỹ đạo và biên bám. Hệ thống chưa triển khai điều phối phân tán, chèn điểm chờ động giữa tuyến, rolling replan hay điều động phục hồi deadlock.

Mô hình robot và watchdog hoạt động ở mức động học. Hình học chassis, mô hình UWB có nhiễu, giới hạn tải/phanh và proximity hỗ trợ thí nghiệm phần mềm. Chứng cứ hiện có áp dụng cho các cấu hình, backend và seed đã ghi nhận. Động lực học bánh, độ trượt, phanh vật lý, UWB RF thực tế, giới hạn truyền thông trường hợp xấu nhất và an toàn vận hành phần cứng cần quy trình kiểm chứng riêng.

Thứ tự đọc mã nguồn theo mức độ phụ thuộc:

1. **Một robot.** Đọc `tc01_single.json`, `main.run()`, `RobotAgent.assign()` và `astar()`. Đối chiếu route với các mốc `TASK_ASSIGN`, `RESERVE_GRANT`, `RELEASE` và `TASK_COMPLETED`.
2. **Xung đột tài nguyên.** Đọc `tc04_head_on.json`, `Graph.resources()` và `TrafficManager.update()`. Đối chiếu với tài nguyên cạnh dùng chung giữa hai hướng.
3. **Quỹ đạo đồng thời.** Đọc `demo.json`, `TimedReservations.search()` và `ParallelFleet.tick()`. Đối chiếu timestamp simulation, phase khởi hành và tiến độ trong telemetry.
4. **Vòng phản hồi.** Đọc `UWBSimulator.update()`, `AdaptiveCruise.evaluate()`, adapter và `sysCall_actuation()`. Lần từ phép đo đến estimate, vận tốc lệnh và pose ở bước kế tiếp.
5. **Điều khiển và nghiệm thu.** Đọc `Dashboard.drain()` và `RunLogger.finish()`. Đối chiếu receipt HTTP với vòng đời nhiệm vụ và kết quả cuối.

| Tài liệu | Nội dung |
| --- | --- |
| [README](../README.md) | Thiết lập, chạy, quản lý scene và tra cứu lỗi |
| [Hướng dẫn từ đầu](HUONG_DAN_TU_DAU.md) | Thực hành trên scene và đọc repository theo bài tập |
| [Đặc tả thuật toán](../algorithm/algorithms.md) | Công thức, tham số, hệ tọa độ, mô hình thời gian và biên điều phối |
| [Atomic baseline](IMPLEMENTATION.md) và [nghiệm thu atomic](VALIDATION.md) | Hợp đồng cấp/release bundle và các số liệu baseline |
| [Nghiệm thu timed](PARALLEL_VALIDATION.md) | Chuyển động đồng thời và kiểm tra tương tác qua HTTP |
| [Lệnh kiểm thử](TEST_COMMANDS.md) và [kết quả coverage](TEST_VALIDATION.md) | Phân tầng kiểm thử và phạm vi đo |
| [Tài liệu yêu cầu tham chiếu](../REFERENCE.md) | Mục tiêu, thiết kế, lịch sử và phạm vi tham chiếu |
