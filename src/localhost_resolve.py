"""DNS shim: resolve api.localhost / authenticate.localhost to 127.0.0.1.

This machine's DNS client does not auto-resolve *.localhost, and editing
C:\\Windows\\System32\\drivers\\etc\\hosts requires admin elevation we don't
have (and won't request without asking). This is the equivalent of curl's
`--resolve host:port:ip` -- it only affects socket-level address
resolution for these two demo hostnames, in this process. TLS SNI and the
HTTP Host header still carry the real hostname (taken from the URL), so
Pomerium's route/cert matching is unaffected.

DEVIATION (found during Task 3, fixed here in Task 4): the original pin
only matched `str` hosts, which is all sync httpx/httpcore ever resolves
with. `httpx.AsyncClient` resolves via anyio -> asyncio `loop.getaddrinfo`,
which calls `socket.getaddrinfo` with `host` already encoded to **bytes**
-- so the pin silently never matched for async callers and every async
Pomerium call failed with `getaddrinfo failed`. Fixed by decoding bytes
hosts before the membership check, so this one shim now covers both sync
and async callers; Task 3's per-caller workaround in src/loop.py has been
removed now that it lives here.
"""
import socket

_PINNED = {"api.localhost", "authenticate.localhost"}
_orig_getaddrinfo = socket.getaddrinfo


def _patched_getaddrinfo(host, *args, **kwargs):
    hostname = host.decode() if isinstance(host, bytes) else host
    if hostname in _PINNED:
        host = "127.0.0.1"
    return _orig_getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _patched_getaddrinfo
