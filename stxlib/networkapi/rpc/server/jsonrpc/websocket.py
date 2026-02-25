import asyncio
import threading
from typing import Optional, Set, Dict, Any
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from uvicorn import Config, Server

from ....server import LoggableRPCServer

class JSONRPCoverWebsocket(LoggableRPCServer):
    """
    JSON-RPC server implementation over WebSockets.
    Includes client role management (controller/observer) and heartbeat mechanism.
    """

    def __init__(
        self,
        *,
        port: int,
        path: Optional[str] = None,
        host: str,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._port = port
        self._path = path
        self._host = host

        self._app = FastAPI()
        self._app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["*"],
            allow_credentials=True,
        )
        
        self._config: Optional[Config] = None
        self._server: Optional[Server] = None
        self._server_thread: Optional[threading.Thread] = None
        
        self._request_queue: asyncio.Queue = asyncio.Queue()
        self._connected_clients: Set[WebSocket] = set()
        self._client_roles: Dict[WebSocket, str] = {}
        
        # Create broadcast queue
        self._broadcast_queue: asyncio.Queue = asyncio.Queue()
        self._last_pong: Dict[WebSocket, float] = {}

    @asynccontextmanager
    async def _lifespan(self, _app: FastAPI):
        """
        Manage the lifecycle of background tasks.
        """
        self._last_pong = {ws: asyncio.get_event_loop().time() for ws in self._connected_clients}
        
        task = asyncio.create_task(self._process_request())
        broadcast_task = asyncio.create_task(self._broadcast_messages())
        heartbeat_task = asyncio.create_task(self._heartbeat())
        
        yield
        
        task.cancel()
        broadcast_task.cancel()
        heartbeat_task.cancel()

    async def _heartbeat(self, interval: float = 5.0, timeout: float = 10.0):
        """
        Periodically check client health and send pings.
        """
        while True:
            now = asyncio.get_event_loop().time()
            to_remove = set()
            
            for ws in list(self._connected_clients):
                last = self._last_pong.get(ws, now)
                
                # Check for timeout
                if now - last > timeout:
                    role = self._client_roles.pop(ws, None)
                    to_remove.add(ws)
                    self._last_pong.pop(ws, None)
                    if role:
                        self.broadcast_message({
                            "jsonrpc": "2.0",
                            "method": "client_disconnected",
                            "params": {"role": role}
                        })
                    continue
                
                # Send ping
                try:
                    await ws.send_json({"method": "ping"})
                except Exception:
                    role = self._client_roles.pop(ws, None)
                    to_remove.add(ws)
                    if role:
                        self.broadcast_message({
                            "jsonrpc": "2.0",
                            "method": "client_disconnected",
                            "params": {"role": role}
                        })
            
            self._connected_clients -= to_remove
            await asyncio.sleep(interval)

    async def _process_jsonrpc_command(self, websocket: WebSocket):
        """
        Handle WebSocket connection, assign role, and listen for messages.
        """
        await websocket.accept()
        
        if "controller" in self._client_roles.values():
            role = "observer"
        else:
            role = "controller"

        self._connected_clients.add(websocket)
        self._client_roles[websocket] = role
        
        await websocket.send_json({
            "jsonrpc": "2.0",
            "method": "set_role",
            "params": {"role": role}
        })
        
        try:
            while True:
                try:
                    rpc_command = await websocket.receive_json()
                    # If it's a pong response, update timestamp
                    if isinstance(rpc_command, dict) and rpc_command.get("result") == "pong":
                        self._last_pong[websocket] = asyncio.get_event_loop().time()
                    else:
                        await self._request_queue.put((websocket, rpc_command))
                except WebSocketDisconnect:
                    break
                except RuntimeError:
                    break
        finally:
            self._connected_clients.discard(websocket)
            self._client_roles.pop(websocket, None)

    async def _handle_command(self, *, websocket: WebSocket, function, params, id):
        """
        Execute the RPC command and send the result.
        """
        try:
            result = function(**params) if isinstance(params, dict) else function(*params)
        except Exception as e:
            result = {"error": str(e)}
            self.log(level='error', message=f"Command execution error: {e}")
            
        response = {
            "id": id,
            "jsonrpc": "2.0",
            "result": result
        }
        try:
            await websocket.send_json(response)
        except Exception:
            pass

    async def _process_request(self):
        """
        Worker to process requests from the queue.
        """
        while True:
            websocket, jsonrpc_data = await self._request_queue.get()
            request_id = jsonrpc_data.get('id')
            
            try:
                method_name = jsonrpc_data.get('method')
                params = jsonrpc_data.get('params', {})
                method = getattr(self._api_instance, method_name, None)
                
                if callable(method):
                    # Fire and forget / Async execution
                    continue_function = self._handle_command(
                        websocket=websocket,
                        function=method,
                        params=params,
                        id=request_id
                    ) 
                    asyncio.create_task(continue_function)
                else:
                    response = {
                        "jsonrpc": "2.0",
                        "error": {"code": -32601, "message": "Method not found"},
                        "id": request_id
                    }
                    await websocket.send_json(response)
            except Exception as e:
                self.log(level='error', message=f"Request processing error: {e}")
                response = {
                    "jsonrpc": "2.0",
                    "error": {"code": -32700, "message": "Invalid JSON payload"},
                    "id": request_id
                }
                try:
                    await websocket.send_json(response)
                except Exception:
                    pass

    async def _broadcast_messages(self):
        """
        Worker to broadcast messages to all connected clients.
        """
        while True:
            message = await self._broadcast_queue.get()
            to_remove = set()
            for websocket in list(self._connected_clients):
                try:
                    await websocket.send_json(message)
                except Exception:
                    to_remove.add(websocket)
            self._connected_clients -= to_remove

    def broadcast_message(self, message: dict):
        """
        Public method to enqueue a broadcast message.
        """
        self._broadcast_queue.put_nowait(message)

    def initialize_server(self) -> bool:
        self._app.add_api_websocket_route(
            path=self._path if self._path else '/',
            endpoint=self._process_jsonrpc_command
        )
        self._config = Config(
            app=self._app, 
            host=self._host, 
            port=self._port, 
            log_level='error'
        )
        self._server = Server(self._config)
        self._app.router.lifespan_context = self._lifespan
        return True

    def start_server(self) -> bool:
        if self._server is None:
            return False
        self._server_thread = threading.Thread(target=self._server.run, daemon=True)
        self._server_thread.start()
        return True

    def stop_server(self) -> bool:
        if self._server is None or self._server_thread is None:
            return False
        try:
            self._server.should_exit = True
            self._server_thread.join()
            return True
        except TimeoutError as e:
            self.log(level='error', message=f"Stop server timeout: {e}")
            return False