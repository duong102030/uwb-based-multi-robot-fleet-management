# UWB warehouse fleet — CoppeliaSim Edu

Kho 18 × 12 m, 4 cụm kệ, 5 trạm, giao lộ X1/X2, 4 UWB anchors và 3 AMR mặc định. Scene chứa 10 robot để bật theo cấu hình. Fleet Manager Python dùng ZeroMQ, A*, reservation node/edge/zone, safety độc lập, định vị L0–L3, truyền thông delay/loss/duplicate và dashboard.

## Chạy ngay trên máy của bạn

Môi trường Python đã được tạo trong .venv. Mở Terminal:

~~~bash
cd /home/rsc/Documents/Work_for_self/coppeliarobotics_simulation
./run_demo.sh
~~~

Lệnh này mở CoppeliaSim, nạp scene và chạy Fleet Manager. Vào **http://127.0.0.1:8080** để xem dashboard bản đồ/trạng thái. Robot lấy/trả hàng rồi trở về ô đỗ; demo kết thúc khi 3 nhiệm vụ hoàn tất. Ctrl+C trong Terminal để dừng. Simulator do launcher tạo sẽ được đóng khi lệnh kết thúc.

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

Có 15 scenario trong config/scenarios. Với simulator đã mở, đổi --scenario, thêm --seed 43 hoặc --duration 300. Bỏ --realtime để chạy nhanh và tắt viewport trong thời gian kiểm thử; thêm --render nếu muốn xem ở chế độ nhanh.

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

Mock kiểm thử logic độc lập, không thay thế bằng chứng CoppeliaSim. Mỗi run ghi vào results: manifest cấu hình/phiên bản, telemetry.csv, events.jsonl, tasks.csv và metrics.json. Suite ghi results/suite_<backend>.json. Bộ kết quả chốt nằm ở results/suite_coppelia_final.json; các lần thử lỗi/ngắt trước đó được giữ riêng để truy vết. Exit code 0 khi đạt nghiệm thu; 2 khi không đạt.

Dựng lại scene/model sau khi đổi hình học hoặc Lua bridge:

~~~bash
.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/build_scene.py
~~~

Model simulation/models/amr.ttm mở bằng **File → Load model…**. Fleet controller dùng naming/graph của scene warehouse; thả model vào scene khác chưa tự tạo task/graph.

## Thiết kế và giới hạn

Robot **kinematic**: cập nhật pose qua vận tốc, hoạt họa 4 joint bằng động học mecanum, có chassis/rollers/proximity sensors/tag. Chưa kiểm chứng torque, ma sát roller, trượt hoặc phanh động lực học.

Reservation cấp nguyên bundle hành trình, gồm đường về ô đỗ. Chỉ cấp khi toàn bộ node, edge vô hướng và zone đều rảnh. FIFO ưu tiên yêu cầu cũ trên tài nguyên giao nhau để ngăn starvation. Chính sách này loại bỏ hold-and-wait và head-on. Route không giao nhau có thể chạy đồng thời; route giao nhau thường chạy lần lượt. Chưa tối ưu throughput bằng reservation theo thời gian.

ENTER/EXIT dùng footprint và uncertainty. Zone đã thoát đổi về RESERVED, vẫn giữ bundle đến khi về parking và RELEASE hợp lệ. Token cũ/trùng không giải phóng quyền khác. Heartbeat timeout giữ BLOCKED. Phục hồi baseline bằng dừng simulator, kiểm tra sự cố và khởi chạy lại scene ban đầu; không tự xóa khóa trong phiên đang chạy.

Local Safety dùng proximity sensor CoppeliaSim cộng cảm biến hình học lý tưởng theo hướng chuyển động để bù blind spots; mock chỉ dùng cảm biến lý tưởng. Ground truth cho cảm biến này mô phỏng đo môi trường, không sửa pose định vị. Navigation và kiểm tra RELEASE dùng nguồn localization đã chọn. Evaluator đọc ground truth riêng để tính clearance/collision/reservation violations. Vật cản được khai báo trong scenario đóng cạnh liên quan đối với yêu cầu mới; robot đã có quyền dùng local stop.

Dừng kinematic có hiệu lực ngay tại timestep; khoảng phát hiện tính bảo thủ theo tốc độ/gia tốc. Không suy ra bảo đảm dừng robot thật. Clearance dùng hình tròn bao footprint bán kính 0.40 m; simulator còn kiểm tra collision chassis với nhóm vật cản.

Dashboard giám sát chỉ đọc. Điều phối phân tán, ROS 2, firmware STM32/ESP32, phần cứng UWB và mecanum động lực học chính xác chưa triển khai. Xem docs/IMPLEMENTATION.md và docs/VALIDATION.md để đối chiếu REFERENCE.

## Xử lý lỗi

- Port 23000 đã dùng: dùng simulator đang mở + Terminal 2 hoặc đóng phiên cũ. Launcher không dừng ứng dụng khác.
- ZeroMQ timeout: kiểm tra CoppeliaSim và addon Connectivity → ZMQ remote API server, cổng khớp --port; dùng launcher --gui.
- Simulation đã chạy: nhấn Stop, đợi dừng hẳn rồi chạy Python.
- Python wrapper thiếu zmq/cbor2: dùng open_project.sh hoặc launcher để chọn .venv và sandbox Lua.
- Robot WAITING: xem owner X1/X2; baseline giữ cả route đến khi về parking.
- FAULT/BLOCKED: xem events.jsonl. Đây là hành vi mong đợi trong testcase lỗi. Chạy demo để reset thí nghiệm.
- Sau khi sửa config hình học: dựng lại scene. Runner nạp scene trên đĩa; lưu chỉnh sửa GUI có chủ đích trước khi chạy.

Tham khảo [ZeroMQ API chính thức](https://manual.coppeliarobotics.com/en/zmqRemoteApiOverview.htm) và [Scenes and Models](https://manual.coppeliarobotics.com/en/scenesAndModels.htm).

![Ảnh render tổng quan từ scene CoppeliaSim](docs/warehouse_overview.png)
