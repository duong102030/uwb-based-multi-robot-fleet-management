# UWB-Based Autonomous Mobile Robot for Indoor Logistics

> **Tài liệu tham chiếu dự án:** Mô phỏng kho hàng và quản lý, điều phối nhiều robot di động bằng **CoppeliaSim Edu**.

| Thuộc tính | Nội dung |
| --- | --- |
| Tên tài liệu | `REFERENCE.md` |
| Phiên bản tài liệu | 1.1 |
| Ngày cập nhật | 06/10/2026 |
| Trạng thái | Đã triển khai baseline kinematic và các tùy chọn UWB/dashboard; đối chiếu hiện trạng ở mục 16 |
| Nền tảng mô phỏng | **CoppeliaSim Edu** |
| Baseline phần mềm dự kiến | CoppeliaSim Edu 4.10.x, Python 3, ZeroMQ Remote API |
| Môi trường phát triển dự kiến | Ubuntu 24.04 |
| Quy mô mục tiêu ban đầu | Kho hàng 18 × 12 m, 3 AMR, 4 cụm kệ, 2 vùng xung đột, 4 UWB anchor placeholders |
| Đầu ra trọng tâm | Scene `.ttt` chạy trong CoppeliaSim Edu, mã nguồn điều khiển, cấu hình và kết quả kiểm thử |

## Mục lục

