# Phạm vi triển khai và quyết định kỹ thuật

**Cập nhật 28/10/2026:** demo mặc định đã chuyển sang timed trajectory reservations, profile tải/phanh, ACC giảm nhịp chung và dashboard giao nhiệm vụ. Xem [algorithms.md](../algorithm/algorithms.md) và [PARALLEL_VALIDATION.md](PARALLEL_VALIDATION.md). Các phần bên dưới ghi thiết kế **atomic baseline** trước nâng cấp, vẫn áp dụng cho các testcase TC và `demo_legacy`.

Ngày triển khai: 02/10/2026 (Asia/Ho_Chi_Minh). Nguồn yêu cầu: REFERENCE.md phiên bản 1.0. Ban đầu repository chỉ có tài liệu tham chiếu; scene và mã nguồn được dựng mới.

## Đối chiếu lộ trình

| Phase | Triển khai | Giới hạn thực tế |
| --- | --- | --- |
| P1 | Scene thật, .ttm, graph, waypoint, logging, adapter ZeroMQ | Chuyển động kinematic |
| P2 | Nhiều yêu cầu X1; token, WAIT/GRANT/ENTER/EXIT/RELEASE | Xin quyền ngay từ parking, trước toàn bộ tuyến |
| P3 | 3 robot, registry, task queue, FIFO, timeout, panel | FIFO ưu tiên yêu cầu cũ; chưa dùng ETA |
| P4 | Bundle nguyên tử cho node/edge/zone/station, edge vô hướng | Giữ cả đường về; throughput bảo thủ |
| P5 | Proximity volumes 4 hướng + geometric local safety, vật cản và phục hồi | Bộ cảm biến lý tưởng bù blind spots; dừng tức thời kinematic |
| P6 | L0/L1/L2/L3, range 3D, multilateration, latency/dropout, uncertainty | Yaw từ simulator; known tag height; chưa mô phỏng RF |
| P7 | Transport nội bộ delay/loss/duplicate, token fencing, heartbeat BLOCKED, command watchdog | Chưa giả lập tầng Wi-Fi hoặc RF; motion API là liên kết localhost trực tiếp |
| P8 | Dashboard HTTP chỉ đọc, cấu hình 10 robot | Chưa có distributed coordination, ROS 2 hoặc giao task qua web |
| P9 | Các interface tách riêng để thay adapter | Chưa triển khai firmware/phần cứng robot thật |

## Kiến trúc

Main là chủ sở hữu duy nhất của simulation stepping. Fleet Manager phối hợp scheduler, agents, traffic và localization. Thuật toán không phụ thuộc API simulator; CoppeliaSimAdapter thực thi qua ZeroMQ; MockAdapter cho kiểm thử logic.

FleetBridge là customization script trong scene, cung cấp snapshot/configure/apply/obstacle và cập nhật model trong sysCall_actuation. Watchdog kiểm tra tuổi lệnh theo simulation time. Scene mở độc lập giữ robot đứng yên; controller Python tự Start/Stop.

Graph có lưới 3 × 3, 5 trạm và 10 nhánh parking. A* tối ưu tổng chiều dài; speed limit được áp dụng ở navigation. Tất cả route đi quanh kệ. Parking 08–10 được chỉnh để nằm ngoài vùng xung đột và không chiếm lane đang chạy.

## Điều phối bảo thủ

Mỗi nhiệm vụ gồm các trạm và đường trở về parking riêng. Atomic acquisition chỉ thành công nếu toàn bộ bundle rảnh và không có yêu cầu cũ hơn đang chờ tài nguyên giao nhau. Robot chờ ở parking, nên không giữ một phần bundle trong khi chờ phần còn lại.

Node resources bao gồm trạm; edge resources chuẩn hóa hai đầu theo thứ tự để cùng khóa hai chiều. Zone X1/X2 được thêm vào bundle khi route đi qua node tương ứng. Entry/exit dùng pose ước lượng, footprint và uncertainty; RELEASE cần pose mới/hợp lệ và toàn bộ body đã tách khỏi shared nodes tại parking.

Trạng thái OCCUPIED ở zone phản ánh robot đang ở gần zone. Khi thoát hoàn toàn, zone chuyển RESERVED nhưng bundle chưa được trao cho robot khác. RELEASE toàn bundle chỉ xảy ra khi về parking. Đây là khác biệt có chủ đích so với reservation theo từng đoạn; một robot có thể giữ quyền X1 trong khi đã đi đến trạm Drop_A.

Không có maneuver nhường đường trong lane hoặc thu hồi quyền đang dùng. Chu trình wait-for được phát hiện bằng module conflict_detector; chính sách nguyên tử phòng ngừa chu trình do hold-and-wait. TC11 kiểm chứng phát hiện chu trình tổng hợp và phòng ngừa, chưa chứng minh phục hồi deadlock bằng chuyển động trong scene.

## Định vị và an toàn

Navigation và RELEASE dùng đúng nguồn localization của thí nghiệm. Mẫu UWB có thời điểm đo, nhận, nguồn, validity, uncertainty và ground truth tại thời điểm đo chỉ để evaluator căn chỉnh RMSE. Không dùng ground truth để sửa estimate. L1 không có phép multilateration; L2/L3 tính ranges tới anchors 3D với tag height 0.36 m, giải vị trí XY, refine residual bằng least squares.

Pose stale hoặc không đạt uncertainty liên tục quá timeout dẫn đến FAULT và khóa tài nguyên. Mất heartbeat không giải phóng bundle. RELEASE sai token hoặc message cũ/trùng bị từ chối. Request/grant/release được retry định kỳ qua transport impairment.

Safety có quyền đưa command về 0, vẫn giữ tài nguyên. Bộ cảm biến hình học lý tưởng theo hướng lệnh mô phỏng quan sát vật cản cục bộ; proximity volumes thật của scene bổ sung phép đo. Ground truth tại đây là nguồn phát sinh cảm biến, tương tự simulator tạo proximity readings. Evaluator là lớp riêng, không gửi correction cho fleet.

Vật cản được thông báo trong scenario còn đánh dấu cạnh không khả dụng đối với cấp quyền mới, để không cấp entry vào tuyến có lối ra đang chặn. Vật cản xuất hiện khi robot đã chạy kích hoạt local safety và robot tiếp tục sau khi obstacle được bỏ.

## Kiểm thử và dữ liệu

TC09: stale/duplicate RELEASE được kiểm thử trực tiếp trên ReservationTable và transport, không có file scene scenario riêng. TC11: cycle detection và prevention được kiểm thử trên graph tài nguyên. Các TC còn lại có scenario chạy mock/CoppeliaSim.

Collision count hình học đếm lúc bắt đầu tiếp xúc theo từng cặp, dùng circle radius 0.40 m bao body. Native collision count từ sim.checkCollision kiểm tra chassis với tường/kệ/obstacle/robot khác; không đếm tiếp xúc bánh với sàn. Không dùng một kết quả này để chứng nhận an toàn phần cứng.

Task completion được ghi sau khi robot trở về parking và RELEASE thành công. Task duration bao gồm đi, phục vụ, chờ và quay về. RMSE mỗi robot/mỗi timestamp đo chỉ được đếm một lần. Manifest ghi toàn bộ config, seed, timestep, Python, simulator version/revision/engine, và mode kinematic.

Xem VALIDATION.md để biết chính xác những kiểm thử đã chạy và giới hạn bằng chứng.
