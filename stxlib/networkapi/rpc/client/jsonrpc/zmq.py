import json
import threading
import time
from typing import Any, Optional

import zmq

from .loggable import LoggableJSONRPCAPIClient
from .....helper.logger import Logger

# Default configuration
DEFAULT_ZMQ_TIMEOUT_MS = 3000
DEFAULT_CONNECT_TIMEOUT_SEC = 5.0


class ClientJSONRPCoverZMQ(LoggableJSONRPCAPIClient):
    """
    JSON-RPC client implementation using ZeroMQ (REQ/REP pattern).
    
    This client is thread-safe and implements the 'Lazy Pirate' pattern:
    it automatically destroys and recreates the socket upon timeouts or errors
    to recover from stuck states.
    """

    def __init__(
        self,
        *,
        name: str,
        logger: Optional[Logger] = None,
        ip: str = 'localhost',
        port: int,
        timeout: int = DEFAULT_ZMQ_TIMEOUT_MS
    ) -> None:
        """
        Initialize the ZMQ client.

        Args:
            name: Identifier for the client.
            logger: Logger instance.
            ip: Target server IP.
            port: Target server port.
            timeout: Socket receive/send timeout in milliseconds.
        """
        super().__init__(name=name, logger=logger)
        self._ip = ip
        self._port = port
        self._zmq_timeout = timeout

        self._context = zmq.Context()
        self._socket: Optional[zmq.Socket] = None
        self._lock = threading.Lock()
        
        # Initialize socket immediately
        self._reconnect_socket()

    def _reconnect_socket(self) -> None:
        """
        Closes the existing socket (if any) and creates a new one.
        This is used to recover from timeouts or ZMQ errors.
        """
        if self._socket:
            # Set linger to 0 to prevent hanging on close if peers are gone
            self._socket.setsockopt(zmq.LINGER, 0)
            self._socket.close()

        self._socket = self._context.socket(zmq.REQ)
        self._socket.setsockopt(zmq.RCVTIMEO, self._zmq_timeout)
        self._socket.setsockopt(zmq.SNDTIMEO, self._zmq_timeout)
        self._socket.connect(f'tcp://{self._ip}:{self._port}')

    def _transact_packet(self, json_str: str) -> Optional[str]:
        """
        Sends a message and waits for a reply.
        Handles ZMQ errors by resetting the socket.
        """
        if not self._socket:
            self._reconnect_socket()

        try:
            with self._lock:
                self._socket.send_string(json_str)
                response = self._socket.recv_string()
                return response

        except zmq.error.Again:
            self.log(level='error', message=f"ZMQ Timeout ({self._zmq_timeout}ms) communicating with {self._ip}:{self._port}")
            self._reconnect_socket()
            return None

        except Exception as e:
            self.log(level='error', message=f"ZMQ Transaction Error: {e}")
            self._reconnect_socket()
            return None

    def ping(self) -> bool:
        """
        Checks connectivity by sending a '_ping' RPC method.
        """
        jsonrpc_command = self.generate_rpc_command(method_name='_ping')
        response = self._transact_packet(json.dumps(jsonrpc_command))
        return bool(response)

    def call(self, method_name: str, **kwargs: Any) -> Optional[str]:
        """
        Executes a remote procedure call.
        """
        jsonrpc_command = self.generate_rpc_command(method_name=method_name, **kwargs)
        return self._transact_packet(json.dumps(jsonrpc_command))

    def connect(self, timeout_sec: float = DEFAULT_CONNECT_TIMEOUT_SEC) -> bool:
        """
        Polls the server with a ping until connection is established or timeout is reached.
        """
        elapsed_time = 0.0
        check_interval = 0.1

        while True:
            if elapsed_time >= timeout_sec:
                self.log(level='error', message="Failed to connect: Timeout")
                return False

            if self.ping():
                self.log(level='debug', message=f"Connected to ZMQ server at {self._ip}:{self._port}")
                return True
            
            time.sleep(check_interval)
            elapsed_time += check_interval

    def is_connected(self) -> bool:
        """
        Checks connection status using a heartbeat packet.
        """
        return bool(self._transact_packet('{}'))
