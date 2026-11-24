"""Scene-tool ownership, stopped-state guards and PNG coordinate conversion checks."""

from contextlib import contextmanager
import struct
from unittest.mock import Mock
import zlib

import pytest

from tools import build_scene, capture_scene, simulator_client


@pytest.mark.parametrize('stage', ['configuration', 'body'])
@pytest.mark.unit
def test_scene_client_closes_after_failure(monkeypatch, stage):
    """Both socket setup and RPC-body failures must release the owned client."""

    client = Mock()

    if stage == 'configuration':
        client.socket.setsockopt.side_effect = ValueError('primary configuration failure')

    monkeypatch.setattr(simulator_client, 'RemoteAPIClient', lambda **kwargs: client)

    with pytest.raises(ValueError, match='primary'):
        with simulator_client.open_simulator_client(23020):
            raise ValueError('primary body failure')

    client.socket.close.assert_called_once_with(linger=0)
    client.context.term.assert_called_once()


@pytest.mark.unit
def test_scene_client_cleanup_preserves_primary_error(monkeypatch):
    """A socket-close failure must not hide the original RPC failure or skip term."""

    client = Mock()
    client.socket.close.side_effect = OSError('close failure')
    monkeypatch.setattr(simulator_client, 'RemoteAPIClient', lambda **kwargs: client)

    with pytest.raises(ValueError, match='primary') as caught:
        with simulator_client.open_simulator_client(23020):
            raise ValueError('primary RPC failure')

    client.context.term.assert_called_once()
    assert any('close failure' in note for note in caught.value.__notes__)


@pytest.mark.parametrize('tool,entrypoint', [(build_scene, 'build'), (capture_scene, 'capture')])
@pytest.mark.unit
def test_scene_tools_reject_running_simulation_before_scene_mutation(monkeypatch, tool, entrypoint):
    """A running simulator must never be closed, replaced or saved by these tools."""

    client = Mock()
    client.require.return_value.simulation_stopped = 0
    client.require.return_value.getSimulationState.return_value = 1

    @contextmanager
    def open_client(_port):
        """Yield one fake owned connection without contacting a simulator."""

        yield client

    monkeypatch.setattr(tool, 'open_simulator_client', open_client)

    with pytest.raises(RuntimeError, match='Stop simulation'):
        getattr(tool, entrypoint)(23020)

    client.require.return_value.closeScene.assert_not_called()
    client.require.return_value.loadScene.assert_not_called()
    client.require.return_value.saveScene.assert_not_called()


@pytest.mark.unit
def test_capture_png_preserves_rgb_and_inverts_sensor_rows(monkeypatch, tmp_path):
    """A 1×2 sensor image must become top-down PNG rows with valid chunk CRCs."""

    sim = Mock()
    sim.simulation_stopped = 0
    sim.getSimulationState.return_value = 0
    # Native bottom row red, top row blue; PNG must put blue first.
    sim.getVisionSensorImg.return_value = (bytes([255, 0, 0, 0, 0, 255]), [1, 2])
    client = Mock()
    client.require.return_value = sim

    @contextmanager
    def open_client(_port):
        """Yield the configured image-sensor fake without remote resources."""

        yield client

    monkeypatch.setattr(capture_scene, 'open_simulator_client', open_client)
    monkeypatch.setattr(capture_scene, 'ROOT', tmp_path)
    monkeypatch.setattr(capture_scene.time, 'sleep', lambda _seconds: None)
    (tmp_path / 'docs').mkdir()
    (tmp_path / 'simulation').mkdir()
    capture_scene.capture(23020)
    data = (tmp_path / 'docs/warehouse_overview.png').read_bytes()
    assert data[:8] == b'\x89PNG\r\n\x1a\n'
    chunks = {}
    offset = 8

    while offset < len(data):
        length = struct.unpack('!I', data[offset:offset + 4])[0]
        tag = data[offset + 4:offset + 8]
        payload = data[offset + 8:offset + 8 + length]
        crc = struct.unpack('!I', data[offset + 8 + length:offset + 12 + length])[0]
        assert crc == zlib.crc32(tag + payload) & 0xffffffff
        chunks[tag] = payload
        offset += length + 12

    assert struct.unpack('!2I5B', chunks[b'IHDR']) == (1, 2, 8, 2, 0, 0, 0)
    assert zlib.decompress(chunks[b'IDAT']) == bytes([0, 0, 0, 255, 0, 255, 0, 0])
    sim.startSimulation.assert_not_called()
