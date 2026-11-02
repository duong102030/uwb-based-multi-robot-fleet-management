# UWB warehouse fleet — CoppeliaSim Edu

Kho 18 × 12 m, 4 cụm kệ, 5 trạm, giao lộ X1/X2, 4 UWB anchors và 3 AMR mặc định. Scene chứa 10 robot để bật theo cấu hình. Demo mới dùng điều phối quỹ đạo không gian–thời gian để 3 robot chạy song song, ACC điều chỉnh tốc độ theo khoảng trống, profile tải/phanh và UWB L2 có trễ. Các testcase baseline vẫn dùng atomic reservation. Thuật toán và công thức: [algorithm/algorithms.md](algorithm/algorithms.md).

## Chạy ngay trên máy của bạn

Môi trường Python đã được tạo trong .venv. Mở Terminal:

~~~bash
cd /home/rsc/Documents/Work_for_self/coppeliarobotics_simulation
./run_demo.sh
~~~

Lệnh này mở CoppeliaSim, nạp scene và chạy Fleet Manager. Vào **http://127.0.0.1:8080** để xem dashboard bản đồ/trạng thái. Ba robot nhận nhiệm vụ với tải 1000/600/0 kg, di chuyển đồng thời khi lịch cho phép, rồi trở về ô đỗ; demo kết thúc khi 3 nhiệm vụ hoàn tất. Ctrl+C trong Terminal để dừng. Simulator do launcher tạo sẽ được đóng khi lệnh kết thúc.

Để giữ cửa sổ CoppeliaSim và thao tác project, dùng hai Terminal.

## Mở scene và chạy bằng hai Terminal

**Terminal 1:**

~~~bash
cd /home/rsc/Documents/Work_for_self/coppeliarobotics_simulation
./open_project.sh
~~~

Hoặc mở CoppeliaSim, chọn **File → Open scene…**, chọn:

~~~text
/home/rsc/Documents/Work_for_self/coppeliarobotics_simulation/simulation/warehouse.ttt
~~~

Trong scene hierarchy, mở Warehouse để thấy Environment, Racks, Stations, Traffic, Navigation, UWB, Robots, Cameras và FleetBridge. Camera mặc định nhìn tổng quan kho. Robot xanh/cam/tím; X1/X2 có màu và panel nhãn trạng thái.

**Terminal 2:**

~~~bash
cd /home/rsc/Documents/Work_for_self/coppeliarobotics_simulation
.venv/bin/python main.py --backend coppelia --scenario demo --realtime --dashboard 8080
~~~

Giữ simulation ở **Stopped** trước khi chạy lệnh. Python nạp lại scene gốc, tự Start, tiến từng bước và Stop. Bấm Play riêng chỉ mở simulation, không tự phân công nhiệm vụ. Chỉ chạy một Fleet Manager cho mỗi simulator.

## Giao nhiệm vụ trực tiếp trên dashboard

Để tự giao nhiệm vụ thay vì chạy danh sách demo có sẵn:

~~~bash
./run_demo.sh interactive
~~~

Mở **http://127.0.0.1:8080**, chọn robot, trạm và tải trọng (0–1500 kg), bấm **Giao nhiệm vụ**. Ví dụ giao AMR_01 đến Pickup_A, AMR_02 đến Pickup_B và AMR_03 đến Station_C. Mỗi robot thực hiện task rồi tự về home; task tiếp theo của cùng robot nằm trong hàng đợi. Receipt `APPLIED` xác nhận backend đã nhận task, không có nghĩa task đã hoàn thành.

Dashboard hiển thị vận tốc, tải, D safety, khoảng trống phía trước, nguồn/tuổi/sai số vị trí, tuyến và hàng đợi. Bật ground truth để đối chiếu với estimate. **Tạm dừng** giảm nhịp toàn đội; **Tiếp tục** khôi phục nhịp nếu không có FAULT. Phiên interactive chờ lệnh tối đa 3600 s simulation; Ctrl+C để kết thúc. Không dùng nút web thay cho dừng khẩn cấp phần cứng.

