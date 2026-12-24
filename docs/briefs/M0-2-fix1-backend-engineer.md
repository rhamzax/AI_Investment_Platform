# M0-2 fix round 1: the network guard misses async connections on Windows

Your earlier work is still in your worktree: backend/tests/, backend/pytest.ini, backend/requirements-dev.txt, backend/README.md. Only backend/tests/ may change.

Problem found in review, backend/tests/conftest.py: the guard replaces only socket.socket.connect and connect_ex. On Windows asyncio uses the Proactor event loop, which connects through _overlapped.ConnectEx and never calls socket.connect. httpx.AsyncClient or an async model SDK could therefore reach the network from a test.

Fix:
1. Also block socket.getaddrinfo for any host that is not loopback. asyncio skips getaddrinfo when the host is already an IP address, so check that case too, and block it at the event loop's sock_connect if needed.
2. Keep loopback working, including getaddrinfo with a host of None or "localhost".
3. Add async tests with asyncio.run, one for a hostname (example.com, port 80) and one for a literal IP (8.8.8.8, port 53). Both must raise the guard's error, not a timeout or an OSError. Do not add a pytest plugin.

Run `python -m pytest backend`. Reply with the files changed and the real output.
