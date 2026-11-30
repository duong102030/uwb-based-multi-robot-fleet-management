# Câu hỏi và lời giải bảo vệ kỹ thuật — UWB Warehouse Fleet

Tài liệu ôn tập nguyên lý mobile robot, kiến trúc phần mềm và kiểm chứng của repository. Nội dung được đối chiếu với mã nguồn ngày 30/11/2026. Các câu hỏi trùng chủ đề trong trao đổi được gộp để tránh lặp lời giải.

Các ví dụ tính toán là minh họa lý thuyết theo tham số đã chỉ rõ. Kết quả thực nghiệm được dẫn từ báo cáo lịch sử kèm phạm vi của từng lần chạy. Phiên biên soạn này chỉ kiểm tra tài liệu và liên kết nguồn.

## Mục lục

1. [Bài toán, phạm vi và vận hành](#1-bai-toan)
2. [Nguyên lý chuyển động mobile robot](#2-mobile-robot)
3. [Lập tuyến và điều khiển bám quỹ đạo](#3-dieu-khien)
4. [Định vị và cảm biến](#4-dinh-vi)
5. [Điều phối đội robot](#5-dieu-phoi)
6. [Tải trọng, khoảng cách và dừng](#6-tai-trong)
7. [Server, giao thức và luồng thực thi](#7-giao-tiep)
8. [Kiểm chứng và câu hỏi phản biện](#8-kiem-chung)
9. [Trình tự demo và bản đồ mã nguồn](#9-demo)

<a id="1-bai-toan"></a>
## 1. Bài toán, phạm vi và vận hành

### Câu 01. Project giải quyết bài toán gì?

Hệ thống quản lý nhiều robot vận chuyển trong kho có lối đi và trạm dùng chung. Một nhiệm vụ gồm robot được chọn, danh sách trạm, tải trọng và hành trình trở về vị trí đỗ riêng. Fleet Manager chịu trách nhiệm chọn tuyến, điều phối quyền sử dụng không gian, tạo lệnh vận tốc, giám sát định vị và ghi kết quả.

Khó khăn xuất hiện khi các nhiệm vụ có tuyến giao nhau. Từng robot có đường đi hợp lệ vẫn có thể xung đột với robot khác nếu thời điểm di chuyển thiếu điều phối. Vì vậy cần kết hợp tính hợp lệ hình học với lịch di chuyển của cả đội.

**Nguồn triển khai** gồm `FleetManager.tick()`, `ParallelFleet.tick()` và `RobotAgent.assign()`. [Fleet atomic](../fleet/fleet_manager.py) · [Fleet timed](../fleet/parallel_fleet.py) · [Robot agent](../robot/robot_agent.py)

### Câu 02. Tiêu chí nào đánh giá hệ thống thành công?

`RunLogger.finish()` tổng hợp số nhiệm vụ hoàn thành, thời gian mô phỏng, throughput, va chạm hình học, va chạm native và vi phạm reservation. Với scenario thông thường, điều kiện `accepted` cần hoàn thành toàn bộ nhiệm vụ, không có FAULT và không có va chạm/vi phạm reservation. Với scenario khai báo `expected_fault`, tiêu chí chuyển sang trạng thái FAULT và tài nguyên BLOCKED, đồng thời vẫn yêu cầu các điều kiện không va chạm/vi phạm.

Các metric bổ sung gồm khoảng trống nhỏ nhất giữa robot, clearance với môi trường, RMSE định vị và mức độ chạy đồng thời. Đọc từng metric cùng định nghĩa của nó. Ví dụ `maximum_speed_mps` được ghi từ vận tốc lệnh, còn khoảng trống được tính từ pose truth phục vụ đánh giá.

**Nguồn triển khai** gồm `RunLogger.observe()` và `RunLogger.finish()`. [Logger và metric](../tools/run_logger.py)

### Câu 03. Phần nào do project xây dựng và phần nào sử dụng thư viện?

Repository chứa thuật toán A*, quản lý atomic/timed reservation, mô hình UWB, điều khiển bám, ACC, transport giả lập, HTTP dashboard, công cụ dựng scene và logger. CoppeliaSim cung cấp scene, object/joint, callback mô phỏng, truy vấn va chạm và Remote API. NumPy được sử dụng cho tính toán số, gồm least squares trong định vị và xử lý mẫu quỹ đạo.

Khi báo cáo đóng góp của cá nhân hoặc nhóm, cần đối chiếu lịch sử phát triển và phân công. Việc một module nằm trong repository chỉ xác nhận phạm vi mã nguồn đang có, chưa xác nhận tác giả cá nhân.

**Nguồn đối chiếu** gồm danh sách dependency và cấu trúc repository. [Dependencies](../requirements.txt) · [README](../README.md)

### Câu 04. Vì sao chạy `demo` thì robot tự chạy? Làm sao để robot chờ giao nhiệm vụ?

`demo.json` khai báo sẵn ba nhiệm vụ. Sau khi khởi tạo, scheduler có đầu vào để phân công và lập lịch. `interactive.json` có `tasks` rỗng và `interactive` bằng `true`, giữ phiên hoạt động để nhận nhiệm vụ từ dashboard.

Với simulator được mở bằng `./open_project.sh`, chờ trạng thái Stopped rồi chạy controller từ thư mục gốc repository bằng lệnh sau.

```bash
.venv/bin/python main.py --backend coppelia --scenario interactive --realtime --dashboard 8080
```

Dashboard cho chọn robot, trạm và tải trước khi gửi. Giới hạn phiên mặc định của scenario này là 3600 giây mô phỏng. Chỉ một controller điều khiển một simulator tại một thời điểm.

**Nguồn triển khai** gồm `main.run()`, cấu hình scenario và `ParallelFleet.submit()`. [Runner](../main.py) · [Demo](../config/scenarios/demo.json) · [Interactive](../config/scenarios/interactive.json) · [Nhận task](../fleet/parallel_fleet.py)

<a id="2-mobile-robot"></a>
## 2. Nguyên lý chuyển động mobile robot

### Câu 05. Robot dùng cấu hình chuyển động nào? Vì sao có thể đi ngang?

Mô hình động học sử dụng bốn bánh mecanum với bố trí X-roller. Mỗi bánh có con lăn nghiêng, cho phép chuyển động tiếp xúc tạo các thành phần theo phương dọc và ngang. Phối hợp chiều quay của bốn bánh làm các thành phần cộng hoặc triệt tiêu, tạo chuyển động tiến/lùi, ngang và quay.

Trong mặt phẳng, vận tốc thân có ba thành phần `(vx_body, vy_body, yaw_rate)`. Khả năng tạo vận tốc ngang giúp robot đổi hướng tịnh tiến trong kho trong khi giữ hướng thân. Khả năng động học này phù hợp với điều khiển holonomic đang được dùng trong project.

Project triển khai ánh xạ động học X-roller và hoạt ảnh joint bánh. Phạm vi kiểm chứng tương tác con lăn, ma sát và độ trượt được nêu ở Câu 12.

**Nguồn triển khai** gồm `MecanumController.wheels()` và `sysCall_actuation()`. [Động học Python](../robot/mecanum_controller.py) · [Lua bridge](../simulation/scripts/fleet_bridge.lua)

### Câu 06. Các hệ tọa độ và đơn vị được quy định thế nào?

| Đại lượng | Bố trí dữ liệu | Đơn vị và hệ quy chiếu |
| --- | --- | --- |
| Pose | `[x, y, yaw]` | m, m, rad trong hệ kho/world |
| Lệnh adapter | `[vx, vy, yaw_rate]` | m/s, m/s, rad/s trong hệ world |
| Vận tốc thân | `[vx_body, vy_body, omega]` | Tịnh tiến theo trục thân và quay quanh trục z |
| Tốc độ góc bánh | `[FL, FR, RL, RR]` | rad/s theo quy ước X-roller |
| Thứ tự bánh | Front Left, Front Right, Rear Left, Rear Right | Trước trái, trước phải, sau trái, sau phải |

Gọi góc thân trong world là `ψ`. Phép đổi vận tốc world sang body là phép quay góc `−ψ`.

```text
vx_body = cos(ψ) × vx_world + sin(ψ) × vy_world
vy_body = −sin(ψ) × vx_world + cos(ψ) × vy_world
```

Ví dụ `ψ = π/2`, vận tốc world `(0,5, 0)` m/s trở thành body `(0, −0,5)` m/s. Dashboard đổi dấu y khi vẽ SVG vì trục y màn hình hướng xuống. Lua dùng chỉ số mảng từ 1, Python đọc chuỗi theo chỉ số từ 0.

**Nguồn triển khai** gồm `MecanumController.world_to_body()`, `sysCall_actuation()` và mã render bản đồ. [Chuyển hệ tọa độ](../robot/mecanum_controller.py) · [Bridge](../simulation/scripts/fleet_bridge.lua) · [Dashboard](../dashboard/app.js)

### Câu 07. Tính tốc độ bốn bánh từ vận tốc thân như thế nào?

Đặt `r` là bán kính bánh, `lx`, `ly` là hai khoảng cách hình học từ tâm đến cụm bánh và `k = lx + ly`. Với vận tốc thân `(vx, vy, ω)`, ánh xạ của project là

```text
ω_FL = (vx − vy − kω) / r
ω_FR = (vx + vy + kω) / r
ω_RL = (vx + vy − kω) / r
ω_RR = (vx − vy + kω) / r
```

`vx`, `vy` tính bằng m/s, `ω` tính bằng rad/s, `r` và `k` tính bằng m. Vì vậy kết quả có đơn vị rad/s. Tham số cơ sở là `r = 0,075 m`, `lx = 0,23 m`, `ly = 0,22 m`, suy ra `k = 0,45 m`.

Ánh xạ này phụ thuộc bố trí con lăn, thứ tự bánh và chiều dương joint. Khi thay model robot thật cần xác minh lại ba quy ước đó.

**Nguồn triển khai** gồm `MecanumController.wheels()` và khối `wheel_rates` trong `sysCall_actuation()`. [Công thức Python](../robot/mecanum_controller.py) · [Cấu hình](../config/robots.json) · [Công thức Lua đang chạy](../simulation/scripts/fleet_bridge.lua)

### Câu 08. Khi robot chạy, các bánh có cùng tốc độ không?

Tốc độ từng bánh phụ thuộc tổ hợp chuyển động. Bảng dưới áp dụng cho chuyển động thuần và quy ước dấu của project.

| Chuyển động | Đầu vào body | Tốc độ `[FL, FR, RL, RR]` |
| --- | --- | --- |
| Tiến | `(v, 0, 0)` | `[v/r, v/r, v/r, v/r]` |
| Lùi | `(-v, 0, 0)` | `[-v/r, -v/r, -v/r, -v/r]` |
| Ngang theo +y | `(0, v, 0)` | `[-v/r, v/r, v/r, -v/r]` |
| Quay dương tại chỗ | `(0, 0, ω)` | `[-kω/r, kω/r, -kω/r, kω/r]` |
| Chéo với vx = vy = v | `(v, v, 0)` | `[0, 2v/r, 2v/r, 0]` |

Với `v = 0,5 m/s`, tiến thẳng cho cả bốn bánh `6,667 rad/s`. Đi ngang cùng tốc độ cho `[-6,667, +6,667, +6,667, -6,667] rad/s`. Chuyển động hỗn hợp có thể làm cả độ lớn và dấu của các bánh khác nhau.

**Nguồn triển khai và kiểm thử** gồm `MecanumController.wheels()` và `test_mecanum_roundtrip()`. [Động học](../robot/mecanum_controller.py) · [Test mecanum](../tests/test_core.py)

### Câu 09. Vì sao robot quay được? Làm sao quay đúng 90°?

Với lệnh quay thuần, ánh xạ X-roller tạo tốc độ bánh trái và phải có dấu đối nhau theo bảng ở Câu 08. Trong mô hình động học lý tưởng, vận tốc góc thân bằng `ω`. Góc quay tích lũy tuân theo

```text
Δθ = ∫ ω(t) dt
Δθ = ω × T           khi ω không đổi
```

Ví dụ toán học, `ω = π/4 rad/s` trong `T = 2 s` tạo `Δθ = π/2 rad`, tương ứng 90°. Với tham số project, độ lớn tốc độ bánh khi đó là `kω/r ≈ 4,712 rad/s`.

Trong Lua, yaw được cập nhật bằng `yaw_next = yaw + command[3] × step_s`. Để một robot thật đạt góc đích, cần phản hồi góc, tính sai số có xử lý chu kỳ góc và giảm tốc khi tới đích. Project hiện có khả năng tích phân yaw ở bridge, còn timed controller đang phát yaw rate bằng 0. Ví dụ 90° ở trên chưa phải chức năng quay đến góc đích đã được thực hiện trong demo.

**Nguồn triển khai** gồm `sysCall_actuation()` và `ParallelFleet._track()`. [Tích phân yaw](../simulation/scripts/fleet_bridge.lua) · [Lệnh timed](../fleet/parallel_fleet.py)

### Câu 10. Robot rẽ tuyến 90° có đồng nghĩa thân xe quay 90° không?

Hướng vận tốc tịnh tiến và hướng thân là hai đại lượng riêng. Robot mecanum có thể đổi vận tốc world từ `(v, 0)` sang `(0, v)` trong khi yaw giữ nguyên. Trong timed mode, `ParallelFleet._track()` trả `(vx, vy, 0.0)` nên robot giữ hướng thân khi đi qua các đoạn tuyến khác hướng.

Quỹ đạo hiện tại dùng các đoạn rest-to-rest. Robot giảm vận tốc về điểm nối rồi tăng tốc trên đoạn tiếp theo. Vì vậy khi quan sát demo cần nhìn yaw hoặc marker hướng thân để xác định có quay thân hay chỉ đổi hướng tịnh tiến.

**Nguồn triển khai** gồm `Segment.point()`, `Trajectory.__init__()` và `ParallelFleet._track()`. [Quỹ đạo](../planning/timed_trajectory.py) · [Bám quỹ đạo](../fleet/parallel_fleet.py)

### Câu 11. Có thể suy ra vận tốc thân từ tốc độ bánh không?

Có thể dùng phép ánh xạ ngược đang có trong `MecanumController.body()`.

```text
vx = r × (ω_FL + ω_FR + ω_RL + ω_RR) / 4
vy = r × (−ω_FL + ω_FR + ω_RL − ω_RR) / 4
ω  = r × (−ω_FL + ω_FR − ω_RL + ω_RR) / (4k)
```

Hàm này khôi phục vận tốc trong mô hình bánh lý tưởng. Kiểm thử round-trip đưa vận tốc thân qua `wheels()` rồi `body()` để kiểm tra tính nhất quán của phép biến đổi. Trong robot thật, dùng encoder để suy ra chuyển động còn chịu ảnh hưởng bởi độ trượt và sai số hình học. Luồng định vị hiện tại của project dùng nguồn localization được chọn, chưa dùng encoder bánh làm odometry độc lập.

**Nguồn triển khai** gồm `MecanumController.body()` và `FleetManager.update_localization()`. [Ánh xạ ngược](../robot/mecanum_controller.py) · [Nguồn localization](../fleet/fleet_manager.py)

### Câu 12. Trong CoppeliaSim, bánh xe tạo chuyển động thân bằng cách nào?

Luồng thực thi hiện tại đi từ vận tốc thân world đến pose và hoạt ảnh bánh.

1. Python gửi `[vx_world, vy_world, yaw_rate]` qua adapter.
2. `apply()` lưu batch lệnh trong Lua bridge.
3. `sysCall_actuation()` lấy timestep và kiểm tra tuổi lệnh.
4. Bridge cập nhật vị trí theo `p_next = p + v × dt`, cập nhật yaw theo tích phân vận tốc góc.
5. Bridge đổi vận tốc sang body, tính bốn tốc độ bánh và cập nhật góc joint bằng `setJointPosition()`.

Pose chassis do vận tốc lệnh tích phân quyết định. Các joint bánh biểu diễn chuyển động tương ứng. Phạm vi này là mô phỏng động học. Những kết luận về lực kéo tiếp xúc, trượt bánh, mô-men động cơ hay hiệu quả phanh vật lý cần mô hình và thực nghiệm bổ sung.

`MecanumController` cung cấp công thức Python để sử dụng và kiểm thử. Luồng CoppeliaSim thực thi công thức tương ứng trực tiếp trong Lua bridge.

**Nguồn triển khai** gồm `CoppeliaSimAdapter.step()`, `apply()` và `sysCall_actuation()`. [Adapter](../adapters/coppeliasim_adapter.py) · [Bridge](../simulation/scripts/fleet_bridge.lua) · [Động học Python](../robot/mecanum_controller.py)

### Câu 13. Kích thước robot ảnh hưởng tránh va chạm thế nào?

Cấu hình cơ sở có footprint `0,6 × 0,5 m` và bán kính bao `0,4 m`. Đường tròn bán kính này bao footprint nên thuận tiện cho phép tính khoảng trống độc lập với yaw. Với hai robot cùng bán kính `r`, khoảng trống thân hình tròn là `distance(center_i, center_j) − 2r`.

Timed reservation dùng bán kính tăng thêm tracking envelope. Trong `demo`, `0,4 + 0,08 = 0,48 m` cho mỗi robot, cộng phần bù giữa mẫu khi so quỹ đạo. Đánh giá native trong simulator sử dụng hình học chassis để bổ sung góc nhìn khác với phép bao tròn.

**Nguồn triển khai** gồm `TimedReservations.__init__()`, `TimedReservations.search()` và `RunLogger.observe()`. [Reservation](../planning/timed_trajectory.py) · [Đánh giá](../tools/run_logger.py) · [Cấu hình demo](../config/scenarios/demo.json)

<a id="3-dieu-khien"></a>
## 3. Lập tuyến và điều khiển bám quỹ đạo

### Câu 14. Robot tìm đường bằng thuật toán nào?

`astar()` tìm tuyến trên đồ thị kho. Node biểu diễn điểm di chuyển, trạm hoặc parking, cạnh biểu diễn kết nối có chiều và chiều dài. Chi phí là chiều dài Euclid của cạnh, heuristic là khoảng cách Euclid đến đích. Với cách định nghĩa chi phí này, heuristic cung cấp cận dưới hợp lệ.

Thuật toán dùng heap ưu tiên và cập nhật chi phí tốt nhất đến mỗi node. Khi tới đích, nó truy vết `parents` để dựng tuyến. Nếu node không tồn tại hoặc không có đường, hàm phát sinh `ValueError`. Robot xây tuyến qua các trạm theo thứ tự rồi trở về home.

**Nguồn triển khai** gồm `Graph`, `astar()` và `RobotAgent.assign()`. [Đồ thị](../planning/graph.py) · [A*](../planning/astar.py) · [Ghép tuyến nhiệm vụ](../robot/robot_agent.py)

### Câu 15. Lập đường đi, lập quỹ đạo và bám quỹ đạo khác nhau thế nào?

| Công việc | Đầu vào chính | Đầu ra |
| --- | --- | --- |
| Lập đường đi | Graph, điểm đầu, trạm đích | Danh sách node |
| Lập quỹ đạo | Tuyến, giới hạn chuyển động, thời gian phục vụ | Vị trí tham chiếu theo phase time |
| Đặt lịch | Quỹ đạo ứng viên, kế hoạch các robot khác | Thời điểm xuất phát phù hợp |
| Bám quỹ đạo | Vị trí dự đoán và vị trí tham chiếu | Vận tốc world mỗi tick |

Một đường đi ngắn vẫn có thể phải chờ lâu vì xung đột. Trong timed mode, hệ thống tìm thời điểm xuất phát trên tuyến đã chọn. Cách triển khai này có tính ưu tiên theo thứ tự kế hoạch, chưa chứng minh tối ưu toàn cục về tổng thời gian hoàn thành.

**Nguồn triển khai** gồm `astar()`, `Trajectory`, `TimedReservations.search()` và `ParallelFleet._track()`. [Routing](../planning/astar.py) · [Trajectory và lịch](../planning/timed_trajectory.py) · [Tracking](../fleet/parallel_fleet.py)

### Câu 16. Quỹ đạo timed sử dụng công thức nào? Vì sao cần gia tốc và jerk?

Trên mỗi cạnh, hệ thống chuẩn hóa thời gian thành `u` trong `[0,1]` rồi dùng hàm tiến triển bậc năm.

```text
s(u) = 10u³ − 15u⁴ + 6u⁵
p(u) = p_start + s(u) × (p_end − p_start)
```

Đạo hàm vận tốc và gia tốc bằng 0 tại hai đầu đoạn, tạo chuyển động rest-to-rest. Jerk là đạo hàm của gia tốc, đơn vị m/s³. Giới hạn jerk giúp tham chiếu tránh đổi gia tốc quá gắt.

`Trajectory.__init__()` chọn thời lượng bằng giá trị lớn nhất từ các ràng buộc vận tốc, gia tốc và jerk. Các hệ số cực đại đạo hàm được đặt tên trong module. Hàm dùng một phần giới hạn gia tốc/jerk để dành dư địa bám. Bộ bám tiếp tục giới hạn biến thiên vận tốc theo gia tốc hoặc giảm tốc. Việc tham chiếu có giới hạn jerk cần được phân biệt với bảo đảm jerk cho mọi lệnh hiệu chỉnh và mọi tình huống lỗi.

**Nguồn triển khai** gồm `Segment.point()`, `Trajectory.__init__()` và `ParallelFleet._track()`. [Profile bậc năm](../planning/timed_trajectory.py) · [Giới hạn lệnh bám](../fleet/parallel_fleet.py)

### Câu 17. Robot tính lệnh vận tốc để bám như thế nào?

Ở timed mode, fleet dự đoán vị trí XY, lấy tham chiếu tại phase hiện tại và phase tiếp theo, rồi kết hợp bước tiến tham chiếu với hiệu chỉnh sai số.

```text
tracking_target = predicted
                + (reference_next − reference_now)
                + gain × (reference_now − predicted) × dt
v_desired = (tracking_target − predicted) / dt
```

`_track()` giới hạn độ lớn vận tốc theo profile tải, sau đó giới hạn độ lớn vector thay đổi vận tốc theo gia tốc hoặc phanh. Điều kiện giảm tốc dựa trên tích vô hướng giữa vận tốc trước và vector thay đổi. Kết quả gồm hai vận tốc world và yaw rate bằng 0.

Ở atomic mode, `Navigation.command()` hướng vector vận tốc về waypoint, giảm tốc độ mong muốn khi khoảng cách nhỏ và giới hạn thay đổi vector vận tốc theo gia tốc. Hai chế độ sử dụng cơ chế bám riêng.

**Nguồn triển khai** gồm `ParallelFleet.tick()`, `ParallelFleet._track()` và `Navigation.command()`. [Timed tracking](../fleet/parallel_fleet.py) · [Atomic navigation](../robot/navigation.py)

### Câu 18. Khi nào được coi là đến trạm hoặc hoàn thành nhiệm vụ?

Trong timed mode, quỹ đạo có đoạn đứng yên để phục vụ tại trạm. `service_s` được biểu diễn theo phase time, nên thời gian mô phỏng thực hiện phục vụ có thể dài hơn khi phase giảm nhịp.

Hoàn thành toàn bộ nhiệm vụ cần phase đã qua cuối kế hoạch, vị trí dự đoán cách home dưới `arrival_tolerance_m` và tốc độ lệnh dưới `0,03 m/s`. Sau đó fleet gọi `finish()`, bỏ plan đã hoàn thành và trở về trạng thái sẵn sàng cho nhiệm vụ tiếp theo. Robot không có plan vẫn chiếm home trong bảng timed reservation.

Ở atomic mode, xác nhận về home còn gắn với điều kiện clearance và RELEASE bundle thành công. HTTP receipt có ý nghĩa tiếp nhận/áp dụng lệnh, còn hoàn thành được ghi bằng event và danh sách completed.

**Nguồn triển khai** gồm `ParallelFleet.tick()`, `FleetManager.finish()` và `FleetManager.clear_to_release()`. [Timed completion](../fleet/parallel_fleet.py) · [Atomic completion](../fleet/fleet_manager.py)

### Câu 19. Nếu robot lệch đường thì xử lý thế nào?

Sai số nhỏ được hiệu chỉnh qua thành phần phản hồi của bộ bám. Trong timed mode, nếu khoảng cách giữa vị trí dự đoán và tham chiếu vượt `tracking_envelope_m`, fleet chốt `TRACKING_ENVELOPE` và đưa toàn đội vào FAULT. Lệnh vận tốc được giảm theo profile phanh lỗi, quyền reservation được giữ.

`demo` và `interactive` ghi đè tracking envelope thành `0,08 m`. Giá trị này tham gia cả dự trữ không gian khi lập lịch và giám sát khi chạy. Evaluator còn kiểm độc lập bằng truth, giúp phát hiện vi phạm thực tế dù vị trí ước lượng có sai số.

**Nguồn triển khai** gồm `ParallelFleet.tick()`, `ParallelFleet._fault()` và `ParallelFleet.reservation_valid()`. [Giám sát và fault](../fleet/parallel_fleet.py) · [Đánh giá độc lập](../tools/run_logger.py)

<a id="4-dinh-vi"></a>
## 4. Định vị và cảm biến

### Câu 20. Định vị L0/L1/L2/L3 lấy vị trí robot từ đâu?

| Chế độ | Nguồn XY | Ý nghĩa |
| --- | --- | --- |
| L0 | Truth simulator được chọn tường minh | Mốc đối chiếu với định vị lý tưởng |
| L1 | XY truth cộng nhiễu Gaussian | Mô phỏng nhiễu trực tiếp tọa độ |
| L2 | Khoảng cách 3D đến anchors cộng nhiễu | Ước lượng XY bằng multilateration |
| L3 | Range có thêm bias/outlier theo cấu hình | Thí nghiệm suy giảm phép đo |

Trong UWB simulator, yaw được lấy từ simulator. Vì vậy chất lượng hướng thân cần được trình bày cùng giả thiết này. Định vị XY L2/L3 dùng ranges sinh từ truth rồi giải ước lượng. Truth lưu kèm mẫu có vai trò đối chiếu evaluator, trong khi navigation dùng nguồn localization được chọn.

**Nguồn triển khai** gồm `GroundTruth`, `UWBSimulator.update()` và `FleetManager.update_localization()`. [L0 và cấu trúc Pose](../localization/ground_truth.py) · [UWB](../localization/uwb_simulator.py) · [Chọn nguồn định vị](../fleet/fleet_manager.py)

### Câu 21. Tính vị trí từ khoảng cách UWB như thế nào?

Với anchor thứ i tại `(xi, yi, zi)`, tag ở độ cao biết trước `h`, mô hình đo là

```text
di = sqrt((x−xi)² + (y−yi)² + (h−zi)²) + noise_i
```

`multilaterate()` trừ thành phần độ cao bình phương, lập hệ tuyến tính bằng cách lấy hiệu phương trình với anchor đầu tiên, rồi giải least squares để có XY khởi tạo. Tiếp theo thực hiện năm lần cập nhật Gauss–Newton dựa trên residual khoảng cách 3D.

Hàm khởi tạo yêu cầu ít nhất ba anchor hữu hạn và hình học XY có rank hai. Kho hiện có bốn anchor. Uncertainty kết hợp mức nhiễu cấu hình, hình học Jacobian và residual. Đây là đại lượng giám sát theo mô hình, cần thực nghiệm bổ sung để diễn giải thành xác suất bao phủ ngoài thực tế.

**Nguồn triển khai** gồm `UWBSimulator.__init__()` và `UWBSimulator.multilaterate()`. [Giải multilateration](../localization/uwb_simulator.py) · [Anchor kho](../config/warehouse.json)

### Câu 22. Khi phép đo đến trễ, mất mẫu hoặc uncertainty cao thì sao?

Mẫu mang thời điểm đo `measured_s` và thời điểm nhận `received_s`. UWB simulator xếp mẫu vào heap theo thời điểm giao để tạo độ trễ. Dropout khiến lần đo đó không sinh mẫu mới, nên mẫu cuối có thể trở nên cũ.

Timed fleet dự đoán XY từ vận tốc lệnh. Khi có mẫu mới hợp lệ, nó bù tuổi mẫu bằng vận tốc và blend với dự đoán. Gain L2/L3 hiện là `0,2`. Luồng này sử dụng lệnh và phép đo đã chọn để ước lượng vị trí.

`_localize()` chốt các lỗi dữ liệu không hợp lệ, quá tuổi hoặc uncertainty vượt giới hạn theo điều kiện triển khai. Resume giữ nguyên lỗi đã chốt. Tuổi mẫu và watchdog được tính theo simulation time.

**Nguồn triển khai** gồm `UWBSimulator.update()`, `ParallelFleet._localize()` và validation đầu vào localization. [Sinh/giao mẫu](../localization/uwb_simulator.py) · [Observer và fault](../fleet/parallel_fleet.py) · [Validation](../localization/validation.py)

### Câu 23. RMSE định vị khác sai số bám quỹ đạo như thế nào?

RMSE định vị so XY ước lượng với truth tại thời điểm phép đo. Với N mẫu hợp lệ, biểu thức là căn bậc hai của trung bình bình phương sai số khoảng cách XY. Logger căn chỉnh theo thời điểm đo và tránh đếm lặp một mẫu qua nhiều tick.

Sai số bám so vị trí robot với vị trí tham chiếu quỹ đạo tại phase tương ứng. Một robot có định vị chính xác vẫn có thể bám kém vì điều khiển, giới hạn chuyển động hoặc lịch không phù hợp. Ngược lại, estimate gần tham chiếu vẫn có thể che sai lệch thật, nên evaluator dùng truth để kiểm tracking độc lập.

**Nguồn triển khai** gồm `RunLogger.observe()` và `ParallelFleet.reservation_valid()`. [RMSE và metric](../tools/run_logger.py) · [Tracking evaluator](../fleet/parallel_fleet.py)

### Câu 24. Robot cảm nhận vật cản bằng gì? Có tự tìm đường vòng không?

Adapter kết hợp dữ liệu proximity trong scene với phép tính hình học theo hướng chuyển động để có local gap. Truth được dùng ở lớp phát sinh cảm biến hình học. Fleet nhận kết quả đo qua giao diện sensing.

Trong baseline atomic, vật cản khai báo trong scenario có thể đóng tài nguyên/cạnh liên quan đối với yêu cầu mới. Robot đã chạy được local safety dừng và có thể tiếp tục khi vật cản được bỏ. Trong timed mode, gap nhỏ giới hạn nhịp chung qua ACC. Hiện tượng robot dừng chờ cần được giải thích theo các cơ chế này. Khả năng tự tìm đường vòng tổng quát quanh mọi vật cản động cần kiểm tra bằng yêu cầu và kịch bản riêng.

**Nguồn triển khai** gồm `CoppeliaSimAdapter.sensing()`, `FleetManager.tick()`, `ParallelFleet.tick()` và `SafetyController`. [Sensing](../adapters/coppeliasim_adapter.py) · [Atomic](../fleet/fleet_manager.py) · [Timed](../fleet/parallel_fleet.py) · [Local safety](../robot/safety_controller.py)

<a id="5-dieu-phoi"></a>
## 5. Điều phối đội robot

### Câu 25. Hai robot cùng đến giao lộ thì ai được đi trước?

Câu trả lời phụ thuộc mode. Atomic cấp quyền cho bundle tài nguyên theo ưu tiên yêu cầu cũ trên những tài nguyên giao nhau. Timed đặt lịch quỹ đạo theo các kế hoạch đã commit và tìm thời điểm xuất phát đủ khoảng cách.

Do đó một robot đi trước có thể do thời điểm yêu cầu, thứ tự cấp plan hoặc mức xung đột của tuyến. Dashboard hiển thị X1/X2 là thông tin quan sát. Trong timed mode, bảng trajectory reservation là thành phần quyết định lịch di chuyển.

**Nguồn triển khai** gồm `TrafficManager.update()`, `ParallelFleet._assign()` và `TimedReservations.search()`. [Phân xử atomic](../fleet/traffic_manager.py) · [Phân công timed](../fleet/parallel_fleet.py) · [Tìm lịch](../planning/timed_trajectory.py)

### Câu 26. Atomic reservation giữ và giải phóng tài nguyên thế nào?

Robot xin một bundle cho cả hành trình qua các trạm và trở về. Bundle bao gồm node, edge, station và zone liên quan. Edge chuẩn hóa hai đầu giúp hai chiều dùng chung tài nguyên loại trừ.

`ReservationTable.acquire()` chỉ cấp khi toàn bundle khả dụng. Token đánh dấu thế hệ quyền sở hữu. `release()` yêu cầu robot sở hữu, token đúng và `clear=True`, đồng thời bảo vệ trạng thái bị block. Điều kiện clearance do fleet xác nhận từ pose mới/hợp lệ và footprint đã về vùng cho phép. Qua khỏi giao lộ có thể đổi trạng thái hiển thị zone nhưng bundle tiếp tục được giữ đến khi kết thúc hành trình.

Nếu heartbeat timeout, quyền được chuyển BLOCKED và giữ lại. Cách giữ toàn bundle giảm khả năng chạy song song khi các tuyến có nhiều tài nguyên giao nhau.

**Nguồn triển khai** gồm `ReservationTable.acquire()/release()/block()`, `TrafficManager.release()` và `FleetManager.clear_to_release()`. [Bảng quyền](../fleet/reservation_table.py) · [Traffic manager](../fleet/traffic_manager.py) · [Clearance](../fleet/fleet_manager.py)

### Câu 27. Timed reservation kiểm tra xung đột thế nào, kể cả giữa hai mẫu?

Mỗi robot có quỹ đạo vòng về home trên phase clock chung. `search()` thử các thời điểm xuất phát cách nhau theo `departure_slot_s`, đối chiếu với plan đã có và home của robot đang đỗ.

Quỹ đạo được lấy mẫu trên lưới thời gian chung. `swept_minimum()` tìm khoảng cách nhỏ nhất trên từng đoạn chuyển động tương đối giữa hai mẫu. Điều này phát hiện trường hợp hai robot đổi phía cho nhau trong khoảng mẫu dù khoảng cách ở hai đầu vẫn lớn. Thuật toán còn thêm tracking envelope và phần bù sai số dây cung.

Đây là kiểm tra swept-disc với xấp xỉ đoạn giữa mẫu và phần bù theo mô hình. Giá trị cấu hình và giả thiết bám là một phần của điều kiện sử dụng kết quả. Plan mới được commit trên simulation thread và search cũ được khởi động lại khi tập plan thay đổi.

**Nguồn triển khai** gồm `swept_minimum()`, `TimedReservations.search()/commit()` và `ParallelFleet._assign()`. [Kiểm tra xung đột](../planning/timed_trajectory.py) · [Commit theo tick](../fleet/parallel_fleet.py) · [Test giữa mẫu](../tests/test_parallel.py)

### Câu 28. Nếu một robot chạy chậm, vì sao cả đội có thể chậm theo?

Các trajectory timed dùng chung phase time `τ`. Hệ số scale `ρ` xác định tốc độ tiến triển của đồng hồ này.

```text
dτ / dt_sim = ρ
τ_next = τ + ρ × dt_sim
0 ≤ ρ ≤ 1
```

Fleet lấy giới hạn từ các điều kiện ACC, cấp quyền, planning, pause và tình trạng cảm biến để điều chỉnh scale chung. Khi các robot cùng chậm theo một phase clock, thứ tự tương đối trên lịch tham chiếu được giữ. Sai số bám và các tình huống lỗi vẫn cần giám sát riêng.

Ba đồng hồ cần phân biệt là simulation time cho sensing/watchdog, phase time cho lịch tham chiếu và wall-clock cho thời gian chạy trên máy. `--realtime` điều tiết nhịp theo thời gian thực. Nó không bảo đảm tính toán đáp ứng hạn thời gian cứng.

**Nguồn triển khai** gồm `ParallelFleet.tick()`, `ParallelFleet.set_paused()` và vòng lặp runner. [Phase clock](../fleet/parallel_fleet.py) · [Realtime runner](../main.py)

### Câu 29. Hệ thống xử lý deadlock và starvation thế nào?

Atomic acquisition toàn bundle giúp phòng ngừa tình huống robot giữ một phần tài nguyên rồi chờ phần còn lại. FIFO ưu tiên yêu cầu cũ trên tập tài nguyên giao nhau. Retry giữ timestamp ban đầu để yêu cầu không mất lượt. Module `wait_cycles()` còn phát hiện chu trình wait-for phục vụ chẩn đoán.

Bảo đảm tiến triển phụ thuộc tài nguyên có thể được giải phóng và đường đi khả thi. Tài nguyên BLOCKED do lỗi có thể giữ hệ thống chờ đến khi kiểm tra và khởi động lại. Timed mode dùng tìm lịch ưu tiên trong horizon hữu hạn, có thể vào `PLANNING_WAIT` khi chưa tìm được lịch phù hợp. Kết quả FIFO của baseline chỉ áp dụng cho cơ chế atomic tương ứng.

**Nguồn triển khai và kiểm thử** gồm `TrafficManager.update()`, `wait_cycles()`, `test_fifo_no_starvation()` và `test_deadlock_detection_and_atomic_prevention()`. [FIFO](../fleet/traffic_manager.py) · [Cycle detection](../planning/conflict_detector.py) · [Test atomic](../tests/test_core.py) · [Planning wait](../fleet/parallel_fleet.py)

### Câu 30. Gói cấp quyền đến muộn, trùng hoặc heartbeat mất thì sao?

Atomic dùng request ID và token để gắn thông điệp với đúng nhiệm vụ và thế hệ quyền. RELEASE cũ hoặc trùng bị từ chối. Timed chỉ nhận `TRAJECTORY_GRANT` khớp task ID và token hiện tại, retry grant khoảng 0,2 giây mô phỏng và giảm phase trước điểm xuất phát nếu chưa sẵn sàng.

Heartbeat sử dụng timestamp mô phỏng. Timed nhận heartbeat bằng phép lấy max để gói cũ không làm lùi thời điểm liên lạc cuối. Khi quá timeout, atomic giữ quyền ở BLOCKED, timed chốt lỗi toàn đội và giữ reservation. Chính sách này tránh cấp lại không gian trong khi vị trí/trạng thái robot chưa được xác nhận.

**Nguồn triển khai** gồm `FleetManager.handle_messages()`, `TrafficManager.update()` và `ParallelFleet._messages()/tick()`. [Atomic messages](../fleet/fleet_manager.py) · [Heartbeat atomic](../fleet/traffic_manager.py) · [Timed messages](../fleet/parallel_fleet.py)

<a id="6-tai-trong"></a>
## 6. Tải trọng, khoảng cách và dừng

### Câu 31. Tải trọng làm thay đổi chuyển động như thế nào?

`motion_profile.limits()` tính tổng khối lượng từ khối lượng rỗng và payload. Giới hạn gia tốc dựa trên cấu hình, lực kéo chia khối lượng và giới hạn ma sát. Phanh thường và phanh lỗi có tham số lực/giảm tốc riêng.

```text
m = m_empty + payload
acceleration = min(a_config, F_drive / m, μg)
brake = min(b_service, F_brake / m, μg)
```

Ví dụ với payload `1000 kg`, khối lượng rỗng `250 kg`, tổng khối lượng là `1250 kg`. `800/1250 = 0,64 m/s²` cho lực kéo và `700/1250 = 0,56 m/s²` cho phanh thường, trước khi đối chiếu các giới hạn còn lại.

Trong demo, trần không tải được ghi đè thành `2 m/s`, có tải chịu thêm trần `1,5 m/s`. Payload được áp dụng cho cả nhiệm vụ đến khi về home. Các tham số lực là giả thiết mô phỏng và giới hạn được áp dụng ở phần mềm điều khiển.

**Nguồn triển khai** gồm `limits()` và `ParallelFleet._assign()`. [Profile tải](../robot/motion_profile.py) · [Cấu hình cơ sở](../config/robots.json) · [Ghi đè demo](../config/scenarios/demo.json) · [Áp dụng profile](../fleet/parallel_fleet.py)

### Câu 32. Khoảng cách an toàn được tính thế nào? Gap khác D safety ra sao?

Gap là khoảng trống đang có theo hướng chuyển động, sau các xử lý hình học và độ bảo thủ. D safety là khoảng trống cần theo mô hình dừng.

```text
D = M + v × T_reaction + v² / (2b)
```

`M` có đơn vị m, `v` là m/s, `T_reaction` là s và `b` là độ lớn giảm tốc dương theo m/s². Công thức giả thiết vật cản đứng yên, chuyển động trong thời gian phản ứng rồi giảm tốc đều. ACC tăng margin bằng uncertainty và có thể giảm gap theo tuổi phép đo peer.

Để giải thích số trên dashboard, phải truy đúng `b` được truyền ở call site. Timed coordination hiện truyền `coordination_deceleration_mps2`, mặc định `0,12 m/s²`, vào ACC. Vì vậy D hiển thị có thể lớn hơn phép tính dùng phanh tải ở Câu 31.

Ví dụ minh họa `v=1 m/s`, `T=0,25 s`, `M=0,10 m`, `b=0,12 m/s²` cho `D≈4,517 m`.

**Nguồn triển khai** gồm `stopping_distance()`, `AdaptiveCruise.evaluate()` và call site trong `ParallelFleet.tick()`. [Công thức dừng](../robot/motion_profile.py) · [ACC](../robot/adaptive_cruise.py) · [Giảm tốc coordination](../fleet/parallel_fleet.py)

### Câu 33. Gap giảm thì robot tự giảm tốc như thế nào?

`safe_speed()` đảo công thức khoảng cách dừng để tìm vận tốc cho phép.

```text
v_safe = max(0, sqrt((bT)² + 2b × max(0, gap − M)) − bT)
```

`AdaptiveCruise.evaluate()` kết hợp local gap với robot phía trước nằm trong hành lang chuyển động. Nó xét uncertainty, tuổi phép đo và giới hạn time headway khi có leader. Timed fleet chuyển vận tốc cho phép thành giới hạn scale chung, sau đó giảm/tăng scale theo slew bound.

`closing_speed_mps` được cung cấp để quan sát. Công thức dừng hiện dùng giả thiết vật cản đứng yên, nên cách diễn giải cần theo công thức và call site đang chạy.

**Nguồn triển khai** gồm `safe_speed()`, `AdaptiveCruise.evaluate()` và `ParallelFleet.tick()`. [Vận tốc cho phép](../robot/motion_profile.py) · [Hành lang và leader](../robot/adaptive_cruise.py) · [Áp dụng scale](../fleet/parallel_fleet.py)

### Câu 34. Pause, FAULT và mất toàn bộ controller khác nhau thế nào?

| Tình huống | Hành vi hiện tại |
| --- | --- |
| Pause timed | Scale chung giảm dần. Hiệu chỉnh vị trí nhỏ vẫn có thể tiếp tục |
| Resume timed | Cho phép scale tăng khi điều kiện hợp lệ và không có lỗi đã chốt |
| FAULT timed | Chốt lỗi toàn đội, scale về 0, vận tốc lệnh giảm theo emergency brake profile, giữ quyền |
| Mất Python khi simulator còn tiến thời gian | Lua watchdog đưa lệnh quá tuổi về zero theo simulation time |

`command_timeout_s` cơ sở là `0,3 s`. Nếu mô phỏng không tiến, tuổi lệnh theo simulation time cũng không tăng. Watchdog Lua hiện tạo dừng động học tức thời khi lệnh hết hạn. Hành vi này cần được đưa vào giới hạn khi trình bày khả năng phanh và dừng khẩn cấp vật lý.

**Nguồn triển khai** gồm `ParallelFleet.set_paused()`, `ParallelFleet._fault()`, nhánh fault trong `tick()` và `sysCall_actuation()`. [Pause/fault](../fleet/parallel_fleet.py) · [Watchdog Lua](../simulation/scripts/fleet_bridge.lua)

<a id="7-giao-tiep"></a>
## 7. Server, giao thức và luồng thực thi

### Câu 35. Khi bấm Giao nhiệm vụ, lệnh đi qua những đâu?

```mermaid
flowchart TD
    A[Trình duyệt] -->|HTTP POST JSON| B[HTTP handler]
    B --> C[Hàng đợi lệnh]
    C --> D[Dashboard.drain trên simulation thread]
    D --> E[ParallelFleet.submit và scheduler]
    E --> F[A* và timed reservation]
    F --> G[Bộ bám tạo vận tốc world]
    G --> H[CoppeliaSimAdapter.step]
    H -->|ZeroMQ Remote API| I[FleetBridge.apply]
    I --> J[sysCall_actuation cập nhật pose và bánh]
```

`main.run()` đọc snapshot, drain lệnh đầu tick, cập nhật fleet, ghi đánh giá và công bố snapshot dashboard, rồi gửi lệnh/tiến bước qua adapter. UI tiếp tục polling để nhận trạng thái mới. Một lần gửi HTTP có thể thành công ở bước xếp hàng nhưng bị từ chối khi áp dụng nếu task không hợp lệ với trạng thái fleet lúc đó.

**Nguồn triển khai** gồm `sendCommand()`, HTTP `do_POST()`, `Dashboard.drain()`, `ParallelFleet.submit()` và `main.run()`. [Browser](../dashboard/app.js) · [HTTP backend](../tools/dashboard.py) · [Task](../fleet/parallel_fleet.py) · [Runner](../main.py)

### Câu 36. Project dùng giao thức gì? Vì sao có HTTP và ZeroMQ?

| Kết nối | Giao thức/cơ chế hiện tại | Vai trò |
| --- | --- | --- |
| Browser ↔ dashboard server | HTTP, JSON, localhost | Gửi task/pause, đọc snapshot |
| Python ↔ CoppeliaSim | ZeroMQ Remote API, RPC localhost | Configure, đọc trạng thái, apply và stepping |
| Sự kiện điều phối nội bộ | Transport priority queue có seed | Giả lập delay/loss/duplicate |

HTTP phù hợp luồng request/response và API của trình duyệt. UI lấy trạng thái mỗi `500 ms`, tránh request chồng nhau. ZeroMQ Remote API là giao diện tích hợp simulator được adapter sử dụng để gọi API và bridge. `--port` mặc định `23000`, `--dashboard 8080` chọn cổng dashboard. URL thực tế được server in khi khởi động.

Việc có transport giả lập cho thông điệp điều phối là một lựa chọn mô hình thí nghiệm. Độ trễ UWB, transport event và kết nối Remote API là ba đường dữ liệu có cấu hình và ý nghĩa riêng.

**Nguồn triển khai** gồm `Dashboard.__init__()`, `requestJson()/updateState()`, `CoppeliaSimAdapter.__init__()` và `Transport`. [HTTP](../tools/dashboard.py) · [Polling](../dashboard/app.js) · [Remote API](../adapters/coppeliasim_adapter.py) · [Transport](../communication/transport.py)

### Câu 37. Các API và trạng thái phản hồi có nghĩa gì?

| API hoặc trạng thái | Ý nghĩa |
| --- | --- |
| `GET /api/state` | Snapshot robot, fleet, queue và receipt |
| `POST /api/tasks` | Gửi task JSON gồm id, robot, stops, payload_kg |
| `POST /api/pause` | Gửi cờ paused dạng boolean |
| HTTP 202 / QUEUED | Lệnh đã vào hàng đợi HTTP backend |
| APPLIED | Simulation thread đã áp dụng lệnh |
| REJECTED | Bước áp dụng từ chối lệnh và ghi lỗi |
| TASK_COMPLETED | Event hoàn thành nhiệm vụ trong fleet |

Ví dụ payload gửi task hợp lệ về hình thức như sau.

```json
{
  "id": "JOB-001",
  "robot": "AMR_01",
  "stops": ["Pickup_A"],
  "payload_kg": 600
}
```

Backend còn kiểm robot tồn tại, ID duy nhất, danh sách 1–12 trạm đã khai báo, tuyến đi/về và tải hữu hạn trong giới hạn. UI hiện chọn một trạm, API hỗ trợ nhiều trạm. Task tiếp theo của cùng robot được xếp chờ. Hành vi hủy task đang chạy hoặc đổi đích giữa hành trình cần chức năng riêng.

**Nguồn triển khai** gồm HTTP handler, `Dashboard.drain()` và `ParallelFleet.submit()`. [API và receipt](../tools/dashboard.py) · [Validation task](../fleet/parallel_fleet.py)

### Câu 38. Vì sao phải có command queue? Ai sở hữu simulation stepping?

HTTP server xử lý request bằng các thread. Nếu handler trực tiếp sửa scheduler, plan hoặc vận tốc trong lúc simulation thread đang duyệt, dữ liệu có thể mất nhất quán hoặc lệnh bị áp dụng giữa tick. Queue chuyển việc thay đổi fleet về một điểm xác định trên simulation thread.

`Dashboard.drain()` áp dụng command, snapshot/receipt được bảo vệ đồng bộ. `main.run()` điều phối một vòng stepping, adapter thực hiện yêu cầu tiến bước. Quyền sở hữu này giữ thứ tự đọc dữ liệu, tính lệnh và bước mô phỏng rõ ràng.

Queue HTTP được giới hạn `128` lệnh, body tối đa `8192 bytes`, receipt được giữ có giới hạn. Handler kiểm Content-Type JSON và Origin. Backend hiện bind localhost, với phạm vi truy cập và xác thực theo triển khai cục bộ.

**Nguồn triển khai và kiểm thử** gồm `Dashboard.drain()`, `Dashboard.update()` và `test_dashboard_queue_applied_only_on_simulation_thread()`. [Đồng bộ HTTP](../tools/dashboard.py) · [Stepping](../main.py) · [Test ownership](../tests/test_parallel.py)

### Câu 39. Transport giả lập tạo mất gói, trễ và trùng thế nào?

`Transport.send()` dùng PRNG có seed để quyết định loss/duplicate. Gói được đưa vào priority queue theo thời điểm giao, sequence và insertion counter. `receive(now)` phát các gói đến hạn theo simulation time. Gói trùng giữ sequence và nhận thêm độ trễ theo chính sách trong module.

Đây là cách tạo thí nghiệm lặp lại cho thông điệp điều phối. Cơ chế retry và chống gói cũ nằm ở tầng xử lý protocol, cần kiểm riêng theo atomic hoặc timed. Luồng telemetry robot qua mạng độc lập và tầng RF/Wi-Fi nằm ngoài mô hình transport hiện tại.

**Nguồn triển khai** gồm `Transport.send()/receive()` và `Message`. [Transport](../communication/transport.py) · [Message](../communication/message.py) · [Test delay/loss/duplicate](../tests/test_core.py)

<a id="8-kiem-chung"></a>
## 8. Kiểm chứng và câu hỏi phản biện

### Câu 40. Có bằng chứng gì cho kết quả tránh xung đột và chạy song song?

Báo cáo timed ngày 28/10/2026 ghi ba lượt CoppeliaSim seed 42/43/44 hoàn thành 3/3 nhiệm vụ, có thời gian nhiều robot chạy đồng thời, và các lượt ghi nhận đều có collision hình học/native bằng 0, tracking violations bằng 0. Đây là bằng chứng của các run được báo cáo.

Khi bảo vệ, mở report, tìm run cụ thể rồi chỉ ra manifest, metrics, tasks và events nếu có. Giải thích một lần cấp lịch, thời điểm các robot chạy đồng thời và các khoảng chờ. Số liệu lịch sử phải đi cùng backend, seed, cấu hình và phiên bản của run. Phiên biên soạn tài liệu này chưa chạy lại các thí nghiệm đó trên trạng thái code hiện tại.

**Nguồn bằng chứng** gồm báo cáo baseline, timed và logger tạo metric. [Baseline lịch sử](VALIDATION.md) · [Timed lịch sử](PARALLEL_VALIDATION.md) · [Logger](../tools/run_logger.py)

### Câu 41. Mock, CoppeliaSim và browser kiểm chứng được những gì?

| Mức kiểm chứng | Những gì cần xác nhận |
| --- | --- |
| Unit/pure logic | Công thức, validation, token, conflict, profile, đầu vào biên |
| Mock integration | Luồng task, điều phối và lỗi với backend động học có kiểm soát |
| CoppeliaSim integration | RPC, script nhúng trong scene, cấu hình robot, callback, native contact, watchdog |
| Browser | Render map/bảng, click, phản hồi lỗi, trạng thái mất kết nối, responsive và bàn phím |
| Robot thật | Sensor/actuator, odometry, slip, tải, mạng, năng lực phanh và các yêu cầu an toàn tương ứng |

Syntax JavaScript và HTTP response chỉ cung cấp bằng chứng cho phần được thực thi. Việc scene `.ttt` chứa đúng Lua cũng cần kiểm riêng sau khi sửa bridge. Công cụ `validate_scene.py` phục vụ kiểm nội dung script nhúng và hành vi scene.

**Nguồn kiểm chứng** gồm các test, scene validator và interactive validator. [Tests](../tests/) · [Scene validator](../tools/validate_scene.py) · [Interactive validator](../tools/validate_interactive.py)

### Câu 42. Nếu kiểm chứng riêng mobile robot, cần thí nghiệm nào?

Có thể đề xuất ma trận dưới đây cho một đợt kiểm chứng mới. Mỗi thí nghiệm cần lưu đầu vào, tham số, dữ liệu quan sát và ngưỡng được thống nhất trước khi kết luận.

| Thí nghiệm | Đại lượng cần quan sát |
| --- | --- |
| Tiến/lùi | Tốc độ bốn bánh theo công thức, sai số XY và khoảng cách thực hiện |
| Đi ngang | Dấu từng bánh, dịch chuyển ngang và độ giữ yaw |
| Đi chéo | Tổ hợp bánh hoạt động, hướng vector vận tốc |
| Quay thuần ở mức bridge | Góc tích lũy, yaw rate và dấu bánh |
| Đổi hệ tọa độ với yaw = π/2 | World velocity và body velocity sau biến đổi |
| Bám tuyến qua điểm nối | Sai số tracking, vận tốc, gia tốc và thời gian dừng |
| Nhiều mức tải | Trần vận tốc, gia tốc và giảm tốc lệnh |
| Dropout/trễ định vị | Tuổi mẫu, uncertainty, thời điểm fault |

`test_mecanum_roundtrip()` hiện kiểm phép biến đổi. Những test profile, pause/fault và localization có trong `test_parallel.py`. Thử quay góc đích khép kín cần chức năng điều khiển góc được triển khai trước. Chưa có kết quả thực nghiệm mới cho ma trận đề xuất này trong tài liệu.

**Nguồn tham khảo** gồm test động học và timed. [Test cơ sở](../tests/test_core.py) · [Test timed](../tests/test_parallel.py)

### Câu 43. Những giới hạn nào cần nói rõ khi bảo vệ?

- Chuyển động chassis được cập nhật động học. Bánh xe được biểu diễn bằng joint animation.
- Yaw của định vị UWB hiện lấy từ simulator. Mô hình RF và chất lượng hướng đo thực cần kiểm chứng bổ sung.
- Thông số tải, lực và giảm tốc là giả thiết mô phỏng. Các mức payload trong demo cần được trình bày cùng giả thiết này.
- Timed scheduling ưu tiên các plan đã commit, có horizon hữu hạn. Một số task/layout có thể không tìm được lịch.
- Pause điều tiết phase. FAULT và watchdog có hành vi dừng riêng như Câu 34.
- Các report đã lưu có phạm vi theo run. Chứng minh an toàn phần cứng cần quy trình và bằng chứng tương ứng.

Đây là các giới hạn ảnh hưởng trực tiếp cách diễn giải kết quả và hướng phát triển. [Phạm vi triển khai](IMPLEMENTATION.md) · [Giới hạn timed](PARALLEL_VALIDATION.md) · [Thuật toán](../algorithm/algorithms.md)

### Câu 44. Đưa sang robot thật cần bổ sung những gì?

Cần chọn nền tảng cơ khí, xác nhận quy ước bánh và hiệu chuẩn bán kính/kích thước. Tầng điều khiển cần encoder, vòng tốc độ động cơ và cơ chế chuyển lệnh vận tốc thân sang actuator. Định vị cần nguồn hướng, odometry và thuật toán kết hợp cảm biến có mô hình sai số phù hợp.

Tầng tích hợp cần mạng và protocol robot–server, chính sách thứ tự/retry, đồng bộ thời gian, telemetry và hành vi khi mất kết nối. Các giới hạn tải, lực kéo và phanh phải được đo hoặc xác định từ thiết kế thực. Cơ chế bảo vệ người và dừng khẩn cấp cần thiết kế, phân tích và thử nghiệm theo yêu cầu ứng dụng cụ thể.

Các module planning/fleet có thể được xem xét tái sử dụng qua adapter, sau khi kiểm lại hợp đồng thời gian, khả năng bám và độ bất định của nền tảng thực.

**Điểm mở rộng liên quan** gồm adapter, cấu hình motion và các ranh giới module đã tách. [Adapter hiện tại](../adapters/coppeliasim_adapter.py) · [Mock adapter](../adapters/mock_adapter.py) · [Motion profile](../robot/motion_profile.py)

<a id="9-demo"></a>
## 9. Trình tự demo và bản đồ mã nguồn

### 9.1. Trình tự demo gợi ý cho buổi bảo vệ

1. Mở scene và giải thích các trạm, lối đi, parking, anchor và robot.
2. Chạy `interactive`, chỉ ra danh sách task rỗng và trạng thái chờ.
3. Giao một task, quan sát receipt và phân biệt với hoàn thành.
4. Giao thêm task cho robot khác có tuyến giao nhau, giải thích lịch và khoảng chờ dựa trên log.
5. Quan sát vị trí ước lượng, lớp truth tùy chọn, gap, D safety và phase scale.
6. Pause rồi Resume, đối chiếu đáp ứng với chính sách timed.
7. Sau khi kết thúc, mở manifest, metrics và tasks của chính lần chạy demo.

Scenario lỗi nên được chọn trước và chạy ở phiên riêng với tiêu chí rõ ràng. Chỉ công bố kết quả sau khi kiểm tra dữ liệu của lần chạy tương ứng.

### 9.2. Bản đồ tra cứu implementation

| Nội dung cần giải thích | File và hàm chính |
| --- | --- |
| Vòng đời, config hiệu lực, stepping | [main.py](../main.py), `run()` |
| Động học body ↔ bánh | [mecanum_controller.py](../robot/mecanum_controller.py), `wheels()`, `body()`, `world_to_body()` |
| Vận tốc → pose, yaw, joint bánh | [fleet_bridge.lua](../simulation/scripts/fleet_bridge.lua), `apply()`, `sysCall_actuation()` |
| RPC và sensing | [coppeliasim_adapter.py](../adapters/coppeliasim_adapter.py), `read()`, `sensing()`, `step()` |
| Đường đi | [astar.py](../planning/astar.py), `astar()` |
| Quỹ đạo và kiểm tra xung đột | [timed_trajectory.py](../planning/timed_trajectory.py), `Trajectory`, `swept_minimum()`, `TimedReservations.search()` |
| Điều phối và tracking timed | [parallel_fleet.py](../fleet/parallel_fleet.py), `_assign()`, `_track()`, `tick()` |
| Atomic và clearance | [fleet_manager.py](../fleet/fleet_manager.py), `tick()`, `clear_to_release()` |
| FIFO và timeout atomic | [traffic_manager.py](../fleet/traffic_manager.py), `update()` |
| Token và release | [reservation_table.py](../fleet/reservation_table.py), `acquire()`, `release()` |
| Profile tải, D safety | [motion_profile.py](../robot/motion_profile.py), `limits()`, `stopping_distance()`, `safe_speed()` |
| ACC | [adaptive_cruise.py](../robot/adaptive_cruise.py), `evaluate()` |
| UWB | [uwb_simulator.py](../localization/uwb_simulator.py), `multilaterate()`, `update()` |
| Lệnh và snapshot HTTP | [dashboard.py](../tools/dashboard.py), `Dashboard.drain()`, `Dashboard.update()` |
| Polling và tương tác | [app.js](../dashboard/app.js), `updateState()`, `sendCommand()` |
| Kết quả và tiêu chí | [run_logger.py](../tools/run_logger.py), `observe()`, `finish()` |

Liên kết dùng đường dẫn tương đối trong repository để thuận tiện mở từ Markdown preview và khi chuyển checkout. Tên hàm đi kèm giúp tìm implementation bằng tìm kiếm symbol trong IDE.