Muốn giữ cửa sổ simulator, dùng `./open_project.sh` và Terminal 2:

~~~bash
.venv/bin/python main.py --backend coppelia --scenario interactive --realtime --dashboard 8080
~~~

Trần tốc độ demo là 2 m/s không tải, 1.5 m/s có tải; đường ngắn, gia tốc và ACC có thể làm tốc độ thực tế thấp hơn. Đây là mô hình nhỏ 0.6 × 0.5 m; cấu hình payload không tự biến hình học robot thành xe công nghiệp tải tấn.

## Cài lại / chuyển máy

Ubuntu 24.04, Python 3.12, CoppeliaSim Edu 4.10.0 rev0:

~~~bash
./setup.sh
export COPPELIASIM_ROOT="/đường/dẫn/CoppeliaSim_Edu_V4_10_0_rev0_Ubuntu24_04"
./run_demo.sh
~~~

Launcher thêm .venv/bin vào PATH và chọn sandbox Lua, không yêu cầu cài Python package toàn hệ thống. Dependency được pin trong requirements.txt; test dependencies ở requirements-dev.txt.

## Các tùy chọn

~~~bash
./run_demo.sh tc02_x1
./run_demo.sh tc05_obstacle
./run_demo.sh tc06_uwb_l2
./run_demo.sh tc08_heartbeat
./run_demo.sh fleet10
~~~

Các scenario nằm trong config/scenarios. `demo` và `interactive` dùng timed coordination; `demo_legacy`, `fleet10` và các testcase TC giữ cơ chế atomic baseline. Với simulator đã mở, đổi --scenario, thêm --seed 43 hoặc --duration 300. Bỏ --realtime để chạy nhanh và tắt viewport trong thời gian kiểm thử; thêm --render nếu muốn xem ở chế độ nhanh.

- config/warehouse.json: tọa độ, graph, anchors, stations, parking.
- config/robots.json: footprint, tốc độ, gia tốc, tolerance, timeout, động học bánh.
- Scenario: robot count, task queue, service time, localization và communication impairments.
- L0: ground truth; L1: Gaussian noise vị trí; L2: range 3D + multilateration 2D, biết độ cao tag; L3: NLOS bias/outliers.
- Yaw lấy từ simulator ở mọi mode, UWB không đo hướng.
- tc06_uwb_bad và tc08_heartbeat: kết quả mong đợi là FAULT/BLOCKED an toàn.

## Kiểm thử và tái lập

~~~bash
.venv/bin/python -m pytest -q
.venv/bin/python tools/run_suite.py --backend mock --seeds 42 43 44
.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/run_suite.py --backend coppelia
~~~

Mock kiểm thử logic độc lập, không thay thế bằng chứng CoppeliaSim. Mỗi run ghi vào results: manifest cấu hình/phiên bản, telemetry.csv, events.jsonl, tasks.csv và metrics.json. Suite mặc định tạo report có timestamp trong results. Có thể chỉ định `--report`, nhưng đường dẫn đã tồn tại sẽ bị từ chối trước khi chạy; dùng tên mới cho mỗi lần kiểm thử. `results/suite_coppelia_final.json` là bằng chứng lịch sử của baseline, không phải kết quả của mã hiện tại. Exit code 0 khi đạt nghiệm thu; 2 khi không đạt.

Bằng chứng timed mode trước đợt cập nhật này: [docs/PARALLEL_VALIDATION.md](docs/PARALLEL_VALIDATION.md). Bằng chứng đợt cập nhật coding rules và follow-up documentation/naming: [docs/ENGINEERING_REVIEW.md](docs/ENGINEERING_REVIEW.md). Inventory source sau sửa: [source_rules_followup_20261102.json](results/source_rules_followup_20261102.json). Kết quả baseline cũ không tự chứng minh timed mode. Chạy riêng demo mới nhiều seed bằng:

