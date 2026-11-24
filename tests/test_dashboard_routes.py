"""HTTP asset whitelist, bounded commands and strict request/receipt behavior."""

from types import SimpleNamespace
import errno
import json
import urllib.error
import urllib.request

import pytest

from tools import dashboard as dashboard_module
from tools.dashboard import COMMAND_QUEUE_CAPACITY, Dashboard, RECEIPT_CAPACITY


@pytest.mark.parametrize("reason", [errno.EACCES, errno.EADDRINUSE])
@pytest.mark.integration
def test_auto_dashboard_recovers_only_for_implicit_port(monkeypatch, reason):
    """An unavailable preferred port permits automatic binding while fixed ports stay strict."""
    server_class = dashboard_module.ThreadingHTTPServer
    preferred = dashboard_module.PREFERRED_DASHBOARD_PORT

    def bind(address, handler):
        if address[1] == preferred:
            raise OSError(reason, "port unavailable")
        return server_class(address, handler)

    monkeypatch.setattr(dashboard_module, "ThreadingHTTPServer", bind)
    instance = Dashboard(None)
    try:
        url = f"http://127.0.0.1:{instance.server.server_port}/api/state"
        with urllib.request.urlopen(url, timeout=2) as response:
            assert response.status == 200
    finally:
        instance.close()
    with pytest.raises(OSError) as failure:
        Dashboard(preferred)
    assert failure.value.errno == reason


@pytest.fixture
def dashboard():
    """Start an isolated listener; do not create or advance a simulator."""

    instance = Dashboard(0)
    instance.data = {'control_enabled': True}

    try:
        yield instance
    finally:
        instance.close()


def request(dashboard, path, body=None, content_type='application/json'):
    """Return HTTP status/content type/body, including error responses."""

    url = f'http://127.0.0.1:{dashboard.server.server_port}{path}'

    if body is None:
        query = urllib.request.Request(url)
    else:
        query = urllib.request.Request(url, body, {'Content-Type': content_type})

    try:
        response = urllib.request.urlopen(query, timeout=3)
    except urllib.error.HTTPError as error:
        response = error

    with response:
        return response.status, response.headers.get_content_type(), response.read()


@pytest.mark.parametrize(
    'path,mime',
    [('/', 'text/html'), ('/styles.css', 'text/css'), ('/app.js', 'text/javascript')],
)
@pytest.mark.integration
def test_explicit_assets_have_correct_mime(dashboard, path, mime):
    """Only the three named dashboard assets may return their declared MIME types."""

    status, content_type, body = request(dashboard, path)
    assert status == 200 and content_type == mime and body

    if path == '/':
        assert b'src="/app.js" defer' in body and b'href="/styles.css"' in body
        assert b'<style>' not in body and b'<script>' not in body


@pytest.mark.parametrize(
    'path',
    ['/../README.md', '/AGENTS.md', '/app.js/../../README.md', '/missing.css'],
)
@pytest.mark.integration
def test_assets_do_not_expose_arbitrary_files(dashboard, path):
    """Unknown and traversal-like paths must never expose repository files."""

    assert request(dashboard, path)[0] == 404


@pytest.mark.parametrize(
    'body',
    [b'{"payload_kg":NaN}', b'{"payload_kg":1e999}', b'[]', b'{', b'{}' * 5000],
)
@pytest.mark.integration
def test_invalid_or_oversized_json_is_rejected_before_queue(dashboard, body):
    """Malformed/nonfinite/oversized JSON must have no queue or receipt side effects."""

    assert request(dashboard, '/api/tasks', body)[0] == 400
    assert dashboard.commands.empty() and not dashboard.receipts


@pytest.mark.integration
def test_content_type_and_pause_boolean_are_authoritative(dashboard):
    """The backend must enforce JSON content type and a real boolean pause flag."""

    assert request(dashboard, '/api/tasks', b'{}', 'text/plain')[0] == 415
    assert request(dashboard, '/api/pause', b'{"paused":1}')[0] == 400
    assert dashboard.commands.empty()


@pytest.mark.integration
def test_queue_boundary_returns_429_and_preserves_queued_receipts(dashboard):
    """Capacity rejection must retain every pending command and its receipt."""

    for index in range(COMMAND_QUEUE_CAPACITY):
        dashboard.receipts[str(index)] = {'status': 'QUEUED'}
        dashboard.commands.put_nowait((str(index), '/api/tasks', {}))

    assert request(dashboard, '/api/tasks', b'{}')[0] == 429
    assert len(dashboard.receipts) == COMMAND_QUEUE_CAPACITY
    assert dashboard.commands.qsize() == COMMAND_QUEUE_CAPACITY


@pytest.mark.integration
def test_terminal_receipt_evicted_but_pending_receipts_retained(dashboard):
    """Receipt eviction may remove completed entries but must retain queued work."""

    dashboard.receipts['terminal'] = {'status': 'APPLIED'}

    for index in range(RECEIPT_CAPACITY - 1):
        dashboard.receipts[str(index)] = {'status': 'QUEUED'}

    assert request(dashboard, '/api/tasks', b'{}')[0] == 202
    assert len(dashboard.receipts) == RECEIPT_CAPACITY
    assert 'terminal' not in dashboard.receipts and '0' in dashboard.receipts


@pytest.mark.integration
def test_invalid_task_is_queued_then_rejected_on_simulation_thread(dashboard):
    """HTTP enqueue acknowledgment must remain distinct from backend task validation."""

    status, _, body = request(dashboard, '/api/tasks', b'{"id":"bad"}')
    command_id = json.loads(body)['command_id']
    assert status == 202 and dashboard.receipts[command_id]['status'] == 'QUEUED'

    def reject(_body):
        """Model a fleet task-validation rejection at the simulation-thread drain boundary."""

        raise ValueError('Invalid robot')
    dashboard.drain(SimpleNamespace(submit=reject))
    assert dashboard.receipts[command_id] == {'status': 'REJECTED', 'error': 'Invalid robot'}
