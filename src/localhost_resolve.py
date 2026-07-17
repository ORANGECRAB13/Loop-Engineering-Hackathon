"""DNS shim: resolve api.localhost / authenticate.localhost to 127.0.0.1.

This machine's DNS client does not auto-resolve *.localhost, and editing
C:\\Windows\\System32\\drivers\\etc\\hosts requires admin elevation we don't
have (and won't request without asking). This is the equivalent of curl's
`--resolve host:port:ip` -- it only affects socket-level address
resolution for these two demo hostnames, in this process. TLS SNI and the
HTTP Host header still carry the real hostname (taken from the URL), so
Pomerium's route/cert matching is unaffected.
"""
import socket

_PINNED = {"api.localhost", "authenticate.localhost"}
_orig_getaddrinfo = socket.getaddrinfo


def _patched_getaddrinfo(host, *args, **kwargs):
    if host in _PINNED:
        host = "127.0.0.1"
    return _orig_getaddrinfo(host, *args, **kwargs)


socket.getaddrinfo = _patched_getaddrinfo