~~~bash
.venv/bin/python tools/run_suite.py --backend mock --scenarios demo --seeds 42 43 44 --report "results/parallel_mock_$(date -u +%Y%m%dT%H%M%S).json"
~~~

Nếu chỉ sửa Lua bridge, cập nhật code trong scene đã lưu; công cụ này giữ nguyên hình học, camera và model:

~~~bash
.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/update_scene.py
~~~

Sau đó dùng `tools/validate_scene.py` trong launcher để kiểm tra source được nhúng, configure lặp, idle và watchdog. Nếu sửa hình học, dựng lại scene/model (thao tác này thay thế scene được sinh):

~~~bash
.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/build_scene.py
~~~

Model simulation/models/amr.ttm mở bằng **File → Load model…**. Fleet controller dùng naming/graph của scene warehouse; thả model vào scene khác chưa tự tạo task/graph.

## Thiết kế và giới hạn

Robot **kinematic**: cập nhật pose qua vận tốc, hoạt họa 4 joint bằng động học mecanum, có chassis/rollers/proximity sensors/tag. Chưa kiểm chứng torque, ma sát roller, trượt hoặc phanh động lực học.

Trong các scenario **atomic baseline**, reservation cấp nguyên bundle hành trình, gồm đường về ô đỗ. Chỉ cấp khi toàn bộ node, edge vô hướng và zone đều rảnh. FIFO ưu tiên yêu cầu cũ trên tài nguyên giao nhau để ngăn starvation. Chính sách này loại bỏ hold-and-wait và head-on. Route không giao nhau có thể chạy đồng thời; route giao nhau thường chạy lần lượt. Chưa tối ưu throughput bằng reservation theo thời gian.

ENTER/EXIT dùng footprint và uncertainty. Zone đã thoát đổi về RESERVED, vẫn giữ bundle đến khi về parking và RELEASE hợp lệ. Token cũ/trùng không giải phóng quyền khác. Heartbeat timeout giữ BLOCKED. Phục hồi baseline bằng dừng simulator, kiểm tra sự cố và khởi chạy lại scene ban đầu; không tự xóa khóa trong phiên đang chạy.

Local Safety dùng proximity sensor CoppeliaSim cộng cảm biến hình học lý tưởng theo hướng chuyển động để bù blind spots; mock chỉ dùng cảm biến lý tưởng. Ground truth cho cảm biến này mô phỏng đo môi trường, không sửa pose định vị. Navigation và kiểm tra RELEASE dùng nguồn localization đã chọn. Evaluator đọc ground truth riêng để tính clearance/collision/reservation violations. Vật cản được khai báo trong scenario đóng cạnh liên quan đối với yêu cầu mới; robot đã có quyền dùng local stop.

Trong baseline và Lua watchdog khi mất controller, dừng kinematic có hiệu lực ngay tại timestep; khoảng phát hiện tính bảo thủ theo tốc độ/gia tốc. Không suy ra bảo đảm dừng robot thật. Clearance dùng hình tròn bao footprint bán kính 0.40 m; simulator còn kiểm tra collision chassis với nhóm vật cản.

**Timed mode mới:** các segment được đặt chỗ theo thời gian trên quỹ đạo quintic, không độc quyền cả tuyến đến hết task. Planner hiện dịch thời điểm khởi hành; chưa chèn chờ giữa đường hoặc rolling replan. ACC giảm nhịp chung của toàn fleet để giữ lịch tương đối, nên một robot bị hạn chế có thể làm cả đội chậm lại. Nhiễu lớn, tracking lỗi hoặc mất heartbeat latch FAULT và phanh theo profile; Resume không xóa lỗi. Lua watchdog khi mất hẳn Python vẫn dừng kinematic tức thời. Xem [thuật toán](algorithm/algorithms.md) và [kiểm chứng nâng cấp](docs/PARALLEL_VALIDATION.md).

Dashboard hỗ trợ giao nhiệm vụ và pause/resume trong timed mode; scenario atomic chỉ giám sát. Điều phối phân tán, ROS 2, firmware STM32/ESP32, phần cứng UWB và mecanum động lực học chính xác chưa triển khai. Xem docs/IMPLEMENTATION.md và docs/VALIDATION.md để đối chiếu REFERENCE.

