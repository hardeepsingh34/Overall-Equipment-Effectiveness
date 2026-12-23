"""Finds PLCs on a network by looking for devices that answer on the S7 port."""

import ipaddress
import socket
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from app.core.errors import PlcError

from .client import Endpoint
from .protocols import connect

MAX_ADDRESSES = 1024
CONNECT_TIMEOUT = 0.7


@dataclass(frozen=True)
class Found:
    ip: str
    is_plc: bool  # False: the port is open, but the device did not answer like a PLC
    model: str | None = None


def local_addresses() -> list[str]:
    """This PC's own network addresses."""
    try:
        addresses = socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        addresses = []
    return [a for a in addresses if not ipaddress.ip_address(a).is_loopback]


def local_networks() -> list[str]:
    """The /24 network around each address of this PC."""
    networks = {ipaddress.ip_network(f"{a}/24", strict=False) for a in local_addresses()}
    return [str(n) for n in sorted(networks)]


def parse_network(text: str) -> ipaddress.IPv4Network:
    try:
        network = ipaddress.IPv4Network(text.strip(), strict=False)
    except ValueError:
        raise ValueError("Enter a network such as 192.168.0.0/24.") from None
    if network.num_addresses > MAX_ADDRESSES:
        raise ValueError(f"That is too large. Scan up to {MAX_ADDRESSES} addresses, such as a /24.")
    # Scanning is only meant for the plant's own network, never the internet.
    if not network.is_private and not any(
            network.overlaps(ipaddress.ip_network(n)) for n in local_networks()):
        raise ValueError("Only this PC's own network or a private network can be scanned.")
    return network


def _port_open(ip: str, port: int) -> bool:
    try:
        with socket.create_connection((ip, port), CONNECT_TIMEOUT):
            return True
    except OSError:
        return False


def _identify(ip: str, port: int, protocol: str) -> Found:
    try:
        with connect(Endpoint(ip, port, protocol=protocol)) as reader:
            return Found(ip, True, reader.model())
    except PlcError:
        return Found(ip, False)


def scan(network: ipaddress.IPv4Network, port: int = 102, protocol: str = "s7") -> list[Found]:
    addresses = [str(ip) for ip in network.hosts()]
    with ThreadPoolExecutor(64) as pool:
        answers = pool.map(lambda ip: _port_open(ip, port), addresses)
        open_ips = [ip for ip, is_open in zip(addresses, answers) if is_open]
    with ThreadPoolExecutor(8) as pool:
        return list(pool.map(lambda ip: _identify(ip, port, protocol), open_ips))
