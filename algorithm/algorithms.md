# Thuật toán điều phối đội AMR và mô hình chuyển động

Phiên bản triển khai: 28/10/2026. Tài liệu mô tả mã nguồn hiện có, phân biệt rõ chế độ `timed` mới và `atomic` kế thừa. Đơn vị SI: mét, giây, kg, radian. Các thông số lực, ma sát, giảm tốc là **giả thiết mô phỏng**, không phải số liệu phanh đã đo của một AMR thương mại.

## 0. Cách đọc ký hiệu và tra giá trị

Mỗi mục dưới đây có bảng định nghĩa ký hiệu, đơn vị, nơi lấy giá trị và ví dụ thay số. Cần phân biệt:

- **Tham số cấu hình:** giá trị người dùng đặt trước khi chạy, ví dụ `reaction_time_s = 0.25` s.
- **Hằng số trong mã:** giá trị viết trực tiếp trong chương trình, ví dụ $g_0=9.81$ m/s²; đổi JSON không thay đổi hằng số này.
- **Đầu vào nhiệm vụ:** tải trọng, robot và trạm do scenario hoặc dashboard cung cấp.
- **Đại lượng runtime:** vị trí, tốc độ, tuổi dữ liệu, D safety, thời điểm được cấp quyền; chúng thay đổi mỗi tick, không có một giá trị cố định cho mọi lần chạy.
- **Giá trị suy ra:** kết quả tính từ các đại lượng trên, ví dụ $m=250+1000=1250$ kg. Các ví dụ minh họa không phải số đo thực nghiệm; kết quả đo nằm trong `results` và báo cáo kiểm chứng.

Các bảng chốt theo file cấu hình đang có ngày 28/10/2026. Nạp cấu hình theo thứ tự: [robots.json](../config/robots.json), sau đó ghi đè các khóa trong `scenario.robot_overrides` tại [demo.json](../config/scenarios/demo.json). Profile tải được tính thêm khi robot nhận task. Các scenario khác có thể có giá trị khác; `manifest.json` của từng lượt chạy mới là cấu hình của lượt đó.

### 0.1. Bảng tham số cấu hình đang sử dụng

| Tham số / khóa JSON | Đơn vị | Giá trị gốc trong robots.json | Giá trị hiệu lực trong demo timed | Ý nghĩa |
| --- | --- | ---: | ---: | --- |
| `max_speed_mps` | m/s | 0.65 | 2.0 | Trần tốc độ không tải; không phải tốc độ luôn đạt được |
| `motion.loaded_max_speed_mps` | m/s | 1.5 | 1.5 | Trần bổ sung khi có tải, vẫn bị chặn bởi trần toàn cục |
| `acceleration_mps2` | m/s² | 0.8 | 0.8 | Cap gia tốc trước khi xét lực/khối lượng |
| `motion.empty_mass_kg` | kg | 250 | 250 | Khối lượng xe không tải |
| `motion.max_payload_kg` | kg | 1500 | 1500 | Tải tối đa được chấp nhận |
| `motion.drive_force_n` | N | 800 | 800 | Lực kéo giả định |
| `motion.brake_force_n` | N | 700 | 700 | Lực phanh service giả định |
| `motion.emergency_brake_force_n` | N | 1200 | 1200 | Lực phanh emergency giả định |
| `motion.service_deceleration_mps2` | m/s² | 0.6 | 0.6 | Cap giảm tốc service |
| `motion.emergency_deceleration_mps2` | m/s² | 1.0 | 1.0 | Cap giảm tốc emergency |
| `motion.friction_coefficient` | Không đơn vị | 0.6 | 0.6 | Hệ số bám giả định |
| `motion.max_jerk_mps3` | m/s³ | 1.2 | 1.2 | Tham số giới hạn jerk của trajectory tham chiếu |
| `footprint` | m | [0.6, 0.5] | [0.6, 0.5] | Dài/rộng chassis |
| `radius_m` | m | 0.4 | 0.4 | Circle bao footprint dùng cho kiểm tra hình học |
| `tracking_envelope_m` | m | 0.12 | 0.08 | Biên sai lệch bám trajectory cho phép |
| `safety_margin_m` | m | 0.18 | 0.08 | Khoảng dự phòng cơ sở; chưa cộng uncertainty |
| `reaction_time_s` | s | 0.25 | 0.25 | Thời gian phản ứng giả định trong công thức ACC |
| `time_headway_s` | s | 0.8 | 0.8 | Khoảng thời gian bám xe mục tiêu |
| `coordination_deceleration_mps2` | m/s² | 0.12 | 0.12 | Giảm tốc giả định cho ACC điều tiết phase chung |
| `dt_s` | s | 0.05 | 0.05 | Bước điều khiển/simulator: 20 Hz |
| `reservation_sample_s` | s phase | 0.1 | 0.1 | Bước lấy mẫu tối đa khi kiểm tra quỹ đạo |
| `departure_slot_s` | s phase | 0.5 | 0.5 | Bước dịch thời điểm khởi hành |
| `planning_horizon_s` | s phase | 900 | 900 | Giới hạn tìm độ dịch khởi hành |
| `phase_slew_per_s` | 1/s | 0.15 | 0.15 | Tốc độ thay đổi scale phase |
| `tracking_gain` | 1/s | 0.8 | 0.8 | Gain hiệu chỉnh sai lệch vị trí |
| `arrival_tolerance_m` | m | 0.12 | 0.12 | Sai số vị trí cho phép khi về home |
| `localization_timeout_s` | s | 0.65 | 0.65 | Ngưỡng tuổi dữ liệu định vị |
| `heartbeat_timeout_s` | s | 0.7 | 0.7 | Ngưỡng tuổi heartbeat |
| `command_timeout_s` | s | 0.3 | 0.3 | Ngưỡng tuổi lệnh tại Lua watchdog |
| `tag_height_m` | m | 0.36 | 0.36 | Độ cao tag UWB đã biết |
| `wheel_radius_m` | m | 0.075 | 0.075 | Bán kính bánh |
| `half_length_m` / `half_width_m` | m | 0.23 / 0.22 | 0.23 / 0.22 | Khoảng cách hình học trong ánh xạ mecanum |

Trong demo, `edge_speed_mps = 2.0` m/s thay speed limit từng cạnh; profile có tải vẫn chặn ở 1.5 m/s. `service_s = 1` s **phase**, `duration_s = 900` s **simulation**, seed = 42; ba tải nhiệm vụ lần lượt là 1000, 600 và 0 kg. Khi phase chạy chậm, phục vụ 1 s phase có thể mất hơn 1 s simulation. Đồng hồ simulation cũng không đồng nhất với thời gian thực chạy trên máy.

### 0.2. Quy ước toán học và hệ tọa độ

| Ký hiệu | Ý nghĩa và cách đọc |
| --- | --- |
| $p=(x,y)$ | Vector vị trí trong mặt phẳng kho; x/y tính bằng m theo world frame của scene |
| $v=(v_x,v_y)$ | Vector vận tốc m/s; khi công thức cần scalar speed thì dùng độ lớn Euclidean của vector |
| $i,j$ | Chỉ số robot, node hoặc anchor theo ngữ cảnh; không phải một giá trị cấu hình |
| $k$ | Chỉ số tick; riêng mục mecanum dùng k cho tổng hai kích thước, được định nghĩa lại tại mục đó |
| $t$, `now` | Thời gian simulation, đơn vị s |
| $\tau$ | Thời gian phase chung dùng để truy vấn trajectory, đơn vị s phase |
| $\Delta t$ | Bước simulation/control 0.05 s; khác bước reservation 0.1 s phase |
| $\lVert z\rVert_2$ | Độ dài Euclidean: với vector 2D là căn tổng bình phương hai thành phần |
| $a\cdot b$ | Tích vô hướng hai vector |
| $A^T$, $A^+$ | Chuyển vị và giả nghịch đảo Moore–Penrose |
| $\operatorname{clip}(z,l,h)$ | Giới hạn z vào đoạn [l,h], tức min(h,max(l,z)) |
| $\min$, $\max$ | Lấy giá trị nhỏ nhất/lớn nhất trong các đối số |
| $\arg\min$ | Giá trị biến làm biểu thức mục tiêu nhỏ nhất |
| Dấu mũ $\hat{p}$ | Đại lượng ước lượng; không phải ground truth |
| $p^-$ | Ước lượng tiên đoán trước khi cập nhật đo |
| GT | Ground truth chỉ dùng làm nguồn sinh cảm biến/evaluator theo kiến trúc |

