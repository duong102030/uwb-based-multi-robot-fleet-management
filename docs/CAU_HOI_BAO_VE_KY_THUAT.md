# Câu hỏi và lời giải bảo vệ kỹ thuật — UWB Warehouse Fleet

Tài liệu ôn tập nguyên lý mobile robot, kiến trúc phần mềm và kiểm chứng của repository. Nội dung được đối chiếu với mã nguồn ngày 03/12/2026. Các câu hỏi trùng chủ đề trong trao đổi được gộp để tránh lặp lời giải. Các đoạn “Diễn giải”, ví dụ và trình tự ngay dưới từng câu giúp đọc từ khái niệm đến luồng thực thi. Mục 10 trình bày các phép suy luận toán học dùng chung.

Các ví dụ tính toán là minh họa lý thuyết theo tham số đã chỉ rõ. Kết quả thực nghiệm được dẫn từ báo cáo lịch sử kèm phạm vi của từng lần chạy. Phiên biên soạn này chỉ kiểm tra tài liệu và liên kết nguồn.

Ngày 04/12/2026 bổ sung Mục 11, giải thích xuyên suốt trường hợp hai robot cùng đến Pickup_A. Hai hình mới dùng tọa độ graph và kết quả gọi planner trực tiếp từ checkout. Thời gian trên hình là phase time của kế hoạch. Phần bổ sung được kiểm tra bằng tính toán offline, chưa chạy lại CoppeliaSim cho ví dụ này.

