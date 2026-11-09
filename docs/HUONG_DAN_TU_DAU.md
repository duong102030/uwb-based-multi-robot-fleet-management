# Học dự án robot kho từ đầu với CoppeliaSim

Tài liệu dành cho người mới, tổng hợp phần điều tra repository và hướng dẫn từ setup, phân tích bài toán, chạy chương trình đến tự xây dựng từng thành phần. Chương trình dùng Python, Lua, Bash và dashboard HTML/CSS/JavaScript; giao tiếp simulator qua ZeroMQ. Các lệnh bên dưới thực hiện từ thư mục gốc repository, trừ khi có chỉ dẫn khác.

Ngày tổng hợp: **09/11/2026**, múi giờ Asia/Ho_Chi_Minh. Kết quả thực chạy ngày 05/11/2026 được ghi riêng ở cuối tài liệu; không coi chúng là kết quả kiểm thử mới của ngày tổng hợp.

## Mục lục

1. [Bài toán và phạm vi dự án](#1-bài-toán-và-phạm-vi-dự-án)
2. [Hiểu kiến trúc trước khi chạy](#2-hiểu-kiến-trúc-trước-khi-chạy)
3. [Setup môi trường](#3-setup-môi-trường)
4. [Chạy một robot bằng hai Terminal](#4-chạy-một-robot-bằng-hai-terminal)
5. [Chạy demo và tự giao nhiệm vụ](#5-chạy-demo-và-tự-giao-nhiệm-vụ)
6. [Tạo scene và chương trình đầu tiên](#6-tạo-scene-và-chương-trình-đầu-tiên)
7. [Cách repository dựng kho và robot](#7-cách-repository-dựng-kho-và-robot)
8. [Hiểu bản đồ và tìm đường A*](#8-hiểu-bản-đồ-và-tìm-đường-a)
9. [Tự tạo scenario](#9-tự-tạo-scenario)
10. [Học điều phối nhiều robot](#10-học-điều-phối-nhiều-robot)
11. [Học định vị UWB và xử lý lỗi](#11-học-định-vị-uwb-và-xử-lý-lỗi)
12. [Đọc kết quả và kiểm thử](#12-đọc-kết-quả-và-kiểm-thử)
13. [Quy trình sửa cấu hình, Lua và scene](#13-quy-trình-sửa-cấu-hình-lua-và-scene)
14. [Lỗi thường gặp](#14-lỗi-thường-gặp)
15. [Lộ trình học và tiêu chí hoàn thành](#15-lộ-trình-học-và-tiêu-chí-hoàn-thành)
16. [Bằng chứng đã chạy và tài liệu tham khảo](#16-bằng-chứng-đã-chạy-và-tài-liệu-tham-khảo)

## 1. Bài toán và phạm vi dự án

Đây là mô phỏng đội robot di động vận chuyển trong kho. Một nhiệm vụ thông thường gồm:

```text
Ô đỗ → trạm nhận hàng → trạm trả hàng → ô đỗ → hoàn tất nhiệm vụ
```

Tại trạm, robot dừng trong thời gian phục vụ cấu hình. Chương trình chưa mô phỏng thao tác gắp/thả vật lý hoặc thay đổi tải tại từng trạm; payload của timed task được áp dụng cho chuyến đi.

Khi có nhiều robot, hệ thống cần tìm đường, phân công task, đặt chỗ tài nguyên/quỹ đạo, hạn chế xung đột, phản ứng với vật cản và xử lý dữ liệu định vị/truyền thông không đạt yêu cầu.

| Thành phần | Cấu hình hiện tại |
| --- | --- |
| Kho | 18 × 12 m |
| Cụm kệ | 4 |
| Trạm | 5 |
| Vùng xung đột | X1 và X2 |
| UWB anchors | 4 |
| Robot được lưu trong scene | 10 |
| Robot hoạt động trong demo | 3 |
| Bước điều khiển | 0,05 s, tương đương 20 Hz |
| Chuyển động | Kinematic |

**Kinematic** nghĩa là vị trí được cập nhật từ vận tốc và bước thời gian. Bánh xe được hoạt họa bằng ánh xạ mecanum; chưa có kiểm chứng torque, ma sát roller, trượt bánh hoặc phanh động lực học. Payload như 1000 kg tác động vào mô hình giới hạn chuyển động, chưa chứng minh khả năng tải của robot thật.

Không cần cài ROS 2, firmware hoặc frontend framework để chạy phạm vi hiện có.

## 2. Hiểu kiến trúc trước khi chạy

```text
JSON / Dashboard
       ↓
Python main.py — sở hữu duy nhất vòng lặp stepping
       ↓
Scheduler → tìm đường → điều phối → điều khiển vận tốc
       ↓
CoppeliaSimAdapter → ZeroMQ → Lua FleetBridge
       ↓
Robot trong scene

Simulator → sinh cảm biến / định vị → đầu vào điều khiển
Simulator truth → evaluator độc lập → metrics và logs
```

| Thành phần | Vai trò |
| --- | --- |
| CoppeliaSim | Mô phỏng kho, robot, cảm biến và kiểm tra collision |
| Python | Quyết định nhiệm vụ, đường đi và lệnh vận tốc |
| Lua FleetBridge | Đọc trạng thái và áp dụng lệnh trong scene |
| JSON | Mô tả warehouse, robot và scenario |
| Dashboard | Xem trạng thái, giao task và pause/resume trong timed mode |
| Mock backend | Kiểm tra logic không cần mở CoppeliaSim |

**Chỉ mở scene và bấm Play chưa làm robot nhận nhiệm vụ.** Controller Python mới thực hiện việc đó. Chỉ chạy một controller cho mỗi simulator.

HTTP request threads chỉ enqueue lệnh; `Dashboard.drain()` áp dụng lệnh trên simulation thread. HTTP acknowledgment không đồng nghĩa nhiệm vụ hoàn thành.

Các đơn vị chính là mét, giây, kg và radian. Pose qua bridge theo world frame có thứ tự `[x_m, y_m, yaw_rad]`; lệnh vận tốc có thứ tự `[vx_mps, vy_mps, yaw_rate_radps]`. Lua chuyển world velocity sang body frame để tính tốc độ bánh theo thứ tự FL, FR, RL, RR.

## 3. Setup môi trường

### 3.1. Đi vào repository

```bash
cd /home/rsc/Documents/Work_for_self/coppeliarobotics_simulation
```

Môi trường đã quan sát trong đợt điều tra ngày 05/11/2026: Ubuntu 24.04.5 LTS, Python 3.12.3, có `.venv` và executable simulator tại đường dẫn mặc định của launcher. Đây là thông tin tại thời điểm kiểm tra; dùng các lệnh dưới để kiểm tra lại máy hiện tại.

```bash
python3 --version
.venv/bin/python --version
.venv/bin/python -m pip check
```

Nếu `.venv` có sẵn và dependencies hợp lệ, chuyển sang bước chạy. Không cần tạo lại môi trường mỗi lần mở dự án.

### 3.2. Khi cần tạo môi trường hoặc chuyển máy

```bash
bash setup.sh
```

Script tạo `.venv` và cài dependencies đã pin trong `requirements-dev.txt`, bao gồm runtime requirements và pytest. Không cài pip packages toàn hệ thống.

Nếu Python báo thiếu `venv`, trên Ubuntu cài gói hệ điều hành rồi chạy lại setup:

```bash
sudo apt install python3-venv
bash setup.sh
```

Giữ cách pin dependency của repository; không tự nâng mọi package chỉ để thử chạy.

### 3.3. Chỉ định CoppeliaSim

```bash
export COPPELIASIM_ROOT="/home/rsc/Documents/Work_for_self/download/CoppeliaSim_Edu_V4_10_0_rev0_Ubuntu24_04"
test -x "$COPPELIASIM_ROOT/coppeliaSim.sh"
```

Đặt biến trỏ tới **thư mục chứa `coppeliaSim.sh`**, không trỏ tới file tải nén. Thay đường dẫn nếu bản cài của bạn ở vị trí khác. `export` chỉ áp dụng cho Terminal hiện tại và các tiến trình con; đặt lại ở Terminal mới nếu cần. Script hiện có fallback tới đường dẫn trên.

Môi trường tham chiếu của repository là CoppeliaSim Edu 4.10.0 rev0 và Python 3.12. Phiên bản khác cần kiểm tra tương thích API và scene; không mặc định đã được kiểm chứng.

### 3.4. Chọn interpreter trong IDE

```text
/home/rsc/Documents/Work_for_self/coppeliarobotics_simulation/.venv/bin/python
```

Tài liệu dùng `.venv/bin/python` trực tiếp nên không bắt buộc activate môi trường bằng `source`.

## 4. Chạy một robot bằng hai Terminal

Mục tiêu: chạy `tc01_single`, dùng định vị L0 và không inject lỗi truyền thông để tập trung quan sát luồng cơ bản.

### 4.1. Terminal 1: mở simulator và scene

```bash
cd /home/rsc/Documents/Work_for_self/coppeliarobotics_simulation
bash open_project.sh
```

Scene được mở là `simulation/warehouse.ttt`. Giữ simulation ở **Stopped** trước khi chạy controller.

Trong scene hierarchy, mở `Warehouse`:

```text
Warehouse
├── Environment
├── Racks
├── Stations
├── Traffic
├── Navigation
├── UWB
├── Robots
├── Cameras
└── FleetBridge
```

Tìm các đối tượng sau để làm quen:

```text
/Warehouse/Robots/AMR_01
/Warehouse/Navigation/Home_01
/Warehouse/FleetBridge
```

Chúng lần lượt là robot, vị trí home trong graph và script cầu nối. `open_project.sh` chỉ mở scene; nó chưa chạy fleet controller.

### 4.2. Terminal 2: chạy Python

```bash
cd /home/rsc/Documents/Work_for_self/coppeliarobotics_simulation

.venv/bin/python main.py \
  --backend coppelia \
  --scenario tc01_single \
  --realtime \
  --dashboard 8080
```

| Đối số | Ý nghĩa |
| --- | --- |
| `--backend coppelia` | Điều khiển simulator qua adapter |
| `--scenario tc01_single` | Chọn bài một robot |
| `--realtime` | Thêm nhịp chờ theo timestep để dễ quan sát |
| `--dashboard 8080` | Mở dashboard HTTP localhost |

`--realtime` của runner không bảo đảm simulation time bằng chính xác wall-clock time: tính toán, rendering và RPC còn tốn thời gian.

Mở trình duyệt tại **http://127.0.0.1:8080**. Cổng `8080` là dashboard; cổng `23000` là ZeroMQ, hai cổng phục vụ hai mục đích khác nhau.

Nhiệm vụ:

```text
AMR_01: Home_01 → Pickup_A → Drop_A → Home_01
```

Quan sát Python tự Start, robot đến trạm, dừng phục vụ, quay về home và chương trình in kết quả. Khi controller kết thúc, dashboard đóng; simulator mở ở Terminal 1 vẫn được giữ lại.

**Runner nạp lại scene đã lưu trên đĩa trước khi chạy.** Lưu riêng những thay đổi GUI có chủ đích trước khi chạy, vì chỉnh sửa chưa lưu sẽ bị thay thế.

## 5. Chạy demo và tự giao nhiệm vụ

### 5.1. Demo ba robot với simulator đang mở

Sau khi bài trước kết thúc và simulation đã Stopped, dùng Terminal 2:

```bash
.venv/bin/python main.py \
  --backend coppelia \
  --scenario demo \
  --realtime \
  --dashboard 8080
```

Demo dùng timed coordination, UWB L2 và ba task có payload 1000/600/0 kg. Các robot có thể chạy đồng thời khi lịch cho phép.

### 5.2. Cách một lệnh tự mở và đóng simulator

Đóng phiên simulator ở Terminal 1 trước khi dùng cách này:

```bash
bash run_demo.sh demo
```

Launcher tự mở simulator, chạy controller và đóng simulator do nó tạo khi kết thúc. Ctrl+C trong Terminal để kết thúc phiên. Launcher không dừng ứng dụng khác để chiếm cổng.

Không dùng `run_demo.sh` đồng thời với một simulator khác đã chiếm cổng `23000`; khi đó hãy dùng cách hai Terminal.

### 5.3. Tự giao task

Với simulator đang mở và Stopped:

```bash
.venv/bin/python main.py \
  --backend coppelia \
  --scenario interactive \
  --realtime \
  --dashboard 8080
```

Hoặc, nếu chưa mở simulator:

```bash
bash run_demo.sh interactive
```

Trên dashboard:

1. Chọn `AMR_01`.
2. Chọn trạm `Pickup_A`.
3. Đặt tải `0 kg` trong lần học đầu.
4. Bấm **Giao nhiệm vụ**.
5. Quan sát robot đến trạm rồi về home.
6. Sau đó giao thêm task cho robot thứ hai.

| Trạng thái | Ý nghĩa |
| --- | --- |
| `QUEUED` | Lệnh đã vào hàng đợi |
| `APPLIED` | Backend đã áp dụng lệnh trên simulation thread |
| `REJECTED` | Lệnh bị từ chối; xem lý do |
| Task hoàn tất | Robot hoàn thành vòng đời task theo mode |

`APPLIED` **không** có nghĩa task đã hoàn tất. HTTP 202 chỉ xác nhận enqueue.

Trong timed mode, Tạm dừng yêu cầu giảm phase scale chung; không phải dừng tức thời. Tiếp tục không xóa FAULT đã latch. Phiên interactive có giới hạn 3600 s simulation, không nhất thiết là đúng một giờ wall-clock.

## 6. Tạo scene và chương trình đầu tiên

### 6.1. Scene khác với thư mục mã nguồn

| Thành phần | Nội dung |
| --- | --- |
| `.ttt` | Scene: môi trường, model, script nhúng, views |
| `.ttm` | Một model có thể đưa vào scene |
| Thư mục repository | Python, Lua nguồn, JSON, launcher, dashboard, tests |

Trong dự án đã có `simulation/warehouse.ttt` và `simulation/models/amr.ttm`. Chỉ load model robot vào scene khác chưa tạo graph, task hoặc toàn bộ hợp đồng mà fleet controller cần.

### 6.2. Tạo nơi thực hành riêng

Từ thư mục gốc:

```bash
mkdir -p learning
```

Sau khi controller đã kết thúc:

1. Giữ một CoppeliaSim chạy ở cổng `23000`.
2. Chọn **File → New scene** trong simulator; tên menu có thể khác theo phiên bản.
3. Lưu scene riêng tại `learning/01_motion.ttt`.
4. Giữ simulation Stopped.
5. Không chạy `main.py` trong bài riêng này, vì adapter của nó nạp lại `warehouse.ttt`.

### 6.3. Bài đi thẳng đầu tiên

Ví dụ dưới đây là **bài thực hành đề xuất, chưa chạy trên GUI trong đợt điều tra**. Nó tạo cuboid static rồi cập nhật pose trực tiếp, chưa dùng bánh xe hoặc định vị. Chạy trong scene học riêng, không chạy trên scene kho đang điều khiển.

Tạo `learning/01_motion.py`:

```python
"""Move a static cuboid along world +X using localhost ZeroMQ stepping.

Requires a stopped learning scene. This is pose control, not wheel dynamics.
"""

import time

from coppeliasim_zmqremoteapi_client import RemoteAPIClient


SIMULATION_STEP_S = 0.05
MOTION_DURATION_S = 5.0
ROBOT_SPEED_MPS = 0.2


def main() -> None:
    """Create LearningRobot and move it for five simulation seconds."""
    client = RemoteAPIClient(host="127.0.0.1", port=23000)

    try:
        sim = client.require("sim")
        if sim.getSimulationState() != sim.simulation_stopped:
            raise RuntimeError("Stop the learning scene before running")

        existing_robot = sim.getObject("/LearningRobot", {"noError": True})
        if existing_robot != -1:
            raise RuntimeError("LearningRobot exists; use a fresh learning scene")

        robot_handle = sim.createPrimitiveShape(
            sim.primitiveshape_cuboid,
            [0.6, 0.5, 0.22],
            0,
        )
        sim.setObjectAlias(robot_handle, "LearningRobot")

        # Static body: this exercise owns pose instead of using rigid-body forces.
        sim.setObjectInt32Param(robot_handle, sim.shapeintparam_static, 1)
        sim.setObjectPosition(robot_handle, sim.handle_world, [0.0, 0.0, 0.2])
        sim.setFloatParam(sim.floatparam_simulation_time_step, SIMULATION_STEP_S)
        sim.setStepping(True)
        sim.startSimulation()

        try:
            while sim.getSimulationTime() < MOTION_DURATION_S:
                position_m = sim.getObjectPosition(robot_handle, sim.handle_world)
                position_m[0] += ROBOT_SPEED_MPS * sim.getSimulationTimeStep()
                sim.setObjectPosition(robot_handle, sim.handle_world, position_m)
                sim.step()
                time.sleep(SIMULATION_STEP_S)
        finally:
            sim.stopSimulation()
    finally:
        client.socket.close(linger=0)
        client.context.term()


if __name__ == "__main__":
    main()
```

Chạy từ thư mục gốc:

```bash
.venv/bin/python learning/01_motion.py
```

Nguyên lý là `vị trí mới = vị trí cũ + vận tốc × timestep`. Bài này đi khoảng `0,2 × 5 = 1 m`. Simulator có thể khôi phục vị trí khi Stop; quan sát trong lúc simulation đang chạy. Nếu chạy lại, dùng scene trống hoặc xóa riêng `LearningRobot` trong scene học; ví dụ chủ động từ chối tạo robot trùng tên.

Bài tập tiếp theo: giảm tốc độ xuống 0,1 m/s; đổi cập nhật từ `position_m[0]` sang `position_m[1]`; dùng vận tốc âm để đảo chiều. Mục tiêu là hiểu world X/Y, timestep và stepping trước khi học robot đầy đủ.

## 7. Cách repository dựng kho và robot

[tools/build_scene.py](../tools/build_scene.py) dựng scene bằng API simulator theo thứ tự:

```text
Đọc cấu hình → sàn/tường → kệ → đường/trạm/parking
→ anchors → 10 robot → FleetBridge → camera → lưu .ttt/.ttm
```

Robot có chassis, deck, UWB tag, bốn wheel joints, hình bánh/roller và bốn proximity sensors. Quy ước bánh:

| Tên | Vị trí |
| --- | --- |
| FL | Trước trái |
| FR | Trước phải |
| RL | Sau trái |
| RR | Sau phải |

Lua cập nhật chassis theo world velocity rồi đổi world→body để hoạt họa bánh. Wheel joints chưa tạo lực đẩy thân robot bằng mô phỏng tiếp xúc.

**Kích thước chassis được viết trực tiếp trong builder là `[0.6, 0.5, 0.22]` m.** Đổi `footprint` trong JSON chưa tự đổi thân 3D. Thay hình học robot cần kiểm tra đồng bộ body, circle radius, vị trí bánh, cảm biến, tag, layout và builder.

Khi đã hiểu và muốn tái dựng scene, đóng simulator đang chiếm cổng và chạy:

```bash
.venv/bin/python tools/with_sim.py --gui -- \
  .venv/bin/python tools/build_scene.py
```

**Lệnh thay thế scene/model được sinh:** `simulation/warehouse.ttt` và `simulation/models/amr.ttm`. Lưu bản sao các thay đổi GUI/model muốn giữ trước khi dùng. Không cần build lại để chạy scenario có sẵn.

## 8. Hiểu bản đồ và tìm đường A*

Scene 3D dùng cho mô phỏng/quan sát; graph trong [warehouse.json](../config/warehouse.json) dùng để tìm đường. Vẽ đường trên sàn chưa tự tạo một cạnh graph.

```text
NW ───────── NC ───────── NE
│            │            │
MW ───────── MC ───────── ME
│            │            │
SW ───────── SC ───────── SE
```

Các nhánh parking nối vào graph chính. Node có tọa độ XY theo world frame, đơn vị mét. Station alias ánh xạ sang node, ví dụ `Pickup_A → MW = (-7, 0)`, `Drop_A → ME = (7, 0)`.

[planning/astar.py](../planning/astar.py) dùng `f(n) = g(n) + h(n)`: chi phí đã đi cộng khoảng cách Euclidean đến đích. Chi phí cạnh là chiều dài, nên thuật toán tối ưu chiều dài tuyến; chưa trực tiếp tối ưu thời gian hay năng lượng.

Chạy thử không cần simulator:

```bash
.venv/bin/python - <<'PY'
from config.validation import load_json
from planning.astar import astar
from planning.graph import Graph

world = load_json("config/warehouse.json")
graph = Graph(world)
print(astar(graph, "Pickup_A", "Drop_A"))
PY
```

Với graph hiện có, tuyến ngắn nhất là `MW → MC → ME`. Đây là kết quả dự kiến từ graph, không phải phép kiểm thử GUI. Task đầy đủ còn ghép tuyến tới các stops và quay về home.

## 9. Tự tạo scenario

Tạo `config/scenarios/learn_single.json`, giữ nguyên file testcase gốc:

```json
{
  "name": "learn_single",
  "duration_s": 300,
  "seed": 42,
  "robots": 1,
  "localization": {
    "mode": "L0"
  },
  "transport": {
    "delay_s": 0,
    "loss": 0,
    "duplicate": 0
  },
  "service_s": 1,
  "tasks": [
    {
      "id": "LEARN-001",
      "robot": "AMR_01",
      "stops": ["Pickup_A", "Drop_A"]
    }
  ]
}
```

| Trường | Ý nghĩa |
| --- | --- |
| `duration_s` | Giới hạn thời gian simulation |
| `seed` | Seed cho các thành phần ngẫu nhiên |
| `robots` | Số robot hoạt động; scene hiện chứa tối đa 10 |
| `localization` | Nguồn/mô hình vị trí dùng điều khiển |
| `transport` | Delay, loss, duplicate của transport mô phỏng |
| `service_s` | Thời gian phục vụ: simulation seconds ở atomic, phase seconds ở timed |
| `tasks` | Nhiệm vụ; ID phải duy nhất |

Scenario này dùng **atomic mode** vì không có `coordination: timed`.

Kiểm tra mock trước:

```bash
.venv/bin/python main.py --backend mock --scenario learn_single
```

Sau đó mở lại scene kho với `open_project.sh`, giữ Stopped và chạy:

```bash
.venv/bin/python main.py \
  --backend coppelia \
  --scenario learn_single \
  --realtime \
  --dashboard 8080
```

Thử đổi một stop thành `Station_C`; dự đoán tuyến trước khi quan sát. Nếu muốn học timed scenario, bắt đầu từ bản sao `demo.json` để giữ đầy đủ cấu hình liên quan.

## 10. Học điều phối nhiều robot

| Nội dung | Atomic | Timed |
| --- | --- | --- |
| Scenario tiêu biểu | `demo_legacy`, `fleet10`, các TC | `demo`, `interactive` |
| Đặt chỗ | Bundle node/edge/zone của toàn hành trình | Quỹ đạo theo thời gian |
| Đường về home | Trong bundle | Trong lịch quỹ đạo |
| Tuyến giao nhau | Thường phải chờ nhau đến hết chuyến | Có thể dùng chung vị trí ở thời điểm khác nhau |
| Thực thi | Bám waypoint baseline | Bám quintic trajectory |
| Dashboard task/pause | Giám sát | Hỗ trợ điều khiển |

### 10.1. Atomic: xin đủ quyền trước khi đi

Robot chỉ được cấp khi toàn bộ bundle tài nguyên cần thiết rảnh. Cạnh hai chiều dùng khóa chuẩn hóa chung để ngăn đối đầu. FIFO ưu tiên yêu cầu cũ trên tài nguyên giao nhau.

Bundle được giữ cả đường về. Ra khỏi X1 chỉ đổi trạng thái zone OCCUPIED→RESERVED, chưa giải phóng toàn bundle. RELEASE cần token khớp và clearance hợp lệ ở home. Mất heartbeat giữ BLOCKED; không tự trả khóa để robot khác đi vào vùng chưa được xác nhận clear.

Đọc `fleet/reservation_table.py`, `fleet/traffic_manager.py`, `fleet/fleet_manager.py`.

### 10.2. Timed: cùng vị trí, khác thời điểm

Planner tạo quỹ đạo và thử dịch thời điểm khởi hành để tránh xung đột với các quỹ đạo đã đặt chỗ. Robot được biểu diễn bằng circle cộng tracking envelope. Kiểm tra xét chuyển động giữa samples, không chỉ khoảng cách tại các snapshot.

Quỹ đạo quintic rest-to-rest chạy từ nghỉ đến nghỉ trên mỗi cạnh; mọi waypoint đều dừng, chưa bo cua liên tục. Trần tốc độ không có nghĩa robot luôn đạt tốc độ đó. Jerk được giới hạn trên trajectory tham chiếu, chưa được bảo đảm cho mọi lệnh thực thi sau tracking/phase changes/phanh lỗi.

Đọc `planning/timed_trajectory.py`, `fleet/parallel_fleet.py`, `robot/motion_profile.py`, `robot/adaptive_cruise.py`.

### 10.3. Ba loại thời gian

| Đồng hồ | Công dụng |
| --- | --- |
| Simulation time | Tuổi dữ liệu cảm biến, heartbeat, watchdog, thời lượng run |
| Phase time | Tiến độ chung của trajectory timed |
| Wall-clock time | Nhịp chờ, timeout khởi động/RPC và thời gian người dùng chờ |

Nếu timestep là 0,05 s và phase scale là 0,5 thì phase tiến 0,025 s mỗi tick. ACC hạn chế scale chung, nên một robot bị hạn chế có thể làm chậm cả đội. Pause giảm scale; Resume không xóa fault latch.

Timed planner hiện chủ yếu dịch departure trên tuyến cố định; chưa chèn chờ giữa đường, rolling replan hoặc tìm mọi cách chọn tuyến/thứ tự. `PLANNING_WAIT` có thể xuất hiện dù một giải pháp khác về tuyến/thứ tự tồn tại.

Thực hành theo thứ tự: `tc01_single → tc02_x1 → tc03_fifo → tc04_head_on → demo_legacy → demo`. Không chuyển semantics release/timeout của atomic sang timed.

## 11. Học định vị UWB và xử lý lỗi

| Mức | Ý nghĩa |
| --- | --- |
| L0 | Dùng simulator truth trực tiếp, được chọn rõ ràng |
| L1 | Gaussian noise lên vị trí XY |
| L2 | Khoảng cách 3D tới anchors, tính XY với tag height đã biết |
| L3 | L2 cộng bias/outliers theo mô hình NLOS |

```text
Truth → sinh ranges → noise/dropout/delay → multilateration → estimate
Truth → evaluator độc lập để tính sai số
```

Trong L1/L2/L3, evaluator không sửa estimate bằng truth. Yaw vẫn lấy từ simulator ở mọi mức; UWB của dự án chưa tự đo hướng. Đây là mô hình noise/range, chưa phải mô phỏng RF đầy đủ.

Đọc [localization/uwb_simulator.py](../localization/uwb_simulator.py). Phân biệt measurement timestamp, receipt timestamp, uncertainty, validity và tuổi mẫu theo simulation time.

Khi chưa có simulator mở, lần lượt chạy từng lệnh, đợi phiên trước kết thúc:

```bash
bash run_demo.sh tc06_uwb_l1
bash run_demo.sh tc06_uwb_l2
bash run_demo.sh tc06_uwb_l3
```

Các bài lỗi:

| Scenario | Nội dung |
| --- | --- |
| `tc05_obstacle` | Vật cản và phản ứng cục bộ |
| `tc07_transport` | Delay/loss/duplicate thông điệp |
| `tc06_uwb_bad` | Định vị không đạt yêu cầu |
| `tc08_heartbeat` | Mất heartbeat |

Hai bài cuối mong đợi FAULT/BLOCKED và vẫn không collision/violation; hoàn thành 0 task có thể đúng tiêu chí. Transport impairment không mô phỏng toàn bộ mạng Wi-Fi; ZeroMQ motion link vẫn là localhost trực tiếp.

## 12. Đọc kết quả và kiểm thử

Mỗi run tạo một thư mục mới trong `results`:

| File | Nội dung |
| --- | --- |
| `manifest.json` | Cấu hình hiệu lực, seed, môi trường và backend |
| `metrics.json` | Kết quả tổng hợp và acceptance |
| `tasks.csv` | Thông tin nhiệm vụ |
| `telemetry.csv` | Trạng thái theo thời gian |
| `events.jsonl` | Các sự kiện để truy nguyên lỗi |

Bài nominal cần đủ task, về home theo vòng đời và không geometric/native collision hoặc reservation violation. Expected-fault cần đạt điều kiện lỗi dự kiến, vẫn không collision/violation. Không chỉ nhìn chuyển động rồi kết luận pass.

Reservation violation của timed kiểm tracking envelope; atomic kiểm ownership zone. Hai tiêu chí khác nhau, không so như cùng một phép đo. Native collision của mock không thay thế kiểm tra native collision trong simulator.

Chạy tests:

```bash
.venv/bin/python -m pytest -q
```

Chạy mock suite:

```bash
.venv/bin/python tools/run_suite.py \
  --backend mock \
  --scenarios tc01_single demo_legacy demo \
  --seeds 42
```

Khi cổng `23000` chưa có simulator khác sử dụng:

```bash
.venv/bin/python tools/with_sim.py --gui -- \
  .venv/bin/python tools/run_suite.py \
  --backend coppelia \
  --scenarios tc01_single demo \
  --seeds 42
```

Suite tạo report mới có timestamp. Nếu chỉ định `--report`, chọn tên chưa tồn tại; công cụ từ chối ghi đè. Exit code của runner là 0 khi accepted và 2 khi run hoàn tất nhưng không đạt; lỗi runtime có thể kết thúc bằng exception.

Mock kiểm logic, không chứng minh geometry/API/scene trên CoppeliaSim. HTTP tests không chứng minh layout và thao tác click trong browser.

## 13. Quy trình sửa cấu hình, Lua và scene

| Muốn đổi | File bắt đầu |
| --- | --- |
| Task, số robot, lỗi thí nghiệm | `config/scenarios/*.json` |
| Thông số robot | `config/robots.json` và overrides của scenario |
| Kho, graph, anchors | `config/warehouse.json` |
| Robot/scene được sinh | `tools/build_scene.py` |
| Routing | `planning/astar.py` |
| Atomic coordination | `fleet/traffic_manager.py`, `fleet/reservation_table.py` |
| Timed coordination | `fleet/parallel_fleet.py`, `planning/timed_trajectory.py` |
| Bridge | `simulation/scripts/fleet_bridge.lua` |
| Dashboard | `dashboard/index.html`, `styles.css`, `app.js` |

### 13.1. Cấu hình hiệu lực

```text
robots.json → scenario.robot_overrides → profile payload khi nhận timed task
```

Overrides cập nhật khóa ở cấp trên cùng, không deep merge. Nếu override `motion`, phải khai báo đầy đủ object bắt buộc. Xem manifest để biết cấu hình thực sự dùng. `scenario.robots` quyết định số robot hoạt động; đừng chỉ sửa `count` trong robots.json.

Không tăng uncertainty/tracking/timeout thresholds tùy ý để né lỗi. Kiểm tra nguyên nhân trước và giữ các đơn vị, frames, clocks đúng hợp đồng.

### 13.2. Sửa Lua

Sửa `.lua` nguồn chưa thay code đã nhúng trong `.ttt`. Sau khi lưu các thay đổi scene muốn giữ và đóng simulator đang chiếm cổng:

```bash
.venv/bin/python tools/with_sim.py --gui -- \
  .venv/bin/python tools/update_scene.py
```

Công cụ này cập nhật Lua trong saved scene, giữ geometry/camera/model. Sau đó kiểm tra source nhúng, configure lặp, idle và watchdog:

```bash
.venv/bin/python tools/with_sim.py --gui -- \
  .venv/bin/python tools/validate_scene.py
```

Các lệnh trên là hướng dẫn tái lập, chưa được thực thi trong lần tổng hợp tài liệu này.

### 13.3. Sửa geometry

Builder cần dựng lại asset liên quan; lưu bản sao trước khi chạy vì build thay `.ttt`/`.ttm`. Adapter kiểm warehouse config nhúng trong scene khớp JSON. Chỉ sửa JSON hoặc chỉ di chuyển vật thể GUI chưa bảo đảm geometry điều hướng, cảm biến và evaluator đồng bộ.

Quy trình: xác định thay đổi → sửa nguồn/cấu hình → build/update asset phù hợp → kiểm tra saved scene → focused tests → mock → CoppeliaSim → đọc logs/metrics. Không regenerate asset không liên quan.

## 14. Lỗi thường gặp

| Hiện tượng | Kiểm tra/cách xử lý |
| --- | --- |
| Bấm Play, robot đứng yên | Chạy controller Python; scene chưa tự giao task |
| Simulation đang chạy | Stop, đợi dừng hẳn rồi chạy controller |
| Cổng 23000 đã dùng | Dùng simulator hiện có qua Terminal 2, hoặc đóng đúng phiên trước khi dùng launcher |
| Dashboard không vào được | Kiểm tra controller còn chạy và có `--dashboard 8080` |
| Thiếu zmq/cbor2 | Dùng `.venv/bin/python`, launcher và dependencies của dự án |
| ZeroMQ timeout | Kiểm tra simulator, addon ZMQ, cổng và simulator log |
| GUI edits biến mất | Runner nạp scene đã lưu trên đĩa |
| Đổi tốc độ nhưng không thấy tác dụng | Kiểm tra overrides, edge limits, payload, trajectory và ACC |
| WAITING | Có thể đang chờ quyền atomic hoặc departure slot timed |
| PLANNING_WAIT | Chưa tìm được lịch phù hợp; xem route/home chắn và cấu hình |
| ACC_LIMIT | Hạn chế nhịp theo khoảng trống, chưa nhất thiết là FAULT |
| TRACKING_ENVELOPE / LOCALIZATION_UNCERTAIN | Xem events và định vị; không tùy tiện nới ngưỡng |
| Resume vẫn FAULT | Resume không xóa latched fault; kiểm tra rồi khởi chạy lại thí nghiệm |
| warehouse.json differs from saved scene | Geometry JSON và saved scene chưa đồng bộ; xem quy trình build |

Không kill tùy tiện listener của cổng để chạy dự án. Khi lỗi, đọc `events.jsonl` của đúng run và `results/simulator_*.log` của launcher tương ứng.

## 15. Lộ trình học và tiêu chí hoàn thành

| Buổi | Thực hành | Tự kiểm tra kiến thức |
| --- | --- | --- |
| 1 | Mở scene, chạy `tc01_single` | Phân biệt simulator và controller |
| 2 | Scene riêng, chương trình đi thẳng | Hiểu pose, world frame, velocity, timestep |
| 3 | Graph và A* riêng | Giải thích được tuyến giữa hai trạm |
| 4 | Tạo `learn_single.json` | Tự đổi task và đọc kết quả |
| 5 | X1, FIFO, head-on | Hiểu vì sao robot chờ quyền |
| 6 | `demo_legacy` và `demo` | Phân biệt atomic/timed, simulation/phase time |
| 7 | L0→L1→L2→L3 | Phân biệt truth/estimate, trễ và uncertainty |
| 8 | Obstacle, heartbeat, transport | Giải thích được hành vi lỗi |
| 9 | Interactive dashboard | Phân biệt QUEUED/APPLIED/task completion |
| 10 | Tests, metrics, build/update | Tự kiểm chứng một thay đổi nhỏ |

Thứ tự đọc mã:

```text
config/scenarios/tc01_single.json
→ main.py
→ adapters/coppeliasim_adapter.py
→ simulation/scripts/fleet_bridge.lua
→ planning/graph.py và planning/astar.py
→ robot/robot_agent.py và robot/navigation.py
→ fleet/fleet_manager.py
→ planning/timed_trajectory.py và fleet/parallel_fleet.py
→ localization/uwb_simulator.py
→ tools/dashboard.py và dashboard/*
```

Khi tự xây dựng lại từ đầu, tiến từng mức: vật thể chuyển động → một robot bám waypoint → graph/A* → vòng đời task → atomic nhiều robot → cảm biến/định vị/lỗi → timed trajectory/ACC → dashboard/evidence. Mỗi mức cần có đầu vào, đầu ra và tiêu chí kiểm tra trước khi thêm mức kế tiếp.

Bạn có thể coi giai đoạn học này hoàn thành khi tự tạo được một scenario, giải thích được tuyến và quyền di chuyển, chạy được cả mock/CoppeliaSim, đọc được manifest/metrics và truy được nguyên nhân một lỗi dự kiến. Đây là mức hiểu dự án mô phỏng; không phải nghiệm thu robot phần cứng.

## 16. Bằng chứng đã chạy và tài liệu tham khảo

### 16.1. Đợt điều tra ngày 05/11/2026

| Lệnh đã thực chạy | Kết quả ghi nhận |
| --- | --- |
| `.venv/bin/python -m pip check` | `No broken requirements found.` |
| `.venv/bin/python -m pytest -q --tb=short` | **110 passed in 18.56s**, sau khi cho phép socket localhost |
| `bash -n setup.sh run_demo.sh open_project.sh` | Exit code 0 |

Lượt pytest đầu trong sandbox hạn chế socket có 93 passed, 1 failed và 16 errors, với lỗi tạo socket localhost. Lượt chạy lại có quyền socket localhost đạt 110 tests như trên. Không dùng lỗi môi trường của lượt đầu để suy ra dashboard bị lỗi chức năng.

Mock suite đã thực chạy:

```bash
.venv/bin/python tools/run_suite.py \
  --backend mock \
  --scenarios tc01_single demo_legacy demo tc04_head_on tc05_obstacle tc07_transport \
  --seeds 42
```

Kết quả: **6/6 accepted**, exit code 0. [Report ngày 05/11/2026](../results/20261105T110041030728Z_suite_mock.json) trỏ tới output từng run. Không ghi đè báo cáo nghiệm thu cũ.

Chưa chạy GUI CoppeliaSim, chưa kiểm tra layout/click trình duyệt và chưa chạy ví dụ `learning/01_motion.py` trong đợt điều tra đó. Việc tổng hợp file ngày 09/11/2026 không chạy lại bộ nghiệm thu. Các lệnh hướng dẫn không được đánh dấu PASS nếu chưa thực thi.

### 16.2. Tài liệu trong repository

- [README: cách vận hành hiện có](../README.md).
- [Thuật toán và công thức](../algorithm/algorithms.md).
- [Thiết kế atomic baseline](IMPLEMENTATION.md).
- [Bằng chứng baseline lịch sử](VALIDATION.md).
- [Bằng chứng timed mode lịch sử](PARALLEL_VALIDATION.md).
- [Engineering review và các giới hạn kiểm chứng](ENGINEERING_REVIEW.md).

Các báo cáo lịch sử chứng minh những lượt chạy được ghi nhận tại thời điểm đó; không tự chứng minh mã sau này luôn đạt.

### 16.3. Tài liệu CoppeliaSim chính thức

- [ZeroMQ remote API](https://manual.coppeliarobotics.com/en/zmqRemoteApiOverview.htm): kết nối Python và stepping.
- [Scenes and models](https://manual.coppeliarobotics.com/en/scenesAndModels.htm): phân biệt `.ttt` và `.ttm`.
- [Simulation](https://manual.coppeliarobotics.com/en/simulation.htm): trạng thái mô phỏng, timestep và stepping.

Đối chiếu manual của bản cài khi đổi phiên bản. Dự án hiện không chứng minh an toàn người, UWB RF thực, phanh động lực học, worst-case latency hoặc khả năng vận hành tải tấn của phần cứng.