Heading/yaw và tốc độ quay dùng rad và rad/s; bản đồ dashboard đảo dấu y khi vẽ SVG để phía +y của world hướng lên trên màn hình.

## 1. Kiến trúc và dữ liệu

Luồng thực thi:

```text
HTTP dashboard → command queue → main simulation thread → task scheduler
                                                    ↓
Simulator truth → localization → state predictor → timed reservations
                                                    ↓
                              ACC → shared phase clock → trajectory tracker
                                                    ↓
                                      body velocity → ZeroMQ → FleetBridge
Simulator truth → independent evaluator → metrics / telemetry / events
```

`main.py` là chủ sở hữu duy nhất của simulation stepping. HTTP threads chỉ xếp lệnh; `Dashboard.drain()` áp dụng lệnh ở đầu tick trên simulation thread. Không sửa fleet đồng thời từ HTTP thread.

Trạng thái robot gồm ID, task, home, route, pose ước lượng, timestamp đo/nhận, uncertainty, validity, vận tốc lệnh trước, tải trọng, profile lực/phanh và trajectory. Dashboard hiển thị pose ước lượng; ground truth là một lớp đối chiếu tùy chọn. Evaluator được đọc truth nhưng không dùng nó để sửa định vị.

Nguồn: `fleet/parallel_fleet.py`, `tools/dashboard.py`, `main.py`.

## 2. Bản đồ và A*

### Ký hiệu và đầu vào

| Ký hiệu | Định nghĩa | Đơn vị / giá trị |
| --- | --- | --- |
| $G,V,E$ | Đồ thị, tập node, tập cạnh | Đọc `nodes`, `edges` trong warehouse.json |
| $i,j,n$ | ID node đầu/cuối/node đang xét | Ví dụ MW, MC, ME |
| $x_i,y_i$ | Tọa độ node i | m; MW = (-7,0), MC = (0,0), ME = (7,0) |
| $w(i,j)$ | Chi phí đi một cạnh | m, tính từ tọa độ |
| $g(n)$ | Chiều dài đường tốt nhất từ start đến n đang biết | m, runtime; không phải gia tốc trọng trường |
| $h(n)$ | Khoảng cách thẳng từ n đến goal | m, heuristic runtime |
| $f(n)$ | Điểm ưu tiên g+h | m, runtime |
| Home, $Stop_q$ | Ô đỗ riêng và trạm thứ q trong task | ID node/trạm từ scenario/dashboard |

**Ví dụ:** MW→MC dài 7 m, MC→ME dài 7 m. Với goal ME, tại MC: g = 7 m, h = 7 m, f = 14 m. Đường MW→MC→ME có chi phí 14 m. Giá trị này không bao gồm thời gian chờ hay quay về home.

Đồ thị $G=(V,E)$ có nút giao, trạm và parking. Cạnh hai chiều có chiều dài:

$$
 w(i,j)=\sqrt{(x_j-x_i)^2+(y_j-y_i)^2}.
$$

A* dùng $f(n)=g(n)+h(n)$, với $h(n)=\|p_n-p_{goal}\|_2$. Heuristic Euclidean là admissible và consistent khi chi phí cạnh là chiều dài Euclidean. Priority queue bỏ entry cũ nếu `g` không còn khớp best cost.

Mỗi nhiệm vụ ghép các đường ngắn nhất:

$$
 Home\to Stop_1\to\cdots\to Stop_k\to Home.
$$

A* tối ưu **chiều dài**, chưa tối ưu thời gian đến đích, năng lượng hoặc đồng thời lựa chọn đường tránh xung đột. Trạm phải ánh xạ thành node hợp lệ. Parking riêng của robot luôn là điểm bắt đầu/kết thúc nhiệm vụ hiện tại.

Nguồn: `planning/graph.py`, `planning/astar.py`, `robot/robot_agent.py`.

## 3. Profile tải trọng và giới hạn lực

### Ký hiệu và nguồn giá trị

| Ký hiệu | Định nghĩa | Giá trị / nguồn |
| --- | --- | --- |
| $m_0,m_p,m$ | Khối lượng xe, hàng và tổng | kg; 250, task.payload_kg, tổng hai giá trị |
| $F_{drive},F_{brake},F_{emergency}$ | Lực kéo, phanh service, phanh emergency | N; 800, 700, 1200 trong `motion` |
| $\mu$ | Hệ số bám sàn giả định | 0.6, không đơn vị |
| $g_0$ | Gia tốc trọng trường | 9.81 m/s², hằng số trong `motion_profile.py` |
| $a_{cfg},a_+$ | Cap cấu hình và gia tốc sau giới hạn lực | m/s²; 0.8 và kết quả tính theo tải |
| $b_{service,cfg},b_{emergency,cfg}$ | Cap giảm tốc cấu hình | 0.6 và 1.0 m/s² |
| $b_s,b_e$ | Giảm tốc service/emergency sau giới hạn lực | m/s², tính khi nhận task |
| $v_{global},v_{loaded},v_{max}$ | Trần toàn cục, trần có tải, trần hiệu lực | m/s; demo 2, 1.5, min tương ứng |

**Ví dụ thay số, tải 1000 kg:** m = 1250 kg; μg₀ = 5.886 m/s²; a₊ = min(0.8,800/1250,5.886) = 0.64 m/s²; bₛ = min(0.6,700/1250,5.886) = 0.56 m/s²; bₑ = min(1,1200/1250,5.886) = 0.96 m/s².

| Payload ví dụ (kg) | Tổng khối lượng (kg) | a₊ (m/s²) | bₛ (m/s²) | bₑ (m/s²) | Trần tốc độ demo (m/s) |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 250 | 0.8000 | 0.6000 | 1.0000 | 2.0 |
| 600 | 850 | 0.8000 | 0.6000 | 1.0000 | 1.5 |
| 1000 | 1250 | 0.6400 | 0.5600 | 0.9600 | 1.5 |
| 1500 | 1750 | 0.4571 | 0.4000 | 0.6857 | 1.5 |

Với khối lượng xe $m_0$, tải $m_p$, tổng khối lượng:

$$
 m=m_0+m_p.
$$

Các giới hạn đơn giản hóa:

$$
 a_+=\min(a_{cfg},F_{drive}/m,\mu g_0),
$$

$$
 b_s=\min(b_{service,cfg},F_{brake}/m,\mu g_0),
$$

$$
 b_e=\min(b_{emergency,cfg},F_{emergency}/m,\mu g_0).
$$

$b_s,b_e$ là độ lớn giảm tốc dương. Xe có tải dùng $v_{max}=\min(v_{global},v_{loaded})$; xe không tải dùng $v_{global}$. Payload phải hữu hạn và trong `[0, max_payload_kg]`.

Cấu hình hiện tại: xe 250 kg, tải tối đa 1500 kg, lực kéo 800 N, phanh service 700 N, phanh emergency 1200 N; cap service 0.6 m/s², emergency 1 m/s², ma sát 0.6. Ví dụ tải 1000 kg: $a_+=0.64$, $b_s=0.56$, $b_e=0.96$ m/s² trước các giới hạn khác. Giới hạn tốc độ demo: không tải 2 m/s, có tải 1.5 m/s.

Mô hình bỏ qua độ dốc, chuyển tải lên từng bánh, tâm khối lượng, tipping, lực cản lăn, nhiệt phanh và giới hạn motor theo tốc độ. Đổi payload có hiệu lực từ đầu nhiệm vụ đến khi về home; chưa mô hình hóa thay tải tại từng pickup/drop.

Nguồn: `robot/motion_profile.py`, `config/robots.json`.

## 4. Quỹ đạo quintic rest-to-rest

### Ký hiệu và cách dùng

| Ký hiệu | Định nghĩa | Đơn vị / nguồn |
| --- | --- | --- |
| $p_0,p_1$ | Tọa độ hai đầu một cạnh | Vector m, từ graph |
| $L$ | Chiều dài cạnh | m, khoảng cách giữa p₀ và p₁ |
| $t_0,T$ | Phase bắt đầu cạnh và thời lượng cạnh | s phase; start do planner cấp, T tính từ công thức |
| $u$ | Tiến độ chuẩn hóa trong cạnh, clip vào [0,1] | Không đơn vị |
| $s,s',s'',s'''$ | Hàm nội suy và đạo hàm theo u | Không đơn vị; không phải trực tiếp vận tốc/gia tốc vật lý |
| $v_{edge}$ | Trần tốc độ hiệu lực của cạnh và robot | m/s, min(speed profile, speed cạnh/override) |
| $J_{max}$ | Tham số jerk danh định | 1.2 m/s³ từ `motion.max_jerk_mps3` |