Bổ sung tiếp ngày 04/12/2026, cả 44 câu có ảnh minh họa PNG và tình huống phân tích từng bước. Các sơ đồ luồng được xuất thành ảnh từ nội dung sơ đồ đang có. Phép tính được đối chiếu bằng các hàm của repository khi áp dụng được. Những phần đề xuất thử nghiệm hoặc hướng triển khai phần cứng được ghi rõ phạm vi trong từng câu.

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
10. [Suy luận toán học từ nguyên lý đến implementation](#10-suy-luan)
11. [Hai robot cùng đến một trạm, từ tuyến đường đến chuyển động](#11-hai-robot-cung-den-tram)

<a id="1-bai-toan"></a>
## 1. Bài toán, phạm vi và vận hành

### Câu 01. Project giải quyết bài toán gì?

**Minh họa — Mục tiêu và các tầng thực hiện**

![Luồng giải thích Câu 01, Project giải quyết bài toán gì?](images/defense_q01_flow.png)

**Ví dụ trọng tâm** — AMR_01 nhận Pickup_A. Fleet xây tuyến từ home đến trạm rồi trở về, đồng thời xét kế hoạch robot khác.

Hệ thống quản lý nhiều robot vận chuyển trong kho có lối đi và trạm dùng chung. Một nhiệm vụ gồm robot được chọn, danh sách trạm, tải trọng và hành trình trở về vị trí đỗ riêng. Fleet Manager chịu trách nhiệm chọn tuyến, điều phối quyền sử dụng không gian, tạo lệnh vận tốc, giám sát định vị và ghi kết quả.

Khó khăn xuất hiện khi các nhiệm vụ có tuyến giao nhau. Từng robot có đường đi hợp lệ vẫn có thể xung đột với robot khác nếu thời điểm di chuyển thiếu điều phối. Vì vậy cần kết hợp tính hợp lệ hình học với lịch di chuyển của cả đội.

**Nguồn triển khai** gồm `FleetManager.tick()`, `ParallelFleet.tick()` và `RobotAgent.assign()`. [Fleet atomic](../fleet/fleet_manager.py) · [Fleet timed](../fleet/parallel_fleet.py) · [Robot agent](../robot/robot_agent.py)

**Diễn giải từ một nhiệm vụ cụ thể**

Giả sử AMR_01 đang ở home và nhận nhiệm vụ đến Pickup_A. Trước hết hệ thống xác nhận robot và trạm tồn tại. Sau đó nó xây tuyến home → Pickup_A → home trên graph. Scheduler giao task cho agent đang rảnh. Bộ điều phối xác định điều kiện khởi hành, bộ bám tạo vận tốc, adapter thực thi chuyển động và logger ghi quan sát.

Nếu AMR_02 có tuyến cắt tuyến đó, bài toán thêm ràng buộc sử dụng không gian chung. Một tuyến riêng lẻ hợp lệ chưa đủ để xác định thời điểm an toàn cho cả đội. Đó là lý do kiến trúc có cả routing, reservation và tracking. Task mô tả mục tiêu, route mô tả đường, plan mô tả diễn biến theo thời gian, command mô tả vận tốc của một tick.

**Tự kiểm tra hiểu bài** — Khi robot đã có route nhưng chưa có quyền khởi hành, hãy tìm trạng thái WAITING và các event cấp quyền. Việc tìm được đường và việc được phép thực hiện có hai điều kiện hoàn tất riêng.

**Phân tích từng bước bằng một tình huống cụ thể**

AMR_01 nhận một task tới Pickup_A, payload 600 kg, rồi trở về Home_01.

1. Task cho biết mục tiêu vận hành. RobotAgent.assign() ghép tuyến Home_01 → MW → Home_01 vì Pickup_A ánh xạ tới MW.
2. Hai cạnh của vòng đi và về cùng dài 1,1 m. Tổng chiều dài hình học là 2,2 m, trước khi xét thời gian phục vụ và chờ.
3. Trong timed mode, planner thêm thời gian vào từng đoạn rồi xét robot khác. Robot chỉ được bám sau khi grant đúng task/token được nhận.
4. Đến trạm, robot thực hiện service rồi trở về. TASK_COMPLETED được ghi khi điều kiện cuối hành trình được thỏa mãn.

**Dữ liệu cần đối chiếu** — Đọc cùng task ID trong TASK_ASSIGN, TIMED_GRANT và TASK_COMPLETED để nối nhiệm vụ với tuyến và lịch.

**Điều kiện của ví dụ** — Chiều dài 2,2 m được suy từ graph. Thời gian hoàn thành còn phụ thuộc profile tải, phase, sensing và lịch.


### Câu 02. Tiêu chí nào đánh giá hệ thống thành công?

**Minh họa — Đọc kết quả theo thứ tự**

![Luồng giải thích Câu 02, Tiêu chí nào đánh giá hệ thống thành công?](images/defense_q02_flow.png)

**Ví dụ trọng tâm** — 3 task trong 120 s cho throughput quy đổi 90 task/giờ. Cần đọc cùng số lỗi và va chạm trước khi kết luận.

`RunLogger.finish()` tổng hợp số nhiệm vụ hoàn thành, thời gian mô phỏng, throughput, va chạm hình học, va chạm native và vi phạm reservation. Với scenario thông thường, điều kiện `accepted` cần hoàn thành toàn bộ nhiệm vụ, không có FAULT và không có va chạm/vi phạm reservation. Với scenario khai báo `expected_fault`, tiêu chí chuyển sang trạng thái FAULT và tài nguyên BLOCKED, đồng thời vẫn yêu cầu các điều kiện không va chạm/vi phạm.

Các metric bổ sung gồm khoảng trống nhỏ nhất giữa robot, clearance với môi trường, RMSE định vị và mức độ chạy đồng thời. Đọc từng metric cùng định nghĩa của nó. Ví dụ `maximum_speed_mps` được ghi từ vận tốc lệnh, còn khoảng trống được tính từ pose truth phục vụ đánh giá.

**Nguồn triển khai** gồm `RunLogger.observe()` và `RunLogger.finish()`. [Logger và metric](../tools/run_logger.py)

**Cách đọc metric theo từng bước**

1. Xác định scenario là chạy nhiệm vụ thông thường hay chủ động thử lỗi bằng `expected_fault`.
2. Đọc `tasks_total`, `tasks_completed` và danh sách faults để biết mục tiêu vận hành có đạt không.
3. Đọc riêng collision hình học, native collision và reservation violations. Mỗi đại lượng đo một điều kiện khác nhau.
4. Chỉ sau đó diễn giải thời gian hoàn thành, throughput và concurrency.

Công thức throughput xuất phát từ số nhiệm vụ chia khoảng thời gian quan sát. Nếu N task hoàn thành trong T giây mô phỏng thì `throughput_tasks_per_hour = N/T × 3600`. Ví dụ tổng hợp 3 task trong 120 s cho 90 task/giờ quy đổi. Đây là tỷ lệ của cửa sổ chạy được đo, chưa phải năng suất ổn định sau nhiều giờ vận hành.

`task_success_rate = completed/total`, và code đặt bằng 1 khi total=0 để tránh chia 0. Vì vậy phiên interactive chưa nhận task có tỷ lệ 1 vẫn cần được diễn giải cùng số task bằng 0. `accepted` kiểm tiêu chí phần mềm của run, với phạm vi phụ thuộc backend và cấu hình.

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ tổng hợp có 3 task, hoàn thành 3 task trong 120 s simulation.

1. Tỷ lệ hoàn thành bằng 3/3 = 1. Throughput quy đổi bằng 3 × 3600/120 = 90 task/giờ simulation.
2. Nếu faults rỗng và cả collision hình học, native collision, reservation violations đều bằng 0, nhánh nominal mới đủ điều kiện accepted.
3. Giữ nguyên 3/3 nhưng thêm một robot FAULT thì nhánh nominal phải bị từ chối. Tổng số task hoàn thành không tự làm mất điều kiện lỗi.
4. Với expected_fault=true, phải đọc lại tiêu chí FAULT cùng BLOCKED và các bộ đếm va chạm/vi phạm.

**Dữ liệu cần đối chiếu** — Đối chiếu tasks_total, tasks_completed, faults, blocked_resources và accepted trong cùng metrics.json.

**Điều kiện của ví dụ** — Các số 3 và 120 là ví dụ tính tay. Phát biểu hiệu năng thực nghiệm phải dẫn một run đã lưu.


### Câu 03. Phần nào do project xây dựng và phần nào sử dụng thư viện?

**Minh họa — Ranh giới phần mềm**

![Luồng giải thích Câu 03, Phần nào do project xây dựng và phần nào sử dụng thư viện?](images/defense_q03_flow.png)

**Ví dụ trọng tâm** — Project lập hệ phương trình range, NumPy giải least squares, còn simulator cung cấp truth để sinh phép đo.

Repository chứa thuật toán A*, quản lý atomic/timed reservation, mô hình UWB, điều khiển bám, ACC, transport giả lập, HTTP dashboard, công cụ dựng scene và logger. CoppeliaSim cung cấp scene, object/joint, callback mô phỏng, truy vấn va chạm và Remote API. NumPy được sử dụng cho tính toán số, gồm least squares trong định vị và xử lý mẫu quỹ đạo.

Khi báo cáo đóng góp của cá nhân hoặc nhóm, cần đối chiếu lịch sử phát triển và phân công. Việc một module nằm trong repository chỉ xác nhận phạm vi mã nguồn đang có, chưa xác nhận tác giả cá nhân.

**Nguồn đối chiếu** gồm danh sách dependency và cấu trúc repository. [Dependencies](../requirements.txt) · [README](../README.md)

**Cách phân biệt tầng trách nhiệm khi đọc code**

Bắt đầu từ `main.run()` để thấy thứ tự gọi các module. Theo `create_adapter()` đến backend để thấy giao diện simulator. Sau đó trở về `ParallelFleet.tick()` hoặc `FleetManager.tick()` để xem quyết định điều phối. Cuối cùng mở logger để thấy dữ liệu được dùng đánh giá.

Ví dụ A* quyết định chuỗi node bằng dữ liệu graph, còn CoppeliaSim cung cấp pose qua Remote API. NumPy giải least squares, còn project quyết định phương trình range, cấu hình noise và chính sách lỗi. Khi giải thích đóng góp, nêu rõ thuật toán và cách tích hợp nào nằm trong mã project, thư viện nào thực hiện phép tính nền.

**Phân tích từng bước bằng một tình huống cụ thể**

Xét một phép đổi vận tốc body thành tốc độ bốn bánh và một lời gọi RPC.

1. MecanumController.wheels() trong repository trực tiếp tính biểu thức theo r, k và ba thành phần vận tốc.
2. A*, ghép tuyến, reservation và chính sách task cũng do mã repository quyết định.
3. NumPy giải các bài toán least squares của multilateration. ZeroMQ client thực hiện giao tiếp RPC với API simulator.
4. CoppeliaSim cung cấp scene, object, callback và native collision. Kết quả do nhiều tầng ghép lại nên cần chỉ ra tầng nào thực hiện từng việc.

**Dữ liệu cần đối chiếu** — Theo một call từ main.create_adapter() đến CoppeliaSimAdapter.step(), rồi tìm FleetBridge.apply() trong Lua.

**Điều kiện của ví dụ** — Việc gọi thư viện để tính số hoặc vận chuyển dữ liệu không tự xác nhận thuật toán fleet hay scene đã được kiểm chứng.


### Câu 04. Vì sao chạy `demo` thì robot tự chạy? Làm sao để robot chờ giao nhiệm vụ?

**Minh họa — Từ scenario đến nhiệm vụ**

![Luồng giải thích Câu 04, Vì sao chạy `demo` thì robot tự chạy? Làm sao để robot chờ giao nhiệm vụ?](images/defense_q04_flow.png)

**Ví dụ trọng tâm** — demo có ba task ban đầu. interactive có danh sách rỗng, chờ submit và tiếp tục đến giới hạn thời lượng. Ô “Có task” chỉ được thực hiện khi queue có nhiệm vụ phù hợp.

`demo.json` khai báo sẵn ba nhiệm vụ. Sau khi khởi tạo, scheduler có đầu vào để phân công và lập lịch. `interactive.json` có `tasks` rỗng và `interactive` bằng `true`, giữ phiên hoạt động để nhận nhiệm vụ từ dashboard.

Với simulator được mở bằng `./open_project.sh`, chờ trạng thái Stopped rồi chạy controller từ thư mục gốc repository bằng lệnh sau.

```bash
.venv/bin/python main.py --backend coppelia --scenario interactive --realtime --dashboard 8080
```

Dashboard cho chọn robot, trạm và tải trước khi gửi. Giới hạn phiên mặc định của scenario này là 3600 giây mô phỏng. Chỉ một controller điều khiển một simulator tại một thời điểm.

**Nguồn triển khai** gồm `main.run()`, cấu hình scenario và `ParallelFleet.submit()`. [Runner](../main.py) · [Demo](../config/scenarios/demo.json) · [Interactive](../config/scenarios/interactive.json) · [Nhận task](../fleet/parallel_fleet.py)

**Trình tự khởi động và vòng đời**

1. `open_project.sh` mở simulator/scene để người dùng quan sát.
2. Controller đọc warehouse, robot config và scenario, áp dụng `robot_overrides`, rồi validation trước khi chạy.
3. Adapter kết nối simulator, nạp/cấu hình scene theo workflow và bắt đầu stepping.
4. Fleet khởi tạo scheduler từ danh sách `tasks` của scenario.
5. Với `demo`, danh sách có task nên quá trình phân công bắt đầu. Với `interactive`, controller tiếp tục tick để chờ lệnh mới.

`interactive=true` làm runner tiếp tục sau khi mọi task hiện có hoàn thành. Giới hạn duration vẫn được kiểm theo simulation time. Khi cần chạy phiên mới, dừng controller cũ, chờ simulator Stopped rồi khởi động lại để tránh hai vòng điều khiển cùng ghi lệnh.

**Phân tích từng bước bằng một tình huống cụ thể**

Simulator đã mở bằng open_project.sh và đang Stopped. Người dùng muốn tự giao nhiệm vụ.

1. Trong Git Bash thứ hai ở gốc repo, chạy .venv/Scripts/python.exe main.py --backend coppelia --scenario interactive --realtime --dashboard-auto.
2. interactive có tasks rỗng và interactive=true. Fleet khởi đầu với robot ở home, tiếp tục nhận lệnh khi các task đã xong.
3. Mở URL in sau Dashboard, chọn robot, trạm và payload. Đọc QUEUED rồi APPLIED để xác nhận đường tiếp nhận lệnh.
4. Theo dõi đến TASK_COMPLETED nếu cần xác nhận trọn nhiệm vụ. Giới hạn phiên interactive là 3600 s simulation.

**Dữ liệu cần đối chiếu** — So tasks của demo với interactive và điều kiện fleet.done trong main.run(). Linux dùng .venv/bin/python.

**Điều kiện của ví dụ** — Controller yêu cầu scene Stopped trước startup và nạp lại scene đã lưu. Thời gian wall-clock có thể vượt duration simulation.


<a id="2-mobile-robot"></a>
## 2. Nguyên lý chuyển động mobile robot

### Câu 05. Robot dùng cấu hình chuyển động nào? Vì sao có thể đi ngang?

![Hình 1. Bố trí bánh và dấu tốc độ khi đi ngang](images/mecanum_lateral.png)

**Hình 1. Bố trí bánh và dấu tốc độ khi đi ngang.** Theo mũi tên +yB để xác định chiều chuyển động thân. Nét chéo là sơ đồ trục con lăn tiếp xúc trong mô hình, các dấu ± dùng quy ước tốc độ bánh của project. Đây là hình giải thích hình học, không phải ảnh chụp scene.

**Công thức và hình minh họa** — [Mục 10, phần A](#10-suy-luan).

Mô hình động học sử dụng bốn bánh mecanum với bố trí X-roller. Mỗi bánh có con lăn nghiêng, cho phép chuyển động tiếp xúc tạo các thành phần theo phương dọc và ngang. Phối hợp chiều quay của bốn bánh làm các thành phần cộng hoặc triệt tiêu, tạo chuyển động tiến/lùi, ngang và quay.

Trong mặt phẳng, vận tốc thân có ba thành phần `(vx_body, vy_body, yaw_rate)`. Khả năng tạo vận tốc ngang giúp robot đổi hướng tịnh tiến trong kho trong khi giữ hướng thân. Khả năng động học này phù hợp với điều khiển holonomic đang được dùng trong project.

Project triển khai ánh xạ động học X-roller và hoạt ảnh joint bánh. Phạm vi kiểm chứng tương tác con lăn, ma sát và độ trượt được nêu ở Câu 12.

**Nguồn triển khai** gồm `MecanumController.wheels()` và `sysCall_actuation()`. [Động học Python](../robot/mecanum_controller.py) · [Lua bridge](../simulation/scripts/fleet_bridge.lua)

**Phân tích từng bước bằng một tình huống cụ thể**

Muốn đi ngang theo body +y với vy = 0,5 m/s, vx = 0 và omega = 0.

1. Dùng bán kính bánh r = 0,075 m. Mỗi độ lớn tốc độ bánh là 0,5/0,075 = 6,667 rad/s.
2. Theo thứ tự FL, FR, RL, RR, vector tốc độ là [−6,667; +6,667; +6,667; −6,667].
3. Các thành phần tương ứng dọc thân triệt tiêu trong ánh xạ ngược, còn thành phần ngang cộng lại thành vy = 0,5 m/s.
4. Vì omega = 0, heading giữ nguyên trong khi tọa độ thân dịch ngang. Hình bố trí bánh giúp kiểm dấu từng joint.

**Dữ liệu cần đối chiếu** — Thế vector bánh vào MecanumController.body() và kiểm đầu ra (0; 0,5; 0).

**Điều kiện của ví dụ** — Đây là tính toán động học lý tưởng theo quy ước của project. Tiếp xúc con lăn và trượt cần thí nghiệm riêng trên nền thực.


### Câu 06. Các hệ tọa độ và đơn vị được quy định thế nào?

![Hình 2. Hệ world và body khi yaw bằng 90°](images/world_body_frames.png)

**Hình 2. Hệ world và body khi yaw bằng 90°.** Trục màu xanh lam thuộc world, trục xanh lá thuộc body. Vector vận tốc world +x tương ứng body −y. Gốc hai hệ được đặt trùng để tập trung vào phép quay vector vận tốc.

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

**Cách tự suy luận phép quay**

Một vector có thành phần body (vx,vy) tương ứng vx lần vector trục x thân và vy lần vector trục y thân. Trong world, hai vector trục này lần lượt là (cosψ,sinψ) và (−sinψ,cosψ). Ghép chúng thành hai cột cho ma trận R(ψ). Đảo phép đổi bằng Rᵀ vì hai trục đơn vị trực giao.

Với ψ=90°, trục trước của robot hướng world +y. Muốn đi world +x, robot cần đi sang phải trong hệ thân, tức body vy âm. Điều này giúp kiểm dấu của công thức mà không cần nhớ máy móc ma trận. Xem [phần A.7](#10-suy-luan) cho biểu thức và liên hệ tích phân.

**Phân tích từng bước bằng một tình huống cụ thể**

Robot quay thân yaw = 90°, yêu cầu vận tốc world (0,5; 0) m/s.

1. cos(90°) = 0 và sin(90°) = 1. Phép quay world → body cho vx_body = 0, vy_body = −0,5.
2. Thân robot đang hướng world +y. Đi world +x lúc này tương ứng đi về phía body −y.
3. Với omega = 0 và r = 0,075 m, tốc độ bánh là [+6,667; −6,667; −6,667; +6,667] rad/s.
4. Dashboard vẽ tọa độ world và đảo chiều y để bắc xuất hiện phía trên. Chuyển đổi màn hình này không đổi vận tốc vật lý.

**Dữ liệu cần đối chiếu** — Dùng world_to_body(0.5, 0, pi/2), sau đó wheels() để kiểm hai ranh giới frame nối tiếp nhau.

**Điều kiện của ví dụ** — Một vector đúng độ lớn nhưng sai frame sẽ làm sai hướng di chuyển. Luôn ghi đơn vị và thứ tự thành phần.


### Câu 07. Tính tốc độ bốn bánh từ vận tốc thân như thế nào?

**Minh họa — Tính bánh từ vận tốc thân**

![Luồng giải thích Câu 07, Tính tốc độ bốn bánh từ vận tốc thân như thế nào?](images/defense_q07_flow.png)

**Ví dụ trọng tâm** — Body (0,5; 0; 0) với r=0,075 m cho cả bốn bánh 6,667 rad/s. Xem phần A cho nguồn gốc từng hệ số ma trận.

**Công thức và hình minh họa** — [Mục 10, phần A](#10-suy-luan).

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

**Phân tích từng bước bằng một tình huống cụ thể**

Chuyển động hỗn hợp body (vx; vy; omega) = (0,5; 0,2; 0,4), r = 0,075 m, k = 0,45 m.

1. Phần quay đóng góp k × omega = 0,45 × 0,4 = 0,18 m/s vào từng biểu thức bánh.
2. FL = (0,5 − 0,2 − 0,18)/0,075 = 1,600 rad/s. FR = (0,5 + 0,2 + 0,18)/0,075 = 11,733 rad/s.
3. RL = (0,5 + 0,2 − 0,18)/0,075 = 6,933 rad/s. RR = (0,5 − 0,2 + 0,18)/0,075 = 6,400 rad/s.
4. Bốn giá trị khác nhau vì mỗi bánh nhận tổ hợp đóng góp tịnh tiến và quay khác nhau.

**Dữ liệu cần đối chiếu** — MecanumController.wheels(0.5, 0.2, 0.4) phải cho cùng kết quả trước khi làm tròn.

**Điều kiện của ví dụ** — Ví dụ dùng vận tốc body. Đầu vào từ adapter là world nên cần đổi frame trước khi tính bánh.


### Câu 08. Khi robot chạy, các bánh có cùng tốc độ không?

**Minh họa — Chọn chuyển động rồi tính bánh**

![Luồng giải thích Câu 08, Khi robot chạy, các bánh có cùng tốc độ không?](images/defense_q08_flow.png)

**Ví dụ trọng tâm** — Body (0,5; 0,5; 0) cho [0; 13,333; 13,333; 0] rad/s. Tốc độ thân tổng là khoảng 0,707 m/s.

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

**Cách suy ra từng hàng của bảng**

Bắt đầu từ ma trận ở Câu 07. Muốn chuyển động thuần theo một trục thì cho hai thành phần vận tốc còn lại bằng 0. Muốn đi chéo đặt vx=vy=V và ω=0, khi đó FL/RR có V−V=0, FR/RL có V+V=2V. Muốn vừa đi vừa quay, giữ cả ba thành phần và cộng các đóng góp theo từng hàng.

Độ lớn vận tốc thân khi vx=vy=V là √2 V. Do đó V trong ví dụ đi chéo là từng thành phần, còn tốc độ tổng thể là √2 V. Nếu muốn tốc độ tổng bằng S theo góc α, chọn vx=S cosα và vy=S sinα trước khi tính bánh. Dấu âm biểu thị chiều quay theo quy ước joint đã chọn.

**Phân tích từng bước bằng một tình huống cụ thể**

So chuyển động tiến và chéo với vx = 0,5 m/s, yaw rate bằng 0.

1. Khi vy = 0, cả bốn bánh bằng 6,667 rad/s. Độ lớn vận tốc thân là 0,5 m/s.
2. Khi tăng vy lên 0,5, FL và RR có tử số 0. FR và RL có tử số 1,0 m/s nên đạt 13,333 rad/s.
3. Tốc độ thân chéo lúc này bằng sqrt(0,5² + 0,5²) = 0,7071 m/s.
4. Muốn giữ tốc độ tổng 0,5 m/s khi đi chéo 45°, đặt vx = vy = 0,5/sqrt(2) ≈ 0,3536 m/s.

**Dữ liệu cần đối chiếu** — Phân biệt vận tốc từng trục, độ lớn vận tốc thân và tốc độ góc từng bánh trong bảng tính.

**Điều kiện của ví dụ** — Bánh có tốc độ 0 vẫn thuộc cấu hình động học đang xét. Phân tích lực và tiếp xúc thực cần mô hình tương ứng.


### Câu 09. Vì sao robot quay được? Làm sao quay đúng 90°?

**Minh họa — Từ yaw rate đến góc quay**

![Luồng giải thích Câu 09, Vì sao robot quay được? Làm sao quay đúng 90°?](images/defense_q09_flow.png)

**Ví dụ trọng tâm** — Với omega=π/4 rad/s giữ 2 s, góc tăng π/2 rad. Đây là ví dụ động học, timed demo hiện gửi yaw rate bằng 0.

**Công thức và hình minh họa** — [Mục 10, phần A](#10-suy-luan).

Với lệnh quay thuần, ánh xạ X-roller tạo tốc độ bánh trái và phải có dấu đối nhau theo bảng ở Câu 08. Trong mô hình động học lý tưởng, vận tốc góc thân bằng `ω`. Góc quay tích lũy tuân theo

```text
Δθ = ∫ ω(t) dt
Δθ = ω × T           khi ω không đổi
```

Ví dụ toán học, `ω = π/4 rad/s` trong `T = 2 s` tạo `Δθ = π/2 rad`, tương ứng 90°. Với tham số project, độ lớn tốc độ bánh khi đó là `kω/r ≈ 4,712 rad/s`.

Trong Lua, yaw được cập nhật bằng `yaw_next = yaw + command[3] × step_s`. Để một robot thật đạt góc đích, cần phản hồi góc, tính sai số có xử lý chu kỳ góc và giảm tốc khi tới đích. Project hiện có khả năng tích phân yaw ở bridge, còn timed controller đang phát yaw rate bằng 0. Ví dụ 90° ở trên chưa phải chức năng quay đến góc đích đã được thực hiện trong demo.

**Nguồn triển khai** gồm `sysCall_actuation()` và `ParallelFleet._track()`. [Tích phân yaw](../simulation/scripts/fleet_bridge.lua) · [Lệnh timed](../fleet/parallel_fleet.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ bridge quay thuần với omega = pi/4 rad/s trong 2 s, dt = 0,05 s.

1. Có 2/0,05 = 40 bước tích phân. Mỗi bước tăng yaw thêm pi/4 × 0,05 ≈ 0,03927 rad.
2. Tổng góc tăng 40 × 0,03927 ≈ pi/2, tương ứng 90°.
3. Tốc độ bánh theo quy ước project là [−4,712; +4,712; −4,712; +4,712] rad/s.
4. Để kiểm chiều quay, so dấu omega với thay đổi yaw thực trong snapshot, rồi kiểm joint tương ứng.

**Dữ liệu cần đối chiếu** — Đây là bài tính quay ở mức bridge. Timed tracking hiện trả yaw_rate = 0 trong nhiệm vụ thông thường.

**Điều kiện của ví dụ** — Bài tính omega × T giả thiết lệnh còn tươi và simulation có đủ 40 bước. Điều khiển đến góc đích cần phản hồi riêng.


### Câu 10. Robot rẽ tuyến 90° có đồng nghĩa thân xe quay 90° không?

**Minh họa — Đổi hướng tịnh tiến khi giữ yaw**

![Luồng giải thích Câu 10, Robot rẽ tuyến 90° có đồng nghĩa thân xe quay 90° không?](images/defense_q10_flow.png)

**Ví dụ trọng tâm** — Yaw=0, chuyển từ đi +x sang +y làm bộ dấu bánh đổi từ [+,+,+,+] sang [−,+,+,−].

Hướng vận tốc tịnh tiến và hướng thân là hai đại lượng riêng. Robot mecanum có thể đổi vận tốc world từ `(v, 0)` sang `(0, v)` trong khi yaw giữ nguyên. Trong timed mode, `ParallelFleet._track()` trả `(vx, vy, 0.0)` nên robot giữ hướng thân khi đi qua các đoạn tuyến khác hướng.

Quỹ đạo hiện tại dùng các đoạn rest-to-rest. Robot giảm vận tốc về điểm nối rồi tăng tốc trên đoạn tiếp theo. Vì vậy khi quan sát demo cần nhìn yaw hoặc marker hướng thân để xác định có quay thân hay chỉ đổi hướng tịnh tiến.

**Nguồn triển khai** gồm `Segment.point()`, `Trajectory.__init__()` và `ParallelFleet._track()`. [Quỹ đạo](../planning/timed_trajectory.py) · [Bám quỹ đạo](../fleet/parallel_fleet.py)

**Ví dụ quan sát chuyển động ở góc cua**

Giả sử yaw=0 trong suốt nhiệm vụ. Trên đoạn đầu, lệnh body là (V,0,0) nên cả bốn bánh quay cùng dấu. Tới node chuyển đoạn, tham chiếu rest-to-rest giảm về vận tốc 0. Trên đoạn tiếp theo hướng +y, lệnh trở thành (0,V,0) và dấu bánh chuyển sang [−,+,+,−]. Vị trí đổi từ đi dọc sang ngang trong khi hướng thân vẫn bằng 0.

Muốn xác nhận robot quay thân, theo dõi yaw và yaw_rate. Độ cong của đường XY hoặc hình dạng tuyến trên dashboard chỉ mô tả đường tịnh tiến. Công thức liên hệ góc thân với thời gian là tích phân ω ở Câu 09.

**Phân tích từng bước bằng một tình huống cụ thể**

Robot có route qua hai đoạn vuông góc và yaw ban đầu bằng 0.

1. Trên đoạn world +x với v = 0,5 m/s, body cũng có (0,5; 0; 0), nên bốn bánh cùng dương.
2. Trajectory rest-to-rest giảm vận tốc tham chiếu về 0 tại node nối hai đoạn.
3. Trên đoạn world +y tiếp theo, body có (0; 0,5; 0), nên bánh chuyển sang [−,+,+,−].
4. Cả hai đoạn đều có omega = 0. Đường XY rẽ 90° trong khi hướng thân vẫn giữ gần yaw ban đầu theo mô hình.

**Dữ liệu cần đối chiếu** — Quan sát đồng thời polyline tuyến, mũi hướng thân và yaw trong pose để giải thích chuyển động.

**Điều kiện của ví dụ** — Các nhiễu hoặc tác động ngoài mô hình có thể làm yaw thực khác. Controller góc khép kín cần được thiết kế nếu yêu cầu thay đổi.


### Câu 11. Có thể suy ra vận tốc thân từ tốc độ bánh không?

**Minh họa — Kiểm tra hai chiều ánh xạ**

![Luồng giải thích Câu 11, Có thể suy ra vận tốc thân từ tốc độ bánh không?](images/defense_q11_flow.png)

**Ví dụ trọng tâm** — Bộ [−a,+a,+a,−a] cho vx=0, vy=ra và omega=0. Bánh đo thực có thể tạo phần dư do trượt hoặc sai số.

**Công thức và hình minh họa** — [Mục 10, phần A](#10-suy-luan).

Có thể dùng phép ánh xạ ngược đang có trong `MecanumController.body()`.

```text
vx = r × (ω_FL + ω_FR + ω_RL + ω_RR) / 4
vy = r × (−ω_FL + ω_FR + ω_RL − ω_RR) / 4
ω  = r × (−ω_FL + ω_FR − ω_RL + ω_RR) / (4k)
```

Hàm này khôi phục vận tốc trong mô hình bánh lý tưởng. Kiểm thử round-trip đưa vận tốc thân qua `wheels()` rồi `body()` để kiểm tra tính nhất quán của phép biến đổi. Trong robot thật, dùng encoder để suy ra chuyển động còn chịu ảnh hưởng bởi độ trượt và sai số hình học. Luồng định vị hiện tại của project dùng nguồn localization được chọn, chưa dùng encoder bánh làm odometry độc lập.

**Nguồn triển khai** gồm `MecanumController.body()` và `FleetManager.update_localization()`. [Ánh xạ ngược](../robot/mecanum_controller.py) · [Nguồn localization](../fleet/fleet_manager.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Dùng bốn tốc độ bánh tính từ body (0,5; 0,2; 0,4) ở Câu 07.

1. Tổng tốc độ bánh xấp xỉ 26,6667 rad/s. Nhân r/4 = 0,01875 cho vx = 0,5 m/s.
2. Tổ hợp −FL + FR + RL − RR xấp xỉ 10,6667 rad/s. Nhân r/4 cho vy = 0,2 m/s.
3. Tổ hợp −FL + FR − RL + RR = 9,6 rad/s. Nhân r/(4k) cho omega = 0,4 rad/s.
4. Giữ các số chưa làm tròn trong chương trình để so round-trip với sai số số học nhỏ.

**Dữ liệu cần đối chiếu** — Kiểm body(wheels(vx, vy, omega)) khôi phục ba thành phần ban đầu.

**Điều kiện của ví dụ** — Phép khôi phục là quan hệ mô hình. Project chưa lấy encoder thực để xây odometry độc lập cho navigation.


### Câu 12. Trong CoppeliaSim, bánh xe tạo chuyển động thân bằng cách nào?

**Minh họa — Một tick trong Lua**

![Luồng giải thích Câu 12, Trong CoppeliaSim, bánh xe tạo chuyển động thân bằng cách nào?](images/defense_q12_flow.png)

**Ví dụ trọng tâm** — vx=0,5 m/s trong dt=0,05 s làm x tăng 0,025 m. Bánh bán kính 0,075 m tăng góc khoảng 0,333 rad nếu đi thẳng.

Luồng thực thi hiện tại đi từ vận tốc thân world đến pose và hoạt ảnh bánh.

1. Python gửi `[vx_world, vy_world, yaw_rate]` qua adapter.
2. `apply()` lưu batch lệnh trong Lua bridge.
3. `sysCall_actuation()` lấy timestep và kiểm tra tuổi lệnh.
4. Bridge cập nhật vị trí theo `p_next = p + v × dt`, cập nhật yaw theo tích phân vận tốc góc.
5. Bridge đổi vận tốc sang body, tính bốn tốc độ bánh và cập nhật góc joint bằng `setJointPosition()`.

Pose chassis do vận tốc lệnh tích phân quyết định. Các joint bánh biểu diễn chuyển động tương ứng. Phạm vi này là mô phỏng động học. Những kết luận về lực kéo tiếp xúc, trượt bánh, mô-men động cơ hay hiệu quả phanh vật lý cần mô hình và thực nghiệm bổ sung.

`MecanumController` cung cấp công thức Python để sử dụng và kiểm thử. Luồng CoppeliaSim thực thi công thức tương ứng trực tiếp trong Lua bridge.

**Nguồn triển khai** gồm `CoppeliaSimAdapter.step()`, `apply()` và `sysCall_actuation()`. [Adapter](../adapters/coppeliasim_adapter.py) · [Bridge](../simulation/scripts/fleet_bridge.lua) · [Động học Python](../robot/mecanum_controller.py)

**Theo dõi một tick bằng số cụ thể**

Giả sử snapshot cho world pose (1,2,0), lệnh (0,5,0,0) theo thứ tự vx,vy,yaw_rate và timestep 0,05 s. Lua tăng x thêm 0,5×0,05=0,025 m, giữ y và yaw. Pose tiếp theo là (1,025,2,0).

Với r=0,075 m, bốn bánh có tốc độ 6,667 rad/s. Mỗi góc joint tăng khoảng 6,667×0,05=0,333 rad trong tick. Ví dụ cho thấy pose và hoạt ảnh bánh cùng được tính từ lệnh. Muốn kiểm chứng chuyển động phát sinh từ mô-men motor và tiếp xúc sàn, cần mô hình actuator/contact khác với luồng hiện tại.

**Phân tích từng bước bằng một tình huống cụ thể**

Pose world ban đầu (1; 2; 0), lệnh (0,5; 0; 0), timestep 0,05 s.

1. Lua tính dx = vx × dt = 0,025 m, dy = 0 và delta_yaw = 0.
2. Pose tiếp theo trở thành (1,025; 2; 0). Đây là kết quả tích phân vận tốc lệnh.
3. Bốn bánh ở 6,667 rad/s nên góc joint mỗi bánh tăng khoảng 0,3333 rad trong cùng bước.
4. Nếu ngừng cập nhật lệnh trong khi simulation vẫn tiến, watchdog dùng simulation age để quyết định lúc đưa lệnh về zero.

**Dữ liệu cần đối chiếu** — Theo apply(), sysCall_actuation(), setObjectPosition() và setJointPosition() trong FleetBridge.

**Điều kiện của ví dụ** — Một bước này kiểm pose integration và wheel animation. Phép đo lực kéo, motor torque và ma sát cần mô hình vật lý khác.


### Câu 13. Kích thước robot ảnh hưởng tránh va chạm thế nào?

**Minh họa — Từ footprint đến ngưỡng khoảng cách**

![Luồng giải thích Câu 13, Kích thước robot ảnh hưởng tránh va chạm thế nào?](images/defense_q13_flow.png)

**Ví dụ trọng tâm** — Footprint 0,6×0,5 m có bán kính góc 0,3905 m. Chọn r=0,4 m và envelope=0,08 m cho bán kính reservation 0,48 m.

Cấu hình cơ sở có footprint `0,6 × 0,5 m` và bán kính bao `0,4 m`. Đường tròn bán kính này bao footprint nên thuận tiện cho phép tính khoảng trống độc lập với yaw. Với hai robot cùng bán kính `r`, khoảng trống thân hình tròn là `distance(center_i, center_j) − 2r`.

Timed reservation dùng bán kính tăng thêm tracking envelope. Trong `demo`, `0,4 + 0,08 = 0,48 m` cho mỗi robot, cộng phần bù giữa mẫu khi so quỹ đạo. Đánh giá native trong simulator sử dụng hình học chassis để bổ sung góc nhìn khác với phép bao tròn.

**Nguồn triển khai** gồm `TimedReservations.__init__()`, `TimedReservations.search()` và `RunLogger.observe()`. [Reservation](../planning/timed_trajectory.py) · [Đánh giá](../tools/run_logger.py) · [Cấu hình demo](../config/scenarios/demo.json)

**Suy ra bán kính bao từ hình chữ nhật**

Với chiều dài L và chiều rộng W, khoảng cách lớn nhất từ tâm đến footprint nằm ở góc, bằng `sqrt((L/2)²+(W/2)²)` theo Pythagore. Thay L=0,6 m và W=0,5 m cho khoảng 0,3905 m. Bán kính 0,4 m bao các góc của footprint trong mặt phẳng.

Khoảng cách tâm hai đĩa phải ít nhất r1+r2 để chúng không chồng nhau. Khi dự trữ sai số tracking e cho mỗi robot, bán kính mỗi đĩa tăng thành r+e. Với demo, khoảng cách tâm cơ sở của hai đĩa reservation là 2×0,48=0,96 m trước khi thêm chord_error. Đây là khoảng cách tâm, cần phân biệt với khoảng trống giữa hai footprint.

**Phân tích từng bước bằng một tình huống cụ thể**

Footprint 0,6 × 0,5 m, radius 0,4 m, tracking envelope interactive 0,08 m.

1. Nửa kích thước là 0,3 và 0,25 m. Góc footprint cách tâm sqrt(0,3² + 0,25²) ≈ 0,390512 m.
2. Radius 0,4 m bao footprint. Hai tâm cách 1,2 m cho pair gap hình tròn bằng 1,2 − 0,8 = 0,4 m.
3. Planner dùng R = 0,4 + 0,08 = 0,48 m. Khoảng cách tâm cơ sở của hai reservation là 0,96 m.
4. Với a_config = 0,8 và bước mẫu 0,1 s phase, chord_error = 0,002 m, nâng ngưỡng kế hoạch lên 0,962 m.

**Dữ liệu cần đối chiếu** — So từng giá trị với footprint, radius_m, tracking_envelope_m và reservation_sample_s của cấu hình hiệu lực.

**Điều kiện của ví dụ** — Pair gap hình tròn, khoảng cách tâm reservation và native collision dùng các định nghĩa hình học riêng.


<a id="3-dieu-khien"></a>
## 3. Lập tuyến và điều khiển bám quỹ đạo

### Câu 14. Robot tìm đường bằng thuật toán nào?

**Minh họa — Vòng lặp A***

![Luồng giải thích Câu 14, Robot tìm đường bằng thuật toán nào?](images/defense_q14_flow.png)

**Ví dụ trọng tâm** — Hai tuyến cùng nối S đến G dài 5 m và 7 m, nếu cùng khả dụng và không có tuyến khác thì tuyến 5 m là nghiệm ngắn nhất. Vòng lặp tiếp tục khi còn heap và chưa tìm thấy goal.

**Công thức và hình minh họa** — [Mục 10, phần I](#10-suy-luan).

`astar()` tìm tuyến trên đồ thị kho. Node biểu diễn điểm di chuyển, trạm hoặc parking, cạnh biểu diễn kết nối có chiều và chiều dài. Chi phí là chiều dài Euclid của cạnh, heuristic là khoảng cách Euclid đến đích. Với cách định nghĩa chi phí này, heuristic cung cấp cận dưới hợp lệ.

Thuật toán dùng heap ưu tiên và cập nhật chi phí tốt nhất đến mỗi node. Khi tới đích, nó truy vết `parents` để dựng tuyến. Nếu node không tồn tại hoặc không có đường, hàm phát sinh `ValueError`. Robot xây tuyến qua các trạm theo thứ tự rồi trở về home.

**Nguồn triển khai** gồm `Graph`, `astar()` và `RobotAgent.assign()`. [Đồ thị](../planning/graph.py) · [A*](../planning/astar.py) · [Ghép tuyến nhiệm vụ](../robot/robot_agent.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Trên graph thực, tìm route Home_02 → Pickup_A, tức node MW.

1. Home_02 → NC dài 1 m, NC → MC dài 4,5 m, MC → MW dài 7 m, tổng 12,5 m.
2. Qua NW cũng có tổng 1 + 7 + 4,5 = 12,5 m. Hai lựa chọn có cùng tổng chiều dài.
3. Khi xét một node, A* ưu tiên g + h. Khoảng cách thẳng từ Home_02 đến MW khoảng sqrt(7² + 5,5²) = 8,902 m là cận dưới.
4. Node được mở rộng và parent được lưu theo heap. Tuyến cuối được dựng từ parent khi goal được lấy ra.

**Dữ liệu cần đối chiếu** — Chạy astar(graph, 'Home_02', 'Pickup_A') và cộng chiều dài từng cạnh của kết quả.

**Điều kiện của ví dụ** — Heuristic 8,902 m không phải một cạnh đi thẳng được phép. Robot phải theo các cạnh có trong graph.


### Câu 15. Lập đường đi, lập quỹ đạo và bám quỹ đạo khác nhau thế nào?

**Minh họa — Mỗi tầng trả một loại dữ liệu**

![Luồng giải thích Câu 15, Lập đường đi, lập quỹ đạo và bám quỹ đạo khác nhau thế nào?](images/defense_q15_flow.png)

**Ví dụ trọng tâm** — Một route có thể giữ nguyên trong khi departure bị dời để tránh robot khác. Route đổi và lịch đổi là hai kết quả riêng.

| Công việc | Đầu vào chính | Đầu ra |
| --- | --- | --- |
| Lập đường đi | Graph, điểm đầu, trạm đích | Danh sách node |
| Lập quỹ đạo | Tuyến, giới hạn chuyển động, thời gian phục vụ | Vị trí tham chiếu theo phase time |
| Đặt lịch | Quỹ đạo ứng viên, kế hoạch các robot khác | Thời điểm xuất phát phù hợp |
| Bám quỹ đạo | Vị trí dự đoán và vị trí tham chiếu | Vận tốc world mỗi tick |

Một đường đi ngắn vẫn có thể phải chờ lâu vì xung đột. Trong timed mode, hệ thống tìm thời điểm xuất phát trên tuyến đã chọn. Cách triển khai này có tính ưu tiên theo thứ tự kế hoạch, chưa chứng minh tối ưu toàn cục về tổng thời gian hoàn thành.

**Nguồn triển khai** gồm `astar()`, `Trajectory`, `TimedReservations.search()` và `ParallelFleet._track()`. [Routing](../planning/astar.py) · [Trajectory và lịch](../planning/timed_trajectory.py) · [Tracking](../fleet/parallel_fleet.py)

**Ví dụ phân tách đầu ra từng tầng**

Giả sử graph có route H → A → B → H. A* trả danh sách node. Trajectory bổ sung vị trí tham chiếu ở mỗi phase timestamp, gồm các đoạn đi và service. Reservation có thể dời thời điểm xuất phát từ phase 1 sang phase 4 để tránh plan robot khác. Tracking đọc estimate mỗi tick để đưa robot đến vị trí tham chiếu mới.

Nếu đường không tồn tại, lỗi phát sinh ở routing. Nếu đường tồn tại nhưng chưa có slot phù hợp, robot có thể chờ planning. Nếu slot hợp lệ nhưng vị trí lệch quá xa, lỗi tracking xuất hiện lúc thực thi. Xác định tầng đang lỗi giúp tránh điều chỉnh sai tham số.

**Phân tích từng bước bằng một tình huống cụ thể**

Hai lời gọi dùng cùng route Home_01 → MW → Home_01 nhưng departure khác nhau.

1. Route là chuỗi node và giữ nguyên khi dời departure.
2. Trajectory gắn mỗi đoạn với start/end phase và vị trí tham chiếu bậc năm, kể cả đoạn đứng phục vụ.
3. Timed reservation có thể dời toàn plan thêm 0,5 s hoặc nhiều slot để tránh plan đã commit.
4. Tracking lấy tham chiếu tại phase hiện hành và vị trí dự đoán để phát lệnh vận tốc của tick.

**Dữ liệu cần đối chiếu** — Đọc route trong TASK_ASSIGN rồi start/end trong TIMED_GRANT. Cùng route có thể có nhiều lịch khả thi.

**Điều kiện của ví dụ** — Kết quả tìm đường ngắn nhất chưa xác định lịch hoàn thành nhanh nhất khi nhiều robot dùng chung không gian.


### Câu 16. Quỹ đạo timed sử dụng công thức nào? Vì sao cần gia tốc và jerk?

![Hình 3. Vị trí, vận tốc và gia tốc chuẩn hóa](images/quintic_profile.png)

**Hình 3. Vị trí, vận tốc và gia tốc chuẩn hóa.** Đọc từ trái sang phải để thấy quan hệ đạo hàm. Trục ngang là u trong [0,1]. Các đồ thị được tính từ đa thức trong code, với scale trục đứng riêng. Đây là đồ thị công thức, chưa phải telemetry của một run.

**Công thức và hình minh họa** — [Mục 10, phần C](#10-suy-luan).

Trên mỗi cạnh, hệ thống chuẩn hóa thời gian thành `u` trong `[0,1]` rồi dùng hàm tiến triển bậc năm.

```text
s(u) = 10u³ − 15u⁴ + 6u⁵
p(u) = p_start + s(u) × (p_end − p_start)
```

Đạo hàm vận tốc và gia tốc bằng 0 tại hai đầu đoạn, tạo chuyển động rest-to-rest. Jerk là đạo hàm của gia tốc, đơn vị m/s³. Giới hạn jerk giúp tham chiếu tránh đổi gia tốc quá gắt.

`Trajectory.__init__()` chọn thời lượng bằng giá trị lớn nhất từ các ràng buộc vận tốc, gia tốc và jerk. Các hệ số cực đại đạo hàm được đặt tên trong module. Hàm dùng một phần giới hạn gia tốc/jerk để dành dư địa bám. Bộ bám tiếp tục giới hạn biến thiên vận tốc theo gia tốc hoặc giảm tốc. Việc tham chiếu có giới hạn jerk cần được phân biệt với bảo đảm jerk cho mọi lệnh hiệu chỉnh và mọi tình huống lỗi.

**Nguồn triển khai** gồm `Segment.point()`, `Trajectory.__init__()` và `ParallelFleet._track()`. [Profile bậc năm](../planning/timed_trajectory.py) · [Giới hạn lệnh bám](../fleet/parallel_fleet.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Đoạn Home_01 → MW dài 1,1 m, tải 0 kg và motion override interactive.

1. Ba giới hạn là v_lim = 2 m/s, a_lim = 0,8 m/s² và j_lim = 1,2 m/s³.
2. Các cận thời lượng từ vận tốc, gia tốc và jerk lần lượt khoảng 1,03125 s, 3,98461 s và 4,79142 s phase.
3. Lấy T bằng giá trị lớn nhất, 4,79142 s. Ở u = 0,5 thì s = 0,5, vị trí tham chiếu là trung điểm (−7,55; 0).
4. Nếu departure bằng 0,5 thì đến trạm tại phase 5,29142. Service 1 s rồi trở về cho plan.end ≈ 11,08284.

**Dữ liệu cần đối chiếu** — Đối chiếu một Segment.point() ở đầu, giữa và cuối đoạn với hình quintic và bảng thời gian Mục 11.

**Điều kiện của ví dụ** — Các cận áp dụng cho tham chiếu theo phase. Lệnh bám và chuyển động mô phỏng cần được giám sát thêm.


### Câu 17. Robot tính lệnh vận tốc để bám như thế nào?

**Minh họa — Bộ bám và các giới hạn**

![Luồng giải thích Câu 17, Robot tính lệnh vận tốc để bám như thế nào?](images/defense_q17_flow.png)

**Ví dụ trọng tâm** — v_ref=0,5 m/s, e=0,1 m và K=0,8/s cho v_des=0,58 m/s trước giới hạn. Với v_old=0,5, a=0,64 và dt=0,05, lệnh tăng tối đa đến 0,532 m/s.

**Công thức và hình minh họa** — [Mục 10, phần D](#10-suy-luan).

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

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ một trục có v_ref = 0,5 m/s, e = 0,1 m, gain = 0,8/s, v_old = 0,5 m/s.

1. Trước giới hạn, v_desired = v_ref + K × e = 0,5 + 0,08 = 0,58 m/s.
2. Với profile tải có a = 0,64 m/s² và dt = 0,05 s, độ tăng vận tốc tối đa là 0,032 m/s.
3. Mục tiêu tăng 0,08 m/s vượt cận tick nên lệnh mới chỉ tăng tới 0,532 m/s trong ví dụ cùng hướng.
4. Ở hai trục, code chặn norm vector delta_v. Cận của từng thành phần riêng lẻ không thay thế được cận vector.

**Dữ liệu cần đối chiếu** — Tìm target, predicted, previous_velocity, velocity_delta và velocity_bound trong _track().

**Điều kiện của ví dụ** — Ví dụ cùng hướng làm phép tính thành một trục. Khi đổi hướng phải dùng norm và tích vô hướng theo implementation.


### Câu 18. Khi nào được coi là đến trạm hoặc hoàn thành nhiệm vụ?

![Luồng giải thích Câu 18, Khi nào được coi là đến trạm hoặc hoàn thành nhiệm vụ?](images/defense_q18_flow.png)

**Hình 5. Vòng đời nhiệm vụ timed ở mức khái niệm.** Sơ đồ mô tả nhánh hoàn thành bình thường. Các điều kiện lỗi và pause được giải thích riêng ở Câu 19 và 34. Service có thể xuất hiện nhiều lần theo danh sách trạm.


Trong timed mode, quỹ đạo có đoạn đứng yên để phục vụ tại trạm. `service_s` được biểu diễn theo phase time, nên thời gian mô phỏng thực hiện phục vụ có thể dài hơn khi phase giảm nhịp.

Hoàn thành toàn bộ nhiệm vụ cần phase đã qua cuối kế hoạch, vị trí dự đoán cách home dưới `arrival_tolerance_m` và tốc độ lệnh dưới `0,03 m/s`. Sau đó fleet gọi `finish()`, bỏ plan đã hoàn thành và trở về trạng thái sẵn sàng cho nhiệm vụ tiếp theo. Robot không có plan vẫn chiếm home trong bảng timed reservation.

Ở atomic mode, xác nhận về home còn gắn với điều kiện clearance và RELEASE bundle thành công. HTTP receipt có ý nghĩa tiếp nhận/áp dụng lệnh, còn hoàn thành được ghi bằng event và danh sách completed.

**Nguồn triển khai** gồm `ParallelFleet.tick()`, `FleetManager.finish()` và `FleetManager.clear_to_release()`. [Timed completion](../fleet/parallel_fleet.py) · [Atomic completion](../fleet/fleet_manager.py)

**Đi qua một vòng đời nhiệm vụ**

Task chờ nằm trong `TaskScheduler.queue`. Khi agent rảnh, `take(robot)` lấy task đầu tiên phù hợp robot. Sau assign, task thuộc agent và tuyến đi/về được tạo. Với timed, plan được tìm và grant được xác nhận trước khi thực hiện.

Trên đường, trạng thái có thể là NAVIGATING hoặc SERVICING tùy đoạn plan. Đến cuối, fleet kiểm đồng thời phase hết plan, khoảng cách home trong tolerance và tốc độ đủ nhỏ. Chỉ sau điều kiện này, `finish()` ghi thời gian, event TASK_COMPLETED, xóa task/token đang hoạt động và đặt IDLE.

Ví dụ còn cách home 0,05 m nhưng vẫn chạy 0,2 m/s thì chưa đạt điều kiện tốc độ hoàn thành timed. Ngược lại, đứng yên giữa tuyến cũng chưa đạt điều kiện phase/home. Trong atomic, còn phải theo nhánh RELEASE và clearance riêng.

**Phân tích từng bước bằng một tình huống cụ thể**

Timed plan đã hết phase, robot cách home 0,05 m, arrival_tolerance_m = 0,12 m.

1. Nếu tốc độ còn 0,20 m/s, điều kiện home đạt nhưng điều kiện vận tốc dưới 0,03 m/s chưa đạt.
2. Khi tốc độ xuống 0,02 m/s, phase >= plan.end và khoảng cách vẫn trong tolerance, nhánh timed gọi finish().
3. finish ghi TASK_COMPLETED, lưu assigned/completed time, xóa task/token đang hoạt động và trả agent về IDLE.
4. Timed bỏ plan hoàn tất để robot được xét như đang chiếm home. Atomic còn đi theo nhánh RELEASE với token và clearance.

**Dữ liệu cần đối chiếu** — Đối chiếu điều kiện ghép trong ParallelFleet.tick() với event và dòng tương ứng trong tasks.csv.

**Điều kiện của ví dụ** — Mốc kết thúc phục vụ tại A chỉ hoàn tất một đoạn service. Task còn yêu cầu hành trình trở về home.


### Câu 19. Nếu robot lệch đường thì xử lý thế nào?

**Minh họa — Tracking envelope và lỗi đã chốt**

![Luồng giải thích Câu 19, Nếu robot lệch đường thì xử lý thế nào?](images/defense_q19_flow.png)

**Ví dụ trọng tâm** — Sai số dự đoán 0,09 m vượt envelope demo 0,08 m. Evaluator còn kiểm riêng bằng truth.

Sai số nhỏ được hiệu chỉnh qua thành phần phản hồi của bộ bám. Trong timed mode, nếu khoảng cách giữa vị trí dự đoán và tham chiếu vượt `tracking_envelope_m`, fleet chốt `TRACKING_ENVELOPE` và đưa toàn đội vào FAULT. Lệnh vận tốc được giảm theo profile phanh lỗi, quyền reservation được giữ.

`demo` và `interactive` ghi đè tracking envelope thành `0,08 m`. Giá trị này tham gia cả dự trữ không gian khi lập lịch và giám sát khi chạy. Evaluator còn kiểm độc lập bằng truth, giúp phát hiện vi phạm thực tế dù vị trí ước lượng có sai số.

**Nguồn triển khai** gồm `ParallelFleet.tick()`, `ParallelFleet._fault()` và `ParallelFleet.reservation_valid()`. [Giám sát và fault](../fleet/parallel_fleet.py) · [Đánh giá độc lập](../tools/run_logger.py)

**Hai phép kiểm sai số có mục đích khác nhau**

Bộ điều khiển so predicted với reference để quyết định có tiếp tục điều khiển không. Evaluator so truth với reference tương ứng để ghi nhận sai lệch thực của mô phỏng. Nếu estimate có bias, hai sai số có thể khác nhau.

Khi vượt envelope, lần đầu `_fault()` lưu reason và đổi trạng thái toàn đội. Các lần gọi sau giữ lỗi đầu đã chốt. Lệnh phanh được tạo trong tick, còn reservation vẫn giữ. Việc kiểm tra lỗi phải bắt đầu từ timestamp và reason của FLEET_FAULT, sau đó đối chiếu age, uncertainty và tracking để xác định nguyên nhân.

**Phân tích từng bước bằng một tình huống cụ thể**

Reference ở (2; 0), predicted ở (2,09; 0), envelope interactive 0,08 m.

1. Sai số controller bằng 0,09 m, vượt 0,08 m nên timed fleet chốt TRACKING_ENVELOPE.
2. Nếu predicted ở (2,02; 0) thì controller thấy sai số 0,02 m và vẫn có thể bám bình thường.
3. Giả sử truth khi đó ở (2,10; 0), evaluator độc lập vẫn ghi vi phạm tracking vì sai số actual bằng 0,10 m.
4. Sự khác nhau giữa estimate và truth giúp giải thích vì sao cần cả giám sát điều khiển và đánh giá độc lập.

**Dữ liệu cần đối chiếu** — So FLEET_FAULT và reservation_violations với cùng timestamp/phase của reference.

**Điều kiện của ví dụ** — Truth của evaluator phục vụ phép kiểm. Nó không được hồi tiếp để tự sửa predicted trong noisy localization.


<a id="4-dinh-vi"></a>
## 4. Định vị và cảm biến

### Câu 20. Định vị L0/L1/L2/L3 lấy vị trí robot từ đâu?

**Minh họa — Đường đi của dữ liệu định vị**

![Luồng giải thích Câu 20, Định vị L0/L1/L2/L3 lấy vị trí robot từ đâu?](images/defense_q20_flow.png)

**Ví dụ trọng tâm** — L2 sinh range đến anchor rồi ước lượng XY. L0 chọn truth tường minh, còn yaw trong mô hình UWB hiện lấy từ simulator.

| Chế độ | Nguồn XY | Ý nghĩa |
| --- | --- | --- |
| L0 | Truth simulator được chọn tường minh | Mốc đối chiếu với định vị lý tưởng |
| L1 | XY truth cộng nhiễu Gaussian | Mô phỏng nhiễu trực tiếp tọa độ |
| L2 | Khoảng cách 3D đến anchors cộng nhiễu | Ước lượng XY bằng multilateration |
| L3 | Range có thêm bias/outlier theo cấu hình | Thí nghiệm suy giảm phép đo |

Trong UWB simulator, yaw được lấy từ simulator. Vì vậy chất lượng hướng thân cần được trình bày cùng giả thiết này. Định vị XY L2/L3 dùng ranges sinh từ truth rồi giải ước lượng. Truth lưu kèm mẫu có vai trò đối chiếu evaluator, trong khi navigation dùng nguồn localization được chọn.

**Nguồn triển khai** gồm `GroundTruth`, `UWBSimulator.update()` và `FleetManager.update_localization()`. [L0 và cấu trúc Pose](../localization/ground_truth.py) · [UWB](../localization/uwb_simulator.py) · [Chọn nguồn định vị](../fleet/fleet_manager.py)

**Theo dữ liệu từ simulator đến navigation**

1. Adapter đọc truth pose từ simulator.
2. Với L0, truth trở thành nguồn localization đã chọn tường minh.
3. Với L1, simulator phép đo cộng nhiễu vào XY. Với L2/L3, nó sinh range rồi giải XY.
4. Mẫu được giao theo delay, mang timestamp và uncertainty.
5. Fleet kiểm mẫu và sử dụng estimate/predicted để bám.
6. Logger dùng truth riêng để đánh giá sai số và va chạm.

Mẫu L2 có độ trễ 0,1 s không nhất thiết phản ánh vị trí tại tick hiện tại. Yaw vẫn đến từ simulator trong mô hình này. Khi nói “robot định vị bằng UWB”, cần nói rõ phần XY, chế độ thí nghiệm và giả thiết hướng thân.

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ minh họa truth XY = (1; 2) m, yaw = 0 và một mẫu L1 có nhiễu chọn (0,02; −0,03) m.

1. L0 trả XY (1; 2) vì truth được chọn tường minh làm localization.
2. L1 trả XY (1,02; 1,97) trong mẫu giả định này. Độ lớn nhiễu mẫu không tự bằng sigma của cấu hình.
3. L2 dùng truth để sinh ranges tới anchors, rồi giải XY từ các ranges nhiễu. L3 thêm cơ chế bias/outlier vào các ranges.
4. Mẫu được giao sau delay và mang timestamp. Yaw trong mọi UWB mode hiện lấy từ simulator.

**Dữ liệu cần đối chiếu** — Theo đường tạo measurement_pose trong UWBSimulator.update() rồi update_localization() của fleet.

**Điều kiện của ví dụ** — Vector nhiễu ở ví dụ được chọn để tính tay. Kết quả ngẫu nhiên thực cần seed và thứ tự gọi update.


### Câu 21. Tính vị trí từ khoảng cách UWB như thế nào?

**Minh họa — Giải vị trí UWB**

![Luồng giải thích Câu 21, Tính vị trí từ khoảng cách UWB như thế nào?](images/defense_q21_flow.png)

**Ví dụ trọng tâm** — Anchor XY (0,0),(4,0),(0,3) cùng độ cao tag và range √2,√10,√5 m cho vị trí (1,1) m.

**Công thức và hình minh họa** — [Mục 10, phần E](#10-suy-luan).

Với anchor thứ i tại `(xi, yi, zi)`, tag ở độ cao biết trước `h`, mô hình đo là

```text
di = sqrt((x−xi)² + (y−yi)² + (h−zi)²) + noise_i
```

`multilaterate()` trừ thành phần độ cao bình phương, lập hệ tuyến tính bằng cách lấy hiệu phương trình với anchor đầu tiên, rồi giải least squares để có XY khởi tạo. Tiếp theo thực hiện năm lần cập nhật Gauss–Newton dựa trên residual khoảng cách 3D.

Hàm khởi tạo yêu cầu ít nhất ba anchor hữu hạn và hình học XY có rank hai. Kho hiện có bốn anchor. Uncertainty kết hợp mức nhiễu cấu hình, hình học Jacobian và residual. Đây là đại lượng giám sát theo mô hình, cần thực nghiệm bổ sung để diễn giải thành xác suất bao phủ ngoài thực tế.

**Nguồn triển khai** gồm `UWBSimulator.__init__()` và `UWBSimulator.multilaterate()`. [Giải multilateration](../localization/uwb_simulator.py) · [Anchor kho](../config/warehouse.json)

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ ba anchor XY (0;0), (4;0), (0;3), cùng độ cao tag, ranges sqrt(2), sqrt(10), sqrt(5) m.

1. Viết ba phương trình bình phương khoảng cách. Trừ phương trình anchor đầu khỏi phương trình thứ hai để khử x² + y².
2. Hệ thu được 8x = 8 và 6y = 6, cho nghiệm x = 1 m, y = 1 m.
3. Thế lại ba khoảng cách thu sqrt(2), sqrt(10), sqrt(5), nên residual bằng 0 trong số học lý tưởng.
4. Khi anchor và tag khác độ cao, code khử thêm (z_i − h)² trước khởi tạo tuyến tính rồi tinh chỉnh bằng range 3D.

**Dữ liệu cần đối chiếu** — Chạy multilaterate() với bộ anchor tổng hợp này và kiểm XY gần (1;1).

**Điều kiện của ví dụ** — Đây là hình học tổng hợp để giải tay. Anchor kho thực có tọa độ và độ cao riêng trong warehouse.json.


### Câu 22. Khi phép đo đến trễ, mất mẫu hoặc uncertainty cao thì sao?

**Minh họa — Xử lý phép đo trễ**

![Luồng giải thích Câu 22, Khi phép đo đến trễ, mất mẫu hoặc uncertainty cao thì sao?](images/defense_q22_flow.png)

**Ví dụ trọng tâm** — Tuổi mẫu 0,1 s và vận tốc 0,5 m/s cho phần bù vị trí 0,05 m nếu giả sử vận tốc gần hằng. Vi phạm chính sách dữ liệu có thể chốt fault.

**Công thức và hình minh họa** — [Mục 10, phần F](#10-suy-luan).

Mẫu mang thời điểm đo `measured_s` và thời điểm nhận `received_s`. UWB simulator xếp mẫu vào heap theo thời điểm giao để tạo độ trễ. Dropout khiến lần đo đó không sinh mẫu mới, nên mẫu cuối có thể trở nên cũ.

Timed fleet dự đoán XY từ vận tốc lệnh. Khi có mẫu mới hợp lệ, nó bù tuổi mẫu bằng vận tốc và blend với dự đoán. Gain L2/L3 hiện là `0,2`. Luồng này sử dụng lệnh và phép đo đã chọn để ước lượng vị trí.

`_localize()` chốt các lỗi dữ liệu không hợp lệ, quá tuổi hoặc uncertainty vượt giới hạn theo điều kiện triển khai. Resume giữ nguyên lỗi đã chốt. Tuổi mẫu và watchdog được tính theo simulation time.

**Nguồn triển khai** gồm `UWBSimulator.update()`, `ParallelFleet._localize()` và validation đầu vào localization. [Sinh/giao mẫu](../localization/uwb_simulator.py) · [Observer và fault](../fleet/parallel_fleet.py) · [Validation](../localization/validation.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Tại now = 10,1 s, mẫu đo lúc 10,0 s cho x = 1,0 m, vx = 0,5 m/s.

1. Tuổi mẫu bằng 0,1 s. Bù trễ vận tốc gần hằng cho measured_current = 1,0 + 0,5 × 0,1 = 1,05 m.
2. Giả sử predicted trước blend tại now là 1,02 m. Với gain L2 = 0,2, predicted mới bằng 1,02 + 0,2 × (1,05 − 1,02) = 1,026 m.
3. seen lưu measured_s để cùng một mẫu được giữ qua nhiều tick không bị blend lặp như mẫu mới.
4. Nếu không có mẫu mới đến now = 10,7 s thì age = 0,7 s, lớn hơn localization_timeout_s = 0,65 s và timed có thể chốt lỗi stale theo điều kiện code.

**Dữ liệu cần đối chiếu** — Đọc measured_s, received_s, validity, uncertainty và predicted trước khi giải thích một lỗi định vị.

**Điều kiện của ví dụ** — Bù theo vx hiện tại là xấp xỉ. Chuyển động thay đổi vận tốc trong thời gian trễ tạo sai số cần giám sát.


### Câu 23. RMSE định vị khác sai số bám quỹ đạo như thế nào?

**Minh họa — Hai phép đo sai số**

![Luồng giải thích Câu 23, RMSE định vị khác sai số bám quỹ đạo như thế nào?](images/defense_q23_flow.png)

**Ví dụ trọng tâm** — Hai sai số khoảng cách 0,03 m và 0,04 m cho RMSE≈0,0354 m. Sai số tracking lại so vị trí với reference tại phase tương ứng.

**Công thức và hình minh họa** — [Mục 10, phần F](#10-suy-luan).

RMSE định vị so XY ước lượng với truth tại thời điểm phép đo. Với N mẫu hợp lệ, biểu thức là căn bậc hai của trung bình bình phương sai số khoảng cách XY. Logger căn chỉnh theo thời điểm đo và tránh đếm lặp một mẫu qua nhiều tick.

Sai số bám so vị trí robot với vị trí tham chiếu quỹ đạo tại phase tương ứng. Một robot có định vị chính xác vẫn có thể bám kém vì điều khiển, giới hạn chuyển động hoặc lịch không phù hợp. Ngược lại, estimate gần tham chiếu vẫn có thể che sai lệch thật, nên evaluator dùng truth để kiểm tracking độc lập.

**Nguồn triển khai** gồm `RunLogger.observe()` và `ParallelFleet.reservation_valid()`. [RMSE và metric](../tools/run_logger.py) · [Tracking evaluator](../fleet/parallel_fleet.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Hai mẫu có độ lớn sai số XY so truth cùng lúc đo lần lượt 0,03 m và 0,04 m.

1. Bình phương hai sai số cho 0,0009 và 0,0016 m². Trung bình bằng 0,00125 m².
2. Căn bậc hai cho RMSE ≈ 0,035355 m, tương ứng khoảng 3,54 cm.
3. Nếu cùng một mẫu còn được hiển thị qua nhiều tick, logger dùng robot_id và measured_s để tránh đếm lặp nó.
4. Tracking lại so vị trí với reference đúng phase. Reference 2,0 m và actual 2,1 m cho sai số bám 0,1 m bất kể RMSE trung bình nói trên.

**Dữ liệu cần đối chiếu** — So localization_rmse_m với tracking envelope như hai phép đo có mốc tham chiếu và cách tổng hợp riêng.

**Điều kiện của ví dụ** — RMSE nhỏ chưa bảo đảm mọi mẫu nhỏ. Cần xem ngoại lệ, age, validity và các violation của run.


### Câu 24. Robot cảm nhận vật cản bằng gì? Có tự tìm đường vòng không?

**Minh họa — Từ sensing đến phản ứng**

![Luồng giải thích Câu 24, Robot cảm nhận vật cản bằng gì? Có tự tìm đường vòng không?](images/defense_q24_flow.png)

**Ví dụ trọng tâm** — Vật cản xuất hiện làm gap giảm. Robot chờ rồi đi tiếp khi vật cản mất là hành vi phản ứng cục bộ. Route mới cần được xác nhận riêng trong log.

Adapter kết hợp dữ liệu proximity trong scene với phép tính hình học theo hướng chuyển động để có local gap. Truth được dùng ở lớp phát sinh cảm biến hình học. Fleet nhận kết quả đo qua giao diện sensing.

Trong baseline atomic, vật cản khai báo trong scenario có thể đóng tài nguyên/cạnh liên quan đối với yêu cầu mới. Robot đã chạy được local safety dừng và có thể tiếp tục khi vật cản được bỏ. Trong timed mode, gap nhỏ giới hạn nhịp chung qua ACC. Hiện tượng robot dừng chờ cần được giải thích theo các cơ chế này. Khả năng tự tìm đường vòng tổng quát quanh mọi vật cản động cần kiểm tra bằng yêu cầu và kịch bản riêng.

**Nguồn triển khai** gồm `CoppeliaSimAdapter.sensing()`, `FleetManager.tick()`, `ParallelFleet.tick()` và `SafetyController`. [Sensing](../adapters/coppeliasim_adapter.py) · [Atomic](../fleet/fleet_manager.py) · [Timed](../fleet/parallel_fleet.py) · [Local safety](../robot/safety_controller.py)

**Phân biệt phát hiện, phản ứng và lập lại kế hoạch**

Sensing trả khoảng cách cục bộ theo hướng lệnh. Bộ điều khiển dùng khoảng cách đó để giảm tốc hoặc dừng. Việc tìm một tuyến khác cần dữ liệu graph cập nhật và bước routing/scheduling phù hợp. Ba việc này có đầu vào và đầu ra riêng.

Ví dụ một vật cản xuất hiện giữa hành lang sau khi robot đã có plan. Local gap giảm, timed ACC giảm scale chung. Khi vật cản được bỏ và các điều kiện vẫn hợp lệ, phase có thể tiến lại. Quan sát robot chờ rồi đi tiếp chứng minh phản ứng với gap trong kịch bản đó. Muốn chứng minh tự tìm đường vòng, cần log thể hiện route đổi và thí nghiệm có tuyến thay thế.

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ hình học phẳng có robot tại (1;0), r = 0,4 m và obstacle trụ tại (3;0), radius = 0,35 m.

1. Khoảng cách tâm bằng 2 m. Khoảng hở hai circle theo trục nối tâm là 2 − 0,4 − 0,35 = 1,25 m.
2. Adapter sinh local gap theo hướng chuyển động, với bước quét hình học và cảm biến proximity có hướng phù hợp.
3. Khi gap giảm, timed ACC hạ desired scale. Atomic safety có thể đưa lệnh về zero, còn vật cản khai báo đóng tài nguyên đối với yêu cầu mới.
4. Quan sát route trong TASK_ASSIGN và plan trong TIMED_GRANT để biết tuyến có thay đổi hay chỉ chờ.

**Dữ liệu cần đối chiếu** — Xem obstacle.radius_m, pose, hướng sensing và các event OBSTACLE_ON/OFF của cùng scenario.

**Điều kiện của ví dụ** — 1,25 m là phép tính circle lý tưởng. Giá trị local gap còn phụ thuộc hướng, bước quét và cảm biến native.


<a id="5-dieu-phoi"></a>
## 5. Điều phối đội robot

### Câu 25. Hai robot cùng đến giao lộ thì ai được đi trước?

Ví dụ đầy đủ về hai robot cùng tới Pickup_A, với bản đồ tuyến, lịch trước và sau khi dời departure, nằm ở [Mục 11](#11-hai-robot-cung-den-tram).

**Minh họa — Hai cách xử lý giao lộ**

![Luồng giải thích Câu 25, Hai robot cùng đến giao lộ thì ai được đi trước?](images/defense_q25_flow.png)

**Ví dụ trọng tâm** — A và B cùng cần X1. Atomic cho một bundle giữ X1, timed có thể đặt hai lần đi qua ở hai khoảng phase phù hợp. Hai nhánh thể hiện hai cơ chế điều phối riêng.

Câu trả lời phụ thuộc mode. Atomic cấp quyền cho bundle tài nguyên theo ưu tiên yêu cầu cũ trên những tài nguyên giao nhau. Timed đặt lịch quỹ đạo theo các kế hoạch đã commit và tìm thời điểm xuất phát đủ khoảng cách.

Do đó một robot đi trước có thể do thời điểm yêu cầu, thứ tự cấp plan hoặc mức xung đột của tuyến. Dashboard hiển thị X1/X2 là thông tin quan sát. Trong timed mode, bảng trajectory reservation là thành phần quyết định lịch di chuyển.

**Nguồn triển khai** gồm `TrafficManager.update()`, `ParallelFleet._assign()` và `TimedReservations.search()`. [Phân xử atomic](../fleet/traffic_manager.py) · [Phân công timed](../fleet/parallel_fleet.py) · [Tìm lịch](../planning/timed_trajectory.py)

**Ví dụ phân xử theo từng mode**

Atomic có A xin bundle {X1,E1}, B xin {X1,E2}. Nếu yêu cầu A được nhận trước và đủ điều kiện, A nhận toàn bundle. B phải chờ vì X1 đã có owner. Yêu cầu C dùng {X2,E3} độc lập vẫn có thể được cấp.

Timed có plan A đi qua vùng chung tại một khoảng phase. Search của B thử departure đầu tiên, tính khoảng cách với plan A trên toàn lịch và dời departure nếu xung đột. Hai robot có thể dùng cùng đoạn đường ở các thời điểm phù hợp.

Trong code timed, `_assign()` duyệt agents và commit plan theo trình tự triển khai. Để giải thích một lần chạy cụ thể, đọc TIMED_GRANT và các start/end phase thay vì suy ra ưu tiên từ khoảng cách nhìn trên hình.

**Phân tích từng bước bằng một tình huống cụ thể**

Dùng hai robot tới Pickup_A ở Mục 11, cùng yêu cầu departure tại phase 0,5 s.

1. Khi service_s = 1, robot 01 phục vụ 5,291–6,291, robot 02 phục vụ 23,253–24,253 s phase.
2. Hai plan được chấp nhận với cùng departure 0,5 vì kiểm tra toàn hành trình đủ khoảng cách.
3. Khi service_s = 20, departure ban đầu làm hai lần phục vụ chồng nhau. Robot 02 được dịch tới departure 7,0.
4. Robot 02 vẫn khởi hành trong lúc robot 01 ở A, rồi tới A khi robot 01 đã rời đủ xa.

**Dữ liệu cần đối chiếu** — Đối chiếu hình bản đồ và biểu đồ lịch Mục 11, cùng thứ tự commit plan.

**Điều kiện của ví dụ** — Các số là kế hoạch offline của đúng hai robot và cấu hình đã nêu. Robot thứ ba hoặc submit khác thời điểm có thể đổi lịch.


### Câu 26. Atomic reservation giữ và giải phóng tài nguyên thế nào?

**Minh họa — Điều kiện release atomic**

![Luồng giải thích Câu 26, Atomic reservation giữ và giải phóng tài nguyên thế nào?](images/defense_q26_flow.png)

**Ví dụ trọng tâm** — A đang giữ token A:2. RELEASE cũ A:1 không khớp nên không giải phóng bundle hiện tại.

Robot xin một bundle cho cả hành trình qua các trạm và trở về. Bundle bao gồm node, edge, station và zone liên quan. Edge chuẩn hóa hai đầu giúp hai chiều dùng chung tài nguyên loại trừ.

`ReservationTable.acquire()` chỉ cấp khi toàn bundle khả dụng. Token đánh dấu thế hệ quyền sở hữu. `release()` yêu cầu robot sở hữu, token đúng và `clear=True`, đồng thời bảo vệ trạng thái bị block. Điều kiện clearance do fleet xác nhận từ pose mới/hợp lệ và footprint đã về vùng cho phép. Qua khỏi giao lộ có thể đổi trạng thái hiển thị zone nhưng bundle tiếp tục được giữ đến khi kết thúc hành trình.

Nếu heartbeat timeout, quyền được chuyển BLOCKED và giữ lại. Cách giữ toàn bundle giảm khả năng chạy song song khi các tuyến có nhiều tài nguyên giao nhau.

**Nguồn triển khai** gồm `ReservationTable.acquire()/release()/block()`, `TrafficManager.release()` và `FleetManager.clear_to_release()`. [Bảng quyền](../fleet/reservation_table.py) · [Traffic manager](../fleet/traffic_manager.py) · [Clearance](../fleet/fleet_manager.py)

**Vì sao token cần thiết?**

Giả sử robot A từng giữ bundle với token A:1 rồi đã release. Sau đó A nhận bundle mới với token A:2. Một bản sao RELEASE cũ A:1 đến muộn. Nếu chỉ kiểm robot ID, thông điệp cũ có thể làm mất quyền mới. `release()` hiện so cả owner và token, nên bản sao A:1 không khớp bundle A:2.

Quy trình release gồm xác định các tài nguyên khớp owner/token, kiểm có tài nguyên khớp, clearance được xác nhận và không có trạng thái BLOCKED, rồi mới xóa các mục. Gọi lặp release sau khi đã xóa trả False vì không còn tập khớp.

All-or-nothing acquire kiểm toàn bộ tài nguyên trước khi ghi quyền. Khi một tài nguyên bận, robot không nhận phần còn lại của bundle, nhờ đó tránh giữ một phần trong lúc chờ phần khác.

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ atomic, AMR_01 đang giữ bundle với token AMR_01:2.

1. RELEASE mang token AMR_01:1 tìm không thấy tập quyền hiện hành khớp owner/token nên trả False.
2. RELEASE đúng token nhưng clear=False cũng trả False và giữ nguyên quyền.
3. Khi token đúng, clear=True và không có tài nguyên BLOCKED trong bundle, release xóa quyền và trả True.
4. Gọi lại cùng RELEASE sau khi đã xóa trả False vì không còn tài nguyên khớp.

**Dữ liệu cần đối chiếu** — Chụp bảng resources trước/sau từng lời gọi để thấy stale message không làm mất quyền mới.

**Điều kiện của ví dụ** — clear do fleet tính từ localization và trạng thái hành trình. HTTP client không tự xác nhận clearance bằng một cờ tùy ý.


### Câu 27. Timed reservation kiểm tra xung đột thế nào, kể cả giữa hai mẫu?

![Hình 4. Hai robot giao nhau giữa hai mẫu](images/between_sample_conflict.png)

**Hình 4. Hai robot giao nhau giữa hai mẫu.** Theo robot A màu xanh lam từ trái sang phải và robot B xanh lá theo chiều ngược lại. Hai mẫu đầu/cuối có khoảng cách tâm 1 m, nhưng khoảng giữa đạt 0. Ví dụ tổng hợp dùng để giải thích swept_minimum.

**Công thức và hình minh họa** — [Mục 10, phần G](#10-suy-luan).

Mỗi robot có quỹ đạo vòng về home trên phase clock chung. `search()` thử các thời điểm xuất phát cách nhau theo `departure_slot_s`, đối chiếu với plan đã có và home của robot đang đỗ.

Quỹ đạo được lấy mẫu trên lưới thời gian chung. `swept_minimum()` tìm khoảng cách nhỏ nhất trên từng đoạn chuyển động tương đối giữa hai mẫu. Điều này phát hiện trường hợp hai robot đổi phía cho nhau trong khoảng mẫu dù khoảng cách ở hai đầu vẫn lớn. Thuật toán còn thêm tracking envelope và phần bù sai số dây cung.

Đây là kiểm tra swept-disc với xấp xỉ đoạn giữa mẫu và phần bù theo mô hình. Giá trị cấu hình và giả thiết bám là một phần của điều kiện sử dụng kết quả. Plan mới được commit trên simulation thread và search cũ được khởi động lại khi tập plan thay đổi.

**Nguồn triển khai** gồm `swept_minimum()`, `TimedReservations.search()/commit()` và `ParallelFleet._assign()`. [Kiểm tra xung đột](../planning/timed_trajectory.py) · [Commit theo tick](../fleet/parallel_fleet.py) · [Test giữa mẫu](../tests/test_parallel.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Hai mẫu đầu có A = (−0,5;0), B = (0,5;0). Hai mẫu cuối đổi vị trí cho nhau.

1. Khoảng cách ở cả đầu và cuối khoảng đều bằng 1 m. Vị trí tương đối ban đầu r0 = (−1;0).
2. Thay đổi tương đối delta_r = (2;0), nên lambda* = −(−1 × 2)/4 = 0,5.
3. Tại lambda = 0,5, r0 + lambda × delta_r = (0;0), khoảng cách nhỏ nhất bằng 0 và ứng viên bị loại.
4. Ví dụ chỉ ra vì sao kiểm riêng đầu/cuối khoảng có thể bỏ sót một lần giao nhau.

**Dữ liệu cần đối chiếu** — Chạy swept_minimum() với hai mảng hai điểm trên, rồi so với khoảng cách ở endpoints.

**Điều kiện của ví dụ** — Quỹ đạo thật là bậc năm. Implementation dùng các đoạn nội suy và thêm chord_error theo giả thiết gia tốc.


### Câu 28. Nếu một robot chạy chậm, vì sao cả đội có thể chậm theo?

**Minh họa — Scale chung của đội**

![Luồng giải thích Câu 28, Nếu một robot chạy chậm, vì sao cả đội có thể chậm theo?](images/defense_q28_flow.png)

**Ví dụ trọng tâm** — Scale=0,5 giữ trong 4 s simulation làm phase tiến 2 s. Mọi plan cùng dùng phase này.

**Công thức và hình minh họa** — [Mục 10, phần H](#10-suy-luan).

Các trajectory timed dùng chung phase time `τ`. Hệ số scale `ρ` xác định tốc độ tiến triển của đồng hồ này.

```text
dτ / dt_sim = ρ
τ_next = τ + ρ × dt_sim
0 ≤ ρ ≤ 1
```

Fleet lấy giới hạn từ các điều kiện ACC, cấp quyền, planning, pause và tình trạng cảm biến để điều chỉnh scale chung. Khi các robot cùng chậm theo một phase clock, thứ tự tương đối trên lịch tham chiếu được giữ. Sai số bám và các tình huống lỗi vẫn cần giám sát riêng.

Ba đồng hồ cần phân biệt là simulation time cho sensing/watchdog, phase time cho lịch tham chiếu và wall-clock cho thời gian chạy trên máy. `--realtime` điều tiết nhịp theo thời gian thực. Nó không bảo đảm tính toán đáp ứng hạn thời gian cứng.

**Nguồn triển khai** gồm `ParallelFleet.tick()`, `ParallelFleet.set_paused()` và vòng lặp runner. [Phase clock](../fleet/parallel_fleet.py) · [Realtime runner](../main.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Scale chung rho = 0,5 giữ trong 4 s simulation.

1. Với dt = 0,05 s, mỗi tick phase tiến 0,025 s. Sau 80 tick, phase tiến tổng cộng 2 s.
2. Mọi robot lấy reference tại cùng phase này, nên quan hệ giữa các plan cùng thay đổi theo tiến độ chung.
3. Nếu bắt đầu giảm rho từ 0,6 với slew 0,15/s, mô hình liên tục cần 4 s để về 0.
4. Diện tích dưới đường rho giảm tuyến tính là 0,6 × 4/2 = 1,2 s phase. Euler theo tick cho số gần giá trị liên tục này.

**Dữ liệu cần đối chiếu** — Đọc time_s, phase_s và time_scale cùng một snapshot để phân biệt ba đại lượng.

**Điều kiện của ví dụ** — Phase đứng không đồng nghĩa simulation time đứng. Timestamp cảm biến và watchdog tiếp tục theo simulation.


### Câu 29. Hệ thống xử lý deadlock và starvation thế nào?

**Minh họa — Chu trình chờ trong ví dụ deadlock**

![Luồng giải thích Câu 29, Hệ thống xử lý deadlock và starvation thế nào?](images/defense_q29_flow.png)

**Ví dụ trọng tâm** — Ví dụ tạo chu trình A→B→A. Atomic acquire toàn bundle trước khi chạy giúp tránh giữ một phần rồi chờ phần còn lại.

Atomic acquisition toàn bundle giúp phòng ngừa tình huống robot giữ một phần tài nguyên rồi chờ phần còn lại. FIFO ưu tiên yêu cầu cũ trên tập tài nguyên giao nhau. Retry giữ timestamp ban đầu để yêu cầu không mất lượt. Module `wait_cycles()` còn phát hiện chu trình wait-for phục vụ chẩn đoán.

Bảo đảm tiến triển phụ thuộc tài nguyên có thể được giải phóng và đường đi khả thi. Tài nguyên BLOCKED do lỗi có thể giữ hệ thống chờ đến khi kiểm tra và khởi động lại. Timed mode dùng tìm lịch ưu tiên trong horizon hữu hạn, có thể vào `PLANNING_WAIT` khi chưa tìm được lịch phù hợp. Kết quả FIFO của baseline chỉ áp dụng cho cơ chế atomic tương ứng.

**Nguồn triển khai và kiểm thử** gồm `TrafficManager.update()`, `wait_cycles()`, `test_fifo_no_starvation()` và `test_deadlock_detection_and_atomic_prevention()`. [FIFO](../fleet/traffic_manager.py) · [Cycle detection](../planning/conflict_detector.py) · [Test atomic](../tests/test_core.py) · [Planning wait](../fleet/parallel_fleet.py)

**Ví dụ deadlock và starvation**

Deadlock xuất hiện khi A giữ X chờ Y, còn B giữ Y chờ X. Đồ thị chờ có cạnh A→B và B→A, tạo chu trình. Atomic bundle phòng tình huống này bằng yêu cầu lấy X và Y cùng một lần trước khi đi.

Starvation là một yêu cầu liên tục mất lượt dù hệ thống khác vẫn tiến. FIFO giữ ưu tiên yêu cầu cũ trên tài nguyên giao nhau. Trong `TrafficManager.update()`, tập `earlier_resources` giữ những tài nguyên mà yêu cầu cũ đang chờ để yêu cầu mới giao nhau không vượt lên.

Nếu owner bị BLOCKED và không thể release, FIFO vẫn không thể tạo tài nguyên rảnh. Phân biệt chờ do chính sách thứ tự với chờ do lỗi tài nguyên khi đọc event WAIT, HEARTBEAT_TIMEOUT và trạng thái BLOCKED.

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ deadlock có A giữ X chờ Y, B giữ Y chờ X.

1. Đồ thị wait-for có A → B vì Y do B giữ và B → A vì X do A giữ. Hai cạnh tạo chu trình.
2. Atomic bundle yêu cầu lấy toàn bộ X và Y trước khi đi, nên yêu cầu thất bại không giữ riêng một phần.
3. Với FIFO, yêu cầu cũ có tài nguyên giao nhau giữ ưu tiên qua các lần retry bằng timestamp ban đầu.
4. Nếu owner chuyển BLOCKED do lỗi, tài nguyên vẫn được giữ và các yêu cầu sau có thể phải chờ đến khi xử lý lỗi.

**Dữ liệu cần đối chiếu** — Dùng wait_cycles() cho chu trình tổng hợp và theo dõi tài nguyên do acquire thất bại có được ghi một phần hay không.

**Điều kiện của ví dụ** — Phòng deadlock do cấp một phần và chẩn đoán cycle chưa chứng minh robot thực hiện maneuver phục hồi trên scene.


### Câu 30. Gói cấp quyền đến muộn, trùng hoặc heartbeat mất thì sao?

**Minh họa — Kiểm thông điệp cấp quyền timed**

![Luồng giải thích Câu 30, Gói cấp quyền đến muộn, trùng hoặc heartbeat mất thì sao?](images/defense_q30_flow.png)

**Ví dụ trọng tâm** — Grant T1 đến lúc robot đang thực hiện T2 bị bỏ qua. Heartbeat cũ cũng không làm lùi last_heartbeat vì code lấy max.

Atomic dùng request ID và token để gắn thông điệp với đúng nhiệm vụ và thế hệ quyền. RELEASE cũ hoặc trùng bị từ chối. Timed chỉ nhận `TRAJECTORY_GRANT` khớp task ID và token hiện tại, retry grant khoảng 0,2 giây mô phỏng và giảm phase trước điểm xuất phát nếu chưa sẵn sàng.

Heartbeat sử dụng timestamp mô phỏng. Timed nhận heartbeat bằng phép lấy max để gói cũ không làm lùi thời điểm liên lạc cuối. Khi quá timeout, atomic giữ quyền ở BLOCKED, timed chốt lỗi toàn đội và giữ reservation. Chính sách này tránh cấp lại không gian trong khi vị trí/trạng thái robot chưa được xác nhận.

**Nguồn triển khai** gồm `FleetManager.handle_messages()`, `TrafficManager.update()` và `ParallelFleet._messages()/tick()`. [Atomic messages](../fleet/fleet_manager.py) · [Heartbeat atomic](../fleet/traffic_manager.py) · [Timed messages](../fleet/parallel_fleet.py)

**Dòng thời gian ví dụ cho thông điệp đến muộn**

Giả sử task T1 đã kết thúc và robot đang nhận T2. Một TRAJECTORY_GRANT của T1 đến sau. `_messages()` chỉ đánh dấu ready nếu task ID và token đều khớp task hiện tại. Vì T1 khác T2, grant này không làm T2 khởi hành.

Với heartbeat, nếu đã ghi thời điểm 10,0 s rồi nhận gói cũ 9,7 s, phép max giữ 10,0 s. Tuổi liên lạc tại now=10,4 s là 0,4 s. Đồng hồ ở cả hai vế là simulation time.

Grant retry làm tăng khả năng giao thành công khi có loss nhưng không tự tạo bảo đảm giao trong thời hạn với mọi cấu hình loss. Điều kiện readiness và timeout/fault quyết định phản ứng nếu liên lạc tiếp tục thiếu.

**Phân tích từng bước bằng một tình huống cụ thể**

Task hiện tại là T2 và token AMR_01:T2. Một TRAJECTORY_GRANT cho T1 đến muộn.

1. So task_id trước, T1 khác T2 nên grant cũ không thêm robot vào ready.
2. Ngay cả task ID trùng, token còn phải khớp token hiện tại và token hiện tại phải khác None.
3. Heartbeat có timestamp 9,7 s đến sau khi đã ghi 10,0 s thì last_heartbeat vẫn là 10,0 nhờ phép max.
4. Tại now = 10,8 s, tuổi heartbeat là 0,8 s, vượt timeout cơ sở 0,7 s và timed chốt lỗi nếu điều kiện kiểm được thực thi.

**Dữ liệu cần đối chiếu** — Đọc task, token, ready, last_heartbeat và reason lỗi tại tick tương ứng.

**Điều kiện của ví dụ** — Grant được retry theo simulation time. Loss tùy ý chưa cho bảo đảm mọi grant sẽ đến trong hạn.


<a id="6-tai-trong"></a>
## 6. Tải trọng, khoảng cách và dừng

### Câu 31. Tải trọng làm thay đổi chuyển động như thế nào?

**Minh họa — Từ payload đến profile**

![Luồng giải thích Câu 31, Tải trọng làm thay đổi chuyển động như thế nào?](images/defense_q31_flow.png)

**Ví dụ trọng tâm** — m=1250 kg, F_drive=800 N cho 0,64 m/s². F_brake=700 N cho 0,56 m/s² trước các cận còn lại.

**Công thức và hình minh họa** — [Mục 10, phần B](#10-suy-luan).

`motion_profile.limits()` tính tổng khối lượng từ khối lượng rỗng và payload. Giới hạn gia tốc dựa trên cấu hình, lực kéo chia khối lượng và giới hạn ma sát. Phanh thường và phanh lỗi có tham số lực/giảm tốc riêng.

```text
m = m_empty + payload
acceleration = min(a_config, F_drive / m, μg)
brake = min(b_service, F_brake / m, μg)
```

Ví dụ với payload `1000 kg`, khối lượng rỗng `250 kg`, tổng khối lượng là `1250 kg`. `800/1250 = 0,64 m/s²` cho lực kéo và `700/1250 = 0,56 m/s²` cho phanh thường, trước khi đối chiếu các giới hạn còn lại.

Trong demo, trần không tải được ghi đè thành `2 m/s`, có tải chịu thêm trần `1,5 m/s`. Payload được áp dụng cho cả nhiệm vụ đến khi về home. Các tham số lực là giả thiết mô phỏng và giới hạn được áp dụng ở phần mềm điều khiển.

**Nguồn triển khai** gồm `limits()` và `ParallelFleet._assign()`. [Profile tải](../robot/motion_profile.py) · [Cấu hình cơ sở](../config/robots.json) · [Ghi đè demo](../config/scenarios/demo.json) · [Áp dụng profile](../fleet/parallel_fleet.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Dùng motion config hiện tại, max_speed override 2 m/s và payload 0, 1000, 1500 kg.

1. Payload 0 cho mass 250 kg, acceleration 0,8 m/s², service brake 0,6 m/s² và emergency brake 1,0 m/s².
2. Payload 1000 cho mass 1250 kg. Các cận tương ứng là 0,64, 0,56 và 0,96 m/s².
3. Payload 1500 cho mass 1750 kg. Các cận tương ứng xấp xỉ 0,4571, 0,4 và 0,6857 m/s².
4. Speed cap không tải là 2,0 m/s trong ví dụ, có tải là min(2,0;1,5) = 1,5 m/s.

**Dữ liệu cần đối chiếu** — Gọi limits(config, payload) sau khi áp dụng scenario overrides, rồi so các cận với lực/mass và friction cap.

**Điều kiện của ví dụ** — Payload trong mô hình đổi profile nhưng footprint vẫn lấy từ cấu hình robot. Chưa có số đo lực/phanh xe thật trong ví dụ.


### Câu 32. Khoảng cách an toàn được tính thế nào? Gap khác D safety ra sao?

![D safety gồm phản ứng, phanh và margin](images/safety_distance.png)

**Đọc hình** — Gap là khoảng trống đang có. D safety là tổng ba đoạn cần dự trữ theo mô hình. Ví dụ dùng giảm tốc coordination của timed ACC.

**Công thức và hình minh họa** — [Mục 10, phần B](#10-suy-luan).

Gap là khoảng trống đang có theo hướng chuyển động, sau các xử lý hình học và độ bảo thủ. D safety là khoảng trống cần theo mô hình dừng.

```text
D = M + v × T_reaction + v² / (2b)
```

`M` có đơn vị m, `v` là m/s, `T_reaction` là s và `b` là độ lớn giảm tốc dương theo m/s². Công thức giả thiết vật cản đứng yên, chuyển động trong thời gian phản ứng rồi giảm tốc đều. ACC tăng margin bằng uncertainty và có thể giảm gap theo tuổi phép đo peer.

Để giải thích số trên dashboard, phải truy đúng `b` được truyền ở call site. Timed coordination hiện truyền `coordination_deceleration_mps2`, mặc định `0,12 m/s²`, vào ACC. Vì vậy D hiển thị có thể lớn hơn phép tính dùng phanh tải ở Câu 31.

Ví dụ minh họa `v=1 m/s`, `T=0,25 s`, `M=0,10 m`, `b=0,12 m/s²` cho `D≈4,517 m`.

**Nguồn triển khai** gồm `stopping_distance()`, `AdaptiveCruise.evaluate()` và call site trong `ParallelFleet.tick()`. [Công thức dừng](../robot/motion_profile.py) · [ACC](../robot/adaptive_cruise.py) · [Giảm tốc coordination](../fleet/parallel_fleet.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ timed ACC có v = 1 m/s, reaction 0,25 s, margin 0,10 m và b = 0,12 m/s².

1. Phản ứng tiêu thụ v × T = 0,25 m. Thành phần phanh là v²/(2b) = 4,1667 m.
2. Cộng margin cho D safety ≈ 0,10 + 0,25 + 4,1667 = 4,5167 m.
3. Nếu gap đang có là 2 m, gap nhỏ hơn D safety cho vận tốc 1 m/s nên cần hạ giới hạn chuyển động theo mô hình.
4. Giữ các thông số khác nhưng v = 0,5 cho D ≈ 0,10 + 0,125 + 1,0417 = 1,2667 m.

**Dữ liệu cần đối chiếu** — Phải lấy b từ call site ACC, trong timed đang là coordination_deceleration_mps2.

**Điều kiện của ví dụ** — Margin 0,10 là giá trị chọn cho ví dụ. Margin runtime còn xét cấu hình và uncertainty của robot.


### Câu 33. Gap giảm thì robot tự giảm tốc như thế nào?

**Minh họa — Từ gap đến nhịp điều phối**

![Luồng giải thích Câu 33, Gap giảm thì robot tự giảm tốc như thế nào?](images/defense_q33_flow.png)

**Ví dụ trọng tâm** — Gap=2 m, M=0,1 m, T=0,25 s, b=0,12 m/s² cho v_safe≈0,646 m/s. Reference 1 m/s cho cận scale khoảng 0,646 trước slew.

**Công thức và hình minh họa** — [Mục 10, phần B](#10-suy-luan).

`safe_speed()` đảo công thức khoảng cách dừng để tìm vận tốc cho phép.

```text
v_safe = max(0, sqrt((bT)² + 2b × max(0, gap − M)) − bT)
```

`AdaptiveCruise.evaluate()` kết hợp local gap với robot phía trước nằm trong hành lang chuyển động. Nó xét uncertainty, tuổi phép đo và giới hạn time headway khi có leader. Timed fleet chuyển vận tốc cho phép thành giới hạn scale chung, sau đó giảm/tăng scale theo slew bound.

`closing_speed_mps` được cung cấp để quan sát. Công thức dừng hiện dùng giả thiết vật cản đứng yên, nên cách diễn giải cần theo công thức và call site đang chạy.

**Nguồn triển khai** gồm `safe_speed()`, `AdaptiveCruise.evaluate()` và `ParallelFleet.tick()`. [Vận tốc cho phép](../robot/motion_profile.py) · [Hành lang và leader](../robot/adaptive_cruise.py) · [Áp dụng scale](../fleet/parallel_fleet.py)

**Phân tích từng bước bằng một tình huống cụ thể**

Gap 2 m, margin 0,10 m, reaction 0,25 s, b = 0,12 m/s² và reference speed 1 m/s.

1. bT = 0,03 m/s. Biểu thức dưới căn là 0,03² + 2 × 0,12 × 1,9 = 0,4569.
2. v_safe = sqrt(0,4569) − 0,03 ≈ 0,645944 m/s, nên cận scale từ phép tính này khoảng 0,645944.
3. Nếu scale hiện tại bằng 1 và dt = 0,05, slew 0,15/s cho mức giảm tối đa 0,0075 mỗi tick.
4. Tick đầu scale có thể giảm tới 0,9925 theo slew, sau đó tiếp tục về desired scale nếu điều kiện giữ nguyên.

**Dữ liệu cần đối chiếu** — So speed_limit_mps, time_scale và timestep để thấy khác biệt giữa giới hạn mong muốn và đáp ứng từng tick.

**Điều kiện của ví dụ** — Leader, uncertainty và age có thể làm giới hạn chặt hơn. Cần xem toàn bộ evaluate() để giải thích run thực.


### Câu 34. Pause, FAULT và mất toàn bộ controller khác nhau thế nào?

**Minh họa — Ba đường tác động đến dừng**

![Luồng giải thích Câu 34, Pause, FAULT và mất toàn bộ controller khác nhau thế nào?](images/defense_q34_flow.png)

**Ví dụ trọng tâm** — Bốn nhánh là các hành vi riêng. Resume có thể được APPLIED nhưng fleet vẫn FAULT vì cờ pause và lỗi đã chốt là hai trạng thái riêng.

| Tình huống | Hành vi hiện tại |
| --- | --- |
| Pause timed | Scale chung giảm dần. Hiệu chỉnh vị trí nhỏ vẫn có thể tiếp tục |
| Resume timed | Cho phép scale tăng khi điều kiện hợp lệ và không có lỗi đã chốt |
| FAULT timed | Chốt lỗi toàn đội, scale về 0, vận tốc lệnh giảm theo emergency brake profile, giữ quyền |
| Mất Python khi simulator còn tiến thời gian | Lua watchdog đưa lệnh quá tuổi về zero theo simulation time |

`command_timeout_s` cơ sở là `0,3 s`. Nếu mô phỏng không tiến, tuổi lệnh theo simulation time cũng không tăng. Watchdog Lua hiện tạo dừng động học tức thời khi lệnh hết hạn. Hành vi này cần được đưa vào giới hạn khi trình bày khả năng phanh và dừng khẩn cấp vật lý.

**Nguồn triển khai** gồm `ParallelFleet.set_paused()`, `ParallelFleet._fault()`, nhánh fault trong `tick()` và `sysCall_actuation()`. [Pause/fault](../fleet/parallel_fleet.py) · [Watchdog Lua](../simulation/scripts/fleet_bridge.lua)

**Theo dõi Pause đến Resume**

HTTP pause được enqueue rồi `drain()` gọi `set_paused(True)`. Tick đặt desired_scale về 0, giới hạn mức giảm scale theo slew. Khi scale giảm, tham chiếu tiến chậm dần. Bộ bám vẫn có thể hiệu chỉnh sai số đến điểm tham chiếu đang giữ.

Resume đổi cờ paused về False. Nếu sensor, planning, grant và fault cho phép, desired_scale tăng lại. Khi fault đã chốt, nhánh fault vẫn áp dụng dù cờ paused đã đổi. Do vậy có thể thấy receipt APPLIED cho lệnh resume trong khi fleet vẫn FAULT, vì receipt xác nhận áp dụng cờ vận hành.

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ timed có payload 1000 kg, v_old = 1 m/s và emergency_brake = 0,96 m/s².

1. Khi FAULT đã chốt, scale về 0. Nhánh phanh giảm norm vận tốc lệnh tối đa 0,96 × 0,05 = 0,048 m/s mỗi tick.
2. Nếu giữ cùng profile, tick đầu còn 0,952 m/s và khoảng 21 tick thì lệnh đạt 0 theo phép chặn của code.
3. Pause dùng slew của phase. Resume đổi cờ paused, còn fault_reason đã chốt vẫn ngăn thực thi bình thường.
4. Lua watchdog dùng command age theo simulation time. Nếu Python mất khi simulation không tiến, tuổi lệnh cũng đứng cho tới lúc simulation tiến lại.

**Dữ liệu cần đối chiếu** — Đọc reason, scale, norm command và reservation trước/sau Pause, Resume hoặc FAULT.

**Điều kiện của ví dụ** — Quá trình phanh vẫn có chuyển động. Timed planner hiện chưa dành reachable braking tubes cho mọi tình huống fault.


<a id="7-giao-tiep"></a>
## 7. Server, giao thức và luồng thực thi

### Câu 35. Khi bấm Giao nhiệm vụ, lệnh đi qua những đâu?

![Luồng giải thích Câu 35, Khi bấm Giao nhiệm vụ, lệnh đi qua những đâu?](images/defense_q35_flow.png)

`main.run()` đọc snapshot, drain lệnh đầu tick, cập nhật fleet, ghi đánh giá và công bố snapshot dashboard, rồi gửi lệnh/tiến bước qua adapter. UI tiếp tục polling để nhận trạng thái mới. Một lần gửi HTTP có thể thành công ở bước xếp hàng nhưng bị từ chối khi áp dụng nếu task không hợp lệ với trạng thái fleet lúc đó.

**Nguồn triển khai** gồm `sendCommand()`, HTTP `do_POST()`, `Dashboard.drain()`, `ParallelFleet.submit()` và `main.run()`. [Browser](../dashboard/app.js) · [HTTP backend](../tools/dashboard.py) · [Task](../fleet/parallel_fleet.py) · [Runner](../main.py)

**Theo một task từ trình duyệt đến robot**

Ví dụ trình duyệt gửi task JOB-001. HTTP handler tạo một command_id riêng để theo dõi lần gửi. Command vào queue cùng path và body. Tại đầu tick tiếp theo, `drain()` gọi `submit()`. Submit kiểm task, thêm vào scheduler và trả dữ liệu đã chuẩn hóa. Receipt chuyển APPLIED.

Sau đó agent rảnh lấy task, tạo route, search plan, commit và chờ grant khớp token. Khi phase đạt start và điều kiện hợp lệ, tracking tạo vận tốc. Adapter gửi batch sang Lua rồi tiến simulation. Tick tiếp theo đọc pose mới để đóng vòng phản hồi.

Task ID theo nhiệm vụ, command_id theo lần gửi HTTP và token theo quyền thực thi. Ba định danh có vòng đời và mục đích riêng.

**Phân tích từng bước bằng một tình huống cụ thể**

Người dùng gửi task JOB-001 cho AMR_01, stops=[Pickup_A], payload_kg=600.

1. JavaScript gửi JSON qua POST /api/tasks. HTTP handler kiểm body, content type, origin và sức chứa queue.
2. Khi enqueue thành công, server trả HTTP 202 cùng command_id và status QUEUED.
3. Ở drain tiếp theo, simulation thread gọi fleet.submit(). Nếu task hợp lệ, receipt chuyển APPLIED và task vào scheduler.
4. Scheduler, planner, grant và tracking tiếp tục sau đó. Task chỉ hoàn tất khi fleet ghi TASK_COMPLETED theo hợp đồng đi/về.

**Dữ liệu cần đối chiếu** — Theo command_id trong receipts để kiểm lệnh HTTP, rồi theo task ID JOB-001 trong events để kiểm nhiệm vụ.

**Điều kiện của ví dụ** — Command ID và task ID có hai vai trò khác nhau. Mỗi thao tác đã APPLIED còn có thể gặp chờ hoặc lỗi khi thực thi.


### Câu 36. Project dùng giao thức gì? Vì sao có HTTP và ZeroMQ?

**Minh họa — Các kết nối của hệ thống**

![Luồng giải thích Câu 36, Project dùng giao thức gì? Vì sao có HTTP và ZeroMQ?](images/defense_q36_flow.png)

**Ví dụ trọng tâm** — Gửi task dùng HTTP POST. Python điều khiển CoppeliaSim bằng ZeroMQ Remote API. Transport nội bộ giả lập impairment cho sự kiện điều phối.

| Kết nối | Giao thức/cơ chế hiện tại | Vai trò |
| --- | --- | --- |
| Browser ↔ dashboard server | HTTP, JSON, localhost | Gửi task/pause, đọc snapshot |
| Python ↔ CoppeliaSim | ZeroMQ Remote API, RPC localhost | Configure, đọc trạng thái, apply và stepping |
| Sự kiện điều phối nội bộ | Transport priority queue có seed | Giả lập delay/loss/duplicate |

HTTP phù hợp luồng request/response và API của trình duyệt. UI lấy trạng thái mỗi `500 ms`, tránh request chồng nhau. ZeroMQ Remote API là giao diện tích hợp simulator được adapter sử dụng để gọi API và bridge. `--port` mặc định `23000`, `--dashboard 8080` chọn cổng dashboard. URL thực tế được server in khi khởi động.

Việc có transport giả lập cho thông điệp điều phối là một lựa chọn mô hình thí nghiệm. Độ trễ UWB, transport event và kết nối Remote API là ba đường dữ liệu có cấu hình và ý nghĩa riêng.

**Nguồn triển khai** gồm `Dashboard.__init__()`, `requestJson()/updateState()`, `CoppeliaSimAdapter.__init__()` và `Transport`. [HTTP](../tools/dashboard.py) · [Polling](../dashboard/app.js) · [Remote API](../adapters/coppeliasim_adapter.py) · [Transport](../communication/transport.py)

**Hiểu từng thuật ngữ giao tiếp**

HTTP tổ chức trao đổi thành request và response. Method/path chọn thao tác, còn JSON là định dạng biểu diễn body. RPC là cách gọi hàm ở tiến trình khác. Adapter dùng client ZeroMQ Remote API để gọi thao tác simulator và bridge.

Ví dụ chọn tải 600 kg rồi bấm nút tạo một HTTP POST có JSON. Sau khi backend nhận và lập lịch, lệnh vận tốc được gửi qua RPC ở các tick. Trình duyệt polling GET mỗi 500 ms để lấy snapshot, còn bước mô phỏng cấu hình cơ sở là 0,05 s. Hai nhịp này có mục đích và tốc độ khác nhau.

Cổng xác định dịch vụ trên máy. `127.0.0.1` là loopback của chính máy chạy. Khi truy cập từ một máy khác, địa chỉ đó chỉ về máy truy cập, nên workflow triển khai từ xa cần cấu hình mạng và kiểm soát truy cập riêng.

**Phân tích từng bước bằng một tình huống cụ thể**

So nhịp dashboard polling 500 ms với timestep simulation 0,05 s khi chạy gần thời gian thực.

1. 500 ms tương ứng khoảng 10 bước simulation nếu mỗi bước thực hiện trong 50 ms wall-clock.
2. HTTP nhận yêu cầu người dùng và gửi snapshot. Lệnh actuation giữa Python và simulator đi qua ZeroMQ RPC.
3. Transport loss/delay/duplicate trong Python áp dụng cho message điều phối của thí nghiệm và có simulation timestamp.
4. Ba đường dữ liệu có vai trò và đồng hồ riêng. Thay polling của browser không trực tiếp đổi dt_s của simulator.

**Dữ liệu cần đối chiếu** — Theo fetch() trong app.js, RemoteAPIClient trong adapter và bus.send()/receive() trong fleet.

**Điều kiện của ví dụ** — Tỷ lệ 10 tick là ví dụ khi tốc độ chạy gần realtime. Tải máy và chế độ không realtime thay đổi tỷ lệ wall-clock này.


### Câu 37. Các API và trạng thái phản hồi có nghĩa gì?

**Minh họa — Vòng đời receipt HTTP**

![Luồng giải thích Câu 37, Các API và trạng thái phản hồi có nghĩa gì?](images/defense_q37_flow.png)

**Ví dụ trọng tâm** — APPLIED cho task hợp lệ chỉ xác nhận đã áp dụng việc nhận task. TASK_COMPLETED xuất hiện sau quá trình thực hiện và trở về home.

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

**Phân tích các trường hợp phản hồi**

1. Body JSON sai cú pháp hoặc sai kiểu có thể bị HTTP handler trả 400 trước khi enqueue.
2. Queue đầy trả 429 để thể hiện server chưa nhận thêm command đó.
3. HTTP 202 trả command_id và QUEUED khi enqueue thành công.
4. Task có robot hoặc station không hợp lệ có thể bị `submit()` từ chối ở simulation thread, receipt thành REJECTED.
5. Task hợp lệ có receipt APPLIED rồi còn trải qua planning, waiting và thực thi trước TASK_COMPLETED.

Nếu người dùng gửi lại cùng task ID sau khi task trước đã được chấp nhận, `task_ids` dùng để từ chối trùng. Command_id mới không làm task ID cũ trở thành hợp lệ. Đọc receipt giúp phân biệt lỗi truyền request với từ chối nghiệp vụ.

**Phân tích từng bước bằng một tình huống cụ thể**

Gửi hai HTTP request có command_id khác nhau nhưng cùng task ID JOB-001.

1. Request đầu có thể được HTTP enqueue với QUEUED và sau drain được APPLIED nếu task hợp lệ.
2. Khi JOB-001 đã thuộc task_ids, request thứ hai vẫn là một HTTP command mới nhưng submit từ chối Duplicate task id.
3. Receipt của command thứ hai chuyển REJECTED. Task đầu tiếp tục theo trạng thái của chính nó.
4. Nếu JSON hỏng thì handler có thể trả 400 trước enqueue. Nếu queue đầy, server trả 429 cho request chưa được tiếp nhận.

**Dữ liệu cần đối chiếu** — Đọc cả HTTP status, command_id, receipt status và error để xác định lệnh bị từ chối ở bước nào.

**Điều kiện của ví dụ** — Ví dụ request trùng giả thiết request đầu đã APPLIED trước khi xét submit của request sau.


### Câu 38. Vì sao phải có command queue? Ai sở hữu simulation stepping?

**Minh họa — Quyền sở hữu trạng thái**

![Luồng giải thích Câu 38, Vì sao phải có command queue? Ai sở hữu simulation stepping?](images/defense_q38_flow.png)

**Ví dụ trọng tâm** — Request đến giữa một tick được xếp chờ để áp dụng ở drain. Việc mutation được đưa về luồng sở hữu fleet.

HTTP server xử lý request bằng các thread. Nếu handler trực tiếp sửa scheduler, plan hoặc vận tốc trong lúc simulation thread đang duyệt, dữ liệu có thể mất nhất quán hoặc lệnh bị áp dụng giữa tick. Queue chuyển việc thay đổi fleet về một điểm xác định trên simulation thread.

`Dashboard.drain()` áp dụng command, snapshot/receipt được bảo vệ đồng bộ. `main.run()` điều phối một vòng stepping, adapter thực hiện yêu cầu tiến bước. Quyền sở hữu này giữ thứ tự đọc dữ liệu, tính lệnh và bước mô phỏng rõ ràng.

Queue HTTP được giới hạn `128` lệnh, body tối đa `8192 bytes`, receipt được giữ có giới hạn. Handler kiểm Content-Type JSON và Origin. Backend hiện bind localhost, với phạm vi truy cập và xác thực theo triển khai cục bộ.

**Nguồn triển khai và kiểm thử** gồm `Dashboard.drain()`, `Dashboard.update()` và `test_dashboard_queue_applied_only_on_simulation_thread()`. [Đồng bộ HTTP](../tools/dashboard.py) · [Stepping](../main.py) · [Test ownership](../tests/test_parallel.py)

**Ví dụ race condition và cách queue giải quyết**

Giả sử simulation thread đang duyệt plan của ba robot. Nếu HTTP thread thay đổi tập plan cùng lúc, phép duyệt có thể gặp dữ liệu mới/cũ lẫn nhau hoặc lỗi thay đổi collection. Dù từng thao tác nhỏ chạy được, toàn bộ tính toán của tick có thể không còn nhất quán.

Queue tạo điểm tiếp nhận command, còn `drain()` xác định lúc biến đổi trạng thái trước fleet tick. Lock bảo vệ snapshot/receipt giữa request threads và luồng công bố. Tính đồng bộ này giúp mỗi lớp có chủ sở hữu trạng thái rõ ràng.

Receipt có sức chứa hữu hạn. Backend có thể bỏ receipt đã kết thúc để tạo chỗ, còn queued receipt được giữ cho đến khi xử lý. Client cần quan sát receipt trong quá trình vận hành thay vì giả định server giữ lịch sử receipt vô hạn.

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ simulation thread chưa drain và HTTP queue đang chứa đủ 128 command.

1. Request tiếp theo kiểm commands.full(), nhận HTTP 429 và không tăng queue lên 129.
2. Khi simulation thread drain, mỗi command được áp dụng hoặc từ chối và cập nhật receipt dưới lock.
3. Snapshot mới được công bố sau fleet.tick(), còn adapter.step() vẫn thuộc vòng điều khiển của main.
4. Receipt capacity là 256. Backend có thể bỏ receipt đã kết thúc để có chỗ, đồng thời giữ receipt QUEUED.

**Dữ liệu cần đối chiếu** — Quan sát queue trước drain, receipt sau drain và xác nhận HTTP handler không tự gọi sim.step().

**Điều kiện của ví dụ** — Queue hữu hạn giúp giới hạn command đang chờ. Giới hạn thời gian xử lý và số request threads còn là các khía cạnh riêng.


### Câu 39. Transport giả lập tạo mất gói, trễ và trùng thế nào?

**Minh họa — Transport event giả lập**

![Luồng giải thích Câu 39, Transport giả lập tạo mất gói, trễ và trùng thế nào?](images/defense_q39_flow.png)

**Ví dụ trọng tâm** — Gửi tại 2 s, delay=0,2 s và có duplicate thì đến hạn 2,2 s và 2,3 s. Loss được chọn trước enqueue.

`Transport.send()` dùng PRNG có seed để quyết định loss/duplicate. Gói được đưa vào priority queue theo thời điểm giao, sequence và insertion counter. `receive(now)` phát các gói đến hạn theo simulation time. Gói trùng giữ sequence và nhận thêm độ trễ theo chính sách trong module.

Đây là cách tạo thí nghiệm lặp lại cho thông điệp điều phối. Cơ chế retry và chống gói cũ nằm ở tầng xử lý protocol, cần kiểm riêng theo atomic hoặc timed. Luồng telemetry robot qua mạng độc lập và tầng RF/Wi-Fi nằm ngoài mô hình transport hiện tại.

**Nguồn triển khai** gồm `Transport.send()/receive()` và `Message`. [Transport](../communication/transport.py) · [Message](../communication/message.py) · [Test delay/loss/duplicate](../tests/test_core.py)

**Ví dụ priority queue với delay và duplicate**

Giả sử gói được gửi tại t=2,0 s, delay=0,2 s và lần lấy mẫu chọn duplicate. Gói đầu đến hạn 2,2 s, bản sao đến hạn 2,3 s do duplicate delay hiện tại 0,1 s. Nếu loss được chọn trước enqueue, gói đó không có trong heap để receive trả về.

`receive(now)` lấy tất cả gói có thời điểm giao không lớn hơn now theo sai số số học cho phép. Sequence giữ thứ tự sender, insertion counter phân biệt các entry trùng khóa. Seed giúp tái lập chuỗi chọn ngẫu nhiên nếu giữ cùng thứ tự gọi send.

Thay đổi số lượng hoặc thứ tự event có thể thay đổi chuỗi kết quả mặc dù seed giữ nguyên. Khi so thí nghiệm, lưu cả source/config và seed để tái lập điều kiện.

**Phân tích từng bước bằng một tình huống cụ thể**

Ví dụ deterministic đặt delay_s=0,2, loss=0 và duplicate=1, gửi message tại 2,0 s simulation.

1. Gói đầu được enqueue cho thời điểm 2,2 s. Bản sao được enqueue cho 2,3 s vì DUPLICATE_DELAY_S = 0,1.
2. receive(2,19) trả rỗng. receive(2,2) trả gói đầu, receive(2,3) trả bản sao có cùng sequence.
3. Một transport khác với loss=1 bỏ gói ngay trước enqueue, dù duplicate có đặt bằng 1.
4. Receiver kiểm token/task/request để xử lý gói lặp hoặc gói cũ. Transport chỉ thực hiện impairment và giao theo heap.

**Dữ liệu cần đối chiếu** — Dùng xác suất 0 hoặc 1 để kiểm đường biên xác định, sau đó mới dùng nhiều seed cho xác suất trung gian.

**Điều kiện của ví dụ** — Các xác suất là mô hình thí nghiệm và không phải số đo tỷ lệ mất gói của một mạng Wi-Fi thực.


<a id="8-kiem-chung"></a>
## 8. Kiểm chứng và câu hỏi phản biện

### Câu 40. Có bằng chứng gì cho kết quả tránh xung đột và chạy song song?

**Minh họa — Chuỗi bằng chứng cho một kết luận**

![Luồng giải thích Câu 40, Có bằng chứng gì cho kết quả tránh xung đột và chạy song song?](images/defense_q40_flow.png)

**Ví dụ trọng tâm** — Muốn giải thích robot chờ, tìm event grant/wait và thời điểm của run, rồi đối chiếu phase và trạng thái thay vì chỉ nhìn ảnh cuối.

Báo cáo timed ngày 28/10/2026 ghi ba lượt CoppeliaSim seed 42/43/44 hoàn thành 3/3 nhiệm vụ, có thời gian nhiều robot chạy đồng thời, và các lượt ghi nhận đều có collision hình học/native bằng 0, tracking violations bằng 0. Đây là bằng chứng của các run được báo cáo.

Khi bảo vệ, mở report, tìm run cụ thể rồi chỉ ra manifest, metrics, tasks và events nếu có. Giải thích một lần cấp lịch, thời điểm các robot chạy đồng thời và các khoảng chờ. Số liệu lịch sử phải đi cùng backend, seed, cấu hình và phiên bản của run. Phiên biên soạn tài liệu này chưa chạy lại các thí nghiệm đó trên trạng thái code hiện tại.

**Nguồn bằng chứng** gồm báo cáo baseline, timed và logger tạo metric. [Baseline lịch sử](VALIDATION.md) · [Timed lịch sử](PARALLEL_VALIDATION.md) · [Logger](../tools/run_logger.py)

**Cách đọc một bộ bằng chứng**

Bắt đầu bằng manifest để xác nhận backend, scenario, seed và cấu hình hiệu lực. Sau đó mở metrics để xem tiêu chí tổng hợp. Dùng tasks để kiểm thời điểm assign/complete và events để tìm grant, wait, pause hoặc fault. Telemetry, nếu còn lưu, giúp vẽ diễn biến từng tick.

Ví dụ muốn chứng minh chạy đồng thời, xem `max_simultaneously_moving` và `concurrent_motion_s`. Logger coi một robot đang chuyển động khi norm vận tốc lệnh >0,05 m/s. Vì vậy metric này dựa trên command. Muốn phân tích chuyển động actual, cần đối chiếu thay đổi pose theo thời gian.

Mỗi kết luận nên gắn với đại lượng thực sự được đo. Một run có collision=0 xác nhận các phép kiểm trong run đó, còn phát biểu cho mọi nhiệm vụ/nhiễu cần phạm vi thử rộng hơn hoặc chứng minh phù hợp.

**Phân tích từng bước bằng một tình huống cụ thể**

Đọc record seed 42 trong results/parallel_coppelia.json của đợt timed lịch sử.

1. Record ghi 3/3 task, duration khoảng 94,25 s, max_simultaneously_moving=3 và concurrent_motion_s khoảng 71,40.
2. Tính throughput từ 3 × 3600/94,25 ≈ 114,589 task/giờ simulation, rồi so metric lưu trong record.
3. Đối chiếu collision_count, native_collision_count và reservation_violations đều bằng 0 trong chính record.
4. Mở manifest của run để xác nhận backend, seed, config và scene identity. Các metrics khác cần cùng nguồn run.

**Dữ liệu cần đối chiếu** — Dẫn rõ report lịch sử ngày 28/10/2026 và các file run tương ứng khi trình bày số liệu.

**Điều kiện của ví dụ** — Đây là đọc lại bằng chứng đã lưu. Đợt bổ sung tài liệu này chưa chạy lại simulator để tạo kết quả nghiệm thu mới.


### Câu 41. Mock, CoppeliaSim và browser kiểm chứng được những gì?

**Minh họa — Các mức kiểm chứng**

![Luồng giải thích Câu 41, Mock, CoppeliaSim và browser kiểm chứng được những gì?](images/defense_q41_flow.png)

**Ví dụ trọng tâm** — HTTP trả 202 kiểm được tiếp nhận command. Bấm nút trên browser còn cần xác nhận event, payload và phản hồi hiển thị.

| Mức kiểm chứng | Những gì cần xác nhận |
| --- | --- |
| Unit/pure logic | Công thức, validation, token, conflict, profile, đầu vào biên |
| Mock integration | Luồng task, điều phối và lỗi với backend động học có kiểm soát |
| CoppeliaSim integration | RPC, script nhúng trong scene, cấu hình robot, callback, native contact, watchdog |
| Browser | Render map/bảng, click, phản hồi lỗi, trạng thái mất kết nối, responsive và bàn phím |
| Robot thật | Sensor/actuator, odometry, slip, tải, mạng, năng lực phanh và các yêu cầu an toàn tương ứng |

Syntax JavaScript và HTTP response chỉ cung cấp bằng chứng cho phần được thực thi. Việc scene `.ttt` chứa đúng Lua cũng cần kiểm riêng sau khi sửa bridge. Công cụ `validate_scene.py` phục vụ kiểm nội dung script nhúng và hành vi scene.

**Nguồn kiểm chứng** gồm các test, scene validator và interactive validator. [Tests](../tests/) · [Scene validator](../tools/validate_scene.py) · [Interactive validator](../tools/validate_interactive.py)

**Từ hàm đơn lẻ đến tích hợp toàn hệ thống**

Unit test cung cấp input xác định và kiểm output hoặc trạng thái. Mock integration kiểm nhiều module cùng chạy qua adapter giả lập. CoppeliaSim thêm ranh giới tiến trình, scene nhị phân và callback. Browser thêm rendering và thao tác người dùng.

Ví dụ test A* đúng chưa xác nhận scene chứa đúng kệ. Test HTTP trả 202 chưa xác nhận nút trên trình duyệt gửi đúng body. Test Lua source đúng chưa xác nhận file `.ttt` nhúng đúng phiên bản. Mỗi bước tích hợp cần kiểm phần ranh giới mới xuất hiện.

Khi sửa tài liệu, kiểm nguồn và ví dụ là phạm vi phù hợp. Khi sửa bridge hoặc geometry, cần cập nhật scene bằng công cụ dự án và xác minh asset đã lưu, theo workflow repository.

**Phân tích từng bước bằng một tình huống cụ thể**

Xét thao tác giao task qua nút dashboard và chuyển động cuối cùng trong scene.

1. Unit test có thể xác nhận validation hoặc biến đổi bánh với input xác định.
2. HTTP integration có thể xác nhận 202, QUEUED và APPLIED. Browser còn cần kiểm click tạo payload đúng và feedback hiển thị đúng.
3. Mock kiểm task, controller và điều phối trên adapter kinematic. CoppeliaSim bổ sung scene đã lưu, RPC, Lua callback và native contacts.
4. Vì mỗi lớp thêm một ranh giới, cần bằng chứng tương ứng trước khi mở rộng kết luận sang lớp đó.

**Dữ liệu cần đối chiếu** — Gắn mỗi phát biểu với loại test, backend và dữ liệu mà test thực sự quan sát.

**Điều kiện của ví dụ** — Hình minh họa trong tài liệu diễn giải nguyên lý. Ảnh đó không tự xác nhận browser click hay simulator run đã được thực hiện.


### Câu 42. Nếu kiểm chứng riêng mobile robot, cần thí nghiệm nào?

**Minh họa — Thiết kế thí nghiệm**

![Luồng giải thích Câu 42, Nếu kiểm chứng riêng mobile robot, cần thí nghiệm nào?](images/defense_q42_flow.png)

**Ví dụ trọng tâm** — Đổi payload 0 rồi 1000 kg, giữ route và seed. So profile tính từ limits với tốc độ/gia tốc lệnh và tracking quan sát.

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

**Thiết kế một thí nghiệm có thể giải thích**

Chọn một biến độc lập, ví dụ payload. Giữ route, seed, mode và cấu hình khác cố định. Chạy các mức tải đã chọn, ghi thời gian hoàn thành, vận tốc/gia tốc lệnh và tracking. So sánh với cận tính từ `limits()` trước khi kết luận.

Với động học bánh, chọn các input tiến, ngang, chéo và quay có nghiệm tay ở phần A. So tốc độ tính với hàm `wheels()`, rồi kiểm khôi phục bằng `body()`. Kiểm simulator bổ sung góc joint thay đổi và pose thực tế của scene. Hai mức kiểm cung cấp bằng chứng cho hai lớp khác nhau.

Tiêu chí nên được xác định trước khi chạy. Nếu kết quả lệch dự đoán, kiểm đơn vị, frame, effective config và thời điểm lấy mẫu trước khi thay ngưỡng.

**Phân tích từng bước bằng một tình huống cụ thể**

Đề xuất kiểm chuyển động cơ sở bằng bốn input tiến, ngang, chéo và quay.

1. Tiến (0,5;0;0) dự đoán cả bốn bánh 6,667 rad/s. Ngang (0;0,5;0) dự đoán bộ dấu [−,+,+,−].
2. Chéo (0,5;0,5;0) dự đoán [0;13,333;13,333;0]. Quay (0;0;pi/4) dự đoán [−4,712;+4,712;−4,712;+4,712].
3. Kiểm công thức bằng wheels()/body(). Khi thử scene riêng, ghi pose, yaw và góc joint theo cùng timestamp.
4. Nếu đổi payload, giữ route/seed và cấu hình khác cố định để so với profile dự báo từ limits().

**Dữ liệu cần đối chiếu** — Tách kết quả tính toán hiện có với ma trận thí nghiệm simulator hoặc phần cứng được đề xuất.

**Điều kiện của ví dụ** — Ví dụ bốn input là dự đoán mô hình. Chỉ ghi PASS cho các ca được thực thi và có tiêu chí đã xác định.


### Câu 43. Những giới hạn nào cần nói rõ khi bảo vệ?

**Minh họa — Viết kết luận đúng phạm vi**

![Luồng giải thích Câu 43, Những giới hạn nào cần nói rõ khi bảo vệ?](images/defense_q43_flow.png)

**Ví dụ trọng tâm** — Payload 1000 kg tác động lên profile phần mềm. Muốn kết luận lực kéo thực cần dữ liệu actuator và tiếp xúc tương ứng.

- Chuyển động chassis được cập nhật động học. Bánh xe được biểu diễn bằng joint animation.
- Yaw của định vị UWB hiện lấy từ simulator. Mô hình RF và chất lượng hướng đo thực cần kiểm chứng bổ sung.
- Thông số tải, lực và giảm tốc là giả thiết mô phỏng. Các mức payload trong demo cần được trình bày cùng giả thiết này.
- Timed scheduling ưu tiên các plan đã commit, có horizon hữu hạn. Một số task/layout có thể không tìm được lịch.
- Pause điều tiết phase. FAULT và watchdog có hành vi dừng riêng như Câu 34.
- Các report đã lưu có phạm vi theo run. Chứng minh an toàn phần cứng cần quy trình và bằng chứng tương ứng.

Đây là các giới hạn ảnh hưởng trực tiếp cách diễn giải kết quả và hướng phát triển. [Phạm vi triển khai](IMPLEMENTATION.md) · [Giới hạn timed](PARALLEL_VALIDATION.md) · [Thuật toán](../algorithm/algorithms.md)

**Cách phát biểu giới hạn cùng kết quả**

Nếu nói “robot chở 1000 kg”, giải thích payload là tham số đưa vào mô hình force/mass và giới hạn lệnh. Nếu nói “định vị UWB”, nêu L2/L3 là ranges mô phỏng, noise/delay cấu hình và yaw lấy từ simulator. Nếu nói “không va chạm”, chỉ rõ metric hình học/native và các run được dẫn.

Một cách trình bày có thể kiểm chứng là nêu điều kiện đầu vào, hành vi quan sát, nguồn số liệu rồi giả thiết ảnh hưởng phạm vi kết luận. Điều này giúp người đọc biết chính xác thí nghiệm hỗ trợ phát biểu nào.

**Phân tích từng bước bằng một tình huống cụ thể**

Một demo dùng payload 1000 kg và có metrics collision=0.

1. Giải thích payload làm mass thành 1250 kg và đổi acceleration/service brake thành 0,64/0,56 m/s² theo force model.
2. Chassis vẫn chuyển động kinematic, footprint vẫn theo robot config và các joint bánh là animation.
3. Nêu collision=0 là kết quả của phép kiểm hình học/native trong run, cùng backend và cấu hình của run đó.
4. Khi nói về UWB, chỉ rõ XY được sinh/giải theo mode còn yaw lấy từ simulator, rồi dẫn seed và noise/delay đã dùng.

**Dữ liệu cần đối chiếu** — Mỗi con số cần nối với input, công thức hoặc nguồn dữ liệu đã lưu và phạm vi kết luận của nó.

**Điều kiện của ví dụ** — Tải danh nghĩa, không va chạm trong một run và giả thiết RF chưa đủ để suy ra năng lực vận hành xe thật.


### Câu 44. Đưa sang robot thật cần bổ sung những gì?

**Minh họa — Chuyển từ mô phỏng sang nền tảng thật**

![Luồng giải thích Câu 44, Đưa sang robot thật cần bổ sung những gì?](images/defense_q44_flow.png)

**Ví dụ trọng tâm** — Độ trễ actuator mới làm sai số bám thay đổi. Vì vậy sau khi thay adapter cần đo lại tracking và kiểm điều kiện reservation.

Cần chọn nền tảng cơ khí, xác nhận quy ước bánh và hiệu chuẩn bán kính/kích thước. Tầng điều khiển cần encoder, vòng tốc độ động cơ và cơ chế chuyển lệnh vận tốc thân sang actuator. Định vị cần nguồn hướng, odometry và thuật toán kết hợp cảm biến có mô hình sai số phù hợp.

Tầng tích hợp cần mạng và protocol robot–server, chính sách thứ tự/retry, đồng bộ thời gian, telemetry và hành vi khi mất kết nối. Các giới hạn tải, lực kéo và phanh phải được đo hoặc xác định từ thiết kế thực. Cơ chế bảo vệ người và dừng khẩn cấp cần thiết kế, phân tích và thử nghiệm theo yêu cầu ứng dụng cụ thể.

Các module planning/fleet có thể được xem xét tái sử dụng qua adapter, sau khi kiểm lại hợp đồng thời gian, khả năng bám và độ bất định của nền tảng thực.

**Điểm mở rộng liên quan** gồm adapter, cấu hình motion và các ranh giới module đã tách. [Adapter hiện tại](../adapters/coppeliasim_adapter.py) · [Mock adapter](../adapters/mock_adapter.py) · [Motion profile](../robot/motion_profile.py)

**Lộ trình chuyển từng lớp sang robot thật**

1. Xác minh cơ khí và actuator, gồm chiều quay, encoder, bán kính hiệu dụng và giới hạn motor.
2. Xây vòng điều khiển tốc độ bánh, kiểm lệnh body biến thành chuyển động đo được.
3. Tích hợp định vị và nguồn yaw, đo độ trễ, sai số và độ trượt trên nền thực.
4. Thay adapter bằng transport đến robot, định nghĩa timestamp, thứ tự lệnh, retry và watchdog.
5. Đo profile tải/phanh để cập nhật tham số bằng dữ liệu nền tảng.
6. Kiểm lại tracking envelope và reservation với sai số, trễ và khả năng dừng đã đo.
7. Thực hiện quy trình bảo vệ người, dừng và vận hành theo yêu cầu ứng dụng.

Một thay đổi adapter có thể làm thay đổi độ trễ thực thi và feedback. Vì thế tính mô-đun giúp tổ chức code, còn tính đúng khi chuyển nền tảng cần được kiểm lại theo hợp đồng từng lớp.

**Phân tích từng bước bằng một tình huống cụ thể**

Giả sử thay CoppeliaSimAdapter bằng adapter điều khiển một nền mecanum thật.

1. Xác minh frame, wheel order, dấu joint, bán kính hiệu dụng và kích thước từ encoder/đo thực trước khi dùng ma trận bánh.
2. Cung cấp pose estimate kèm timestamp, validity và uncertainty có ý nghĩa đo được. Cần nguồn yaw cùng odometry và chính sách mất sensor.
3. Định nghĩa thứ tự command, đồng hồ, timeout và hành vi mất kết nối. Đo lại độ trễ actuator cùng tracking envelope trên nền thực.
4. Đo hoặc xác định giới hạn tải/phanh theo thiết kế, rồi kiểm lại các giả thiết reservation và cơ chế bảo vệ của ứng dụng.

**Dữ liệu cần đối chiếu** — Adapter mới phải đáp ứng hợp đồng dữ liệu và vòng đời mà fleet sử dụng, sau đó kiểm tích hợp theo từng tầng.

**Điều kiện của ví dụ** — Đây là hướng mở rộng. Repository hiện chưa cung cấp driver phần cứng, vòng điều khiển motor và bộ bằng chứng an toàn cho nền thật.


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

<a id="10-suy-luan"></a>
## 10. Suy luận toán học từ nguyên lý đến implementation

Phần này mở rộng lời giải các câu 05–33. Đọc theo thứ tự A đến J để nối chuyển động robot, tham chiếu, phép đo và điều phối. Trong mỗi phép suy luận, các đại lượng được xem là thuộc cùng một hệ tọa độ và cùng đồng hồ trừ khi có phép biến đổi được chỉ rõ.


### Lộ trình đọc nhanh phần công thức

| Muốn hiểu | Xem phần | Hình chính |
| --- | --- | --- |
| Robot đi ngang và quay | A | Bố trí bánh, đổi hệ world/body |
| D safety và giảm tốc | B | Quãng phản ứng, phanh, margin |
| Quỹ đạo tăng/giảm tốc | C | Vị trí và các đạo hàm |
| Robot sửa sai số bám | D | Estimate, reference, lệnh vận tốc |
| UWB suy ra tọa độ | E–F | Hình học anchor và bù trễ |
| Tránh xung đột nhiều robot | G–H | Giữa mẫu và phase clock |
| A* chọn đường | I | Graph với chi phí cạnh |

Đọc hình và ví dụ trước, sau đó theo các bước suy luận, cuối cùng mở hàm được dẫn. Các hình là sơ đồ và đồ thị giải tích minh họa. Các con số ví dụ không phải kết quả telemetry của một lượt chạy.

### A. Từ tiếp xúc mecanum đến chuyển động ngang — Câu 05–12

**Mạch suy luận** — Từ vận tốc điểm vật rắn → ràng buộc con lăn → bốn phương trình bánh → vận tốc thân.

![Đọc mô hình mecanum](images/mecanum_lateral.png)

**Ví dụ đọc hình** — Cho vx=0, vy=0,5 m/s, ω=0. Với r=0,075 m, bánh có tốc độ [−6,667; +6,667; +6,667; −6,667] rad/s. Thay ngược thu được vận tốc ngang 0,5 m/s.

Các bước dưới đây giải thích nguồn gốc từng biểu thức trong hình.

#### A.1. Giả thiết và hình học

![Minh họa A.1](images/mecanum_lateral.png)

**Đọc hình** — Nhìn vị trí FL/FR/RL/RR trước khi thay dấu vào phương trình. [SVG phóng lớn](images/mecanum_lateral.svg)

Xét mặt sàn phẳng, chassis cứng, bốn bánh cùng bán kính r, tiếp xúc liên tục, con lăn quay tự do và không trượt theo phương trục con lăn. Đây là mô hình động học lý tưởng. Chọn body x hướng trước, y sang trái, z lên trên. Góc quay dương ngược chiều kim đồng hồ khi nhìn từ trên xuống.

Vị trí bánh là FL=(lx,ly), FR=(lx,−ly), RL=(−lx,ly), RR=(−lx,−ly). Tốc độ góc thân ký hiệu ω, tốc độ bánh ký hiệu φ̇ᵢ. Hai đại lượng này đều có đơn vị rad/s nhưng thuộc hai chuyển động khác nhau.

#### A.2. Công thức gốc về vận tốc điểm trên vật rắn

![Minh họa A.2](images/math_rigid_velocity.png)

**Đọc hình** — Vector vị trí xanh lá đi từ tâm O đến bánh. Vận tốc quay màu cam vuông góc vector đó và có hướng (−ωyᵢ, ωxᵢ). [SVG phóng lớn](images/math_rigid_velocity.svg)

Với điểm i cố định trên chassis, công thức vận tốc là

$$
\mathbf v_i=\mathbf v_O+\boldsymbol\omega\times\mathbf p_i.
$$

Thay ω-vector=(0,0,ω) và pᵢ=(xᵢ,yᵢ,0), tích có hướng cho (−ωyᵢ,ωxᵢ,0). Vì vậy

$$
v_{ix}=v_x-\omega y_i,\qquad v_{iy}=v_y+\omega x_i.
$$

Đây là bước đưa vị trí từng bánh vào công thức. Khi robot quay, bánh ở xa tâm cần thành phần vận tốc tiếp tuyến lớn hơn.

#### A.3. Công thức gốc về ràng buộc lăn

![Minh họa A.3](images/math_roller_constraint.png)

**Đọc hình** — Chiếu lên hướng n của trục con lăn để loại thành phần quay tự do. Góc ±45° tạo tanγ bằng ±1. [SVG phóng lớn](images/math_roller_constraint.svg)

Gọi nᵢ=(cosγᵢ,sinγᵢ) là hướng trục con lăn tiếp xúc chiếu xuống sàn. Chuyển động do con lăn quay nằm vuông góc nᵢ. Chiếu phương trình vận tốc tiếp xúc lên nᵢ sẽ loại được thành phần quay tự do này.

Chọn chiều dương bánh sao cho tốc độ điểm đáy do bánh chính quay là −rφ̇ᵢ theo trục x. Điều kiện không trượt theo nᵢ cho

$$
\mathbf n_i^T(\mathbf v_i-r\dot\phi_i\mathbf e_x)=0.
$$

Khai triển rồi chia cho cosγᵢ khác 0

$$
r\dot\phi_i=v_{ix}+\tan\gamma_i\,v_{iy}.
$$

Thay kết quả vận tốc vật rắn

$$
\boxed{r\dot\phi_i=v_x-\omega y_i+\tan\gamma_i(v_y+\omega x_i)}.
$$

Đây là công thức tổng quát dùng để dựng bốn hàng của ma trận. Với bố trí tương ứng project, tanγᵢ theo thứ tự FL, FR, RL, RR là −1,+1,+1,−1. Góc 45° tạo các hệ số độ lớn bằng 1. Dấu phụ thuộc hướng con lăn và quy ước joint.

Cơ sở ràng buộc lăn theo trục con lăn được trình bày trong nghiên cứu về mecanum. [Zeidis và Zimmermann, 2019](https://d-nb.info/1263770789/34)

#### A.4. Thay riêng từng bánh

![Minh họa A.4](images/mecanum_lateral.png)

**Đọc hình** — Đối chiếu tên bánh trong hình với từng hàng của bảng phép thay bên dưới. [SVG phóng lớn](images/mecanum_lateral.svg)

Đặt k=lx+ly. Thay tọa độ và tanγᵢ vào công thức tổng quát

| Bánh | Phép thay trước khi thu gọn | Kết quả rφ̇ᵢ |
| --- | --- | --- |
| FL | vx−ωly−(vy+ωlx) | vx−vy−kω |
| FR | vx+ωly+(vy+ωlx) | vx+vy+kω |
| RL | vx−ωly+(vy−ωlx) | vx+vy−kω |
| RR | vx+ωly−(vy−ωlx) | vx−vy+kω |

Do đó

$$
\dot{\boldsymbol\phi}=\frac1r A\boldsymbol\xi,
\qquad
A=\begin{bmatrix}1&-1&-k\\1&1&k\\1&1&-k\\1&-1&k\end{bmatrix},
\quad \boldsymbol\xi=\begin{bmatrix}v_x\\v_y\\\omega\end{bmatrix}.
$$

Ba cột biểu diễn đóng góp của tiến, ngang và quay. Với k>0, ba cột độc lập, nên ma trận có rank 3. Trong mô hình vận tốc lý tưởng, có thể tạo ba thành phần vận tốc thân độc lập. Đây là ý nghĩa khả năng chuyển động đa hướng đang dùng trong project.

#### A.5. Suy ra động học thuận và điều kiện tương thích

![Minh họa A.5](images/mecanum_lateral.png)

**Đọc hình** — Lấy bộ dấu bánh trong hình thay vào ba công thức thuận để kiểm vx=0, vy=V và ω=0. [SVG phóng lớn](images/mecanum_lateral.svg)

Từ rφ̇=Aξ, nhân hai vế với Aᵀ. Các cột trực giao nên AᵀA=diag(4,4,4k²). Suy ra

$$
\boldsymbol\xi=r(A^TA)^{-1}A^T\dot{\boldsymbol\phi}.
$$

Khai triển lần lượt cho ba công thức trong Câu 11. Phép này cũng là nghiệm least squares khi tốc độ bánh đo được không hoàn toàn phù hợp mô hình.

Bốn tốc độ bánh lý tưởng cần thỏa φ̇_FL+φ̇_FR−φ̇_RL−φ̇_RR=0. Bởi vậy bốn giá trị tùy ý có thể không cùng tương ứng với một chuyển động thân thỏa toàn bộ ràng buộc không trượt. Với encoder thật, phần dư có thể phản ánh nhiễu, trượt hoặc sai tham số.

#### A.6. Chứng minh chuyển động ngang

![Minh họa A.6](images/mecanum_lateral.png)

**Đọc hình** — Ví dụ V=0,5 m/s tạo bộ tốc độ bánh [−6,667; +6,667; +6,667; −6,667] rad/s. [SVG phóng lớn](images/mecanum_lateral.svg)

Chọn vx=0, vy=V, ω=0. Công thức nghịch cho φ̇=(V/r)[−1,+1,+1,−1]. Đặt a=V/r rồi thế vào công thức thuận

$$
v_x=\frac r4(-a+a+a-a)=0,
$$
$$
v_y=\frac r4(a+a+a+a)=ra=V,
\qquad
\omega=\frac r{4k}(a+a-a-a)=0.
$$

Như vậy thân dịch ngang và giữ hướng. Với V=0,5 m/s và r=0,075 m, độ lớn bánh là 6,667 rad/s. Đây là kết quả ràng buộc vận tốc. Muốn tính lực/mô-men cần thêm mô hình động lực học.

#### A.7. Đổi hệ và tích phân pose

![Minh họa A.7](images/world_body_frames.png)

**Đọc hình** — Yaw 90° khiến world +x tương ứng body −y. Đây là phép quay tọa độ của cùng vector vận tốc. [SVG phóng lớn](images/world_body_frames.svg)

Ma trận quay body sang world là R(ψ)=[[cosψ,−sinψ],[sinψ,cosψ]]. Vì R trực giao, nghịch đảo bằng chuyển vị, nên world sang body dùng R(−ψ). Đây là nguồn gốc công thức `world_to_body()`.

Định nghĩa vận tốc cho dp/dt=v và dψ/dt=ω. Giả sử lệnh giữ hằng trong bước Δt, tích phân cho p_next=p+vΔt và ψ_next=ψ+ωΔt. Lua sử dụng vận tốc world để cập nhật pose rồi đổi sang body để tính hoạt ảnh bánh. Timed controller hiện đặt ω=0.

**Ánh xạ code** gồm `wheels()`, `body()`, `world_to_body()` và `sysCall_actuation()`. [Python mecanum](../robot/mecanum_controller.py) · [Lua actuation](../simulation/scripts/fleet_bridge.lua)

### B. Từ định luật Newton đến profile tải và khoảng cách dừng — Câu 31–33

**Mạch suy luận** — F=ma → giới hạn giảm tốc → quãng phản ứng và phanh → D → đảo công thức tìm v_safe.

![Ba thành phần của D safety](images/safety_distance.png)

**Ví dụ đọc hình** — D = 0,10 + 1×0,25 + 1²/(2×0,12) = 4,517 m. Nếu gap = 2 m với cùng tham số, safe_speed ≈ 0,646 m/s.

Các bước dưới đây giải thích nguồn gốc từng biểu thức trong hình.

#### B.1. Tính giới hạn gia tốc

![Minh họa B.1](images/math_payload_force.png)

**Đọc hình** — Cùng lực 800 N, tổng khối lượng 250 kg và 1250 kg tạo các cận F/m khác nhau. Code còn lấy min với trần cấu hình và μg. [SVG phóng lớn](images/math_payload_force.svg)

Công thức gốc F=ma cho a=F/m. Trên sàn ngang, mô hình ma sát đơn giản cho F≤μmg, do đó a≤μg. Project lấy giá trị nhỏ nhất của giới hạn cấu hình, lực chia khối lượng và μg. Đây là giới hạn phần mềm rút ra từ mô hình lực giả định.

Với m=250+1000=1250 kg, F_drive=800 N, gia tốc từ lực là 0,64 m/s². F_brake=700 N cho 0,56 m/s². Giá trị cuối còn chịu trần cấu hình. Payload tác động đến cả thời lượng quỹ đạo và giới hạn lệnh tracking qua profile.

#### B.2. Suy ra quãng đường phanh

![Minh họa B.2](images/safety_distance.png)

**Đọc hình** — Ba đoạn cộng thành D safety. Với v=1 m/s, phần phanh theo b=0,12 m/s² chiếm 4,167 m. [SVG phóng lớn](images/safety_distance.svg)

Trong thời gian phản ứng T, giả sử vận tốc giữ v, quãng đường là vT. Sau đó giả sử giảm tốc đều b>0. Công thức động học v_final²=v_initial²+2as với a=−b và v_final=0 cho

$$
s_{brake}=\frac{v^2}{2b}.
$$

Cộng margin M

$$
D=M+vT+\frac{v^2}{2b}.
$$

Ví dụ v=1, T=0,25, M=0,10, b=0,12 theo đơn vị SI cho D≈4,517 m. Trong timed ACC, b ở ví dụ là giảm tốc coordination. Profile phanh tải vẫn được sử dụng ở các call site điều khiển tương ứng.

#### B.3. Đảo công thức để lấy vận tốc cho phép

![Minh họa B.3](images/math_safe_speed.png)

**Đọc hình** — Đường ngang gap=2 m cắt đồ thị D(v) tại v≈0,646 m/s. Đây là nghiệm dương của bất đẳng thức dừng. [SVG phóng lớn](images/math_safe_speed.svg)

Yêu cầu D≤G, với G là gap. Khi G>M, nhân với 2b và chuyển vế

$$
v^2+2bTv-2b(G-M)\le0.
$$

Nghiệm dương của phương trình bậc hai cho giới hạn

$$
v_{safe}=\sqrt{(bT)^2+2b(G-M)}-bT.
$$

Code dùng max(0,G−M) và chặn kết quả không âm để xử lý G≤M. Công thức này cần b>0 và các đầu vào hữu hạn. Có thể tự kiểm bằng cách đưa v_safe vào stopping_distance để thu lại G khi G≥M.

#### B.4. Tính gap với robot phía trước

![Minh họa B.4](images/math_peer_gap.png)

**Đọc hình** — L là khoảng chiếu dọc, H là khoảng ngang. Phần căn bậc hai là khoảng từ hình chiếu tâm đến biên gần của vòng tròn. [SVG phóng lớn](images/math_peer_gap.svg)

Gọi u là vector đơn vị theo hướng đi, d=p_peer−p_robot. Chiếu d lên hướng đi cho L=d·u. Khoảng cách ngang là H=|d_xu_y−d_yu_x|. Với tổng bán kính hành lang R, giao của đường chuyển động với đường tròn peer thỏa x²+H²=R². Khoảng cách đến biên gần là

$$
G_{peer}=L-\sqrt{R^2-H^2}.
$$

Code chỉ xét peer ở trước L>0 và H<R. R cộng bán kính hai robot và uncertainty. Sau đó trừ phần gap do tuổi mẫu, kết hợp local sensing và time headway. Khi có leader, giới hạn bổ sung là max(0,(G−M)/T_headway).

**Ánh xạ code** gồm `limits()`, `stopping_distance()`, `safe_speed()`, `AdaptiveCruise.evaluate()` và call site ACC trong `tick()`. [Profile](../robot/motion_profile.py) · [ACC geometry](../robot/adaptive_cruise.py) · [Timed call site](../fleet/parallel_fleet.py)

### C. Từ điều kiện biên đến đa thức quỹ đạo — Câu 15–16

**Mạch suy luận** — Sáu điều kiện biên → sáu hệ số → đạo hàm → giới hạn thời lượng T.

![Vị trí và hai đạo hàm của quỹ đạo](images/quintic_profile.png)

**Ví dụ đọc hình** — Đoạn 1 m, giới hạn v=1 m/s, a=0,8 m/s², j=1,2 m/s³ và η=0,5 cho T≈4,642 s phase. Tại u=0,5, robot ở giữa đoạn và vận tốc tham chiếu khoảng 0,404 m/s.

Các bước dưới đây giải thích nguồn gốc từng biểu thức trong hình.

#### C.1. Đặt bài toán nội suy

![Minh họa C.1](images/quintic_profile.png)

**Đọc hình** — Đầu và cuối đoạn đều có s′=0 và s″=0. Sáu điều kiện này xác định sáu hệ số đa thức. [SVG phóng lớn](images/quintic_profile.svg)

Muốn đi từ a đến b trong thời lượng T, đặt u=(τ−τ_start)/T và p=a+(b−a)s(u). Yêu cầu bắt đầu/kết thúc đúng điểm, vận tốc và gia tốc bằng 0 ở hai đầu tạo sáu điều kiện

$$
s(0)=0,\ s(1)=1,\ s'(0)=s'(1)=0,\ s''(0)=s''(1)=0.
$$

Chọn đa thức bậc năm s=c₀+c₁u+c₂u²+c₃u³+c₄u⁴+c₅u⁵ để có sáu hệ số. Ba điều kiện tại 0 cho c₀=c₁=c₂=0. Ba điều kiện tại 1 cho

$$
c_3+c_4+c_5=1,
\quad3c_3+4c_4+5c_5=0,
\quad6c_3+12c_4+20c_5=0.
$$

Giải hệ thu được c₃=10, c₄=−15, c₅=6. Đây là nguồn gốc s(u)=10u³−15u⁴+6u⁵ trong `Segment.point()`.

#### C.2. Tính các cực đại đạo hàm

![Minh họa C.2](images/quintic_profile.png)

**Đọc hình** — Đọc cực đại của s′ và s″ rồi nhân các hệ số L/T và L/T² để chuyển sang đơn vị vận tốc, gia tốc. [SVG phóng lớn](images/quintic_profile.svg)

$$
s'=30u^2(1-u)^2,
\quad s''=60u-180u^2+120u^3,
\quad s'''=60-360u+360u^2.
$$

Trên [0,1], s' lớn nhất tại u=1/2 bằng 1,875. Cực trị của s'' lấy từ s'''=0, tức u=(3±√3)/6, cho max|s''|=10/√3. max|s'''|=60 tại hai đầu.

Với chiều dài đoạn L, quy tắc đạo hàm hàm hợp cho

$$
v_{peak}=1.875L/T,
\quad a_{peak}=(10/\sqrt3)L/T^2,
\quad j_{peak}=60L/T^3.
$$

#### C.3. Suy ra thời lượng dùng trong code

![Minh họa C.3](images/math_duration_limits.png)

**Đọc hình** — Chọn thanh dài nhất để đồng thời thỏa cả ba cận. Ví dụ này có cận jerk quyết định thời lượng. [SVG phóng lớn](images/math_duration_limits.svg)

Để tôn trọng giới hạn v_max,a_max,j_max, giải từng bất đẳng thức theo T. Project dành hệ số η=0,5 cho gia tốc và jerk của tham chiếu

$$
T=\max\left(
\frac{1.875L}{v_{max}},
\sqrt{\frac{(10/\sqrt3)L}{\eta a_{max}}},
\sqrt[3]{\frac{60L}{\eta j_{max}}}
\right).
$$

Ví dụ L=1 m, v_max=1 m/s, a_max=0,8 m/s², j_max=1,2 m/s³ cho ba cận xấp xỉ 1,875 s, 3,799 s và 4,642 s. Cận jerk quyết định T≈4,642 phase seconds.

Quỹ đạo nghỉ tại mỗi đầu cạnh. Đoạn service giữ nguyên điểm. Khi scale phase thay đổi, đạo hàm theo simulation time còn có thêm tác động của scale như phần H.

**Ánh xạ code** gồm hằng số đạo hàm, `Segment.point()` và `Trajectory.__init__()`. [Timed trajectory](../planning/timed_trajectory.py)

### D. Từ sai số vị trí đến lệnh bám có giới hạn — Câu 17–19

**Mạch suy luận** — Sai số vị trí → feedforward cộng phản hồi → chặn tốc độ → chặn biến thiên vận tốc.

![Tính lệnh từ sai số bám](images/tracking_feedback.png)

**Ví dụ đọc hình** — v_ref=0,5 m/s, sai số 0,1 m và K=0,8/s cho v_des=0,58 m/s. Nếu v_old=0,50 m/s, a_bound=0,64 m/s² và Δt=0,05 s, lệnh sau giới hạn là 0,532 m/s.

Các bước dưới đây giải thích nguồn gốc từng biểu thức trong hình.

#### D.1. Công thức phản hồi cơ sở

![Minh họa D.1](images/tracking_feedback.png)

**Đọc hình** — Sai số e=0,1 m tạo hiệu chỉnh Ke=0,08 m/s, cộng với vận tốc tham chiếu 0,5 m/s. [SVG phóng lớn](images/tracking_feedback.svg)

Đặt e=p_ref−p_est. Một lựa chọn bám vị trí là v_des=v_ref+K e. Hệ số K có đơn vị 1/s. Trong trường hợp lý tưởng v_actual=v_des và estimate chính xác, đạo hàm sai số là ė=−K e, nên e(t)=e(0)e^(−Kt) khi K>0.

Code xấp xỉ v_ref bằng (p_ref,next−p_ref,now)/Δt. Nhân v_des với Δt rồi cộng p_est cho đúng biểu thức `tracking_target` trong Câu 17.

Phân tích hội tụ ở trên dựa trên giả thiết lý tưởng. Saturation, nhiễu và trễ làm đáp ứng thực khác đi, nên project vẫn giám sát tracking envelope.

#### D.2. Chặn vận tốc và biến thiên vector

![Minh họa D.2](images/math_velocity_limit.png)

**Đọc hình** — Mong muốn 0,580 m/s nhưng tick chỉ cho tăng 0,032 m/s, nên lệnh mới là 0,532 m/s. [SVG phóng lớn](images/math_velocity_limit.svg)

Nếu norm(v_des)>v_max, nhân v_des với v_max/norm(v_des) để giữ hướng và giới hạn độ lớn. Sau đó đặt Δv=v_des−v_old. Ràng buộc gia tốc hữu hạn cho norm(Δv)≤a_bound Δt.

$$
\lambda=\min\left(1,\frac{a_{bound}\Delta t}{\max(\|\Delta v\|,\epsilon)}\right),
\quad v_{new}=v_{old}+\lambda\Delta v.
$$

ε tránh chia 0. Code chọn a_bound từ brake khi v_old·Δv<0, còn lại chọn acceleration. Đây là tiêu chí triển khai để nhận diện thành phần thay đổi ngược hướng vận tốc. Gia tốc ghi nhận bằng (v_new−v_old)/Δt.

Ở atomic, `Navigation.command()` dùng hướng e/norm(e), tốc độ mong muốn min(v_edge,v_max,1,5 norm(e)) và giới hạn vector thay đổi tương tự. Khi trong tolerance, nó trả zero và đánh dấu arrived.

**Ánh xạ code** gồm `ParallelFleet.tick()`, `_track()` và `Navigation.command()`. [Timed tracking](../fleet/parallel_fleet.py) · [Atomic tracking](../robot/navigation.py)

### E. Từ định lý Pythagore đến multilateration — Câu 20–21

**Mạch suy luận** — Pythagore 3D → trừ độ cao → lấy hiệu bình phương → least squares → Gauss–Newton.

![Ba range xác định vị trí trong ví dụ XY](images/uwb_geometry.png)

**Ví dụ đọc hình** — Với anchor (0,0), (4,0), (0,3) cùng độ cao tag, range √2, √10, √5 m cho nghiệm (1,1) m. Bộ anchor trong hình là ví dụ tổng hợp.

Các bước dưới đây giải thích nguồn gốc từng biểu thức trong hình.

#### E.1. Phương trình gốc khoảng cách

![Minh họa E.1](images/math_uwb_height.png)

**Đọc hình** — Range d là cạnh huyền. Trừ bình phương chênh lệch độ cao để thu bình phương khoảng cách ngang. [SVG phóng lớn](images/math_uwb_height.svg)

Anchor i tại (xᵢ,yᵢ,zᵢ), tag ở (x,y,h), khoảng cách lý tưởng thỏa

$$
d_i^2=(x-x_i)^2+(y-y_i)^2+(h-z_i)^2.
$$

Biết h, đặt qᵢ=dᵢ²−(h−zᵢ)². Khi đó qᵢ=(x−xᵢ)²+(y−yᵢ)². Dữ liệu range có nhiễu khiến hệ phương trình thường không đồng thời thỏa chính xác.

#### E.2. Khử hạng tử bình phương chưa biết

![Minh họa E.2](images/uwb_geometry.png)

**Đọc hình** — Ví dụ anchor và tag cùng độ cao giúp kiểm phép lấy hiệu bằng tay. Hệ tuyến tính cho x=y=1 m. [SVG phóng lớn](images/uwb_geometry.svg)

Lấy phương trình anchor 0 trừ phương trình i. Các hạng x² và y² triệt tiêu

$$
2(x_i-x_0)x+2(y_i-y_0)y
=q_0-q_i+x_i^2+y_i^2-x_0^2-y_0^2.
$$

Mỗi anchor i>0 cho một hàng A và phần tử b của hệ A p=b, với p=[x,y]ᵀ. Nghiệm least squares tối thiểu hóa norm(Ap−b)². Khi A có rank cột đầy đủ, biểu thức lý thuyết là p=(AᵀA)⁻¹Aᵀb. Code dùng `np.linalg.lstsq` để giải trực tiếp và tránh tự tạo nghịch đảo.

Ví dụ anchor XY ở (0,0),(4,0),(0,3), cùng độ cao tag và tag ở (1,1). Ta có q=(2,10,5). Hai hàng cho 8x=8 và 6y=6, suy ra (x,y)=(1,1) m. Đây là ví dụ tổng hợp để kiểm phép khử.

#### E.3. Tinh chỉnh Gauss–Newton trên khoảng cách gốc

![Minh họa E.3](images/math_gauss_newton.png)

**Đọc hình** — δ là bước dịch estimate được tìm bằng least squares. Ví dụ 1D chỉ minh họa phép tuyến tính hóa, code giải XY với nhiều anchor. [SVG phóng lớn](images/math_gauss_newton.svg)

Đặt fᵢ(p)=sqrt((x−xᵢ)²+(y−yᵢ)²+(h−zᵢ)²). Tuyến tính hóa quanh p hiện tại

$$
f(p+\delta)\approx f(p)+J\delta,
\qquad
J_i=\left[\frac{x-x_i}{f_i},\frac{y-y_i}{f_i}\right].
$$

Muốn f(p+δ) gần d, giải least squares Jδ≈d−f(p), rồi cập nhật p←p+δ. Project lặp đúng năm lần. `predicted_ranges_m`, `range_jacobian`, `position_step_m` lần lượt tương ứng f, J, δ.

**Ánh xạ code** gồm `UWBSimulator.multilaterate()`. [Solver UWB](../localization/uwb_simulator.py)

### F. Từ sai số đo đến uncertainty và dự đoán vị trí — Câu 22–23

**Mạch suy luận** — Timestamp → tuổi mẫu → bù chuyển động → blend → giám sát validity/uncertainty.

![Từ mẫu trễ đến vị trí cập nhật](images/localization_blend.png)

**Ví dụ đọc hình** — Mẫu 2 m trễ 0,1 s, vận tốc 0,5 m/s cho vị trí bù trễ 2,05 m. Blend gain 0,2 với prior 2,02 m cho 2,026 m.

Các bước dưới đây giải thích nguồn gốc từng biểu thức trong hình.

#### F.1. Công thức uncertainty xuất phát từ đâu?

![Minh họa F.1](images/math_uncertainty.png)

**Đọc hình** — Hai thành phần đều có đơn vị mét. Hình minh họa phép cộng bằng số, không gán xác suất bao phủ cho U. [SVG phóng lớn](images/math_uncertainty.svg)

Trong tuyến tính hóa, nếu nhiễu range độc lập có phương sai σ², covariance vị trí xấp xỉ σ²(JᵀJ)⁻¹ khi đủ rank. Trace của covariance là tổng phương sai x,y. Project dùng pseudoinverse để tính đại lượng hình học rồi chọn chỉ báo

$$
U=3\sigma\sqrt{\operatorname{trace}((J^TJ)^+)}
+\sqrt{\frac1N\sum_i(f_i-d_i)^2}.
$$

Phần đầu tăng khi hình học anchor kém, phần sau phản ánh residual range. Hệ số 3 là lựa chọn của mô hình. Nhiễu NLOS có bias và các giả thiết tuyến tính hóa khiến U cần được hiểu như chỉ báo cấu hình, chưa có chứng minh xác suất bao phủ cho mọi tình huống.

Chi tiết code hiện tại tính residual và Jacobian từ vị trí trước lần cập nhật Gauss–Newton cuối, rồi trả XY sau cập nhật cuối. Vì vậy U tương ứng bước tuyến tính hóa cuối được lưu. Đây là điểm cần biết khi so tái lập số học từng dòng.

#### F.2. Bù trễ và blend trong timed observer

![Minh họa F.2](images/localization_blend.png)

**Đọc hình** — Bù tuổi mẫu trước rồi blend với dự đoán. Kết quả 2,026 m nằm giữa prior 2,020 m và mẫu đã bù 2,050 m. [SVG phóng lớn](images/localization_blend.svg)

Từ dp/dt=v, giả sử vận tốc gần hằng trong tuổi mẫu a=t_now−t_measure, ta có p_measure,now≈p_measure+v a. Dự đoán từ tick trước là p_pred=p_prev+vΔt. Khi nhận timestamp mẫu mới hợp lệ, project cập nhật

$$
p_{new}=p_{pred}+g(p_{measure,now}-p_{pred}).
$$

Gain thông thường g=0,2, riêng L0 hoặc chưa có prior thì g=1. Đây là bộ dự đoán và blend với gain cố định. Trễ, gia tốc thực và dropout ảnh hưởng độ chính xác, nên age/validity/uncertainty được kiểm riêng.

#### F.3. Suy ra RMSE

![Minh họa F.3](images/math_rmse.png)

**Đọc hình** — Hai sai số 3 cm và 4 cm cho RMSE khoảng 3,536 cm. Chấm tối là truth, chấm màu là estimate. [SVG phóng lớn](images/math_rmse.svg)

Với sai số vector eᵢ=p_est,i−p_truth,i tại cùng thời điểm đo, lấy bình phương norm rồi trung bình và căn

$$
RMSE=\sqrt{\frac1N\sum_i(e_{ix}^2+e_{iy}^2)}.
$$

Nếu so mẫu trễ với truth hiện tại, sai số sẽ lẫn chuyển động trong thời gian trễ. Logger dùng truth tại thời điểm đo và loại mẫu timestamp lặp để hạn chế sai lệch cách tính này.

**Ánh xạ code** gồm `multilaterate()`, `_localize()` và `RunLogger.observe()/finish()`. [Uncertainty](../localization/uwb_simulator.py) · [Observer](../fleet/parallel_fleet.py) · [RMSE](../tools/run_logger.py)

### G. Từ chuyển động tương đối đến kiểm tra giữa mẫu — Câu 27

**Mạch suy luận** — Hai quỹ đạo → vector tương đối → tối thiểu hóa khoảng cách → thêm bán kính và phần bù.

![Vì sao phải kiểm giữa hai mẫu](images/between_sample_conflict.png)

**Ví dụ đọc hình** — r₀=(−1,0), Δr=(2,0) cho α*=0,5 và d_min=0. Khoảng cách tại hai đầu đều bằng 1 m.

Các bước dưới đây giải thích nguồn gốc từng biểu thức trong hình.

#### G.1. Chuyển bài toán hai robot thành một vector tương đối

![Minh họa G.1](images/between_sample_conflict.png)

**Đọc hình** — Hai đầu mẫu cách nhau 1 m, nhưng điểm giữa có khoảng cách 0. Tối thiểu hóa theo α tìm được vị trí này. [SVG phóng lớn](images/between_sample_conflict.svg)

Giữa hai timestamp, xấp xỉ quỹ đạo bằng đoạn thẳng. Đặt r₀=p_A,0−p_B,0 và Δr=(p_A,1−p_B,1)−r₀. Trong khoảng mẫu, với α∈[0,1], vector tương đối là r(α)=r₀+αΔr.

Muốn khoảng cách nhỏ nhất, tối thiểu hóa bình phương khoảng cách

$$
f(\alpha)=\|r_0+\alpha\Delta r\|^2.
$$

Lấy đạo hàm f'=2r₀·Δr+2α norm(Δr)² và cho bằng 0

$$
\alpha^*=\operatorname{clip}\left(
-\frac{r_0\cdot\Delta r}{\|\Delta r\|^2},0,1\right).
$$

Khoảng cách nhỏ nhất là norm(r₀+α*Δr). Khi Δr≈0, code dùng epsilon ở mẫu số. Lấy min trên các khoảng được `swept_minimum()`.

Ví dụ r₀=(−1,0), r₁=(1,0), α*=0,5 và khoảng cách bằng 0. Hai đầu mẫu đều cách 1 m nhưng giữa mẫu có giao nhau.

#### G.2. Phần bù hình học và tracking

![Minh họa G.2](images/math_reservation_radius.png)

**Đọc hình** — Mỗi robot tăng bán kính thêm envelope. Với interactive, ngưỡng giữa hai tâm tham chiếu là 0,962 m khi cộng δ. [SVG phóng lớn](images/math_reservation_radius.svg)

Mỗi robot được tăng bán kính thành R=radius+tracking_envelope. Kiểm tra ngưỡng hai robot dùng 2R cộng chord_error. Với gia tốc vị trí bị chặn bởi a, sai số nội suy tuyến tính của một quỹ đạo trên khoảng Δt có cận aΔt²/8. Cộng hai robot cho aΔt²/4 khi dùng cùng cận a. Đây là dạng của `chord_error` trong code.

Cận này phụ thuộc giả thiết về gia tốc và độ dài khoảng mẫu. Search dùng sampling theo phase, cùng profile giới hạn và cấu hình sample_s. Bộ kiểm tra sử dụng đoạn thẳng có bù sai số để xấp xỉ quỹ đạo bậc năm.

**Ánh xạ code** gồm `swept_minimum()` và `TimedReservations.search()`. [Swept reservation](../planning/timed_trajectory.py)

### H. Từ đồng hồ phase đến slowdown — Câu 28 và 34

**Mạch suy luận** — Định nghĩa ρ → tích phân phase → đạo hàm chuyển động → giới hạn scale và lookahead.

![Simulation time và phase time](images/phase_clock.png)

**Ví dụ đọc hình** — Giữ ρ=0,5 trong 4 s simulation làm phase tiến 2 s. Khi giảm ρ từ 0,6 với γ=0,15/s, thời gian dừng scale là 4 s và quãng phase còn tiến là 1,2 s.

Các bước dưới đây giải thích nguồn gốc từng biểu thức trong hình.

Định nghĩa ρ=dτ/dt_sim. Tích phân Euler cho τ_next=τ+ρΔt. Khi quỹ đạo là p(τ), quy tắc dây chuyền cho

$$
v_{sim}=\frac{dp}{d\tau}\rho,
\qquad
a_{sim}=\frac{d^2p}{d\tau^2}\rho^2+\frac{dp}{d\tau}\dot\rho.
$$

Vì vậy thay đổi scale ảnh hưởng gia tốc bên cạnh gia tốc tham chiếu. Code giới hạn biến thiên scale bằng slew×Δt. Từ v_sim≈v_ref ρ, giới hạn ACC dẫn đến ρ≤v_safe/v_ref khi v_ref khác 0. Fleet lấy giới hạn chung từ các robot.

![Diện tích dưới scale là phase còn tiến](images/math_phase_stop.png)

**Đọc hình** — Scale giảm từ 0,6 về 0 trong 4 s simulation. Diện tích tam giác là 1,2 s phase. [SVG phóng lớn](images/math_phase_stop.svg)

Lookahead khi chưa có grant dùng quãng phase cần để giảm scale về 0. Nếu ρ̇=−γ hằng, thời gian dừng scale là ρ/γ, tích phân diện tích tam giác cho Δτ_stop=ρ²/(2γ). Đây là nguồn gốc biểu thức `scale ** 2 / (2 * phase_slew_per_s)` trong điều kiện chờ grant.

FAULT là nhánh riêng. Fleet chốt scale về 0, giảm norm vận tốc bằng emergency_brake×Δt và giữ reservation. Resume không xóa fault đã chốt.

**Ánh xạ code** gồm `ParallelFleet.tick()` và `set_paused()`. [Phase và fault](../fleet/parallel_fleet.py)

### I. Từ tối ưu đường đi đến A* — Câu 14 và 29

**Mạch suy luận** — Chi phí cạnh → g(n) → heuristic h(n) → ưu tiên f(n) → truy parent.

![Đường đi và chi phí](images/astar_routes.png)

**Ví dụ đọc hình** — Đồ thị ví dụ có tuyến S–A–G dài 5 m và S–B–G dài 7 m. Nếu cả hai khả dụng và không có cạnh khác, đường ngắn nhất dài 5 m.

Các bước dưới đây giải thích nguồn gốc từng biểu thức trong hình.

Định nghĩa chi phí đường P là tổng chiều dài cạnh, C(P)=Σ length(edge). Gọi g(n) là chi phí tốt nhất hiện biết từ start đến n và h(n) là khoảng cách thẳng từ n đến goal. Bất đẳng thức tam giác cho h(n) không vượt chiều dài bất kỳ đường nối n đến goal, nên h là cận dưới.

A* mở rộng theo f(n)=g(n)+h(n). Khi xét cạnh n→m, tính g_candidate=g(n)+length(n,m). Nếu nhỏ hơn g(m) đang lưu thì cập nhật parent và đưa ứng viên vào heap. Code bỏ heap entry có chi phí cũ để tránh mở rộng lại đường đã bị cải thiện.

Khi goal được lấy ra theo thứ tự ưu tiên này, truy parent để dựng tuyến. Đây là tối ưu chiều dài trên graph đã cung cấp. Lịch nhiều robot bổ sung thời gian chờ sau bước routing. Deadlock atomic được phòng bằng acquire toàn bộ bundle, còn timed tìm các thời điểm xuất phát dựa trên quỹ đạo.

**Ánh xạ code** gồm `astar()`, `TrafficManager.update()` và `TimedReservations.search()`. [A*](../planning/astar.py) · [Atomic arbitration](../fleet/traffic_manager.py) · [Timed search](../planning/timed_trajectory.py)

### J. Cách tự kiểm chứng từ công thức đến code

1. Xác định input và đơn vị ở docstring, ví dụ world velocity hay body velocity, simulation time hay phase time.
2. Viết công thức gốc và liệt kê giả thiết. Chọn một ví dụ nhỏ có thể tính bằng tay.
3. Theo các phép đổi hệ, tuyến tính hóa, đạo hàm hoặc giới hạn để thu biểu thức cuối.
4. Đối chiếu biến trong hàm với ký hiệu và kiểm call site truyền giá trị nào. Ví dụ `brake` trong ACC timed nhận giá trị coordination.
5. Kiểm điều kiện biên như vận tốc 0, gap≤margin, Δr=0, hết thời gian plan hoặc chưa nhận mẫu đầu.
6. Phân biệt kết quả toán học của mô hình với đại lượng evaluator đo và kết quả chạy simulator được lưu.

Các biểu thức trong phần này đã được rà theo source của các module được dẫn. Các test hiện có là điểm bắt đầu để tái lập. Báo cáo lịch sử vẫn giữ phạm vi và ngày chạy của chúng.

<a id="11-hai-robot-cung-den-tram"></a>
## 11. Hai robot cùng đến một trạm, từ tuyến đường đến chuyển động

### 11.1. Mobile robot di chuyển theo những bước nào\

**Câu hỏi bảo vệ** — Khi giao cho hai mobile robot cùng đến vị trí A, hệ thống lập đường, tránh nhau và tạo chuyển động bằng cách nào\

Luồng chính của timed mode là task → route → trajectory → reservation → tracking → adapter → Lua bridge. Mỗi tầng bổ sung một điều kiện để robot có thể thực hiện nhiệm vụ.

| Tầng | Câu hỏi được giải quyết | Kết quả |
| --- | --- | --- |
| Task | Robot nào đến trạm nào, mang tải bao nhiêu\ | Nhiệm vụ trong hàng đợi |
| A* routing | Đi qua các nút nào để đến trạm và về home\ | Danh sách node |
| Trajectory | Tại mỗi phase, robot dự kiến ở tọa độ nào\ | Hàm vị trí tham chiếu theo phase |
| Timed reservation | Quỹ đạo đó có xung đột với robot khác\ | Plan được commit hoặc nhiệm vụ tiếp tục chờ |
| Tracking | Với vị trí ước lượng hiện tại, tick này cần vận tốc nào\ | Lệnh world `[vx, vy, yaw_rate]` |
| Adapter và bridge | Áp dụng lệnh vào simulator như thế nào\ | Pose robot được cập nhật qua một bước mô phỏng |

Robot có thể đã tìm được route và vẫn phải chờ lịch. Robot đã có lịch còn cần grant khớp task/token, định vị hợp lệ và các điều kiện vận hành cho phép tiến.

**Câu trả lời ngắn khi bảo vệ** — Hệ thống dùng A* tìm tuyến trên graph kho, tạo quỹ đạo vị trí theo phase, kiểm tra khoảng cách giữa các quỹ đạo để chọn thời điểm xuất phát, rồi dùng vị trí ước lượng để tính vận tốc bám. Hai robot cùng tới A được bố trí dùng vùng chung tại những phase đủ khoảng cách.

Luồng thực thi nằm trong `RobotAgent.assign()`, `ParallelFleet._assign()`, `ParallelFleet.tick()` và `CoppeliaSimAdapter.step()`. [Ghép tuyến](../robot/robot_agent.py) · [Điều phối và tracking](../fleet/parallel_fleet.py) · [Adapter](../adapters/coppeliasim_adapter.py)

### 11.2. Ví dụ cụ thể trên graph của project

Ví dụ lấy tham số robot từ `robots.json`, áp dụng `robot_overrides` của scenario `interactive`, chọn hai robot AMR_01 và AMR_02, tải mỗi robot bằng 0 kg. Mỗi nhiệm vụ gồm một lần phục vụ tại Pickup_A rồi trở về home riêng. Đây là ví dụ hai robot với cấu hình chuyển động của interactive. Scenario interactive nguyên bản khai báo ba robot.

Đặt A = Pickup_A. Trong cấu hình kho, Pickup_A ánh xạ đến node MW.

| Địa điểm | Node | Tọa độ world XY (m) |
| --- | --- | --- |
| Vị trí đỗ robot 01 | Home_01 | (−8,1; 0) |
| Vị trí đỗ robot 02 | Home_02 | (0; 5,5) |
| Trạm chung A | MW | (−7; 0) |
| Giao điểm giữa kho | MC | (0; 0) |
| Giao điểm phía bắc | NC | (0; 4,5) |
| Giao điểm tây bắc | NW | (−7; 4,5) |

![Tuyến đi và về của hai robot cùng đến Pickup_A, vẽ theo tọa độ graph của kho](images/two_robots_pickup_a_routes.png)

**Đọc hình** — Màu xanh dương là robot 01, xanh lục là robot 02. Nét liền biểu diễn chiều đi, nét đứt biểu diễn chiều về. Cạnh nhạt thể hiện các kết nối graph. Mũi tên được dịch nhẹ để đọc hai chiều, các vị trí node dùng cùng tỷ lệ. Khi dựng ảnh, tọa độ SVG y được đảo dấu để world +y hướng lên. [Bản SVG phóng lớn](images/two_robots_pickup_a_routes.svg)

A* tìm đường bằng

$$
f(n)=g(n)+h(n),\qquad h(n)=\sqrt{(x_n-x_A)^2+(y_n-y_A)^2}.
$$

$g(n)$ là tổng chiều dài cạnh từ start đến n. $h(n)$ là khoảng cách thẳng đến đích. Chi phí cạnh bằng khoảng cách Euclid giữa hai node nối với nhau. A* dùng heuristic này để tìm tuyến ngắn nhất theo tổng chiều dài trên graph.

Kết quả tính từ mã hiện tại cho ví dụ hai robot là

```text
AMR_01 đi   Home_01 → MW
AMR_01 về   MW → Home_01

AMR_02 đi   Home_02 → NC → MC → MW
AMR_02 về   MW → NW → NC → Home_02
```

Robot 01 đi 1,1 m mỗi chiều. Robot 02 đi 1 + 4,5 + 7 = 12,5 m đến A và về qua tuyến dài 7 + 4,5 + 1 = 12,5 m. Đường về của robot 02 cũng có thể đi qua MC với tổng chiều dài bằng nhau. Kết quả trên thể hiện cách A* xử lý các phương án bằng chi phí trong checkout này.

Sự khác nhau giữa tuyến đi và tuyến về trong ví dụ xuất phát từ tìm kiếm A*. Bộ lập lịch timed tiếp tục dùng tuyến đã xây, rồi thử dịch departure để tránh xung đột. Chi phí A* hiện tính chiều dài, còn tổng thời gian hoàn thành chịu thêm thời gian chờ, phục vụ, tải và slowdown.

Tọa độ và alias nằm trong cấu hình kho. `RobotAgent.assign()` ghép tuyến đi, các điểm phục vụ và tuyến về. [Warehouse](../config/warehouse.json) · [A*](../planning/astar.py) · [Robot agent](../robot/robot_agent.py)

### 11.3. Từ một đoạn đường đến hàm vị trí theo thời gian

![Minh họa 11.3](images/quintic_profile.png)

**Đọc hình** — Đồ thị chuẩn hóa giải thích s(u). Ví dụ đoạn 1,1 m bên dưới dùng thời lượng T≈4,791 s riêng.

Xét đoạn từ $\mathbf p_a$ đến $\mathbf p_b$, bắt đầu tại phase $\tau_0$, kéo dài T giây phase. Đặt

$$
u=\operatorname{clip}\left(\frac{\tau-\tau_0}{T},0,1\right),\qquad s(u)=10u^3-15u^4+6u^5.
$$

Vị trí tham chiếu trên đoạn là

$$
\mathbf p_{\mathrm{ref}}(\tau)=\mathbf p_a+s(u)(\mathbf p_b-\mathbf p_a).
$$

Tại đầu đoạn u = 0, robot có tham chiếu ở $\mathbf p_a$. Tại cuối đoạn u = 1, tham chiếu ở $\mathbf p_b$. Tại giữa đoạn u = 0,5, s = 0,5. Hai đạo hàm đầu của s theo u bằng 0 tại hai đầu đoạn, nên quỹ đạo có vận tốc và gia tốc tham chiếu bằng 0 ở đầu/cuối.

Với L là chiều dài đoạn, thời lượng được chọn từ ba giới hạn

$$
T=\max\left(\frac{1{,}875L}{v_{\lim}},\sqrt{\frac{(10/\sqrt{3})L}{0{,}5a_{\lim}}},\sqrt[3]{\frac{60L}{0{,}5j_{\lim}}}\right).
$$

$v_{\lim}$ tính bằng m/s, $a_{\lim}$ bằng m/s² và $j_{\lim}$ bằng m/s³. Jerk là tốc độ thay đổi gia tốc. Hệ số 0,5 trong hai cận sau là `PROFILE_LIMIT_FRACTION` hiện có, dành dư địa gia tốc và jerk của quỹ đạo tham chiếu.

Ví dụ robot 01 đi từ Home_01 đến MW, L = 1,1 m. Với tải 0 kg và các override của interactive, $v_{\lim}=2$, $a_{\lim}=0{,}8$, $j_{\lim}=1{,}2$. Scenario đặt `edge_speed_mps=2`, thay giới hạn tốc độ từng cạnh khi dựng trajectory. Ba cận thời lượng xấp xỉ 1,031 s, 3,985 s và 4,791 s. Do đó T ≈ 4,791 s phase.

Nếu robot khởi hành tại $\tau_0=0{,}5$, nó có tham chiếu đến MW tại (\tau≈5{,}291). Thêm 1 s phục vụ rồi 4,791 s trở về cho thời điểm kết thúc plan (\tau≈11{,}083). Các số này xuất hiện ở biểu đồ lịch bên dưới.

Các giới hạn tải được tính trong `limits()`, các đoạn bậc năm được tạo trong `Trajectory`. Phần suy luận đạo hàm và điều kiện biên đã có ở [Mục 10](#10-suy-luan), phần C. [Profile tải](../robot/motion_profile.py) · [Trajectory](../planning/timed_trajectory.py) · [Interactive](../config/scenarios/interactive.json)

### 11.4. Hai robot đến cùng A nhưng vẫn có thể khởi hành đồng thời

Để so sánh rõ, cả hai lời gọi planner trong ví dụ yêu cầu departure tại phase 0,50 s. Bộ lập lịch commit plan của AMR_01 trước, rồi tìm plan của AMR_02 theo tập kế hoạch hiện có.

![Lịch đi, phục vụ và về của hai robot, so sánh thời gian phục vụ một giây và hai mươi giây phase](images/two_robots_pickup_a_schedule.png)

**Đọc hình** — Trục ngang là phase time, dùng chung tỷ lệ từ 0 đến 80 s cho hai trường hợp. Thanh xám là chờ tại home, thanh màu robot là di chuyển, màu vàng là phục vụ tại A. Số thập phân trong hình dùng dấu chấm. [Bản SVG phóng lớn](images/two_robots_pickup_a_schedule.svg)

Với `service_s=1`, kế hoạch tính được là

| Robot | Departure (s phase) | Phục vụ tại A (s phase) | Về home theo plan (s phase) |
| --- | ---: | ---: | ---: |
| AMR_01 | 0,50 | 5,291–6,291 | 11,083 |
| AMR_02 | 0,50 | 23,253–24,253 | 47,005 |

Robot 01 gần A hơn và đã trở về trước khi robot 02 tới A. Kiểm tra khoảng cách trên toàn plan chấp nhận departure ban đầu cho cả hai. Hai robot được chạy đồng thời vì vị trí của chúng tại cùng phase vẫn đủ cách nhau.

Giữ nguyên tuyến và giới hạn chuyển động, tăng riêng `service_s` thành 20 s cho cả hai robot để minh họa xung đột. Đây là giả thiết của trường hợp thứ hai. Cấu hình interactive trong repo vẫn có `service_s=1`.

Nếu AMR_02 vẫn khởi hành tại 0,50 thì nó đến A tại 23,253, trong khi AMR_01 phục vụ ở A từ 5,291 đến 25,291. Hai khoảng phục vụ chồng nhau và ứng viên bị từ chối.

Planner thử các departure

$$
\tau_{\mathrm{start},2}=0{,}50+k\cdot0{,}50,\qquad k=0,1,2,\ldots
$$

Ứng viên đầu tiên được chấp nhận trong ví dụ này có k = 13, tức departure = 7,00 s phase.

| Robot | Departure (s phase) | Phục vụ tại A (s phase) | Về home theo plan (s phase) |
| --- | ---: | ---: | ---: |
| AMR_01 | 0,50 | 5,291–25,291 | 30,083 |
| AMR_02 | 7,00 | 29,753–49,753 | 72,505 |

AMR_02 chờ thêm 6,50 s phase tại home, rồi đi theo cùng tuyến. Nó đến A sau khi AMR_01 đã rời trạm đủ xa. Thời điểm AMR_02 tới A còn sớm hơn lúc AMR_01 về home, nên hai robot vẫn có thể cùng thực hiện nhiệm vụ.

**Điểm cần giải thích khi bảo vệ** — Chỉ kiểm hai khoảng phục vụ tại A chưa đủ. Planner còn xét toàn bộ chuyển động tiếp cận, rời trạm và trở về. Điều kiện chấp nhận dựa trên khoảng cách giữa các quỹ đạo trong suốt lịch.

Khi không có ứng viên phù hợp trong horizon, hoặc tuyến bị robot đỗ cố định chặn, search báo lỗi để controller giữ nhiệm vụ chờ. Timed mode hiện dùng lập lịch ưu tiên theo thứ tự commit và chưa có rolling replanning tìm tuyến khác khi đang chạy. [Search và commit](../planning/timed_trajectory.py) · [Quản lý chờ](../fleet/parallel_fleet.py)

### 11.5. Công thức kiểm tra hai quỹ đạo có xung đột

![Minh họa 11.5](images/math_reservation_radius.png)

**Đọc hình** — R=0,48 m cho mỗi robot, cộng phần bù giữa mẫu 0,002 m vào tổng hai bán kính.

Gọi $\mathbf p_i(\tau)$ là tọa độ tham chiếu XY của robot i tại phase $\tau$. Khoảng cách giữa hai tâm robot là

$$
d_{ij}(\tau)=\|\mathbf p_i(\tau)-\mathbf p_j(\tau)\|.
$$

Mỗi robot được bao bởi circle bán kính r. Planner tăng bán kính thêm tracking envelope e, nên R = r + e. Với interactive, r = 0,40 m và e = 0,08 m cho R = 0,48 m.

Planner lấy mẫu hai quỹ đạo trên cùng lưới phase và kiểm cả chuyển động nội suy giữa các mẫu. Với vị trí tương đối tại đầu khoảng là $\mathbf r_0$ và thay đổi tương đối trên khoảng là $\Delta\mathbf r$, điểm gần nhau nhất trên hai đoạn nội suy ứng với

$$
\lambda^*=\operatorname{clip}\left(-\frac{\mathbf r_0\cdot\Delta\mathbf r}{\|\Delta\mathbf r\|^2},0,1\right),\qquad d_{\mathrm{chord}}=\|\mathbf r_0+\lambda^*\Delta\mathbf r\|.
$$

Khi $\Delta\mathbf r=0$, khoảng cách tương đối giữ nguyên. Code dùng mẫu số có chặn nhỏ để xử lý trường hợp này. Hàm `swept_minimum()` lấy khoảng cách nhỏ nhất trên các khoảng nội suy.

Ngưỡng chấp nhận của code là

$$
d_{\mathrm{chord,min}}\ge2R+\delta,\qquad \delta=\frac{a_{\mathrm{config}}\Delta\tau_{\mathrm{sample}}^2}{4}.
$$

Với $a_{\mathrm{config}}=0{,}8\ \mathrm{m/s^2}$, $\Delta\tau_{\mathrm{sample}}=0{,}1\ \mathrm{s}$, phần bù $\delta=0{,}002\ \mathrm m$. Ngưỡng là 0,962 m giữa hai tâm tham chiếu.

Trong trường hợp phục vụ 20 s, lịch được chấp nhận cho khoảng cách nội suy nhỏ nhất khoảng 0,963406 m, vừa vượt ngưỡng này. Đây là giá trị tính từ plan. Sai số định vị, bám và chuyển động thực tế còn phải được theo dõi khi thực thi.

Nếu hai robot cùng ở đúng tọa độ A tại cùng một phase, khoảng cách tâm bằng 0, nên lịch đó bị loại. Các vòng tròn tăng bán kính còn loại được trường hợp một robot vừa rời A nhưng vẫn quá gần robot đang tới.

Phần bù giữa mẫu dựa trên giả thiết gia tốc bị chặn. Quỹ đạo bậc năm được kiểm thông qua các đoạn nội suy có phần bù này. Đọc thêm hình giao nhau giữa mẫu và suy luận chuyển động tương đối ở [Mục 10](#10-suy-luan), phần G. [Kiểm tra khoảng cách](../planning/timed_trajectory.py)

### 11.6. Robot thực hiện lịch bằng đồng hồ nào\

![Minh họa 11.6](images/phase_clock.png)

**Đọc hình** — Mốc trong plan là phase. Simulation time đạt mốc đó phụ thuộc scale theo thời gian.

Timed mode dùng phase chung $\tau$, với hệ số scale $\rho$ liên hệ phase time và simulation time

$$
\rho=\frac{d\tau}{dt_{\mathrm{sim}}},\qquad \tau_{k+1}=\tau_k+\rho_k\Delta t.
$$

Nếu $\rho=1$, mỗi giây simulation tiến một giây phase. Nếu $\rho=0{,}5$, mỗi giây simulation chỉ tiến nửa giây phase. Vì vậy các thời điểm 5,291 hoặc 29,753 trong bảng là mốc lịch. Thời gian simulation đạt các mốc đó phụ thuộc diễn biến scale.

Khi cảm biến thấy gap giảm hoặc người vận hành pause, controller giảm scale chung theo slew cấu hình. Tất cả plan dùng cùng phase nên tham chiếu của các robot vẫn được lấy tại cùng một tiến độ lịch. Grant chưa đến, localization invalid và planning đang chạy cũng có thể làm phase chậm hoặc dừng.

Thứ tự này giúp giữ quan hệ giữa các plan khi slowdown. Khả năng thực hiện còn phụ thuộc tracking và chính sách lỗi. Nếu sai lệch vượt envelope hoặc định vị không đạt điều kiện, timed fleet chốt FAULT và giảm vận tốc theo profile lỗi.

Hình phase clock và phép suy luận theo quy tắc dây chuyền nằm ở [Mục 10](#10-suy-luan), phần H. [Phase và fault](../fleet/parallel_fleet.py)

### 11.7. Từ vị trí ước lượng đến lệnh vận tốc và chuyển động trong scene

![Minh họa 11.7](images/tracking_feedback.png)

**Đọc hình** — Sơ đồ số minh họa phản hồi sai số. Các giá trị 1 m và 1,1 m là ví dụ 1D, độc lập với tọa độ hai robot trong mục 11.2.

Trong interactive, mô hình L2 sinh ranges tới các anchor rồi giải vị trí XY. Bộ điều khiển dự đoán/cập nhật vị trí từ lệnh trước và phép đo được chọn. Gọi $\hat{\mathbf p}_k$ là vị trí dự đoán của controller tại tick k.

Biểu thức vận tốc mong muốn trước bước giới hạn trong timed tracking có thể viết lại từ code thành

$$
\mathbf v^*_k=\frac{\mathbf p_{\mathrm{ref}}(\tau_{k+1})-\mathbf p_{\mathrm{ref}}(\tau_k)}{\Delta t}+K\left(\mathbf p_{\mathrm{ref}}(\tau_k)-\hat{\mathbf p}_k\right).
$$

Phần đầu đưa robot tiến theo lịch. Phần sau hiệu chỉnh sai lệch vị trí về quỹ đạo. K có đơn vị s⁻¹. `_track()` tiếp tục chặn độ lớn vận tốc và độ lớn thay đổi vận tốc theo profile. Khi gia tốc là a, mỗi tick có cận $\|\Delta\mathbf v\|\le a\Delta t$. Nhánh giảm tốc dùng cận phanh của profile.

Cảm biến gap và ACC giới hạn tốc độ dựa trên mô hình khoảng cách dừng

$$
D=M+vT_{\mathrm{reaction}}+\frac{v^2}{2b}.
$$

M là margin đã xét bất định, b là giảm tốc dương được truyền vào ACC. Trong timed coordination, call site dùng `coordination_deceleration_mps2`. Giới hạn ACC góp phần hạ scale chung. Phần suy luận và ví dụ D safety đã có ở Mục 10, phần B.

Python gửi $[v_x,v_y,\omega]$ qua adapter. Lua cập nhật pose theo bước simulation

$$
x_{k+1}=x_k+v_x\Delta t,\qquad y_{k+1}=y_k+v_y\Delta t,\qquad \theta_{k+1}=\theta_k+\omega\Delta t.
$$

Chuyển động scene hiện là kinematic. Lua cập nhật vị trí và hướng thân trực tiếp, đồng thời quay wheel joints theo công thức mecanum. Timed controller giữ yaw rate bằng 0, nên robot có thể đổi hướng di chuyển trên mặt phẳng và đi ngang khi thân giữ hướng cũ.

Hoàn thành plan còn được kiểm tra bằng điều kiện về home trong tolerance và vận tốc nhỏ trước khi ghi task completed. Kết thúc phục vụ tại A là một mốc giữa hành trình. Task còn hành trình trở về.

Mã tracking, cảm biến và bước tích phân nằm ở các thành phần sau. [Tracking và phase](../fleet/parallel_fleet.py) · [ACC](../robot/adaptive_cruise.py) · [L2 localization](../localization/uwb_simulator.py) · [Lua actuation](../simulation/scripts/fleet_bridge.lua)

### 11.8. Trả lời các câu hỏi phản biện từ ví dụ

| Câu hỏi | Cách diễn giải đúng với implementation |
| --- | --- |
| Hai robot cùng nhận đích A có đến cùng lúc không\ | Planner chỉ chấp nhận lịch đủ khoảng cách. Cùng điểm đích có thể dùng ở những khoảng phase khác nhau. |
| Có phải luôn cho một robot hoàn thành rồi robot kia mới đi\ | Timed mode cho phép chạy đồng thời khi toàn lịch đáp ứng kiểm tra. Trường hợp 20 s có robot 02 khởi hành tại 7,00 khi robot 01 vẫn phục vụ tại A. |
| Tại sao robot 01 được lập lịch trước trong ví dụ\ | Script bên dưới commit AMR_01 trước. Controller thực tế duyệt agents và xử lý các task theo trạng thái hiện tại. Đọc TIMED_GRANT của run để xác định thứ tự. |
| Có tự tìm đường vòng nếu lịch bị chặn không\ | Search timed hiện thử departure trên route đã có. Tuyến có thể tiếp tục chờ nếu không tìm được lịch. |
| UWB có tự tránh robot khác không\ | UWB cung cấp estimate cho điều khiển. Reservation xét quỹ đạo của đội, local sensing và ACC phản ứng theo gap. |
| Lịch có phải bảo đảm an toàn robot thật không\ | Lịch dùng mô hình circle và envelope cùng các giả thiết sampling/giới hạn chuyển động. Phần cứng cần được kiểm chứng thêm về định vị, latency, phanh và các cơ chế an toàn. |
| Nếu chọn atomic thì ví dụ thay đổi thế nào\ | Atomic cấp toàn bundle đi và về. Hai nhiệm vụ chia sẻ tài nguyên phải chờ quyền theo hợp đồng atomic. Các thời gian trên hình là kết quả timed planner. |

### 11.9. Tái lập số liệu trên hình

Chạy đoạn Python sau từ thư mục gốc repository bằng Python của project. Trên Windows dùng `.venv/Scripts/python.exe`, Linux dùng `.venv/bin/python`. Đoạn này tính hai lịch trực tiếp bằng `TimedReservations.reserve()`, chưa khởi động simulator, UWB, grant transport, ACC hay vòng tracking.

```python
from pathlib import Path

from config.validation import load_json
from planning.astar import astar
from planning.graph import Graph
from planning.timed_trajectory import TimedReservations
from robot.motion_profile import limits

world = load_json(Path("config/warehouse.json"))
config = load_json(Path("config/robots.json"))
scenario = load_json(Path("config/scenarios/interactive.json"))
config.update(scenario["robot_overrides"])
graph = Graph(world)
homes = {
    f"AMR_{index:02}": (
        graph.nodes[f"Home_{index:02}"].x,
        graph.nodes[f"Home_{index:02}"].y,
    )
    for index in (1, 2)
}

for service_s in (1, 20):
    reservations = TimedReservations(graph, homes, config)
    print("service_s", service_s)
    for index in (1, 2):
        robot_id = f"AMR_{index:02}"
        home_id = f"Home_{index:02}"
        outbound = astar(graph, home_id, "Pickup_A")
        inbound = astar(graph, "Pickup_A", home_id)
        route = outbound + inbound[1:]
        service_indices = {len(outbound) - 1: True}
        plan = reservations.reserve(
            robot_id, route, 0.5, limits(config, 0),
            service_indices, service_s, scenario["edge_speed_mps"],
        )
        service_intervals = [
            (round(segment.start, 3), round(segment.end, 3))
            for segment in plan.segments
            if segment.service
        ]
        print(
            robot_id, route, round(plan.start, 3),
            service_intervals, round(plan.end, 3),
        )
```

Để so với phiên dashboard thực tế, đọc các event TIMED_GRANT, cấu hình hiệu lực và thời điểm submit của chính run đó. Robot thứ ba, payload, thứ tự giao nhiệm vụ và trạng thái phase đều có thể làm lịch khác ví dụ hai robot. Hình và bảng ở mục này ghi nhận kết quả tính offline ngày 04/12/2026.
