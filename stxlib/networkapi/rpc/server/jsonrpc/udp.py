import threading
import socket
import selectors
import json
import concurrent.futures
from typing import Tuple, Optional

from .jsonrpc_server import LoggableJSONRPCServer

class JSONRPCOverUDPServer(LoggableJSONRPCServer):
    """
    JSON-RPC server implementation over UDP.
    Uses selectors for non-blocking I/O handling.
    """

    def __init__(
        self,
        *,
        port: int,
        host: str,
        max_buffer_size: int = 4096,
        timeout: float = 1.0,
        max_workers: int = 10,
        **kwargs
    ):
        super().__init__(**kwargs)
        self._port = port
        self._host = host
        self._max_buffer_size = max_buffer_size
        self._timeout = timeout

        self._selector = selectors.DefaultSelector()
        self._server_thread: Optional[threading.Thread] = None

        # Initialize UDP socket
        self._server_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_socket.bind((self._host, self._port))
        self._server_socket.setblocking(False)

        self._executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=max_workers,
            thread_name_prefix="JSONRPC-UDP-Worker"
        )

        self._selector.register(self._server_socket, selectors.EVENT_READ, self._create_handler_thread)

        self._flag_stop = False

    def _handle_request(self, json_string: str, ip_port: Tuple[str, int]) -> None:
        """
        Process the incoming JSON string and send back the response.
        """
        try:
            request = json.loads(json_string)
            response_data = self._handle_jsonrpc(jsonrpc_request=request)
            response = json.dumps(response_data)
            self._server_socket.sendto(response.encode('utf-8'), ip_port)
        except Exception as e:
            self.log(level='error', message=f"Error handling request: {e}")

    def _create_handler_thread(self, sock: socket.socket) -> None:
        """
        Read data from socket and submit task to thread pool.
        """
        try:
            data, ip_port = sock.recvfrom(self._max_buffer_size)
            json_str = data.decode('utf-8')
            self._executor.submit(self._handle_request, json_str, ip_port)
        except BlockingIOError:
            pass
        except Exception as e:
            self.log(level='error', message=f"Socket receive error: {e}")

    def _receive_loop(self) -> None:
        """
        Main loop to select and process I/O events.
        """
        while not self._flag_stop:
            events = self._selector.select(timeout=1)
            for key, _ in events:
                callback = key.data
                sock = key.fileobj
                callback(sock)

    def initialize_server(self) -> bool:
        return True

    def start_server(self) -> bool:
        self._server_thread = threading.Thread(target=self._receive_loop, daemon=True)
        self._server_thread.start()
        return True

    def stop_server(self) -> bool:
        self._flag_stop = True
        if self._server_thread:
            self._server_thread.join()
        
        self._selector.unregister(self._server_socket)
        self._selector.close()
        
        self._executor.shutdown(wait=False)
        self._server_socket.close()
        return True