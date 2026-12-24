import asyncio
import socket

import pytest


def test_outside_address_is_blocked():
    with socket.socket() as s, pytest.raises(RuntimeError, match="Network access blocked"):
        s.connect(("8.8.8.8", 53))


def _async_connect(host, port):
    async def go():
        await asyncio.open_connection(host, port)

    asyncio.run(go())


def test_async_hostname_is_blocked():
    with pytest.raises(RuntimeError, match="Network access blocked"):
        _async_connect("example.com", 80)


def test_async_literal_ip_is_blocked():
    with pytest.raises(RuntimeError, match="Network access blocked"):
        _async_connect("8.8.8.8", 53)


def test_getaddrinfo_blocks_outside_but_allows_loopback():
    with pytest.raises(RuntimeError, match="Network access blocked"):
        socket.getaddrinfo("example.com", 80)
    socket.getaddrinfo(None, 80)
    socket.getaddrinfo("localhost", 80)


def test_async_loopback_still_works():
    async def go():
        server = await asyncio.start_server(lambda r, w: w.close(), "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        _, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.close()
        server.close()

    asyncio.run(go())


def test_loopback_still_works():
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen(1)
        with socket.socket() as client:
            client.connect(server.getsockname())