Đạo hàm theo **phase**: vận tốc tham chiếu là $(p_1-p_0)s'(u)/T$, gia tốc là $(p_1-p_0)s''(u)/T^2$, jerk là $(p_1-p_0)s'''(u)/T^3$. Theo thời gian simulation còn phải xét scale phase ở mục 6.

**Ví dụ cạnh MW→MC, tải 1000 kg:** L = 7 m, v_edge = 1.5 m/s, a₊ = 0.64 m/s², J_max = 1.2 m/s³. Ba cận thời gian lần lượt khoảng 8.750, 11.238 và 8.879 s phase; chọn T ≈ 11.238 s phase. Ở u = 0.5, s = 0.5 nên vị trí là (-3.5,0). Peak speed theo phase ≈ 1.168 m/s, thấp hơn trần 1.5 m/s.

Mỗi cạnh được chạy từ trạng thái nghỉ đến trạng thái nghỉ. Với $u=(\tau-t_0)/T\in[0,1]$:

$$
 s(u)=10u^3-15u^4+6u^5,
 \quad p(\tau)=p_0+(p_1-p_0)s(u).
$$

$$
 s'(u)=30u^2-60u^3+30u^4,
$$

$$
 s''(u)=60u-180u^2+120u^3,
 \quad s'''(u)=60-360u+360u^2.
$$

Các cực đại: $\max s'=1.875$, $\max|s''|=10/\sqrt3$, $\max|s'''|=60$.

Với cạnh dài $L$, chọn:

$$
 T=\max\left(\frac{1.875L}{v_{edge}},
 \sqrt{\frac{(10/\sqrt3)L}{0.5a_+}},
 \sqrt[3]{\frac{60L}{0.5J_{max}}}\right).
$$

Hệ số 0.5 để dành dư địa tăng tốc/jerk cho việc đổi nhịp điều phối và hiệu chỉnh bám. Nếu scenario có `edge_speed_mps`, nó thay speed limit của cạnh cho thí nghiệm đó; nếu không dùng speed limit bản đồ. Luôn áp dụng thêm trần tốc độ theo tải.

Tại trạm, chèn một segment đứng yên dài `service_s`. Mọi waypoint đều dừng; chưa có corner blending hoặc bo cua liên tục. Do cạnh ngắn và giới hạn gia tốc, tốc độ thực tế có thể thấp hơn đáng kể trần 2 m/s.

**Jerk được ràng buộc trên quỹ đạo tham chiếu**. Bộ tracker giới hạn gia tốc nhưng chưa đảm bảo jerk của vận tốc thực thi sau hiệu chỉnh UWB, đổi phase hoặc phanh lỗi. Không được diễn giải `max_jerk_mps3` là bảo đảm jerk cho mọi tình huống.

Nguồn: `planning/timed_trajectory.py`.

## 5. Đặt chỗ không gian–thời gian

### 5.1. Chính sách lập lịch

| Ký hiệu / giá trị | Định nghĩa | Nguồn |
| --- | --- | --- |
| $\tau_{now}$ | Phase khi coordinator lập lịch | Runtime, s phase |
| 0.5 trong công thức start | Lead time cố định trước khởi hành | Hằng số `self.phase + .5` trong ParallelFleet |
| $k$ | Chỉ số thử dịch thời điểm, bắt đầu từ 0 | Số nguyên không âm |
| $\Delta_{slot}$ | Bước dịch thời điểm | `departure_slot_s`, 0.5 s phase |
| Horizon | Độ dịch tối đa được tìm | `planning_horizon_s`, 900 s phase; không phải thời lượng task |

**Ví dụ:** đang ở phase 10 s, các start được thử là 10.5, 11.0, 11.5… s phase. Planner chọn candidate đầu tiên không xung đột; start thực tế không thể biết cố định trước khi xét các robot khác.

`TimedReservations` lập lịch ưu tiên theo thứ tự giao task/robot. Mỗi trajectory có các interval segment `[start, end]`; robot khác có thể dùng cùng cạnh/nút tại thời điểm khác. Không khóa X1 đến hết nhiệm vụ như baseline.

Planner thử thời điểm khởi hành:

$$
 t_{start}=\tau_{now}+0.5+k\Delta_{slot},\quad k=0,1,\ldots
$$

với `departure_slot_s = 0.5`, horizon mặc định 900 s. Trước start và sau end, robot được xem đứng tại home. Robot chưa có trajectory được xem đứng tại home xuyên suốt horizon.

Từng candidate được kiểm tra với **toàn bộ quỹ đạo** robot đã đặt chỗ; chỉ commit khi tất cả cặp đạt. Kiểm tra nhanh hình học phát hiện tuyến luôn bị robot chưa được lập lịch chắn tại home; candidate đó nhận `PLANNING_WAIT`. Một lần thất bại chỉ thử lại khi tập nhiệm vụ được lập lịch thay đổi, tránh tìm kiếm 900 s ở mọi tick.

Đây là **time reservation cho các segment của một hành trình đã định trước**, commit nguyên lịch một cách nguyên tử. Phiên bản này chỉ dịch thời điểm khởi hành, chưa chèn chờ ở node trung gian, chưa rolling-horizon replan hoặc tìm MAPF tối ưu. Vì vậy không tạo hold-and-wait lúc đang chạy, nhưng prioritized planning không complete: có thể không tìm được lịch dù một cách chọn tuyến/thứ tự khác tồn tại. `PLANNING_WAIT` phải được xử lý bằng đổi nhiệm vụ/bản đồ hoặc chạy lại sau kiểm tra; không có bảo đảm starvation-free cho mọi tải công việc.

### 5.2. Kiểm tra swept discs

| Ký hiệu | Định nghĩa | Đơn vị / giá trị |
| --- | --- | --- |
| $r_{body}$ | Bán kính circle vật lý của robot | 0.4 m |
| $e_{tracking}$ | Biên sai lệch vị trí bám dùng để nới circle | Demo 0.08 m, cấu hình gốc 0.12 m |
| $R$ | Bán kính circle reservation | Demo 0.48 m |
| $r_0,r_1$ | Vector vị trí tương đối tại đầu/cuối khoảng lấy mẫu | m, tính cho từng cặp |
| $\Delta r$ | Thay đổi vector tương đối trong khoảng | m |
| $\lambda^*$ | Vị trí chuẩn hóa của điểm gần nhất trong khoảng | [0,1], không đơn vị |
| $d_{min}$ | Khoảng cách tâm nhỏ nhất nội suy giữa hai robot | m |
| $\Delta t_{sample}$ | Bước lấy mẫu reservation tối đa | 0.1 s phase |
| $\epsilon_{chord}$ | Bù sai số xấp xỉ quỹ đạo bằng đoạn thẳng | m |

**Ví dụ:** epsilon_chord = 0.8 × 0.1² / 4 = 0.002 m. Candidate cần khoảng cách tâm ít nhất 2 × 0.48 + 0.002 = **0.962 m** trên mọi interval. Đây là tiêu chí lập lịch, khác D stop trong ACC. Nếu Δr = 0, khoảng cách không đổi; mã dùng mẫu số tối thiểu 10⁻¹⁵ để tránh chia 0.

Mô hình chiếm chỗ là hình tròn bán kính:

$$
 R=r_{body}+e_{tracking}.
$$

Demo có $r_{body}=0.4$ m và $e_{tracking}=0.08$ m. So sánh trên lưới thời gian `reservation_sample_s = 0.1` s. Không chỉ so khoảng cách ở các snapshot: xét chuyển động tương đối tuyến tính giữa hai sample.

Với $r_0=p_i(t)-p_j(t)$, $\Delta r=r_1-r_0$:

$$
 \lambda^*=\operatorname{clip}\left(-\frac{r_0\cdot\Delta r}{\|\Delta r\|^2},0,1\right),
 \quad d_{min}=\|r_0+\lambda^*\Delta r\|.
$$

Candidate được chấp nhận khi mọi interval thỏa:

$$
 d_{min}\ge2R+\epsilon_{chord},
 \quad \epsilon_{chord}=a_{cfg}\Delta t_{sample}^2/4.
$$

