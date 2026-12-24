import ipaddress
import socket

import pytest

_real_connect = socket.socket.connect
_real_connect_ex = socket.socket.connect_ex


def _check(address):
    # Unix sockets have a str/bytes address and never leave the machine.
    if not isinstance(address, tuple):
        return
    host = address[0]
    if isinstance(host, bytes):
        host = host.decode()
    try:
        loopback = host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        loopback = False  # any other hostname could resolve to an outside address
    if not loopback:
        raise RuntimeError(
            f"Network access blocked in tests: tried to connect to {host!r}. "
            "Use fixed sample data and a fake LLM/PriceProvider instead."
        )


@pytest.fixture(autouse=True)
def block_outside_network(monkeypatch):
    # Loopback stays open: asyncio on Windows uses a loopback socket pair.
    monkeypatch.setattr(socket.socket, "connect", lambda self, address: (_check(address), _real_connect(self, address))[1])
    monkeypatch.setattr(socket.socket, "connect_ex", lambda self, address: (_check(address), _real_connect_ex(self, address))[1])
