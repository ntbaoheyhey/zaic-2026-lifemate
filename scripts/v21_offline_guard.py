"""Block Internet sockets only inside an explicitly isolated inference process."""

import socket


def install():
    connect, connect_ex = socket.socket.connect, socket.socket.connect_ex

    def checked_connect(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            raise PermissionError("Offline inference forbids Internet sockets")
        return connect(sock, address)

    def checked_connect_ex(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            raise PermissionError("Offline inference forbids Internet sockets")
        return connect_ex(sock, address)

    socket.socket.connect = checked_connect
    socket.socket.connect_ex = checked_connect_ex
