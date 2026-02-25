import socket
import threading
import time
import json
from abc import abstractmethod
from typing import Any, Optional

from .loggable import LoggableJSONRPCAPIClient
from .....helper.logger import Logger

DEFAULT_BUFFER_SIZE = 4096
DEFAULT_TIMEOUT_SEC = 5.0
DEFAULT_TCP_TIMEOUT = 60.0


class ClientJSONRPCoverSocket(LoggableJSONRPCAPIClient):
    """
    Abstract base class for JSON-RPC clients communicating over sockets.
    Handles the high-level logic for connecting and sending RPC commands.
    """

    def __init__(
        self,
        *,
        name: str,
        logger: Optional[Logger] = None,
        ip: str = 'localhost',
        port: int,
        max_buffer_size: int = DEFAULT_BUFFER_SIZE
    ) -> None:
        super().__init__(name=name, logger=logger)
        self._ip = ip
        self._port = port
        self._max_buffer_size = max_buffer_size

    @abstractmethod
    def _transact_packet(self, json_str: str) -> Optional[str]:
        """
        Sends a JSON string and waits for a response string.
        Must be implemented by subclasses (UDP/TCP).
        """
        pass

    def ping(self) -> bool:
        """
        Checks connectivity by sending a specific '_ping' RPC method.
        """
        jsonrpc_command = self.generate_rpc_command(method_name='_ping')
        response = self._transact_packet(json.dumps(jsonrpc_command))
        return bool(response)

    def call(self, method_name: str, **kwargs: Any) -> Optional[str]:
        """
        Generates a JSON-RPC command and sends it over the socket.
        """
        jsonrpc_command = self.generate_rpc_command(method_name=method_name, **kwargs)
        return self._transact_packet(json.dumps(jsonrpc_command))

    def connect(self, timeout_sec: float = DEFAULT_TIMEOUT_SEC) -> bool:
        """
        Attempts to establish a connection (logic-level) by sending a heartbeat.
        Waits up to `timeout_sec` seconds.
        """
        elapsed_time = 0.0
        check_interval = 0.1

        while True:
            if elapsed_time >= timeout_sec:
                self.log(level='error', message="Failed to connect: Timeout")
                return False

            # Sending empty JSON object as a heartbeat/handshake
            response = self._transact_packet('{}')
            if response:
                self.log(level='debug', message=f"Connected to server at {self._ip}:{self._port}")
                return True
            
            time.sleep(check_interval)
            elapsed_time += check_interval

    def is_connected(self) -> bool:
        """
        Verifies connection status by sending a heartbeat packet.
        """
        return bool(self._transact_packet('{}'))


class ClientJSONRPCoverUDP(ClientJSONRPCoverSocket):
    """
    JSON-RPC client implementation using UDP (Datagrams).
    """

    def __init__(
        self,
        *,
        name: str,
        logger: Optional[Logger] = None,
        ip: str = 'localhost',
        port: int,
        max_buffer_size: int = DEFAULT_BUFFER_SIZE
    ) -> None:
        super().__init__(
            name=name,
            logger=logger,
            ip=ip,
            port=port,
            max_buffer_size=max_buffer_size
        )
        self._client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._client_socket.settimeout(1.0)
        self._lock = threading.Lock()
        
        # Pre-calculate local addresses for verification
        self._local_addresses = {'localhost', '127.0.0.1', '0.0.0.0'}

    def _transact_packet(self, json_str: str) -> Optional[str]:
        try:
            with self._lock:
                # Send Request
                self._client_socket.sendto(
                    json_str.encode('utf-8'), 
                    (self._ip, self._port)
                )

                # Receive Response loop
                while True:
                    data, address = self._client_socket.recvfrom(self._max_buffer_size)
                    sender_ip, sender_port = address

                    # Validate Sender:
                    # 1. Port must match.
                    # 2. IP must match the configured IP OR both must be localhost variants.
                    is_ip_match = (sender_ip == self._ip) or (
                        sender_ip in self._local_addresses and self._ip in self._local_addresses
                    )

                    if is_ip_match and sender_port == self._port:
                        return data.decode('utf-8')
                        
        except Exception as e:
            self.log(level='error', message=f"UDP Transaction Error: {e}")
            return None


def _recv_until_newline(sock: socket.socket, max_bytes: int = 8 * 1024 * 1024) -> bytes:
    """
    Reads data from the socket chunk-by-chunk until a newline ('\n') is found.
    
    Args:
        sock: The active socket connection.
        max_bytes: Safety limit to prevent memory exhaustion.
    
    Returns:
        bytes: The data up to (but not including) the newline.
        
    Raises:
        ConnectionError: If socket closes before newline.
        ValueError: If message exceeds max_bytes.
    """
    buf = bytearray()
    while True:
        chunk = sock.recv(DEFAULT_BUFFER_SIZE)
        if not chunk:
            raise ConnectionError("Socket closed before newline terminator")
        
        buf.extend(chunk)
        
        newline_idx = buf.find(b'\n')
        if newline_idx != -1:
            return bytes(buf[:newline_idx])
            
        if len(buf) > max_bytes:
            raise ValueError("Received message too large without newline")


class ClientJSONRPCoverTCP(ClientJSONRPCoverSocket):
    """
    JSON-RPC client implementation using TCP (Stream).
    Uses a short-lived connection pattern: Connect -> Request -> Response -> Close.
    Protocol expects newline-terminated JSON messages.
    """

    def __init__(
        self,
        *,
        name: str,
        logger: Optional[Logger] = None,
        ip: str = 'localhost',
        port: int,
        max_buffer_size: int = DEFAULT_BUFFER_SIZE
    ) -> None:
        super().__init__(
            name=name,
            logger=logger,
            ip=ip,
            port=port,
            max_buffer_size=max_buffer_size
        )
        self._lock = threading.Lock()

    def _transact_packet(self, json_str: str) -> Optional[str]:
        try:
            with self._lock:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                    s.settimeout(DEFAULT_TCP_TIMEOUT)
                    s.connect((self._ip, self._port))

                    req_line = (json_str.rstrip('\r\n') + '\n').encode('utf-8')
                    s.sendall(req_line)

                    resp_bytes = _recv_until_newline(s)
                    return resp_bytes.decode('utf-8')

        except Exception as e:
            self.log(level='error', message=f"TCP Transaction Error: {e}")
            return None
