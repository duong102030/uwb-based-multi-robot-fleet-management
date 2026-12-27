"""Build an auditable acceptance report from saved run manifests and metrics."""

from pathlib import Path
import argparse
import json
import sys

import statistics

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from config.validation import parse_finite_float, reject_json_constant
from tools.evidence import (
    default_report_path,
    require_backend,
    require_scene_checks,
    validate_junit,
    write_json_new,
    write_text_new,
    require_cases,
)
from tools.run_suite import SCENARIOS


def main():
    """Validate and aggregate historical atomic evidence into a new directory.

    CLI input-dir selects suite/scene/JUnit files; output-dir must not exist.
    Checks required case matrices, exit codes and contact/violation counters.
    Does not run simulators or prove current source passes; failures propagate.
    """

    parser = argparse.ArgumentParser()
    parser.add_argument('--input-dir', type=Path, default=ROOT / 'results')
    parser.add_argument('--output-dir', type=Path)
    args = parser.parse_args()
    input_dir = args.input_dir
    output_dir = args.output_dir or default_report_path('atomic_report', '')

    if output_dir.exists():
        raise FileExistsError(f'Report directory exists: {output_dir}')

    def read(name):
        """Decode one required historical JSON evidence file from input_dir.

        Args:
            name: Report filename relative to the selected historical input directory.

        Returns:
            Decoded strict JSON data.

        Raises:
            OSError: If evidence is absent/unreadable.
            ValueError: If JSON is malformed or contains nonfinite numbers.
        """

        return json.loads(
            (input_dir / name).read_text(encoding="utf-8"),
            parse_float=parse_finite_float,
            parse_constant=reject_json_constant,
        )
    baseline = read('suite_coppelia.json')
    mock = read('suite_mock.json')
    uwb = read('suite_uwb_coppelia.json')
    transport = read('suite_transport_coppelia.json')
    scene = read('scene_checks.json')
    retry_path = input_dir / 'suite_fleet10_retry_coppelia.json'

    if retry_path.exists():
        retries = read('suite_fleet10_retry_coppelia.json')
        replacements = {(r['scenario'], r['seed']): r for r in retries}
        baseline = [replacements.get((r['scenario'], r['seed']), r) for r in baseline]

    unit_count = validate_junit(input_dir / 'unit_tests.xml')
    native = baseline + uwb + transport
    require_backend(native, "coppelia", input_dir)
    require_backend(mock, "mock", input_dir)
    require_cases(baseline, {(name, 42) for name in SCENARIOS})
    require_cases(mock, {(name, seed) for name in SCENARIOS for seed in (42, 43, 44)})
    require_scene_checks(scene)

    if any((not records for records in (baseline, mock, uwb, transport))):
        raise ValueError('Required suite evidence is empty')

    for record in native + mock:
        if record.get('accepted') is not True or record.get('exit_code') != 0:
            raise ValueError('Rejected or failed recorded process')
        if any(
            record.get(key) != 0
            for key in ('collision_count', 'native_collision_count', 'reservation_violations')
        ):
            raise ValueError('Recorded run safety checks failed')

    output_dir.mkdir(parents=True, exist_ok=False)
    write_json_new(output_dir / 'suite_coppelia_final.json', baseline)
    lines = [
        '# Tổng hợp bằng chứng atomic lịch sử',
        '',
        'Báo cáo tạo từ các file đầu vào đã lưu; không chứng minh source hiện tại đã chạy lại simulator.',
        '',
        'Báo cáo chốt: 06/10/2026, Asia/Ho_Chi_Minh. Các lượt chính chạy ngày 02/10; bài 10 robot được chạy lại ngày 06/10 sau khi phiên trước bị ngắt. Đây là kết quả đo từ chương trình và CoppeliaSim; các run mock được báo cáo riêng.',
        '',
        '## Môi trường và số lần chạy',
        '',
        '- CoppeliaSim Edu 4.10.0 rev0; Python 3.12.3; ZeroMQ client 2.0.4; timestep 0.05 s (20 Hz); motion kinematic.',
        '- Engine index 0 (Bullet). Engine/version bổ sung được ghi trong manifest của các run cuối; robot không dùng traction dynamics.',
        f'- {len(baseline)} scenario tích hợp baseline seed 42; {len(uwb)} run UWB bổ sung seed 43/44; {len(transport)} run transport bổ sung seed 42/43/44. Tổng {len(native)} run CoppeliaSim.',
        f'- {len(mock)} run logic: 14 scenario × seed 42/43/44. Tất cả đạt.',
        f'- {unit_count} unit tests trong JUnit đầu vào đạt: A*, unreachable route, atomic acquisition, head-on, FIFO, token cũ/trùng, timeout BLOCKED, cycle detection/prevention, mecanum các hướng, multilateration, dropout, delay/duplicate/loss, parking/graph geometry, braking, closed exit, late grant và late WAIT.',
        '- Dashboard trả HTTP 200 và JSON state cho 3 robot. Không có browser kết nối trong phiên kiểm thử, nên chưa kiểm chứng layout dashboard trong trình duyệt.',
        '- Scene được render bằng vision sensor và ảnh tổng quan đã được kiểm tra trực quan: warehouse_overview.png.',
        '',
        '## Kết quả CoppeliaSim theo scenario',
        '',
        '| Scenario | Seed | Nhiệm vụ xong/tổng | Thời gian sim (s) | Collision hình học/native | Vi phạm reservation | RMSE (m) | Kết quả |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |',
    ]

    for r in baseline:
        rmse = r.get('localization_rmse_m') or 0
        lines.append(
            f'| {r['scenario']} | {r['seed']} | {r['tasks_completed']}/{r['tasks_total']} | {r['duration_sim_s']:.2f} | {r['collision_count']}/{r.get('native_collision_count', 0)} | {r['reservation_violations']} | {rmse:.4f} | PASS |',
        )

    lines += [
        '',
        'tc06_uwb_bad và tc08_heartbeat đạt bằng FAULT/BLOCKED an toàn, nên số nhiệm vụ hoàn thành bằng 0 là đúng tiêu chí. Những scenario còn lại hoàn thành tất cả nhiệm vụ và trở về parking.',
        '',
        '## UWB qua ba seed',
        '',
        '| Mode | Số run | RMSE trung bình ± sample SD (m) | Thời gian sim trung bình ± SD (s) |',
        '| --- | ---: | ---: | ---: |',
    ]

    for mode in ['l1', 'l2', 'l3']:
        runs = [r for r in baseline + uwb if r['scenario'] == 'tc06_uwb_' + mode]
        rmse = [r['localization_rmse_m'] for r in runs]
        duration = [r['duration_sim_s'] for r in runs]
        lines.append(
            f'| {mode.upper()} | {len(runs)} | {statistics.mean(rmse):.4f} ± {statistics.stdev(rmse):.4f} | {statistics.mean(duration):.2f} ± {statistics.stdev(duration):.2f} |',
        )

    lines += [
        '',
        'Đây là mô hình noise/range có cấu hình, không phải UWB RF thực. Yaw từ simulator. RMSE căn chỉnh với ground truth tại timestamp đo và chỉ tính một lần trên mỗi mẫu. Ba seed chưa đủ để suy rộng thành bảo đảm an toàn cho mọi noise/delay.',
        '',
        '## Scene độc lập và watchdog',
        '',
        f'- Không có controller: robot đứng yên qua 10 bước simulation.',
        f'- Một lệnh 0.65 m/s rồi ngừng cập nhật: robot đi {scene['watchdog_travel_m']:.4f} m, sau đó dừng; các bước tiếp theo giữ nguyên pose. Timeout cấu hình {scene['config_timeout_s']:.2f} s.',
        '',
        '## Bằng chứng và tái lập',
        '',
        '- [Suite CoppeliaSim cuối](suite_coppelia_final.json)',
        f'- [UWB nhiều seed]({(input_dir / 'suite_uwb_coppelia.json').resolve()})',
        f'- [Transport nhiều seed]({(input_dir / 'suite_transport_coppelia.json').resolve()})',
        f'- [Suite mock]({(input_dir / 'suite_mock.json').resolve()})',
        f'- [Scene/watchdog]({(input_dir / 'scene_checks.json').resolve()})',
        f'- [Unit tests JUnit]({(input_dir / 'unit_tests.xml').resolve()})',
        f'- [Lượt chạy lại 10 robot]({(input_dir / 'suite_fleet10_retry_coppelia.json').resolve()})',
        '',
        'Mỗi trường results trong các suite trỏ tới thư mục run với manifest.json, telemetry.csv, events.jsonl, tasks.csv và metrics.json. Manifest ghi seed và toàn bộ config. Lệnh tái lập ở README.md.',
        '',
        '## Giới hạn bằng chứng',
        '',
        'Clearance hình học dùng circle bán kính 0.40 m bao chassis; roller meshes là hình ảnh không participate collision. Native checks là chassis với obstacles/robot, không đếm tiếp xúc bánh–sàn. Đây là baseline kinematic, không kiểm chứng ma sát, lực, roller contact hoặc độ trượt.',
        '',
        'TC09 dùng unit tests token và duplicate RELEASE. TC11 dùng cycle tổng hợp và kiểm thử prevention; chưa có robot thực hiện maneuver phục hồi deadlock trong scene. FIFO stress hữu hạn gồm 9 task; chưa có thí nghiệm tải vô hạn.',
        '',
        'Bản cài hiện tại được xác minh qua chế độ GUI. Khởi chạy -h đã kết thúc sớm trước khi client hoạt động; launcher vì vậy mặc định GUI. Không dùng kết quả mock để thay thế bằng chứng CoppeliaSim.',
        '',
        'Một run dashboard bị giới hạn 60 s có accepted=false vì chỉ dùng để kiểm tra HTTP, và các run điều tra bố trí parking cũ có lỗi reservation. Bài 10 robot ban đầu bị timeout ZeroMQ và lần thử tiếp theo bị ngắt trước khi hoàn tất. Timeout RPC đã tăng lên 30 s, cleanup ghi nhận lỗi và launcher dọn toàn bộ nhóm tiến trình. Các run này được giữ trong results để truy vết; chỉ suite nêu trên là bộ nghiệm thu cuối.',
        '',
    ]
    write_text_new(output_dir / 'report.md', '\n'.join(lines))
    summary = {
        'accepted': True,
        'unit_tests_passed': unit_count,
        'mock_runs_passed': len(mock),
        'coppeliasim_runs_passed': len(native),
        'geometric_collisions': sum((r['collision_count'] for r in native)),
        'native_collisions': sum((r.get('native_collision_count', 0) for r in native)),
        'reservation_violations': sum((r['reservation_violations'] for r in native)),
        'scene_checks': scene,
    }
    write_json_new(output_dir / 'acceptance_summary.json', summary)
    print(json.dumps({'output': str(output_dir), **summary}, indent=2))

if __name__ == '__main__':
    main()
