import socket

import pytest


def test_outside_address_is_blocked():
    with socket.socket() as s, pytest.raises(RuntimeError, match="Network access blocked"):
        s.connect(("8.8.8.8", 53))


def test_loopback_still_works():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        with socket.socket() as client:
            client.connect(server.getsockname())
