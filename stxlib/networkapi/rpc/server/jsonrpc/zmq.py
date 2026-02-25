import threading
import json
import zmq
from typing import Optional

from .jsonrpc_server import LoggableJSONRPCServer

class JSONRPCOverZMQServer(LoggableJSONRPCServer):
    """
    JSON-RPC server implementation over ZeroMQ (ZMQ).
    Uses a REP socket for Request-Reply pattern.
    """

    def __init__(
        self,
        *,
        port: int,
        host: str,
        **kwargs
    ):
        super().__init__(**kwargs)
        self._port = port
        self._host = host

        self._context = zmq.Context()
        self._socket = self._context.socket(zmq.REP)
        
        # Important: Bind the socket. 
        # ZMQ strings like 'tcp://*:5555' or 'tcp://0.0.0.0:5555' are expected.
        try:
            self._socket.bind(f'tcp://{self._host}:{self._port}')
        except zmq.ZMQError as e:
            self.log(level='error', message=f"ZMQ Bind Error: {e}")
            raise

        self._server_thread: Optional[threading.Thread] = None
        self._flag_stop = False

    def _receive_loop(self) -> None:
        """
        Poll the ZMQ socket and handle incoming requests.
        """
        poller = zmq.Poller()
        poller.register(self._socket, zmq.POLLIN)
        
        while not self._flag_stop:
            try:
                # Poll with timeout to allow checking _flag_stop
                socks = dict(poller.poll(timeout=100)) # 100ms
                
                if self._socket in socks:
                    try:
                        # Non-blocking receive is redundant here due to poller, 
                        # but safe to use.
                        json_str = self._socket.recv_string(flags=zmq.NOBLOCK)
                        request = json.loads(json_str)
                        
                        response_raw = self._handle_jsonrpc(jsonrpc_request=request)
                        response = json.dumps(response_raw)
                        
                        self._socket.send_string(response)
                        
                    except zmq.ZMQError as e:
                        if e.errno != zmq.EAGAIN:
                            self.log(level='error', message=f"ZMQ Receive/Send Error: {e}")
                    except Exception as e:
                        self.log(level='error', message=f"JSON Handling Error: {e}")
                        # In ZMQ REP/REQ, we must send a reply to maintain state.
                        # If handling failed, try to send an error frame.
                        try:
                            self._socket.send_string(json.dumps({
                                "jsonrpc": "2.0", 
                                "error": {"code": -32603, "message": "Internal Error"}, 
                                "id": None
                            }))
                        except zmq.ZMQError:
                            pass

            except Exception as e:
                self.log(level='error', message=f"ZMQ Loop Error: {e}")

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
            
        try:
            self._socket.close()
            self._context.term()
        except Exception as e:
            self.log(level='error', message=f"Error during ZMQ cleanup: {e}")
            
        return True