1. [Tổng quan dự án](#1-tổng-quan-dự-án)
2. [Mục tiêu và phạm vi](#2-mục-tiêu-và-phạm-vi)
3. [Nền tảng CoppeliaSim Edu](#3-nền-tảng-coppeliasim-edu)
4. [Thiết kế warehouse](#4-thiết-kế-warehouse)
5. [Mô hình robot](#5-mô-hình-robot)
6. [Kiến trúc phần mềm](#6-kiến-trúc-phần-mềm)
7. [Lập kế hoạch đường đi và điều phối giao thông](#7-lập-kế-hoạch-đường-đi-và-điều-phối-giao-thông)
8. [Trạng thái và giao tiếp](#8-trạng-thái-và-giao-tiếp)
9. [Định vị UWB mô phỏng](#9-định-vị-uwb-mô-phỏng)
10. [Hiển thị và ghi dữ liệu](#10-hiển-thị-và-ghi-dữ-liệu)
11. [Cấu trúc mã nguồn dự kiến](#11-cấu-trúc-mã-nguồn-dự-kiến)
12. [Lộ trình triển khai](#12-lộ-trình-triển-khai)
13. [Kiểm thử và đánh giá](#13-kiểm-thử-và-đánh-giá)
14. [Sản phẩm bàn giao và hướng mở rộng](#14-sản-phẩm-bàn-giao-và-hướng-mở-rộng)
15. [Tài liệu tham khảo](#15-tài-liệu-tham-khảo)
16. [Hiện trạng triển khai](#16-hiện-trạng-triển-khai)

## 1. Tổng quan dự án

Dự án xây dựng một hệ thống mô phỏng vận chuyển hàng hóa trong kho bằng nhiều robot di động tự hành (Autonomous Mobile Robot — AMR). **Toàn bộ môi trường kho, robot và quá trình di chuyển sẽ được mô phỏng trực tiếp trong CoppeliaSim Edu.**

Một Fleet Manager độc lập tiếp nhận nhiệm vụ, xác định tuyến đường và phối hợp chuyển động giữa các robot. Các robot phải đi đến đúng trạm, chờ khi tài nguyên giao thông đang được sử dụng và tiếp tục di chuyển khi được cấp quyền. Khi phát hiện vật cản, bộ điều khiển an toàn cục bộ có quyền dừng robot bất kể quyết định điều phối.

Trong giai đoạn đầu, robot sử dụng vị trí thực do simulator cung cấp để kiểm chứng navigation và traffic management. Sau đó, dự án bổ sung mô hình định vị UWB để nghiên cứu ảnh hưởng của sai số vị trí, độ trễ và mất dữ liệu đến hiệu quả điều phối.

Tài liệu này mô tả thiết kế mục tiêu. Các kích thước, cấu hình, đường dẫn mã nguồn và tiêu chí nghiệm thu dưới đây là baseline đề xuất; chỉ được xem là đã triển khai sau khi có mã nguồn, scene và bằng chứng kiểm thử tương ứng.

## 2. Mục tiêu và phạm vi

### 2.1. Mục tiêu chính

- Dựng warehouse có sàn, tường, kệ hàng, trạm nhận/trả hàng, làn di chuyển và vùng giao cắt.
- Mô phỏng robot có khả năng di chuyển đa hướng, hướng tới cấu hình 4 bánh mecanum của robot thật.
- Điều khiển robot hoàn thành nhiệm vụ đi qua chuỗi trạm, ví dụ `Pickup_A → Drop_A`.
- Xây dựng Fleet Manager tập trung, tách biệt với controller của từng robot.
- Quản lý quyền sử dụng giao lộ, node và đoạn đường để xử lý xung đột giữa nhiều robot.
- Bổ sung dừng an toàn khi gặp vật cản và khi dữ liệu điều khiển không còn hợp lệ.
- Đánh giá ảnh hưởng của định vị UWB và chất lượng truyền thông bằng dữ liệu thực nghiệm.

### 2.2. Phân chia phạm vi

| Giai đoạn | Phạm vi |
| --- | --- |
| Milestone đầu tiên | Warehouse, 1 robot chạy theo waypoint, sau đó 2 robot tranh chấp `X1`; dùng ground truth |
| Baseline V1 | 3 AMR, graph navigation, A*, reservation, xử lý xung đột node/edge, local safety cơ bản, log và hiển thị trạng thái |
| Mở rộng nghiên cứu | UWB noise, range-based localization, delay, packet loss, heartbeat timeout, đánh giá nhiều lần chạy |
| Mở rộng tiếp theo | 5–10 robot, dashboard, điều phối phân tán, tích hợp robot thật |

### 2.3. Giới hạn của baseline

- Nhận/trả hàng ban đầu được biểu diễn bằng thời gian phục vụ tại trạm; chưa mô phỏng tay gắp hoặc nâng tải.
- Chưa yêu cầu mô phỏng chi tiết ma sát, độ trượt và tiếp xúc của từng roller mecanum.
- Chưa mô phỏng đầy đủ propagation, multipath và đặc tính RF của UWB.
- Chưa triển khai ROS 2 hoặc điều phối phân tán trong milestone đầu tiên.
- Kết quả không va chạm trong mô phỏng là bằng chứng cho các kịch bản đã thử, không phải chứng nhận an toàn cho robot thật.

## 3. Nền tảng CoppeliaSim Edu

### 3.1. Vai trò của simulator

**CoppeliaSim Edu là nền tảng thực thi simulation của dự án**, đảm nhiệm việc dựng scene, hiển thị robot, cập nhật chuyển động và cung cấp dữ liệu môi trường. Python đảm nhiệm logic điều phối bên ngoài và giao tiếp với simulator qua ZeroMQ Remote API.

| Thành phần | Nơi thực thi | Trách nhiệm |
| --- | --- | --- |
| Warehouse và robot | CoppeliaSim Edu | Mô hình không gian, vật cản, chuyển động và cảm biến mô phỏng |
| Fleet Manager | Python trên máy tính | Quản lý đội robot, nhiệm vụ và điều phối |
| Robot Agent | Python hoặc controller gắn với model | Theo tuyến đường, quản lý trạng thái, tạo lệnh chuyển động |
| Simulator adapter | Python + ZeroMQ Remote API | Đọc trạng thái, gửi lệnh, điều khiển tiến trình simulation |
| Dashboard | Thành phần mở rộng | Giao nhiệm vụ và giám sát; không thay thế simulator |

ZeroMQ Remote API hỗ trợ ứng dụng ngoài điều khiển CoppeliaSim và chạy đồng bộ theo từng bước mô phỏng. Scene được lưu ở định dạng `.ttt`; model robot tái sử dụng được lưu ở định dạng `.ttm`. Xem [T2] và [T3].

### 3.2. Phiên bản và điều kiện sử dụng

Baseline dự kiến là **CoppeliaSim Edu 4.10.x**. Đây là phiên bản mục tiêu của dự án, không phải tuyên bố về phiên bản mới nhất. Khi triển khai cần ghi lại chính xác phiên bản, revision, physics engine và phiên bản Python client đã kiểm thử.

CoppeliaSim Edu chỉ dành cho đối tượng giáo dục được quy định trong giấy phép, như sinh viên, giáo viên và giảng viên tại trường học/đại học; không dùng thương mại. Việc sử dụng cho đề tài cần phù hợp điều kiện đó. Xem [T1].

### 3.3. Nguyên tắc thực thi

- Dùng simulation time làm mốc cho ETA, timeout và log trong thí nghiệm đồng bộ.
- Chỉ một thành phần điều khiển việc tiến bước simulation để tránh xung đột giữa các client.
- Tách adapter của CoppeliaSim khỏi thuật toán A*, reservation và task scheduling.
- Cố định timestep, cấu hình và random seed cho từng lần chạy cần tái lập.
- Chọn physics engine sau khi kiểm thử model robot; không mặc định mọi model mecanum đều hoạt động tương đương trên mọi engine.

## 4. Thiết kế warehouse

### 4.1. Hệ tọa độ và kích thước

Quy ước gốc tọa độ tại tâm sàn; trục `X` theo chiều dài kho, `Y` theo chiều rộng, `Z` hướng lên. Đơn vị chuẩn: mét, giây và radian. Mặt sàn sử dụng làm mốc `z = 0`.

| Thành phần | Thông số khởi tạo đề xuất |
| --- | --- |
| Warehouse | 18 × 12 m; miền làm việc xấp xỉ `x ∈ [-9, 9]`, `y ∈ [-6, 6]` |
| Floor | 18 × 12 × 0,1 m; mặt trên tại `z = 0` |
| Kệ hàng | 4 cụm; mỗi cụm khoảng 4 × 1,2 × 2 m |
| Robot | Footprint ban đầu khoảng 0,6 × 0,5 m |
| Lane | Bề rộng thiết kế khoảng 1,8–2,0 m; kiểm tra khoảng hở theo footprint |
| Conflict zones | `X1`, `X2`; kích thước phải bao phủ các quỹ đạo xung đột và khoảng dự phòng |
| UWB anchors | 4 vị trí gần góc kho; tọa độ và chiều cao lưu trong cấu hình |

Lane width không tự động bảo đảm hai robot đi ngược chiều có thể tránh nhau. Mặc định, đoạn đường hẹp được quản lý như một tài nguyên độc quyền cho đến khi có kiểm thử hình học và điều khiển chứng minh khả năng đi đồng thời.

### 4.2. Bố trí đề xuất

Các tọa độ dưới đây biểu diễn tâm kệ hoặc điểm đích của robot trong mặt phẳng XY.

| Đối tượng | Tọa độ XY dự kiến (m) | Vai trò |
| --- | --- | --- |
| `Rack_A` | `(-3.5, 2.25)` | Kệ phía trên bên trái |
| `Rack_B` | `(3.5, 2.25)` | Kệ phía trên bên phải |
| `Rack_C` | `(-3.5, -2.25)` | Kệ phía dưới bên trái |
| `Rack_D` | `(3.5, -2.25)` | Kệ phía dưới bên phải |
| `Pickup_A` | `(-7, 0)` | Trạm nhận hàng bên trái |
| `Pickup_B` | `(0, 4.5)` | Trạm nhận hàng phía trên |
| `Station_C` | `(-7, -4.5)` | Trạm trung chuyển phía dưới bên trái |
| `Drop_A` | `(7, 0)` | Trạm trả hàng bên phải |
| `Drop_B` | `(7, -4.5)` | Trạm trả hàng phía dưới bên phải |
| `X1` | `(0, 0)` | Giao lộ trung tâm |
| `X2` | `(0, -4.5)` | Giao lộ phía dưới |

Graph ban đầu dùng các tuyến ngang tại `y = 4.5`, `y = 0`, `y = -4.5` và tuyến dọc tại `x = -7`, `x = 0`, `x = 7`. Node đặt tại các giao điểm. Vị trí đỗ/sạc bổ sung phải nằm ngoài vùng giao cắt và có nhánh tiếp cận riêng.

Các lane và conflict zone là lớp hiển thị/tài nguyên logic, không phải vật cản vật lý. Khi dựng bằng shape, cần vô hiệu hóa tính dynamic, respondable và việc tham gia phát hiện vật cản/collision không mong muốn. Sàn, tường, kệ và thân robot được cấu hình riêng theo mục đích kiểm thử.

### 4.3. Tổ chức scene

| Nhóm trong scene | Nội dung |
| --- | --- |
| `Warehouse/Environment` | Floor, Walls |
| `Warehouse/Racks` | Rack_A, Rack_B, Rack_C, Rack_D |
| `Warehouse/Stations` | Pickup_A, Pickup_B, Station_C, Drop_A, Drop_B, vị trí đỗ/sạc |
| `Warehouse/Traffic` | Lane markers, ConflictZone_X1, ConflictZone_X2 |
| `Warehouse/Navigation` | Các Dummy waypoint và metadata graph |
| `Warehouse/UWB` | Anchor_01 đến Anchor_04 |
| `Warehouse/Robots` | AMR_01, AMR_02, AMR_03 |
| `Warehouse/Cameras` | Camera tổng quan và camera theo robot |

## 5. Mô hình robot

### 5.1. Cấu hình mục tiêu

Mỗi robot có chassis, 4 cụm bánh mecanum, cảm biến vật cản phía trước/bên hông và UWB tag. Cấu trúc model phải cho phép đọc pose của thân xe và gửi lệnh chuyển động qua một interface thống nhất.

| Thành phần robot thật dự kiến | Biểu diễn trong simulation |
| --- | --- |
| STM32F407VGT6 | Controller phần mềm; không giả lập firmware MCU ở baseline |
| 4 động cơ GB37-520 | Joint/actuator trong model động lực học |
| 4 bánh mecanum | Model đa hướng; hiệu chỉnh quy ước chiều bánh trước khi chạy navigation |
| MPU6050 | Orientation ground truth hoặc mô hình IMU có sai số ở giai đoạn sau |
| Cảm biến siêu âm | Proximity sensor với vùng phát hiện được cấu hình |
| DWM3001CDK | Interface định vị UWB mô phỏng; không phải giả lập đầy đủ phần cứng RF |
| ESP32/Wi-Fi | Transport adapter và mô hình delay/loss ở giai đoạn mở rộng |

### 5.2. Hai mức độ mô phỏng chuyển động

| Mức | Mục đích | Giới hạn |
| --- | --- | --- |
| Kinematic | Kiểm chứng waypoint, reservation và điều phối nhanh | Không dùng để kết luận về mô-men, độ trượt hoặc khả năng phanh vật lý |
| Dynamic | Kiểm chứng joint, wheel controller và tương tác với môi trường | Cần model, thông số khối lượng, ma sát và engine phù hợp |

Trong chế độ kinematic, robot vẫn phải được kiểm tra khoảng cách và va chạm hình học. Việc cập nhật pose không đồng nghĩa simulator sẽ tự ngăn robot xuyên qua vật cản.

### 5.3. Interface chuyển động

Lệnh chuyển động chuẩn gồm `vx`, `vy`, `wz`, lần lượt có đơn vị m/s, m/s và rad/s trong hệ tọa độ thân robot. Pose gồm `x`, `y`, `yaw` trong hệ tọa độ warehouse.

Mecanum controller chuyển lệnh thân xe thành tốc độ 4 bánh dựa trên bán kính bánh, kích thước chassis, hướng roller và chiều dương của từng joint. Cần kiểm tra riêng các chuyển động tiến, lùi, ngang trái/phải, quay hai chiều và đi chéo trước khi tích hợp navigation.

## 6. Kiến trúc phần mềm

```mermaid
flowchart TD
    Task["Nguồn nhiệm vụ / Dashboard"] --> Fleet["Fleet Manager"]
    Fleet --> Planner["Path Planner"]
    Fleet --> Traffic["Traffic Manager"]
    Traffic <--> Reserve["Reservation Table"]
    Fleet --> Agent["Robot Agents"]
    Traffic --> Agent
    Agent --> Nav["Navigation"]
    Nav --> Safety["Local Safety"]
    Safety --> Adapter["Motion Adapter / ZeroMQ"]
    Adapter <--> Sim["CoppeliaSim Edu"]
    Sim --> Sensors["Cảm biến vật cản"]
    Sensors --> Safety
    Sim --> Loc["Localization Adapter"]
    Loc --> Agent
    Agent --> Fleet
```

### 6.1. Trách nhiệm các module

| Module | Trách nhiệm chính |
| --- | --- |
| Task Scheduler | Nhận và phân công nhiệm vụ, quản lý hàng đợi công việc |
| Fleet Manager | Quản lý vòng đời robot và nhiệm vụ; phối hợp các module |
| Robot Registry | Lưu ID, trạng thái, pose, heartbeat và khả năng nhận việc |
| Path Planner | Tìm tuyến trên navigation graph bằng A* hoặc Dijkstra |
| Traffic Manager | Xét yêu cầu sử dụng tài nguyên, giải quyết xung đột và hàng đợi |
| Reservation Table | Lưu chủ sở hữu, trạng thái và thông tin reservation |
| Robot Agent | Thực thi nhiệm vụ của một robot, báo trạng thái và yêu cầu reservation |
| Navigation | Theo waypoint và tạo vận tốc mục tiêu |
| Local Safety | Giới hạn hoặc đưa lệnh vận tốc về 0 khi có điều kiện không an toàn |
| Localization Adapter | Cung cấp pose theo cùng cấu trúc từ ground truth hoặc UWB |
| Simulator Adapter | Chứa các lời gọi API đặc thù của CoppeliaSim |
| Logger/Evaluator | Ghi sự kiện, telemetry, collision và tính các chỉ số |

### 6.2. Nguyên tắc phân tách

Fleet Manager chạy độc lập trên máy tính; không đặt logic quản lý toàn đội vào script của `AMR_01`. Traffic Manager xử lý quyền sử dụng không gian, còn Local Safety xử lý điều kiện chuyển động tức thời.

Lệnh `GRANT` chỉ xác nhận quyền sử dụng tài nguyên. Robot chỉ chuyển động khi đồng thời có tuyến hợp lệ, quyền đi hợp lệ và điều kiện an toàn cục bộ cho phép.

## 7. Lập kế hoạch đường đi và điều phối giao thông

### 7.1. Navigation graph

Warehouse được biểu diễn bằng graph `G = (V, E)`: node là waypoint, trạm hoặc giao lộ; edge là đoạn đường robot được phép đi.

| Đối tượng | Trường thông tin dự kiến |
| --- | --- |
| Node | `id`, `x`, `y`, `type`, `resource_id` nếu có |
| Edge | `from`, `to`, `length_m`, `speed_limit_mps`, `direction`, `resource_id` |
| Route | Danh sách node theo thứ tự và các tài nguyên phải đi qua |

A* tìm đường theo chi phí khoảng cách hoặc thời gian. **Tuyến tìm được bằng A* chưa phải lịch di chuyển không xung đột**; Traffic Manager vẫn phải cấp quyền trước khi robot sử dụng tài nguyên chung.

### 7.2. Reservation và vùng xung đột

Mỗi tài nguyên độc quyền có tối đa một chủ sở hữu hợp lệ tại một thời điểm trong baseline.

| Trạng thái tài nguyên | Ý nghĩa |
| --- | --- |
| `FREE` | Có thể xét cấp cho robot trong hàng đợi |
| `RESERVED` | Đã cấp quyền; robot chưa xác nhận đi vào |
| `OCCUPIED` | Robot đang sử dụng tài nguyên |
| `BLOCKED` | Không đủ bằng chứng tài nguyên đã trống hoặc có sự cố |

Quy trình cơ bản:

1. Robot tiến đến điểm chờ nằm trước vùng xung đột với khoảng cách đủ để dừng.
2. Robot gửi yêu cầu reservation cho tài nguyên tiếp theo.
3. Traffic Manager cấp `GRANT` hoặc trả `WAIT`.
4. Robot kiểm tra Local Safety trước khi vào vùng đã được cấp quyền.
5. Khi đi vào, robot báo `ENTER`; tài nguyên chuyển sang `OCCUPIED`.
6. Khi toàn bộ footprint đã ra khỏi vùng, robot gửi `RELEASE`.
7. Manager giải phóng và xét robot tiếp theo trong hàng đợi.

Không dùng điều kiện “tâm robot đã qua giao lộ” làm bằng chứng đủ để release. Việc xác định đã ra khỏi vùng phải tính đến kích thước robot, khoảng dự phòng và độ tin cậy của vị trí.

### 7.3. Chính sách ưu tiên và lỗi

- Bắt đầu với hàng đợi FIFO; bổ sung ETA khi đã có logging ổn định.
- Khi dùng ETA, thêm aging theo thời gian chờ để giảm nguy cơ starvation; dùng robot ID làm tie-break ổn định nếu cần.
- Baseline không tự động thu hồi một quyền đã cấp chỉ vì robot khác có ETA nhỏ hơn. Thu hồi cần handshake xác nhận robot cũ đã dừng/chưa vào vùng.
- Mất heartbeat không chứng minh robot đã rời tài nguyên. Giữ `BLOCKED` hoặc tiếp tục khóa tài nguyên cho đến khi xác minh an toàn.
- Timeout chỉ kích hoạt xử lý sự cố; không tự động chuyển một vùng có thể còn robot thành `FREE`.
- Không cấp quyền vào giao lộ khi đầu ra đang bị chặn. Cần kiểm tra hoặc reserve cả không gian thoát phù hợp.

### 7.4. Các loại xung đột cần xử lý

| Xung đột | Ví dụ | Cơ chế dự kiến |
| --- | --- | --- |
| Intersection/node | Hai robot cùng vào `X1` | Reservation vùng giao cắt |
| Head-on | Hai robot đi ngược chiều trên lane hẹp | Khóa chung tài nguyên edge cho cả hai chiều |
| Swap | R1 đi A→B trong khi R2 đi B→A | Xét đồng thời edge và node đích |
| Following | Robot sau tiến quá gần robot trước | Giới hạn khoảng cách và tốc độ; hoặc khóa đoạn đường ở baseline |
| Station occupancy | Hai robot cùng đến một trạm | Reserve vị trí trạm và điểm chờ |
| Deadlock | Các robot giữ tài nguyên và chờ lẫn nhau | Phát hiện chu trình chờ; dùng điểm nhường hoặc lập lại kế hoạch |

Giải quyết được một giao lộ chưa đủ để kết luận đã giải quyết toàn bộ bài toán tránh va chạm đa robot.

## 8. Trạng thái và giao tiếp

### 8.1. Trạng thái nhiệm vụ robot

| Trạng thái | Ý nghĩa và điều kiện chuyển |
| --- | --- |
| `IDLE` | Chờ nhiệm vụ |
| `PLANNING` | Tìm tuyến; thành công thì chuyển `NAVIGATING` |
| `NAVIGATING` | Theo tuyến đến waypoint hoặc điểm yêu cầu reservation |
| `REQUESTING` | Chờ phản hồi từ Traffic Manager |
| `WAITING` | Đứng tại điểm chờ hợp lệ; chờ cấp quyền |
| `CROSSING` | Đang sử dụng tài nguyên được cấp; thoát hoàn toàn rồi release |
| `SERVICING` | Chờ hoàn thành thao tác nhận/trả hàng mô phỏng |
| `COMPLETED` | Hoàn thành nhiệm vụ |
| `FAULT` | Lỗi cần dừng và xử lý |

`SAFETY_STOP` nên là trạng thái an toàn độc lập có thể phủ lên `NAVIGATING` hoặc `CROSSING`. Robot dừng trong zone vẫn giữ quyền chiếm dụng zone; không release chỉ vì tốc độ bằng 0.

### 8.2. Thông điệp ứng dụng

| Message | Hướng truyền | Mục đích |
| --- | --- | --- |
| `TASK_ASSIGN` | Manager → Robot | Giao nhiệm vụ |
| `ROBOT_STATUS` | Robot → Manager | Báo pose, tốc độ, trạng thái và target |
| `HEARTBEAT` | Robot → Manager | Theo dõi kết nối |
| `RESERVE_REQUEST` | Robot → Manager | Xin quyền sử dụng tài nguyên |
| `RESERVE_GRANT` | Manager → Robot | Cấp quyền kèm token |
| `RESERVE_WAIT` | Manager → Robot | Yêu cầu chờ |
| `ENTER` | Robot → Manager | Xác nhận vào vùng |
| `RELEASE` | Robot → Manager | Xác nhận thoát hoàn toàn |
| `FAULT_REPORT` | Robot → Manager | Báo lỗi hoặc dừng an toàn |

Ví dụ payload yêu cầu; các số chỉ minh họa, không phải dữ liệu thực nghiệm:

```json
{
  "type": "RESERVE_REQUEST",
  "request_id": "AMR_01-00042",
  "robot_id": "AMR_01",
  "resource_id": "ZONE_X1",
  "sequence": 42,
  "timestamp_sim_s": 128.5,
  "eta_duration_s": 3.4,
  "pose": {
    "frame_id": "warehouse",
    "x_m": -2.0,
    "y_m": 0.0,
    "yaw_rad": 0.0
  }
}
```

`eta_duration_s` là thời gian dự đoán còn lại đến tài nguyên, không phải timestamp tuyệt đối. `GRANT`, `ENTER` và `RELEASE` phải gắn với token reservation hiện hành; message trùng lặp hoặc đến muộn không được giải phóng quyền của robot khác.

ZeroMQ Remote API kết nối ứng dụng với simulator. Các message ở bảng trên là protocol nội bộ của dự án; có thể chạy trong cùng process trước, sau đó đi qua transport có delay/loss. Đây là hai lớp giao tiếp khác nhau.

## 9. Định vị UWB mô phỏng

### 9.1. Các mức triển khai

| Mức | Dữ liệu định vị | Mục tiêu |
| --- | --- | --- |
| L0 | Ground-truth pose từ CoppeliaSim | Kiểm chứng navigation và traffic logic |
| L1 | Nhiễu cộng vào vị trí, kèm delay/dropout | Đánh giá độ nhạy của điều phối |
| L2 | Khoảng cách tag–anchor có nhiễu, sau đó multilateration | Nghiên cứu thuật toán định vị |
| L3 | Bias NLOS, outlier, tần suất cập nhật và cấu hình anchor | Tạo các tình huống gần thực tế hơn |

Mức L1 là mô hình nhiễu vị trí đơn giản, không tương đương mô phỏng đầy đủ UWB. Các anchor placeholders chỉ có ý nghĩa hiển thị cho đến khi L2 được triển khai.

### 9.2. Interface dữ liệu

Pose định vị gồm vị trí, timestamp đo, timestamp nhận, nguồn dữ liệu, cờ hợp lệ và độ bất định. Một UWB tag chỉ cung cấp vị trí không mặc nhiên đo được yaw; baseline có thể lấy yaw từ simulator, sau đó thay bằng mô hình IMU/odometry và phải ghi rõ nguồn.

Ở L1 có thể dùng `x_est = x_gt + noise_x`, `y_est = y_gt + noise_y`, với noise Gaussian có độ lệch chuẩn cấu hình bằng mét. Ở L2, khoảng cách đo bằng khoảng cách Euclid 3D từ tag đến anchor cộng bias và noise; bài toán vị trí 2D cần biết hoặc giả định chiều cao tag.

Khi đánh giá UWB, navigation và Traffic Manager sử dụng pose ước lượng theo thiết kế thí nghiệm. Ground truth chỉ đi vào bộ đánh giá độc lập để tính sai số, khoảng hở và collision; không âm thầm dùng ground truth để sửa quyết định điều phối.

### 9.3. Sai số và khoảng dự phòng

- Sai số vị trí: `e = sqrt((x_est - x_gt)^2 + (y_est - y_gt)^2)`.
- Có thể tăng spatial margin theo `k × sigma_position`, trong đó `k` không có đơn vị.
- Nếu quy đổi bất định vị trí sang thời gian, cần chia cho vận tốc tiếp cận phù hợp: `delta_t ≈ k × sigma_position / v_approach`.
- Không cộng trực tiếp đại lượng tính bằng mét vào ETA tính bằng giây. Khi robot dừng hoặc vận tốc quá nhỏ, dùng trạng thái chờ/ETA chưa xác định thay cho phép chia không ổn định.

Mô hình Gaussian không tạo ra bảo đảm an toàn tuyệt đối. Các thí nghiệm cần công bố phạm vi noise, tốc độ, delay và điều kiện dừng khi chất lượng định vị không đạt yêu cầu.

## 10. Hiển thị và ghi dữ liệu

### 10.1. Hiển thị trong CoppeliaSim

| Đối tượng | Thông tin hiển thị dự kiến |
| --- | --- |
| Robot | ID, trạng thái, nhiệm vụ, waypoint tiếp theo, tốc độ |
| Conflict zone | Resource ID, owner, trạng thái và số robot đang chờ |
| Tuyến đường | Waypoint và đường đi đang thực thi |
| UWB | Anchor, tag, vị trí ước lượng và ground truth khi bật chế độ đánh giá |
| Camera | Góc nhìn tổng quan và góc theo robot phục vụ demo |

Màu đề xuất: xanh lá cho `FREE`, vàng cho `RESERVED`, đỏ cho `OCCUPIED`, xám cho `BLOCKED`. Luôn có nhãn chữ để tránh phụ thuộc hoàn toàn vào màu.

### 10.2. Dữ liệu mỗi lần chạy

- Cấu hình warehouse, robot, thuật toán, timestep, phiên bản phần mềm và random seed.
- Telemetry theo timestamp: pose, vận tốc lệnh/thực, trạng thái và task ID.
- Sự kiện request, grant, enter, release, safety stop và heartbeat timeout.
- Kết quả nhiệm vụ, thời gian chờ, khoảng cách nhỏ nhất và collision events.
- Với UWB: ground truth, estimate, chất lượng đo và sai số tại các timestamp được căn chỉnh.

Đề xuất CSV cho telemetry/metrics và JSONL cho event log. Video demo hỗ trợ minh họa nhưng không thay thế dữ liệu kiểm thử.

## 11. Cấu trúc mã nguồn dự kiến

Tên thư mục gốc đề xuất: `uwb_mobile_robot_sim/`. Các đường dẫn sau là thiết kế cấu trúc, chưa khẳng định file đã tồn tại.

| Đường dẫn tương đối | Nội dung |
| --- | --- |
| `REFERENCE.md` | Mô tả dự án và các quyết định thiết kế |
| `README.md` | Hướng dẫn cài đặt, chạy demo và tái lập testcase |
| `requirements.txt` | Phiên bản dependency Python đã kiểm thử |
| `simulation/warehouse.ttt` | Scene warehouse chính |
| `simulation/models/amr.ttm` | Model AMR tái sử dụng |
| `simulation/scripts/` | Script hỗ trợ scene/model khi cần |
| `fleet/fleet_manager.py` | Điều phối vòng đời nhiệm vụ và robot |
| `fleet/task_scheduler.py` | Phân công nhiệm vụ |
| `fleet/robot_registry.py` | Trạng thái đội robot |
| `fleet/traffic_manager.py` | Quyết định grant/wait và xử lý sự cố |
| `fleet/reservation_table.py` | Trạng thái tài nguyên |
| `planning/graph.py` | Cấu trúc graph và đọc cấu hình |
| `planning/astar.py` | Tìm đường |
| `planning/conflict_detector.py` | Phát hiện xung đột dự kiến |
| `robot/robot_agent.py` | State machine của từng robot |
| `robot/navigation.py` | Theo waypoint |
| `robot/mecanum_controller.py` | Chuyển vận tốc thân xe thành vận tốc bánh |
| `robot/safety_controller.py` | Điều kiện dừng và giới hạn chuyển động |
| `localization/ground_truth.py` | Nguồn pose chuẩn từ simulator |
| `localization/uwb_simulator.py` | Nhiễu, range và pose ước lượng |
| `communication/message.py` | Schema message |
| `communication/transport.py` | Transport nội bộ và impairment model |
| `adapters/coppeliasim_adapter.py` | Các lời gọi ZeroMQ Remote API |
| `config/warehouse.json` | Hình học, graph, vùng xung đột và anchors |
| `config/robots.json` | Kích thước, tốc độ, controller và cảm biến |
| `config/scenarios/` | Nhiệm vụ, lỗi mô phỏng và tham số testcase |
| `tests/` | Kiểm thử logic và tích hợp |
| `results/` | Log, metrics và manifest của mỗi run |
| `main.py` | Điểm khởi chạy và phối hợp simulation |

## 12. Lộ trình triển khai

| Phase | Công việc | Điều kiện hoàn thành |
| --- | --- | --- |
| P1 — Warehouse và một robot | Dựng môi trường; kết nối Python; chạy tuyến đơn bằng ground truth | Mở được scene, robot đến đích trong tolerance đã cấu hình, có log |
| P2 — Hai robot tại X1 | Điểm chờ, FIFO, request/grant/enter/release | Quan sát được một robot qua, một robot chờ; không đồng chiếm vùng |
| P3 — Ba robot | Task queue, registry, X1/X2, hiển thị, aging và fault timeout | Hoàn thành nhiệm vụ và ghi được thời gian chờ; lỗi không tự giải phóng vùng chưa xác minh |
| P4 — Xung đột đường đi | Reservation node/edge, kiểm tra lối thoát, tình huống head-on/swap | Không cấp quyền đối nghịch trên cùng đoạn độc quyền |
| P5 — Local Safety | Proximity sensors, vật cản bất ngờ, dừng và phục hồi | Dừng trước vật cản trong điều kiện tốc độ/khoảng phát hiện đã kiểm thử |
| P6 — UWB | L1 trước, L2 sau; interface pose có timestamp và uncertainty | So sánh được ground truth và estimate; báo cáo ảnh hưởng lên điều phối |
| P7 — Lỗi truyền thông | Delay, loss, message trùng/muộn và mất heartbeat | Không dùng token cũ; tài nguyên không chắc chắn được giữ khóa |
| P8 — Mở rộng | Dashboard, 5–10 robot, distributed coordination | Thí nghiệm riêng, có so sánh với baseline tập trung |
| P9 — Robot thật | Thay adapter định vị, transport và motion bằng phần cứng | Kiểm thử lại controller và safety trước khi chạy tích hợp |

**Milestone triển khai đầu tiên là P1 + P2:** warehouse thật trong CoppeliaSim Edu, `AMR_01` và `AMR_02` cùng yêu cầu `X1`, Fleet Manager quyết định `GRANT/WAIT`, sau đó `RELEASE` đúng khi robot đã ra khỏi vùng.

## 13. Kiểm thử và đánh giá

### 13.1. Bộ testcase mục tiêu

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| TC01 | Một robot đi từ pickup đến drop | Đến đúng đích, không va kệ/tường |
| TC02 | Hai robot cùng yêu cầu X1 | Chỉ một quyền hợp lệ; robot còn lại chờ ngoài vùng |
| TC03 | Ba robot cùng yêu cầu một tài nguyên | Hàng đợi xử lý theo chính sách; đo được thời gian chờ |
| TC04 | Hai robot đi ngược chiều trên lane hẹp | Không đồng thời được cấp quyền đối nghịch |
| TC05 | Vật cản xuất hiện trên đường | Local Safety dừng robot; có event và điều kiện phục hồi rõ ràng |
| TC06 | UWB noise tăng dần | Đo sai số và hiệu quả điều phối; dừng khi vượt chất lượng cho phép |
| TC07 | Delay hoặc mất message | Không vào vùng khi chưa có quyền hợp lệ |
| TC08 | Mất heartbeat khi robot đang trong X1 | X1 giữ khóa/blocked; robot khác không được vào |
| TC09 | Message RELEASE cũ hoặc trùng | Không giải phóng reservation hiện hành của robot khác |
| TC10 | Robot dừng trong zone hoặc lối ra bị chặn | Không cấp quyền gây chặn thêm giao lộ |
| TC11 | Tạo chu trình chờ giữa các robot | Phát hiện và ghi nhận deadlock; phục hồi theo cơ chế đã triển khai |
| TC12 | Nhiều yêu cầu đến liên tục | Kiểm tra starvation và báo cáo phân bố thời gian chờ |

### 13.2. Chỉ số đánh giá

| Chỉ số | Định nghĩa |
| --- | --- |
| Task success rate | Tỷ lệ nhiệm vụ hoàn thành trên tổng nhiệm vụ được giao |
| Task completion time | Thời gian từ lúc nhận nhiệm vụ đến khi hoàn thành |
| Waiting time | Thời gian robot phải chờ quyền sử dụng tài nguyên |
| Throughput | Số nhiệm vụ hoàn thành trên một đơn vị simulation time |
| Collision count | Số sự kiện va chạm riêng biệt; không đếm lại mỗi frame của cùng một tiếp xúc |
| Minimum clearance | Khoảng hở nhỏ nhất giữa footprint/body, không chỉ khoảng cách hai tâm |
| Reservation violation | Số lần vào vùng không có quyền hoặc có nhiều chủ sở hữu trái quy tắc |
| Localization RMSE | Căn trung bình bình phương sai số vị trí tại timestamp được căn chỉnh |
| Deadlock/starvation | Số lần phát hiện theo định nghĩa và ngưỡng thời gian được cấu hình |

### 13.3. Nguyên tắc nghiệm thu

- Baseline danh định đặt mục tiêu không va chạm và không vi phạm reservation trong các testcase đã công bố.
- TC có lỗi phải đạt trạng thái dừng/blocked an toàn theo thiết kế; không bắt buộc hoàn thành nhiệm vụ khi không đủ thông tin để tiếp tục.
- Mỗi testcase cần lưu cấu hình, log và kết quả, thay vì chỉ nhận xét bằng quan sát video.
- Thí nghiệm ngẫu nhiên phải chạy với nhiều seed và công bố số lần chạy, trung bình, độ phân tán hoặc percentile phù hợp.
- Các ngưỡng tốc độ, gia tốc, khoảng dừng, timeout và tolerance đích phải được chốt trong cấu hình trước nghiệm thu.
- Không báo một phase đã hoàn thành nếu mới có tài liệu hoặc pseudocode.

## 14. Sản phẩm bàn giao và hướng mở rộng

### 14.1. Sản phẩm mục tiêu

| Sản phẩm | Yêu cầu |
| --- | --- |
| `simulation/warehouse.ttt` | Mở và chạy được trong phiên bản CoppeliaSim Edu đã ghi nhận |
| `simulation/models/amr.ttm` | Model robot có tên object/interface nhất quán |
| Mã nguồn Python | Fleet Manager, robot agents, planning, reservation và simulator adapter |
| Cấu hình | Warehouse, robot, graph, scenario và thông số thí nghiệm |
| Hướng dẫn sử dụng | Cách cài môi trường, mở scene, chạy testcase và xử lý lỗi cơ bản |
| Kết quả kiểm thử | Log, metrics, bảng kết quả và video minh họa khi cần |
| Tài liệu thiết kế | `REFERENCE.md` được cập nhật theo quyết định và giới hạn thực tế |

### 14.2. Chuyển tiếp sang robot thật

| Lớp mô phỏng | Thành phần thay thế dự kiến |
| --- | --- |
| Ground-truth/UWB simulator | DWM3001CDK và pipeline định vị thực |
| Motion adapter | Giao tiếp tới STM32F407VGT6 và motor controller |
| Simulated proximity | Cảm biến siêu âm; LiDAR ở giai đoạn nâng cấp |
| Simulated transport | ESP32/Wi-Fi hoặc transport được lựa chọn |
| Orientation từ simulator | MPU6050, encoder và thuật toán fusion phù hợp |

Graph planner, scheduler và reservation có thể được tái sử dụng nhờ interface tách biệt. Tuy nhiên, chuyển sang phần cứng vẫn cần hiệu chỉnh động học, độ trễ, sai số cảm biến, phanh và cơ chế an toàn; không xem đây là thao tác thay driver đơn thuần.

### 14.3. Các quyết định cần chốt khi bắt đầu triển khai

- Phiên bản CoppeliaSim Edu/revision và Python client cụ thể.
- Model mecanum sử dụng, chế độ kinematic/dynamic và physics engine tương thích.
- Tốc độ tối đa, khả năng dừng và kích thước footprint có margin.
- Tọa độ cuối cùng của graph, điểm chờ, parking và vùng xung đột.
- Tần suất controller, localization và heartbeat.
- Tolerance đến đích, timeout và quy tắc phục hồi lỗi.

## 15. Tài liệu tham khảo

Các nguồn dưới đây là tài liệu chính thức của Coppelia Robotics. Mô tả Fleet Manager, warehouse và reservation trong tài liệu này là thiết kế của dự án, không phải tính năng điều phối kho có sẵn của CoppeliaSim.

| Mã | Tài liệu | Nội dung tham chiếu |
| --- | --- | --- |
| T1 | [CoppeliaSim — Licensing](https://manual.coppeliarobotics.com/en/licensing.htm) | Điều kiện sử dụng bản Edu |
| T2 | [CoppeliaSim — ZeroMQ Remote API](https://manual.coppeliarobotics.com/en/zmqRemoteApiOverview.htm) | Kết nối ứng dụng ngoài, Python client và stepping |
| T3 | [CoppeliaSim — Scenes and Models](https://manual.coppeliarobotics.com/en/scenesAndModels.htm) | Scene/model và định dạng `.ttt`/`.ttm` |

**Lưu ý về trạng thái tài liệu:** `REFERENCE.md` là cơ sở để triển khai simulation trên CoppeliaSim Edu. Scene, mã nguồn và kết quả thực nghiệm là các sản phẩm cần thực hiện theo lộ trình, không được tạo ra chỉ bởi việc hoàn thành tài liệu này.


## 16. Hiện trạng triển khai

Bản triển khai ngày 02/10/2026 bổ sung scene [simulation/warehouse.ttt](simulation/warehouse.ttt), model [simulation/models/amr.ttm](simulation/models/amr.ttm), các module Python, cấu hình và bộ testcase. Những phần trước mục này tiếp tục là cơ sở thiết kế; thông tin thực thi cuối cùng được ghi tại [README.md](README.md), [docs/IMPLEMENTATION.md](docs/IMPLEMENTATION.md) và kết quả đo tại [docs/VALIDATION.md](docs/VALIDATION.md).

- Nền tảng đã chạy: CoppeliaSim Edu 4.10.0 rev0, Python 3.12.3, ZeroMQ client 2.0.4; timestep 0.05 s; motion kinematic.
- Warehouse giữ kích thước, các kệ và trạm theo baseline; thêm 10 nhánh parking nằm ngoài conflict zones để hỗ trợ đội 1–10 robot.
- Fleet Manager dùng A*, scheduler, registry, agent state machine và FIFO. Reservation xin toàn bộ node/edge/zone của hành trình và đường về parking theo một bundle nguyên tử. Đây là chính sách bảo thủ thay cho cấp từng đoạn, nhằm loại bỏ hold-and-wait.
- Zone có ENTER/EXIT theo footprint và uncertainty; EXIT chuyển OCCUPIED sang RESERVED nhưng bundle còn giữ đến khi về parking và RELEASE hợp lệ. Timeout/heartbeat không tự giải phóng vùng.
- Local Safety dùng proximity sensors trong simulator và bộ cảm biến hình học lý tưởng theo hướng di chuyển. Body kinematic được kiểm tra collision hình học độc lập và native collision chassis.
- Đã có định vị L0–L3: noise vị trí, ranges 3D, multilateration XY với tag height cố định, delay/dropout, NLOS bias/outliers và kiểm tra chất lượng. Yaw vẫn lấy từ simulator.
- Transport impairment áp dụng request/grant/wait/release/heartbeat. Motion API là kết nối localhost trực tiếp, có watchdog trong scene.
- Dashboard giám sát chỉ đọc và cấu hình 10 robot được bổ sung. Distributed coordination, ROS 2, firmware, UWB RF và động lực học roller tiếp xúc vẫn là hướng mở rộng.
- TC09 kiểm thử token/duplicate RELEASE trực tiếp trên module; TC11 kiểm thử phát hiện chu trình tổng hợp và phòng ngừa deadlock bằng atomic bundle. Chưa có maneuver phục hồi deadlock trong scene.

Chạy nhanh: mở Terminal tại thư mục dự án, chạy ./run_demo.sh. Muốn mở và giữ scene trong CoppeliaSim, chạy ./open_project.sh rồi chạy main.py ở Terminal thứ hai theo README. Python sở hữu việc Start/step/Stop; bấm Play riêng sẽ không tự nhận nhiệm vụ.


## 17. Nâng cấp điều phối song song ngày 28/10/2026

`demo` chuyển sang timed trajectory reservations, UWB L2 có delay, profile tải/phanh và adaptive speed control với nhịp chung. Dashboard hỗ trợ giao task và pause/resume trong timed mode; `interactive` chờ nhiệm vụ từ web. Atomic baseline giữ tại `demo_legacy` và các scenario TC/`fleet10`.

Đặc tả thuật toán thực thi và các giới hạn: [algorithm/algorithms.md](algorithm/algorithms.md). Kết quả kiểm chứng nâng cấp được tách tại [docs/PARALLEL_VALIDATION.md](docs/PARALLEL_VALIDATION.md), không thay bằng chứng baseline cũ.