Phần bù chord dựa trên bound nội suy tuyến tính $a\Delta t^2/8$ cho từng trajectory. Bảo vệ circle/body chỉ đúng khi actual tracking nằm trong envelope đã giả định. Runtime kiểm tra estimated tracking; evaluator kiểm tra actual tracking bằng truth độc lập. Điều này không phải chứng minh an toàn trước nhiễu tùy ý.

Nguồn: `planning/timed_trajectory.py`, `ParallelFleet.reservation_valid()`.

## 6. Đồng hồ phase chung và pause/resume

### Ký hiệu và giá trị

| Ký hiệu | Định nghĩa | Đơn vị / nguồn |
| --- | --- | --- |
| $\tau_k$ | Phase tại tick k | s phase, khởi tạo 0 |
| $\rho_k$ | Tỷ lệ tiến phase so với simulation | Không đơn vị; [0,1], khởi tạo 0 |
| $\rho_{target}$ | Scale mục tiêu do các giới hạn ACC/pause quyết định | Runtime |
| $p'_i(\tau)$ | Vận tốc quỹ đạo robot i theo phase | m/s phase; mã xấp xỉ bằng sai phân trên dt |
| $v_{safe,i}$ | Tốc độ cho phép cuối cùng của ACC robot i | m/s, gồm cả giới hạn headway nếu có leader |
| $\gamma$ | Tốc độ đổi scale tối đa | `phase_slew_per_s` = 0.15 1/s |

**Ví dụ:** dt = 0.05 s, rho = 0.5 thì phase tiến 0.025 s mỗi tick. Scale chỉ đổi tối đa 0.15 × 0.05 = 0.0075 mỗi tick; từ 1 về 0 mất khoảng 6.67 s simulation nếu không có fault override. Với rho = 0.5, lookahead để giảm phase về dừng là 0.5²/(2 × 0.15) ≈ 0.833 s phase. Khi tốc độ tham chiếu gần 0, mã bỏ phép chia thay vì chia cho 0.

Mọi robot thực thi trên cùng thời gian ảo $\tau$:

$$
 \tau_{k+1}=\tau_k+\rho_k\Delta t,\quad0\le\rho\le1.
$$

ACC từng robot trả về một giới hạn tốc độ; coordinator lấy:

