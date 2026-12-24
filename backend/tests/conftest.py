import ipaddress
import socket
import sys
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
def paper_fake_reads_pages(monkeypatch):
    """test_m2_paper's fake table has no .range(); fetch_orders now reads page by page. Give it one, without editing that file."""
    q = getattr(sys.modules.get("test_m2_paper"), "Q", None)
    if q is not None and not hasattr(q, "range"):
        real = q.execute

        def rng(self, a, b):
            self.window = (a, b)
            return self

        def execute(self):
            res = real(self)
            a, b = getattr(self, "window", (0, None))
            res.data = res.data[a:] if b is None else res.data[a:b + 1]
            return res

        monkeypatch.setattr(q, "range", rng, raising=False)
        monkeypatch.setattr(q, "execute", execute)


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
