"""Own short-lived ZeroMQ clients used by scene build/capture tools.

These tools do not own the simulator process. The caller must validate stopped
state before changing scenes; the context closes only its own socket/context.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from coppeliasim_zmqremoteapi_client import RemoteAPIClient
import zmq

SCENE_TOOL_RPC_TIMEOUT_MS = 15000


@contextmanager
def open_simulator_client(port: int) -> Iterator[RemoteAPIClient]:
    """Acquire a local RPC client and release it even if configuration/RPC fails.

    Args:
        port: Existing simulator's localhost ZeroMQ port.

    Yields:
        An owned client with zero linger and bounded receive timeout.

    Raises:
        Exception: Client creation, configuration or RPC errors propagate;
            cleanup errors are attached without hiding an existing failure.
    """

    client = RemoteAPIClient(host='127.0.0.1', port=port)
    primary_error = None

    try:
        client.socket.setsockopt(zmq.LINGER, 0)
        client.socket.setsockopt(zmq.RCVTIMEO, SCENE_TOOL_RPC_TIMEOUT_MS)
        yield client
    except BaseException as error:
        primary_error = error
        raise
    finally:
        try:
            try:
                client.socket.close(linger=0)
            finally:
                client.context.term()
        except BaseException as cleanup_error:
            if primary_error is None:
                raise

            primary_error.add_note(f'Scene tool client cleanup also failed: {cleanup_error}')