$$
 \rho_{target}=\min\left(1,\min_i\frac{v_{safe,i}}{\|p'_i(\tau)\|}\right).
$$

Pause hoặc thiếu dữ liệu hợp lệ đặt target về 0. Scale được slew-limit:

$$
 \rho_{k+1}=\rho_k+\operatorname{clip}(\rho_{target}-\rho_k,-\gamma\Delta t,\gamma\Delta t),
$$

với $\gamma=0.15\,s^{-1}$. Quyền trajectory chưa nhận qua transport khiến đồng hồ giảm nhịp trước start; phần lookahead $\rho^2/(2\gamma)$ dự trù quãng phase cần để dừng.

Đổi cùng một phase cho toàn fleet giữ nguyên thứ tự tương đối của các trajectory trong lịch. **Một robot bị hạn chế có thể làm cả đội chậm lại**; đây là lựa chọn bảo thủ hiện tại, chưa phải ACC độc lập tối ưu throughput.

Pause giảm scale dần, giữ phase khi scale bằng 0; Resume tăng scale dần. Hiệu chỉnh pose nhỏ vẫn có thể tiếp tục để hội tụ về điểm tham chiếu. Pause trên dashboard là yêu cầu vận hành, không phải emergency stop an toàn.

Nguồn: `fleet/parallel_fleet.py`.

## 7. ACC và khoảng cách dừng

### Ký hiệu: phân biệt khoảng trống, margin và giảm tốc

| Ký hiệu | Định nghĩa | Đơn vị / giá trị |
| --- | --- | --- |
| $v$ | Tốc độ hiện tại từ norm vận tốc lệnh trước | m/s, runtime |
| $T_r$ | Thời gian phản ứng giả định | `reaction_time_s` = 0.25 s |
| $b$ | Độ lớn giảm tốc đưa vào công thức đang xét | m/s²; **ACC dùng 0.12**, profile xe tải 1000 kg có bₛ = 0.56 |
| $M$ | Margin tổng trong phép tính ACC | m; safety_margin_m + uncertainty của chính robot |
| $D_{stop}$ | Khoảng trống cần theo mô hình đang xét | m, tính mỗi tick |
| $g_{gap}$ | Khoảng trống dọc hướng chuyển động còn sử dụng được | m, minimum cảm biến/peer, không phải khoảng cách tâm |
| $v_{safe}$ | Trần tốc độ từ nghịch đảo công thức D stop | m/s, runtime |
| $T_h$ | Time headway mục tiêu khi có leader | `time_headway_s` = 0.8 s |
| $v_{headway},v_{allowed}$ | Trần từ headway và trần cuối cùng | m/s, runtime |

Không thay bₛ vào rồi kết luận đó là D dashboard: phải biết hàm gọi đang dùng giảm tốc nào. Ví dụ dưới đây giả sử uncertainty = 0.02 m, nên M = 0.08 + 0.02 = 0.10 m.

**Ví dụ tại v = 1.5 m/s:**

- D theo service profile tải 1000 kg: 0.10 + 1.5 × 0.25 + 1.5²/(2 × 0.56) ≈ **2.484 m**.
- D theo ACC điều tiết phase hiện tại: 0.10 + 1.5 × 0.25 + 1.5²/(2 × 0.12) = **9.850 m**.
- Nếu g_gap = 3 m, ACC cho v_safe ≈ **0.805 m/s**. Headway cho (3−0.10)/0.8 = 3.625 m/s, nên giới hạn có hiệu lực vẫn là 0.805 m/s trước các cap khác.

Đây là các phép thay số minh họa, không phải kết quả đo quãng phanh. Với horizon cảm biến 8 m, ACC bảo thủ còn có thể chặn tốc độ ngay khi trần cấu hình là 2 m/s.

Với tốc độ $v$, reaction time $T_r$, giảm tốc $b$, margin $M$:

$$
 D_{stop}=M+vT_r+\frac{v^2}{2b}.
$$

Đảo công thức để tính tốc độ cho phép trong khoảng trống $g_{gap}$:

$$
 v_{safe}=\max\left(0,\sqrt{(bT_r)^2+2b\max(g_{gap}-M,0)}-bT_r\right).
$$

ACC hiện dùng `coordination_deceleration_mps2 = 0.12` m/s², thấp hơn service brake, nhằm giảm tốc sớm khi nhịp toàn đội thay đổi. Đây là envelope heuristic; chưa có chứng minh rằng rate-limit phase luôn tạo đúng giảm tốc này trong mọi tổ hợp profile và tracking error.

Reaction mặc định 0.25 s. Margin dùng `safety_margin_m + own_uncertainty`. Demo override margin 0.08 m để phù hợp hình học mô hình nhỏ; **không sử dụng margin demo này cho robot tải tấn thật**.

### 7.1. Nhận diện robot phía trước

| Ký hiệu | Định nghĩa | Đơn vị / giá trị |
| --- | --- | --- |
| $u=(u_x,u_y)$ | Vector đơn vị theo hướng trajectory đang đi | Không đơn vị, tính từ hướng chuyển động |
| $\Delta p=p_j-p_i$ | Vị trí robot khác j trừ vị trí robot đang xét i | Vector m, từ localization |
| $d_\parallel,d_\perp$ | Khoảng cách chiếu dọc và độ lệch ngang | m |
| $r$ | Bán kính body | 0.4 m |
| $\eta_i,\eta_j$ | Giá trị uncertainty_m của hai pose | m, runtime; **không phải sigma nhiễu range** |
| $w$ | Bán kính hiệu lực cho kiểm tra hành lang quét | m; 2r + eta_i + eta_j |
| $age_j$ | Tuổi mẫu định vị của robot j | s; max(0, now − measured_s của j) |
| $g_{ij}$ | Gap dự đoán tới robot j đã bù tuổi dữ liệu | m |
| $v_i,v_j$ | Speed của i và vector vận tốc của j | m/s; trong closing speed, v_i là scalar |

**Ví dụ:** i ở (0,0), j ở (3,0), u = (1,0), eta_i = eta_j = 0.02 m, v_i = 1 m/s, age_j = 0.1 s. Khi đó w = 0.84 m; d_parallel = 3 m; d_perp = 0; g_ij = 3 − 0.84 − 0.1 = **2.06 m**. Nếu j đứng yên, closing speed = 1 m/s.

Với hướng chuyển động đơn vị $u$, độ lệch tương đối $\Delta p$:

$$
 d_\parallel=\Delta p\cdot u,
 \quad d_\perp=|\Delta p_xu_y-\Delta p_yu_x|.
$$

Chỉ xét robot có $d_\parallel>0$ và $d_\perp<w$, với $w=2r+\eta_i+\eta_j$. Khoảng trống dọc hành lang quét:

$$
 g_{ij}=d_\parallel-\sqrt{w^2-d_\perp^2}-v_i\,age_j.
$$

Lấy minimum giữa các peer và cảm biến cục bộ. Thêm giới hạn time-headway khi nhận diện leader:

$$
 v_{headway}=\max(0,(g_{gap}-M)/T_h),\quad T_h=0.8s,
$$

$$
 v_{allowed}=\min(v_{safe},v_{headway}).
$$

Closing speed được ghi $v_{closing}=v_i-v_j\cdot u$. Hiện **không dùng quãng phanh xe trước để giảm D**: coi vật cản phía trước có thể đứng yên, là lựa chọn bảo thủ. Giao lộ/cắt ngang được xử lý bằng timed trajectory reservations, không chỉ bằng quy tắc leader.

`gap_m` là khoảng trống theo hành lang dự đoán; khác với khoảng cách Euclidean giữa tâm và khác với minimum clearance tới mọi vật thể trong logger.

Nguồn: `robot/adaptive_cruise.py`, `robot/motion_profile.py`.

## 8. Ước lượng và bám quỹ đạo

### Ký hiệu, dữ liệu vào và giá trị cố định

| Ký hiệu | Định nghĩa | Đơn vị / nguồn |
| --- | --- | --- |
| $t_m$, age | Timestamp đo và tuổi mẫu | s, Pose.measured_s và now − measured_s |
| $z(t_m),z_{now}$ | Vị trí UWB đo được và vị trí đo đã bù trễ | Vector m |
| $\hat p_{k-1},\hat p^-_k,\hat p_k$ | Estimate trước, tiên đoán, estimate sau cập nhật | Vector m, runtime |
| $\alpha$ | Gain trộn đo mới | 0.2 với UWB, 1 với L0; hằng số `_localize()` |
| $p_{ref}$ | Vị trí từ trajectory tại phase yêu cầu | Vector m |
| $K_p$ | Gain sửa sai lệch vị trí | `tracking_gain` = 0.8 1/s |
| $v^*,v_{k-1},v_k$ | Vận tốc mong muốn, lệnh trước và lệnh mới | Vector m/s |
| $\Delta v$, bound | Thay đổi vận tốc mong muốn và thay đổi tối đa cho một tick | Vector m/s và scalar m/s |

**Ví dụ predictor một chiều:** estimate trước là 1.000 m, vận tốc 0.5 m/s, dt = 0.05 s → tiên đoán 1.025 m. Đo z = 1.020 m có age = 0.1 s → z_now = 1.070 m. Với alpha = 0.2, estimate mới = 1.025 + 0.2 × (1.070−1.025) = **1.034 m**.

**Ví dụ tracker một chiều:** reference hiện tại 1.050 m, reference tick tới 1.075 m, estimate 1.034 m → v* = (1.075−1.050)/0.05 + 0.8 × (1.050−1.034) = **0.5128 m/s**. Với tải 1000 kg, tăng tốc tối đa một tick là 0.64 × 0.05 = 0.032 m/s; giảm tốc service tối đa là 0.56 × 0.05 = 0.028 m/s. Mã bảo vệ mẫu số norm rất nhỏ để xử lý Δv = 0.

Mẫu UWB có thời điểm đo $t_m$; tuổi mẫu $age=now-t_m$. Predictor dùng vận tốc lệnh đã thực thi:

$$
 \hat p^-_k=\hat p_{k-1}+v_{k-1}\Delta t,
 \quad z_{now}=z(t_m)+v_{k-1}age.
$$

Khi nhận một timestamp đo mới:

$$
 \hat p_k=\hat p^-_k+\alpha(z_{now}-\hat p^-_k).
$$

$\alpha=0.2$ với UWB, 1 với L0. Khởi tạo từ home đã biết; không lấy truth để sửa estimate. Đây là predictor/complementary filter đơn giản, không phải EKF; phép bù trễ dùng vận tốc hiện tại, chưa replay lịch sử vận tốc.

Vận tốc mong muốn của tracker:

$$
 v^*=\frac{p_{ref}(\tau_{k+1})-p_{ref}(\tau_k)}{\Delta t}
       +K_p(p_{ref}(\tau_k)-\hat p_k).
$$

Clip norm theo `motion.speed`. Với $\Delta v=v^*-v_{k-1}$, chọn bound $a_+\Delta t$ nếu tăng tốc, $b_s\Delta t$ nếu $v_{k-1}\cdot\Delta v<0$, sau đó:

$$
 v_k=v_{k-1}+\min(1,bound/\|\Delta v\|)\Delta v.
$$

Nếu estimated tracking error vượt `tracking_envelope_m`, lỗi latch cả fleet. Kết thúc nhiệm vụ chỉ khi phase đã qua end, estimate gần home trong `arrival_tolerance_m`, và tốc độ dưới 0.03 m/s. Completion được ghi sau khi về home, không phải ngay khi đến trạm.

## 9. Lỗi và phanh

### Tham số phát hiện lỗi và ví dụ phanh

| Đại lượng | Giá trị / nguồn | Cách hiểu |
| --- | --- | --- |
| Tuổi localization tối đa | 0.65 s, localization_timeout_s | Pose không hợp lệ quá thời gian khởi động hoặc mẫu quá cũ gây lỗi |
| Uncertainty tối đa timed | 0.08 m, max_parallel_uncertainty_m | So với uncertainty của pose valid |
| Tuổi heartbeat tối đa | 0.7 s, heartbeat_timeout_s | Timestamp đo simulation; không phải thời gian request HTTP |
| Tracking envelope demo | 0.08 m | Sai lệch estimate so với reference gây fault nếu vượt |
| $b_e$ | Giảm tốc emergency theo tải, m/s² | Không dùng b của ACC |
| $v_k,v_{k+1}$ | Vector lệnh trước/sau phanh | m/s |

**Ví dụ tải 1000 kg, v = 1.5 m/s:** b_e = 0.96 m/s²; mỗi tick giảm speed 0.96 × 0.05 = 0.048 m/s; tick đầu còn 1.452 m/s. Thời gian dừng liên tục lý tưởng v/b_e ≈ 1.563 s và quãng phanh v²/(2b_e) ≈ 1.172 m, **chưa cộng quãng phản ứng**. Thực thi rời rạc có làm tròn theo dt. Nếu speed bằng 0 thì tiếp tục giữ 0.

Các lỗi `LOCALIZATION_STALE`, `LOCALIZATION_UNCERTAIN`, `HEARTBEAT_TIMEOUT`, `TRACKING_ENVELOPE` latch toàn fleet; không cho Resume xóa lỗi. Mỗi robot giữ hướng vận tốc trước đó và giảm norm:

$$
 v_{k+1}=v_k\max(0,1-b_e\Delta t/\|v_k\|).
$$

Tài nguyên fleet chuyển BLOCKED. Cần dừng phiên, kiểm tra nguyên nhân và khởi chạy lại. Không tự giải phóng quyền khi mất heartbeat.

**Giới hạn:** phanh lỗi có thể làm xe lệch trajectory đã đặt chỗ. Chưa reserve reachable braking tubes cho mọi cặp robot; không có bảo đảm chống va chạm cho mọi emergency phát sinh sát nhau. Evaluator vẫn ghi nhận lệch/va chạm, không tự bỏ qua lỗi để làm kết quả pass.

FleetBridge trong scene vẫn là kinematic: `p_next = p + v * dt`, yaw được tích phân từ yaw rate. Watchdog Lua cũ đặt command về zero khi lệnh quá tuổi 0.3 s; nó chưa mô hình hóa coast/brake khi mất toàn bộ tiến trình Python. Do đó Python emergency braking có giảm tốc, nhưng mất controller hoàn toàn vẫn có dừng tức thời tại lớp scene. Chưa thể dùng hệ thống này để xác nhận phanh vật lý.

## 10. UWB L0–L3

### Ký hiệu và cấu hình định vị

| Ký hiệu | Định nghĩa | Đơn vị / kích thước |
| --- | --- | --- |
| $p=(x,y)$ | Vị trí XY tag cần ước lượng | m, vector 2 phần tử |
| $a_i,a_i^{xy}$ | Anchor thứ i trong 3D và phần XY | m; i = 0…3 trong warehouse hiện tại |
| $h$ | Độ cao tag đã biết | 0.36 m; khác h(n) của A* |
| $d_i,\hat d_i$ | Range đo và range dự đoán từ vị trí hiện tại | m |
| $\epsilon_i,\sigma$ | Nhiễu range và độ lệch chuẩn của nó | m; demo sigma = 0.005 m |
| $\mathcal N(0,\sigma^2)$ | Phân phối Gaussian trung bình 0, phương sai sigma² | Sai số ngẫu nhiên, không phải một số cố định |
| $q_i$ | Range bình phương đã trừ thành phần cao độ | m² |
| A, b trong `lstsq(A,b)` | Ma trận/vế phải hệ tuyến tính ban đầu | 3×2 (m) và 3 phần tử (m²); b này không phải giảm tốc |
| $J,J_i$ | Jacobian ranges theo x/y và hàng thứ i | 4×2 và 1×2; không đơn vị |
| $\Delta p$ | Bước hiệu chỉnh Gauss–Newton | Vector m |
| $U$ | Uncertainty heuristic trả về pose | m, runtime; không phải bảo đảm thống kê |
| $RMSE_{range}$ | Căn trung bình bình phương residual các range | m |
| $\operatorname{tr}$ | Tổng phần tử đường chéo ma trận | Phép toán, không có giá trị cố định |

Anchors từ [warehouse.json](../config/warehouse.json): (-8.5,-5.5,2.8), (8.5,-5.5,2.8), (8.5,5.5,2.8), (-8.5,5.5,2.8) m. Ví dụ tag tại (0,0,0.36), range không nhiễu đến mỗi anchor ≈ **10.414 m**; range ngang ≈ 10.124 m. L2 giải ngược để tìm XY từ các range đo này.

| Khóa trong scenario.localization | Demo L2 | Ý nghĩa |
| --- | ---: | --- |
| sigma_m | 0.005 m | Độ lệch chuẩn nhiễu range |
| update_s | 0.1 s | Chu kỳ tạo mẫu, tương đương 10 Hz |
| delay_s | 0.1 s | Trễ từ lúc đo đến lúc nhận |
| dropout | 0 nếu bỏ trống | Xác suất bỏ một mẫu |
| max_uncertainty_m | 0.08 m | Ngưỡng valid của localizer |

L3 trong `tc06_uwb_l3.json` có bộ giá trị khác: sigma 0.03 m, dropout 0.03, NLOS bias anchor 0 là 0.04 m, xác suất outlier mỗi anchor là 0.03 và outlier dương 0.3 m; ngưỡng uncertainty 0.25 m. Không áp các giá trị L3 này cho demo L2 mặc định. L1 áp sigma lên x/y; L2/L3 áp sigma lên range.

- L0: pose ground truth, không nhiễu.
- L1: $x_m=x+\mathcal N(0,\sigma^2)$, tương tự y; uncertainty $3\sigma$.
- L2: range 3D đến anchors, known tag height; giải XY bằng least squares.
- L3: L2 cộng NLOS bias tại anchor đầu và outlier dương ngẫu nhiên.

Với anchor $a_i=(a_{ix},a_{iy},a_{iz})$ và tag height $h$:

$$
 d_i=\sqrt{(x-a_{ix})^2+(y-a_{iy})^2+(h-a_{iz})^2}+\epsilon_i.
$$

Đặt $q_i=d_i^2-(h-a_{iz})^2$. Trừ phương trình anchor 0:

$$
 2(a_i^{xy}-a_0^{xy})^Tp=q_0-q_i+\|a_i^{xy}\|^2-\|a_0^{xy}\|^2.
$$

Giải `lstsq(A,b)` rồi refine 5 bước Gauss–Newton với:

$$
 J_i=(p-a_i^{xy})/\hat d_i,
 \quad\Delta p=\arg\min_\delta\|J\delta-(d-\hat d)\|^2.
$$

Uncertainty heuristic:

$$
 U=3\sigma\sqrt{\operatorname{tr}((J^TJ)^+)}+RMSE_{range}.
$$

L2/L3 trả valid nếu U không vượt cấu hình localizer. Parallel controller kiểm tra thêm `max_parallel_uncertainty_m = 0.08` m; đây là heuristic không phải bound xác suất được chứng minh. Noise lớn có thể gây FAULT thay vì tiếp tục chạy.

Queue mô phỏng measurement update period, dropout và receipt delay. Yaw lấy từ simulator ở mọi mode. Chưa có RF propagation, TDMA/airtime contention hoặc đo peer-to-peer thật.

Demo mới: L2, sigma range 0.005 m, update 0.1 s, delay 0.1 s. Đây là cấu hình thuận lợi để kiểm thử baseline; chưa đại diện đầy đủ môi trường kim loại/NLOS nhà xưởng.

Nguồn: `localization/uwb_simulator.py`, `localization/ground_truth.py`.

## 11. Truyền thông và API dashboard

### Giá trị điều khiển truyền thông

| Trường / hằng số | Demo / giá trị hiện tại | Ý nghĩa |
| --- | --- | --- |
| transport.delay_s | 0 s | Trễ mỗi gói protocol; khác trễ UWB 0.1 s |
| transport.loss | 0 | Xác suất bỏ gói, trong [0,1] |
| transport.duplicate | 0 | Xác suất tạo bản sao, trong [0,1] |
| Duplicate extra delay | 0.1 s | Hằng số Transport.send |
| sequence | Tăng từ 1 | Số thứ tự gói; bản sao giữ sequence gốc |
| seed | 42 | Seed scenario; mỗi localizer dùng thêm chỉ số robot |
| Grant retry | Khoảng 0.2 s | Hằng số ParallelFleet.tick |
| Heartbeat timed | Một lần/tick, 20 Hz | Khi không chủ động inject mất heartbeat |
| HTTP port | 8080 với run_demo.sh | UI/API localhost; không phải cổng ZeroMQ |
| ZeroMQ port | 23000 mặc định | Liên kết Python↔simulator |

Task ví dụ: `{"id":"JOB-001","robot":"AMR_01","stops":["Pickup_A"],"payload_kg":1000}`. `id` là chuỗi duy nhất, `robot` là ID tồn tại, `stops` là danh sách 1–12 trạm đã khai báo, tải phải trong 0–1500 kg. Đây là đầu vào người dùng, không phải biến toán học tự sinh từ UWB.

Transport dùng priority queue `(delivery_time, sequence, insertion_counter)`. Gói bị bỏ với xác suất `loss`; duplicate dùng cùng sequence và đến trễ thêm 0.1 s; delay cố định theo scenario. PRNG được seed để tái lập.

Trong timed mode: heartbeat và trajectory grant đi qua transport; grant retry 0.2 s và được chấp nhận khi task ID + token khớp nhiệm vụ hiện tại. Heartbeat cũ không làm lùi timestamp. Không chạy quá start khi chưa nhận grant. Pose đến từ UWB simulator nội bộ với delay riêng; **chưa mô phỏng thêm một đường mạng telemetry robot→backend độc lập**. ZeroMQ motion link là localhost trực tiếp.

API chỉ bind `127.0.0.1`:

- `GET /api/state`: estimates, truth đối chiếu, velocity, tải, uncertainty, age, route, ACC, queue, receipt lệnh.
- `POST /api/tasks`: `{id, robot, stops, payload_kg}`; enqueue, trả HTTP 202 + command ID.
- `POST /api/pause`: `{paused: true|false}`.

HTTP 202 chỉ xác nhận enqueue. State trả receipt `APPLIED` hoặc `REJECTED`; ID trùng, robot/trạm sai và tải ngoài giới hạn bị từ chối. Queue tối đa 128; body tối đa 8192 bytes; bắt buộc JSON và chặn Origin khác host. Không triển khai auth/TLS cho truy cập từ xa; không bind public.

Scenario `interactive` khởi đầu không task, giữ phiên chạy đến 3600 s hoặc Ctrl+C. Mỗi task web hiện chọn một trạm và tự về home; API hỗ trợ nhiều trạm. Không hỗ trợ hủy task đang chạy hoặc đổi đích giữa hành trình.

## 12. Chế độ atomic kế thừa

### Giá trị baseline và trạng thái tài nguyên

| Ký hiệu / trạng thái | Định nghĩa | Giá trị / nguồn |
| --- | --- | --- |
| $D$ | Ngưỡng khoảng trống để tiếp tục chạy baseline | m, runtime |
| $v$ | Norm vận tốc command đang được kiểm tra | m/s |
| $a_{cfg}$ | Gia tốc được baseline dùng thay cho giảm tốc | 0.8 m/s²; không dùng profile tải |
| safety_margin | Margin cơ sở của scenario atomic | Mặc định 0.18 m |
| Token | Owner + generation tăng dần khi acquire | Chuỗi, ví dụ AMR_01:1 |
| RESERVED / OCCUPIED / BLOCKED | Giữ quyền / đang vào zone / khóa do lỗi | State rời rạc, không phải tọa độ |

**Ví dụ demo_legacy:** v = 0.65 m/s, a_cfg = 0.8 m/s², dt = 0.05 s, margin = 0.18 m → D = 0.65²/(2 × 0.8) + 0.65 × 0.05 + 0.18 = **0.4765625 m**. Không dùng kết quả này để diễn giải D safety của timed demo.

Các scenario không có `coordination: timed` tiếp tục dùng FleetManager cũ. Demo cũ được giữ tại `demo_legacy`.

Tài nguyên gồm node không phải parking, edge vô hướng chuẩn hóa và zone có node nằm trên route. Acquire toàn bộ bundle chỉ thành công nếu tất cả resource rảnh. Pending requests ưu tiên thời điểm yêu cầu rồi ID robot; yêu cầu mới không vượt yêu cầu cũ có resource giao nhau. Token `robot:generation` chống stale/duplicate RELEASE. Chỉ release khi token khớp, toàn body đã clear và không resource nào BLOCKED.

Zone ENTER/EXIT dùng rectangle mở rộng bởi radius + uncertainty; EXIT chỉ đổi OCCUPIED→RESERVED. Bundle giữ đến home. Atomic mode phòng hold-and-wait nhưng hạn chế concurrency. Wait-for graph và DFS tìm cycle chuẩn hóa rotation; chỉ phát hiện, không có maneuver phục hồi.

Safety baseline:

$$
 D=v^2/(2a_{cfg})+v\Delta t+safety\_margin.
$$

Pose invalid/stale, thiếu grant hoặc gap nhỏ hơn D làm command zero ngay. Đây là behavior legacy, khác profile phanh của timed mode.

Nguồn: `fleet/reservation_table.py`, `fleet/traffic_manager.py`, `planning/conflict_detector.py`, `robot/safety_controller.py`.

## 13. Động học mecanum

### Ký hiệu và hệ quy chiếu

| Ký hiệu | Định nghĩa | Đơn vị / giá trị |
| --- | --- | --- |
| $r_w$ | Bán kính bánh xe | 0.075 m |
| $l_x,l_y$ | Hai khoảng cách từ tâm tới vị trí bánh dùng trong mô hình | 0.23 và 0.22 m |
| $k=l_x+l_y$ | Hệ số kích thước mecanum | 0.45 m; **không phải chỉ số tick** trong mục này |
| $v_x,v_y$ | Vận tốc tịnh tiến theo body frame | m/s; khác world frame nếu yaw khác 0 |
| $\omega$ | Yaw rate của thân xe | rad/s; timed mode hiện đặt 0 |
| $\omega_{FL},\omega_{FR},\omega_{RL},\omega_{RR}$ | Tốc độ góc bốn bánh, trước trái/phải, sau trái/phải | rad/s, đầu ra ánh xạ |
| $w_1,w_2,w_3,w_4$ | Cùng bốn tốc độ bánh theo thứ tự trên | rad/s, đầu vào phép nghịch đảo |
| yaw | Góc thân xe trong world frame | rad, từ simulator |
| $R(-yaw)$ | Ma trận quay world→body | Ma trận 2×2 không đơn vị; khác bán kính reservation R |

**Ví dụ:** body velocity (0.5,0,0) m/s, rad/s → cả bốn bánh quay 0.5/0.075 ≈ **6.667 rad/s**. Body velocity (0,0.5,0) → bánh lần lượt (-6.667,+6.667,+6.667,-6.667) rad/s theo quy ước X roller của dự án.

Bánh thứ tự FL, FR, RL, RR; bán kính $r_w$, $k=l_x+l_y$, vận tốc body $(v_x,v_y,\omega)$:

$$
 \begin{bmatrix}\omega_{FL}\\\omega_{FR}\\\omega_{RL}\\\omega_{RR}\end{bmatrix}
 =\frac1{r_w}
 \begin{bmatrix}1&-1&-k\\1&1&k\\1&1&-k\\1&-1&k\end{bmatrix}
 \begin{bmatrix}v_x\\v_y\\\omega\end{bmatrix}.
$$

Nghịch đảo:

$$
 v_x=\tfrac{r_w}{4}(w_1+w_2+w_3+w_4),
\quad v_y=\tfrac{r_w}{4}(-w_1+w_2+w_3-w_4),
$$

$$
 \omega=\tfrac{r_w}{4k}(-w_1+w_2-w_3+w_4).
$$

Đổi world→body bằng rotation $R(-yaw)$. Nếu $v^{world}$ là vector vận tốc XY theo trục kho và $v^{body}$ là vector theo trục thân xe (cả hai tính bằng m/s), phép đổi cụ thể là:

$$
 v^{body}=R(-yaw)v^{world},\qquad
 R(-yaw)=\begin{bmatrix}
 \cos(yaw)&\sin(yaw)\\
 -\sin(yaw)&\cos(yaw)
 \end{bmatrix}.
$$

Ví dụ yaw = π/2 rad, world velocity (0.5,0) m/s → body velocity (0,-0.5) m/s.

Parallel trajectory hiện giữ yaw rate bằng 0, tận dụng chuyển động holonomic. Wheel joints là animation; không có torque control hoặc mô phỏng tiếp xúc roller–sàn.

Nguồn: `robot/mecanum_controller.py`, `simulation/scripts/fleet_bridge.lua`.

## 14. Cảm biến cục bộ và đánh giá độc lập

### Ký hiệu hình học và chỉ số đánh giá

| Ký hiệu | Định nghĩa | Đơn vị / nguồn |
| --- | --- | --- |
| $x,y$ | Tâm robot đang kiểm tra | m |
| $x_c,y_c$ | Tâm rectangle kệ/vật cản | m, từ warehouse |
| $w,h$ trong rectangle | Chiều rộng/cao theo hai trục mặt phẳng | m; h này không phải độ cao tag UWB |
| $r$ | Bán kính circle robot | 0.4 m |
| $d_x,d_y$ | Khoảng lệch từ tâm robot đến rectangle theo từng trục, clip âm về 0 | m |
| clearance | Khoảng trống có dấu giữa circle và rectangle | m; âm là chồng lấn |
| $p_i,p_j$ | Hai tâm robot khi tính pair gap | Vector m |
| $N,n$ | Số mẫu hợp lệ được tính RMSE và chỉ số mẫu | N là số nguyên runtime, không phải lực Newton |
| $x_n,y_n$ | Estimate ở mẫu n | m |
| $x^{GT}(t_{m,n}),y^{GT}(t_{m,n})$ | Truth khớp timestamp đo của mẫu n | m |
| $t_{m,n}$ | Thời điểm đo của mẫu n | s simulation |

Các hằng số cảm biến hình học trong `adapters/geometry.py`: bước quét 0.04 m, tối đa 8 m; adapter chỉ kết hợp proximity sensor nếu cos góc với hướng chuyển động > 0.7 (không đơn vị). Chúng đang được viết trong mã, không đọc từ robots.json.

**Ví dụ hình học:** rectangle tâm (0,0), w = 4 m, h = 1.2 m; robot tâm (3,0), r = 0.4 m → dx = 1 m, dy = 0, clearance = **0.6 m**. Hai tâm robot cách 1.2 m → pair gap = 1.2−0.8 = **0.4 m**.

**Ví dụ RMSE:** hai mẫu có độ lớn sai số vị trí 0.03 và 0.04 m → RMSE = sqrt((0.03²+0.04²)/2) ≈ **0.03536 m**. Hoàn thành 3 task trong 94.25 s simulation → throughput ≈ **114.59 task/giờ simulation**, không phải năng suất đã đo của nhà máy thật.

Directional geometry ray-marches swept footprint theo hướng chuyển động, bước 0.04 m, horizon 8 m. Mỗi sample lấy min clearance tới tường, AABB kệ, circle robot và circle vật cản. Coppelia adapter lấy minimum với proximity sensors thật có hướng phù hợp (cosine > 0.7). Đây là cảm biến lý tưởng bù blind spots; không phải UWB.

Circle–rectangle clearance:

$$
 d_x=\max(|x-x_c|-w/2,0),\quad d_y=\max(|y-y_c|-h/2,0),
\quad clearance=\sqrt{d_x^2+d_y^2}-r.
$$

Circle pair gap: $\|p_i-p_j\|-2r$. Native contacts dùng `sim.checkCollision` chassis với obstacles/robots; không đếm bánh–sàn.

Logger đếm onset collision/violation theo cặp, tránh đếm lại mỗi tick. Trong timed mode, reservation violation là actual pose nằm ngoài tracking envelope của trajectory tại phase; atomic mode kiểm owner zone. Hai tiêu chí khác nhau và không được gộp thành cùng phép đo.

RMSE định vị:

$$
 RMSE=\sqrt{\frac1N\sum_n[(x_n-x^{GT}(t_{m,n}))^2+(y_n-y^{GT}(t_{m,n}))^2]}.
$$

Mỗi `(robot_id, measurement_timestamp)` chỉ tính một lần; truth căn tại lúc đo, không lúc nhận. Throughput = completed/duration × 3600. Concurrency là số lệnh có speed > 0.05 m/s; `concurrent_motion_s` cộng dt khi có ít nhất hai robot như vậy. Đây là command-based concurrency, còn collision/clearance dùng actual truth.

Nominal acceptance cần hoàn thành tất cả task, không geometric/native collision và không reservation violation. Expected-fault acceptance cần FAULT + BLOCKED và vẫn phải không collision/violation. Interrupted/incomplete run không được coi là bằng chứng pass.

## 15. Kiểm thử và giới hạn triển khai

`tests/test_parallel.py` kiểm: swept head-on giữa samples, quintic endpoints, load/brake limits, inverse stopping formula, ACC gap/age, ba robot cùng chạy với L0/L2 và nhiều seed, tracking envelope, pause/resume, phanh lỗi có giảm tốc, telemetry/localization fault, task validation, HTTP enqueue/apply và task mới sau khi hoàn thành chuyến trước. `tests/test_core.py` giữ kiểm thử baseline.

Báo cáo nâng cấp: `docs/PARALLEL_VALIDATION.md`. Dữ liệu cũ tại `docs/VALIDATION.md` là nghiệm thu baseline trước nâng cấp.

Chưa triển khai: safety-rated hardware/PLC, động lực học tải tấn, ổn định tải, phanh thử thực tế, distributed robot controller, ROS 2, rolling replanning, recovery maneuver, reachable braking tubes, chứng minh worst-case latency, hoặc bảo đảm an toàn dựa riêng UWB. Hình học robot vẫn 0.6 × 0.5 m và radius 0.4 m; trường payload không tự làm xe/hàng lớn hơn. Muốn kiểm chứng xe tải lớn phải sửa footprint, layout và dựng lại scene tương ứng.


## 16. Kiểm tra dữ liệu, lập lịch tăng dần và vòng đời thực thi

### 16.1. Tiền điều kiện số học và cấu hình

`config/validation.py` kiểm tra trước side effects: mọi đại lượng thực phải hữu hạn, các khối lượng/lực/gia tốc dùng làm mẫu số phải dương, xác suất thuộc [0,1], payload thuộc [0, payload_max_kg], graph và robot/task references phải hợp lệ. JSON không chấp nhận NaN, Infinity hoặc số thực tràn. Các giá trị vật lý vẫn lấy từ `config/robots.json` và scenario, không thay bằng fallback.

Override vẫn là phép cập nhật object ở cấp trên cùng. Do đó `scenario.robot_overrides.motion` thay toàn bộ `motion`: phải cung cấp đầy đủ các khóa được liệt kê trong `config/validation.py::MOTION_KEYS`. Không có deep merge ngầm. Manifest ghi cấu hình hiệu lực sau override.

### 16.2. Hợp lệ của pose và đầu ra

| Đại lượng | Định nghĩa và điều kiện | Đơn vị / nguồn |
| --- | --- | --- |
| x, y, yaw | Thành phần pose phải hữu hạn | m, m, rad; nguồn localization đã chọn |
| measurement_timestamp | Thời điểm đo; không âm và không sau receipt_timestamp | s simulation |
| receipt_timestamp | Thời điểm nhận; không sau thời điểm tick hiện tại (sai số số học 1e-8 s) | s simulation |
| uncertainty_m | Bán kính bất định hữu hạn, không âm | m; estimator |
| valid | Cờ boolean; false vẫn là estimate invalid dù các số hữu hạn | localization |
| velocity command | Vector world [vx, vy, yaw_rate], cả ba thành phần hữu hạn | m/s, m/s, rad/s |

`localization/validation.py` kiểm tra pose trước navigation. Sai số học hoặc timestamp gây `INVALID_LOCALIZATION`. Estimate hữu hạn cũ/home chỉ phục vụ snapshot invalid và không được dùng như phép sửa định vị bằng truth. Atomic dừng robot và giữ tài nguyên bị chặn; timed latch fault toàn đội và giảm tốc theo profile. `main.py` kiểm tra snapshot/time và command trước adapter; lỗi không được chuyển thành lệnh NaN tới simulator. Lua cũng kiểm tra vector trước khi cập nhật command state.

### 16.3. Search tăng dần trên simulation thread

| Tham số / trạng thái | Định nghĩa | Giá trị / nguồn |
| --- | --- | --- |
| planning_candidates_per_tick | Số lần advance search tối đa mỗi robot mỗi tick | 4, `config/robots.json`; số nguyên dương |
| PLANNING | Search chưa kết thúc, tiếp tục tick sau | Trạng thái runtime |
| PLANNING_WAIT | Đã xét hết ứng viên trong horizon mà không tìm được lịch | Trạng thái runtime |
| planning version | Phiên bản lịch/task dùng khi bắt đầu search | Bộ đếm runtime; không phải thời gian |

`TimedReservations.search()` giữ nguyên công thức quintic, clearance và swept conflict của các mục trước; generator yield sau ứng viên bị từ chối. Không có worker thread điều khiển simulator. Fleet giữ search giữa các tick; nếu lịch thay đổi hoặc departure đã lùi sau phase hiện tại, search bắt đầu lại. Trajectory chỉ được commit khi tìm được ứng viên hợp lệ với phiên bản hiện hành.

Khi còn search, desired phase scale bằng 0; scale thực vẫn giảm theo slew của profile hiện có. Simulation time tiếp tục tiến để xử lý watchdog, cảm biến và HTTP commands; phase time có thể chậm hoặc đứng. Ngân sách ứng viên không chứng minh worst-case wall-clock latency vì chi phí một ứng viên phụ thuộc số segment và reservation.

### 16.4. HTTP, tài nguyên và bằng chứng

HTTP thread chỉ enqueue và đọc snapshot/receipt được đồng bộ; simulation thread drain trước cập nhật fleet. Queue tối đa 128 command, bộ receipt tối đa 256; quá tải trả 429 và không loại receipt đang chờ. Body tối đa 8192 byte, timeout đọc 5 s. `QUEUED` xác nhận xếp hàng; `APPLIED` xác nhận áp dụng lệnh, không xác nhận hoàn thành nhiệm vụ. Frontend polling 500 ms, request timeout 3000 ms; request lỗi làm trạng thái stale hiển thị rõ và khóa thao tác.

Runner đóng adapter, logger và dashboard khi startup, runtime hoặc finalization lỗi; lỗi cleanup không che lỗi chính. Launcher kiểm tra executable/cổng trước khi chạy và chỉ kết thúc process group do nó tạo. `update_scene.py` chỉ cập nhật Lua trong scene; `validate_scene.py` từ chối source mismatch trước khi Start và kiểm tra configure 3/10/3, idle, watchdog theo simulation time.

Suite/report tools tạo đích mới, không ghi đè bằng chứng. Kiểm tra nghiệm thu dùng exception tường minh, vẫn hoạt động khi Python chạy với `-O`; suite rỗng, case thiếu/trùng, JUnit không có test thực thi hoặc child exit khác 0 không được coi là pass. Báo cáo tổng hợp lịch sử không chứng minh mã hiện tại. Các lệnh và kết quả thực chạy cho đợt này nằm ở `docs/ENGINEERING_REVIEW.md`.
