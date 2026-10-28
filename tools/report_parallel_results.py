"""Generate the parallel-upgrade report from recorded evidence, never fabricated values."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]


def main():
    def read(name):return json.loads((ROOT/'results'/name).read_text())
    native=read('parallel_coppelia.json');mock=read('parallel_regression_mock.json');live=read('parallel_interactive_coppelia.json')
    suites=list(ET.parse(ROOT/'results/parallel_unit_tests.xml').getroot().iter('testsuite'))
    tests=sum(int(s.get('tests',0)) for s in suites)
    failed=sum(int(s.get('errors',0))+int(s.get('failures',0)) for s in suites)
    assert not failed and all(r['accepted'] for r in native+mock) and live['accepted']
    lines=['# Kiểm chứng nâng cấp điều phối song song','',
           'Ngày: 28/10/2026, Asia/Ho_Chi_Minh. Báo cáo sinh từ các file kết quả, không thay báo cáo baseline cũ.', '',
           f'- {tests} kiểm thử pytest đạt; gồm 19 kiểm thử baseline và các kiểm thử mới về trajectory, ACC, tải, concurrency, định vị, HTTP và pause/resume.',
           f'- {len(native)} lượt demo timed trên CoppeliaSim Edu 4.10.0 rev0, seed 42/43/44: tất cả hoàn thành 3/3 task.',
           f'- {len(mock)} lượt hồi quy mock: demo mới, demo_legacy, head-on, obstacle và transport; tất cả đạt.',
           '- Một lượt end-to-end trên CoppeliaSim: HTTP gửi ba task có tải, backend áp dụng, pause khi đang chạy, đợi scale về 0 rồi resume; hoàn thành 3/3 task.', '',
           '## Kết quả demo timed trên simulator','',
           '| Seed | Tasks | Robot cùng chuyển động tối đa | Thời gian ≥2 robot chạy (s) | Tổng thời gian sim (s) | Max speed (m/s) | Min robot gap (m) | Collision hình học/native | Tracking violations |',
           '| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |']
    for r in native:
        lines.append(f"| {r['seed']} | {r['tasks_completed']}/{r['tasks_total']} | {r['max_simultaneously_moving']} | {r['concurrent_motion_s']:.2f} | {r['duration_sim_s']:.2f} | {r['maximum_speed_mps']:.3f} | {r['minimum_robot_gap_m']:.3f} | {r['collision_count']}/{r['native_collision_count']} | {r['reservation_violations']} |")
    m=live['metrics']
    lines += ['', '## Giao task và pause/resume qua HTTP','',
              f"- Tasks: {m['tasks_completed']}/{m['tasks_total']}; HTTP receipts APPLIED: {live['http_tasks_applied']}; pause/resume verified: {live['pause_resume_verified']}.",
              f"- Concurrency tối đa: {m['max_simultaneously_moving']}; geometric/native collisions: {m['collision_count']}/{m['native_collision_count']}; tracking violations: {m['reservation_violations']}.",
              '- HTTP 202 được kiểm tra riêng với trạng thái APPLIED; không nhầm enqueue với hoàn thành nhiệm vụ.', '',
              '## Bằng chứng','',
              '- [Pytest JUnit](../results/parallel_unit_tests.xml)',
              '- [CoppeliaSim nhiều seed](../results/parallel_coppelia.json)',
              '- [Hồi quy mock](../results/parallel_regression_mock.json)',
              '- [Interactive trên CoppeliaSim](../results/parallel_interactive_coppelia.json)', '',
              'Các report trỏ tới từng run. Manifest lưu đầy đủ cấu hình; metrics và tasks được giữ trong Git. telemetry/events là dữ liệu chạy cục bộ được .gitignore loại khỏi Git.', '',
              '## Tái lập','', '```bash',
              '.venv/bin/python -m pytest -q --junitxml=results/parallel_unit_tests.xml',
              '.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/run_suite.py --backend coppelia --scenarios demo --seeds 42 43 44 --report results/parallel_coppelia.json',
              '.venv/bin/python tools/run_suite.py --backend mock --scenarios demo demo_legacy tc04_head_on tc05_obstacle tc07_transport --seeds 42 --report results/parallel_regression_mock.json',
              '.venv/bin/python tools/with_sim.py --gui -- .venv/bin/python tools/validate_interactive.py --backend coppelia',
              '.venv/bin/python tools/report_parallel_results.py', '```', '',
              '## Phạm vi bằng chứng','',
              '- Concurrency dựa trên command speed >0.05 m/s. Collision/clearance và tracking envelope được evaluator kiểm từ actual simulator pose.',
              '- `minimum_robot_gap_m` là khoảng trống giữa hai circle body; `minimum_clearance_m` còn tính tường/kệ. Hai metric khác nhau.',
              '- Timed reservation violation kiểm actual tracking envelope, khác owner-zone violation của baseline; không so trực tiếp số violation giữa hai mode như cùng một tiêu chí.',
              '- Demo có tải 1000/600/0 kg, nhưng hình học vẫn là robot nhỏ radius 0.4 m. Thông số lực/phanh là giả thiết, không đo từ xe thật.',
              '- Trần tốc độ 2 m/s không tải và 1.5 m/s có tải; tốc độ đo thấp hơn do quỹ đạo rest-to-rest, cạnh ngắn, cảm biến và ACC. Không tuyên bố đã kiểm chứng vận hành tải tấn ở 2 m/s.',
              '- L2 dùng range sigma 0.005 m và delay 0.1 s; đây là noise thuận lợi. Unit tests kiểm mất mẫu/uncertainty lớn dẫn tới lỗi; chưa chứng minh mọi NLOS hoặc mọi độ trễ.',
              '- Chưa chứng minh emergency braking tubes, worst-case communication, phanh động lực học hoặc an toàn người. Lua watchdog khi mất Python vẫn dừng kinematic tức thời.',
              '- HTTP/API được kiểm thử end-to-end. Browser access host không khả dụng trong phiên này, nên chưa kiểm chứng trực quan layout hoặc thao tác click trong trình duyệt. JavaScript được kiểm cú pháp.',
              '- Một lượt thử helper gặp race ConnectionReset khi HTTP đóng ở cuối phiên; run simulator đó vẫn hoàn thành an toàn. Helper đã xử lý đóng kết nối và lượt end-to-end sau được ghi ở report riêng.',
              '', 'Đặc tả đầy đủ: [algorithm/algorithms.md](../algorithm/algorithms.md).', '']
    (ROOT/'docs/PARALLEL_VALIDATION.md').write_text('\n'.join(lines))
    summary={'accepted':True,'unit_tests':tests,'coppelia_demo_runs':len(native),'mock_regression_runs':len(mock),'interactive_verified':live['accepted']}
    (ROOT/'results/parallel_acceptance.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
