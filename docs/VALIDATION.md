# Kết quả nghiệm thu

Báo cáo chốt: 06/10/2026, Asia/Ho_Chi_Minh. Các lượt chính chạy ngày 02/10; bài 10 robot được chạy lại ngày 06/10 sau khi phiên trước bị ngắt. Đây là kết quả đo từ chương trình và CoppeliaSim; các run mock được báo cáo riêng.

## Môi trường và số lần chạy

- CoppeliaSim Edu 4.10.0 rev0; Python 3.12.3; ZeroMQ client 2.0.4; timestep 0.05 s (20 Hz); motion kinematic.
- Engine index 0 (Bullet). Engine/version bổ sung được ghi trong manifest của các run cuối; robot không dùng traction dynamics.
- 14 scenario tích hợp baseline seed 42; 6 run UWB bổ sung seed 43/44; 3 run transport bổ sung seed 42/43/44. Tổng 23 run CoppeliaSim.
- 42 run logic: 14 scenario × seed 42/43/44. Tất cả đạt.
- 19 unit tests đạt: A*, unreachable route, atomic acquisition, head-on, FIFO, token cũ/trùng, timeout BLOCKED, cycle detection/prevention, mecanum các hướng, multilateration, dropout, delay/duplicate/loss, parking/graph geometry, braking, closed exit, late grant và late WAIT.
- Dashboard trả HTTP 200 và JSON state cho 3 robot. Không có browser kết nối trong phiên kiểm thử, nên chưa kiểm chứng layout dashboard trong trình duyệt.
- Scene được render bằng vision sensor và ảnh tổng quan đã được kiểm tra trực quan: warehouse_overview.png.

## Kết quả CoppeliaSim theo scenario

| Scenario | Seed | Nhiệm vụ xong/tổng | Thời gian sim (s) | Collision hình học/native | Vi phạm reservation | RMSE (m) | Kết quả |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| tc01_single | 42 | 1/1 | 54.00 | 0/0 | 0 | 0.0000 | PASS |
| tc02_x1 | 42 | 2/2 | 115.15 | 0/0 | 0 | 0.0000 | PASS |
| tc03_fifo | 42 | 3/3 | 183.50 | 0/0 | 0 | 0.0000 | PASS |
| tc04_head_on | 42 | 2/2 | 122.45 | 0/0 | 0 | 0.0000 | PASS |
| tc05_obstacle | 42 | 1/1 | 58.35 | 0/0 | 0 | 0.0000 | PASS |
| tc06_uwb_l1 | 42 | 3/3 | 181.65 | 0/0 | 0 | 0.0427 | PASS |
| tc06_uwb_l2 | 42 | 3/3 | 182.05 | 0/0 | 0 | 0.0333 | PASS |
| tc06_uwb_l3 | 42 | 3/3 | 187.65 | 0/0 | 0 | 0.0701 | PASS |
| tc06_uwb_bad | 42 | 0/3 | 10.00 | 0/0 | 0 | 0.8547 | PASS |
| tc07_transport | 42 | 3/3 | 184.10 | 0/0 | 0 | 0.0000 | PASS |
| tc08_heartbeat | 42 | 0/3 | 40.05 | 0/0 | 0 | 0.0000 | PASS |
| tc10_exit_blocked | 42 | 3/3 | 213.55 | 0/0 | 0 | 0.0000 | PASS |
| tc12_aging | 42 | 9/9 | 622.25 | 0/0 | 0 | 0.0000 | PASS |
| fleet10 | 42 | 10/10 | 799.15 | 0/0 | 0 | 0.0000 | PASS |

tc06_uwb_bad và tc08_heartbeat đạt bằng FAULT/BLOCKED an toàn, nên số nhiệm vụ hoàn thành bằng 0 là đúng tiêu chí. Những scenario còn lại hoàn thành tất cả nhiệm vụ và trở về parking.

## UWB qua ba seed

| Mode | Số run | RMSE trung bình ± sample SD (m) | Thời gian sim trung bình ± SD (s) |
| --- | ---: | ---: | ---: |
| L1 | 3 | 0.0429 ± 0.0002 | 181.82 ± 0.15 |
| L2 | 3 | 0.0333 ± 0.0001 | 181.92 ± 0.51 |
| L3 | 3 | 0.0696 ± 0.0005 | 187.45 ± 0.44 |

Đây là mô hình noise/range có cấu hình, không phải UWB RF thực. Yaw từ simulator. RMSE căn chỉnh với ground truth tại timestamp đo và chỉ tính một lần trên mỗi mẫu. Ba seed chưa đủ để suy rộng thành bảo đảm an toàn cho mọi noise/delay.

## Scene độc lập và watchdog

- Không có controller: robot đứng yên qua 10 bước simulation.
- Một lệnh 0.65 m/s rồi ngừng cập nhật: robot đi 0.1625 m, sau đó dừng; các bước tiếp theo giữ nguyên pose. Timeout cấu hình 0.30 s.

## Bằng chứng và tái lập

- [Suite CoppeliaSim cuối](../results/suite_coppelia_final.json)
- [UWB nhiều seed](../results/suite_uwb_coppelia.json)
- [Transport nhiều seed](../results/suite_transport_coppelia.json)
- [Suite mock](../results/suite_mock.json)
- [Scene/watchdog](../results/scene_checks.json)
- [Unit tests JUnit](../results/unit_tests.xml)
- [Lượt chạy lại 10 robot](../results/suite_fleet10_retry_coppelia.json)

Mỗi trường results trong các suite trỏ tới thư mục run với manifest.json, telemetry.csv, events.jsonl, tasks.csv và metrics.json. Manifest ghi seed và toàn bộ config. Lệnh tái lập ở README.md.

## Giới hạn bằng chứng

Clearance hình học dùng circle bán kính 0.40 m bao chassis; roller meshes là hình ảnh không participate collision. Native checks là chassis với obstacles/robot, không đếm tiếp xúc bánh–sàn. Đây là baseline kinematic, không kiểm chứng ma sát, lực, roller contact hoặc độ trượt.

TC09 dùng unit tests token và duplicate RELEASE. TC11 dùng cycle tổng hợp và kiểm thử prevention; chưa có robot thực hiện maneuver phục hồi deadlock trong scene. FIFO stress hữu hạn gồm 9 task; chưa có thí nghiệm tải vô hạn.

Bản cài hiện tại được xác minh qua chế độ GUI. Khởi chạy -h đã kết thúc sớm trước khi client hoạt động; launcher vì vậy mặc định GUI. Không dùng kết quả mock để thay thế bằng chứng CoppeliaSim.

Một run dashboard bị giới hạn 60 s có accepted=false vì chỉ dùng để kiểm tra HTTP, và các run điều tra bố trí parking cũ có lỗi reservation. Bài 10 robot ban đầu bị timeout ZeroMQ và lần thử tiếp theo bị ngắt trước khi hoàn tất. Timeout RPC đã tăng lên 30 s, cleanup ghi nhận lỗi và launcher dọn toàn bộ nhóm tiến trình. Các run này được giữ trong results để truy vết; chỉ suite nêu trên là bộ nghiệm thu cuối.
