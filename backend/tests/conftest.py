import ipaddress
import socket
from asyncio import proactor_events, selector_events

import pytest

_real_connect = socket.socket.connect
_real_connect_ex = socket.socket.connect_ex


def _check_host(host):
    if host is None:  # getaddrinfo(None, ...) means loopback
        return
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


def _check(address):
    # Unix sockets have a str/bytes address and never leave the machine.
    if isinstance(address, tuple):
        _check_host(address[0])


@pytest.fixture(autouse=True)
def block_outside_network(monkeypatch):
    # Loopback stays open: asyncio on Windows uses a loopback socket pair.
    monkeypatch.setattr(socket.socket, "connect", lambda self, address: (_check(address), _real_connect(self, address))[1])
    monkeypatch.setattr(socket.socket, "connect_ex", lambda self, address: (_check(address), _real_connect_ex(self, address))[1])

    real_getaddrinfo = socket.getaddrinfo

    def getaddrinfo(host, *args, **kwargs):
        _check_host(host)
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)

    # asyncio skips getaddrinfo for literal IPs, and the Windows Proactor loop
    # connects through _overlapped.ConnectEx, never socket.connect.
    for cls in (selector_events.BaseSelectorEventLoop, proactor_events.BaseProactorEventLoop):
        real = cls.sock_connect

        async def sock_connect(self, sock, address, _real=real):
            _check(address)
            return await _real(self, sock, address)

        monkeypatch.setattr(cls, "sock_connect", sock_connect)