## Hợp đồng cấu hình và dashboard

Cấu hình được kiểm tra trước khi tạo adapter hoặc mở output: số robot, tọa độ hữu hạn, graph/tuyến đi, anchors, tải, giới hạn chuyển động, thời gian và xác suất. JSON có NaN/Infinity hoặc số tràn bị từ chối. `robot_overrides` tiếp tục cập nhật ở cấp khóa trên cùng: nếu override `motion`, phải khai báo đầy đủ các trường của object này; không tự điền lực phanh hay khối lượng bị thiếu. Manifest lưu cấu hình hiệu lực.

Timed planner xét tối đa `planning_candidates_per_tick` ứng viên bị từ chối cho mỗi robot mỗi tick (mặc định 4); đây là ngân sách công việc, không phải giới hạn thời gian thực. Search tiếp tục ở tick sau; trong lúc còn search, fleet giảm phase scale về 0 theo giới hạn slew hiện có. Kết quả chỉ được commit trên simulation thread sau khi kiểm tra phiên bản lịch. `PLANNING` là đang tìm; `PLANNING_WAIT` là chưa tìm được lịch trong horizon.

Dashboard gồm `dashboard/index.html`, `styles.css`, `app.js`; backend chỉ phục vụ các asset được liệt kê. Polling giữ chu kỳ 500 ms, không chồng request; mất kết nối hiển thị dữ liệu cũ và khóa thao tác cho đến khi cập nhật hợp lệ. HTTP 202 chỉ là `QUEUED`; receipt sau đó là `APPLIED` hoặc `REJECTED`. HTTP thread không sửa fleet hoặc gọi `sim.step()`.

Estimate không hữu hạn hoặc timestamp sai gây `INVALID_LOCALIZATION`; bản đồ có thể giữ estimate hữu hạn gần nhất/ô home với trạng thái invalid để hiển thị. Giá trị này không trở thành localization hợp lệ, và không lấy ground truth để sửa estimate. Timed mode latch lỗi và phanh theo profile; atomic mode dừng và giữ quyền bị chặn.

## Xử lý lỗi

- Port 23000 đã dùng: dùng simulator đang mở + Terminal 2 hoặc đóng phiên cũ. Launcher không dừng ứng dụng khác.
- ZeroMQ timeout: kiểm tra CoppeliaSim và addon Connectivity → ZMQ remote API server, cổng khớp --port; dùng launcher --gui.
- Simulation đã chạy: nhấn Stop, đợi dừng hẳn rồi chạy Python.
- Python wrapper thiếu zmq/cbor2: dùng open_project.sh hoặc launcher để chọn .venv và sandbox Lua.
- Robot WAITING: timed mode chờ departure slot; `PLANNING_WAIT` nghĩa planner chưa tìm được lịch phù hợp hoặc tuyến bị robot đỗ chắn. Atomic baseline giữ cả route đến khi về parking.
- `ACC_LIMIT`: bộ điều khiển giảm nhịp do khoảng trống; không phải FAULT. `TRACKING_ENVELOPE` / `LOCALIZATION_UNCERTAIN`: dừng phiên và kiểm tra cấu hình, không tăng ngưỡng tùy ý để bỏ qua lỗi.
- FAULT/BLOCKED: xem events.jsonl. Đây là hành vi mong đợi trong testcase lỗi. Chạy demo để reset thí nghiệm.
- Sau khi sửa config hình học: dựng lại scene. Runner nạp scene trên đĩa; lưu chỉnh sửa GUI có chủ đích trước khi chạy.

Tham khảo [ZeroMQ API chính thức](https://manual.coppeliarobotics.com/en/zmqRemoteApiOverview.htm) và [Scenes and Models](https://manual.coppeliarobotics.com/en/scenesAndModels.htm).

![Ảnh render tổng quan từ scene CoppeliaSim](docs/warehouse_overview.png)
