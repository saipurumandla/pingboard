import socket

import ipaddress
import requests
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.connection import (HTTPConnection,
                                                  VerifiedHTTPSConnection)
from requests.packages.urllib3.connectionpool import (HTTPConnectionPool,
                                                      HTTPSConnectionPool)
from requests.packages.urllib3.exceptions import ConnectTimeoutError

# ipv4 inside ipv6, can point to a private address too
TUNNELS = [ipaddress.ip_network(net) for net in (u'2002::/16', u'2001::/32',
                                                 u'64:ff9b::/96')]


class PrivateAddress(Exception):
    pass


def is_public(address):
    ip = ipaddress.ip_address(u'%s' % address.split('%')[0])
    if any(ip in net for net in TUNNELS):
        return False
    return ip.is_global and not ip.is_multicast


def connect(host, port, timeout, allow_private=False):
    # connect to the same address that was checked, dns can change
    error = PrivateAddress(host)
    for family, kind, proto, _, address in socket.getaddrinfo(
            host, port, 0, socket.SOCK_STREAM):
        if not allow_private and not is_public(address[0]):
            continue
        sock = socket.socket(family, kind, proto)
        try:
            sock.settimeout(timeout)
            sock.connect(address)
            return sock
        except socket.error as e:
            sock.close()
            error = e
    raise error


class SafeSession(requests.Session):

    def __init__(self, allow_private=False):
        super(SafeSession, self).__init__()
        # a proxy from the environment would go around the check
        self.trust_env = False
        self.sockets = sockets = []

        class Mixin(object):
            def _new_conn(self):
                try:
                    sock = connect(self.host, self.port, self.timeout,
                                   allow_private)
                except socket.timeout:
                    raise ConnectTimeoutError(self, 'connect timeout')
                # own copy, the connection can close its one too early
                sockets.append(sock.dup())
                return sock

        class SafeHTTP(Mixin, HTTPConnection):
            pass

        class SafeHTTPS(Mixin, VerifiedHTTPSConnection):
            pass

        class HTTPPool(HTTPConnectionPool):
            ConnectionCls = SafeHTTP

        class HTTPSPool(HTTPSConnectionPool):
            ConnectionCls = SafeHTTPS

        for prefix in ('http://', 'https://'):
            adapter = HTTPAdapter()
            adapter.poolmanager.pool_classes_by_scheme = {'http': HTTPPool,
                                                          'https': HTTPSPool}
            self.mount(prefix, adapter)

    def cut(self):
        for sock in self.sockets:
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except socket.error:
                pass

    def close(self):
        super(SafeSession, self).close()
        for sock in self.sockets:
            sock.close()
