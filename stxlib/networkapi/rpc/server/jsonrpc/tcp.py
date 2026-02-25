import threading
import socket
import json
import concurrent.futures
from typing import Optional

from .jsonrpc_server import LoggableJSONRPCServer

def recv_until_newline(sock: socket.socket, max_bytes: int = 8 * 1024 * 1024) -> bytes:
    """
    Keep receiving from socket until a newline ('\n') is encountered.
    Returns the data up to but excluding the newline.
    """
    buf = bytearray()
    while True:
        chunk = sock.recv(4096)
        if not chunk:
            raise ConnectionError("Socket closed before newline terminator")
        buf.extend(chunk)
        
        nl_index = buf.find(b'\n')
        if nl_index != -1:
            return bytes(buf[:nl_index])
            
        if len(buf) > max_bytes:
            raise ValueError("Received message too large without newline")

class JSONRPCOverTCPServer(LoggableJSONRPCServer):
    """
    JSON-RPC server implementation over TCP.
    Uses newline-delimited JSON messages.
    """

    def __init__(
        self,
        *,
        port: int,
        host: str,
        max_connection_number: int = 3,
        max_buffer_size: int = 4096,
        timeout: float = 1.0,
        **kwargs
    ):
        super().__init__(**kwargs)
        self._port = port
        self._host = host
        self._max_connection_number = max_connection_number
        self._max_buffer_size = max_buffer_size
        self._timeout = timeout

        self._server_thread: Optional[threading.Thread] = None
        self._server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self._server_socket.settimeout(timeout)

        self._executor = concurrent.futures.ThreadPoolExecutor(
            max_workers=max_connection_number,
            thread_name_prefix="JSONRPC-Worker"
        )

        self._flag_stop = False

    def _handle_request(self, client_socket: socket.socket) -> None:
        """
        Handle individual client connection.
        Reads a newline-terminated JSON request and sends a newline-terminated JSON response.
        """
        try:
            # Request: Read until newline
            req_bytes = recv_until_newline(client_socket)
            json_str = req_bytes.decode('utf-8')
            request = json.loads(json_str)

            # Process
            result_obj = self._handle_jsonrpc(jsonrpc_request=request)

            # Response: JSON + newline
            resp_line = (json.dumps(result_obj, ensure_ascii=False) + '\n').encode('utf-8')
            client_socket.sendall(resp_line)

        except Exception as e:
            self.log(level='error', message=f"Error handling request: {e}")
        finally:
            try:
                client_socket.close()
            except Exception:
                pass

    def _receive_loop(self) -> None:
        """
        Main loop for accepting TCP connections.
        """
        try:
            self._server_socket.bind((self._host, self._port))
            self._server_socket.listen(self._max_connection_number)
        except Exception as e:
            self.log(level='error', message=f"Failed to bind TCP socket: {e}")
            return

        while not self._flag_stop:
            try:
                client_socket, addr = self._server_socket.accept()
                self._executor.submit(self._handle_request, client_socket)
            except socket.timeout:
                continue
            except Exception as e:
                self.log(level='error', message=f"Error accepting connection: {e}")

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
            
        self._executor.shutdown(wait=False)
        self._server_socket.close()
        return True