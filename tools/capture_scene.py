"""Capture the saved CoppeliaSim overview sensor into docs/warehouse_overview.png.

This replaces the simulator's stopped scene and the existing documentation PNG;
it never starts/steps simulation. RGB rows are inverted for PNG top-down order.
"""

from pathlib import Path
import struct
import sys
import time
import zlib

# Keep direct execution from a checkout working before importing project tools.
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools.simulator_client import open_simulator_client
from tools.simulator_paths import simulator_path

SCENE_LOAD_SETTLE_S = .3
RGB_CHANNEL_COUNT = 3
PNG_BIT_DEPTH = 8
PNG_RGB_COLOR_TYPE = 2


def encode_png_chunk(name: str, payload: bytes) -> bytes:
    """Encode a PNG chunk with network-order length and CRC-32.

    Args:
        name: Four-character ASCII chunk type.
        payload: Chunk data bytes.

    Returns:
        Length, type, payload and CRC bytes as required by PNG chunk framing.
    """

    chunk_tag = name.encode()

    return (struct.pack('!I', len(payload)) + chunk_tag + payload
            + struct.pack('!I', zlib.crc32(chunk_tag + payload) & 0xffffffff))


def capture(port: int) -> None:
    """Load the stopped warehouse scene, render its sensor and replace the PNG.

    Args:
        port: Existing CoppeliaSim localhost RPC port.

    Raises:
        RuntimeError: If simulation is running; the scene is left untouched.
        OSError: If the PNG cannot be written.
        Exception: Simulator/RPC failures propagate after owned client cleanup.
    """

    with open_simulator_client(port) as client:
        sim = client.require('sim')

        if sim.getSimulationState() != sim.simulation_stopped:
            raise RuntimeError('Stop simulation before capturing scene')

        sim.loadScene(simulator_path(ROOT / 'simulation/warehouse.ttt'))
        time.sleep(SCENE_LOAD_SETTLE_S)
        camera_handle = sim.getObject('/Warehouse/Cameras/Overview')
        sim.handleVisionSensor(camera_handle)
        image_bytes, image_size = sim.getVisionSensorImg(camera_handle)
        width_px, height_px = image_size

        if isinstance(image_bytes, str):
            image_bytes = image_bytes.encode('latin1')

        # Native sensor rows run bottom-up; PNG filter byte 0 means no filtering.
        rows = b''.join(
            (
                b'\x00'
                + image_bytes[row * width_px * RGB_CHANNEL_COUNT:(row + 1) * width_px * RGB_CHANNEL_COUNT]
            )
            for row in reversed(range(height_px))
        )
        png_bytes = (
            b'\x89PNG\r\n\x1a\n'
            + encode_png_chunk(
                'IHDR',
                struct.pack(
                    '!2I5B',
                    width_px,
                    height_px,
                    PNG_BIT_DEPTH,
                    PNG_RGB_COLOR_TYPE,
                    0,
                    0,
                    0,
                ),
            )
            + encode_png_chunk('IDAT', zlib.compress(rows))
            + encode_png_chunk('IEND', b'')
        )
        output_path = ROOT / 'docs/warehouse_overview.png'
        output_path.write_bytes(png_bytes)
        print(output_path)


if __name__ == '__main__':
    capture(int(sys.argv[1]) if len(sys.argv) > 1 else 23000)
