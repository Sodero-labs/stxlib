import threading
import asyncio
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from uvicorn import Config, Server

from ....server import LoggableRPCServer

class JSONRPCOverHttpServer(LoggableRPCServer):
    """
    JSON-RPC server implementation over HTTP using FastAPI and Uvicorn.
    """

    def __init__(
        self,
        *,
        port: int,
        path: Optional[str] = None,
        host: str,
        **kwargs
    ):
        super().__init__(**kwargs)
        self._port = port
        self._host = host
        self._path = path if path else ""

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

    async def _jsonrpc_handler(self, request: Request) -> JSONResponse:
        """
        Handle incoming HTTP POST requests containing JSON-RPC payloads.
        """
        if request.client:
            self.log(level='debug', message=f"Request from '{request.client.host}'")
            
        request_id = None
        try:
            jsonrpc = await request.json()
            request_id = jsonrpc.get("id")
            method_name = jsonrpc.get("method")
            params = jsonrpc.get("params", {})

            # Retrieve method from API instance
            method = getattr(self._api_instance, method_name, None)
            
            if callable(method):
                result = method(**params) if isinstance(params, dict) else method(*params)
                return JSONResponse(
                    content={
                        "jsonrpc": "2.0",
                        "result": result,
                        "id": request_id
                    }
                )
            else:
                return JSONResponse(
                    status_code=500,
                    content={
                        "jsonrpc": "2.0",
                        "error": {"code": -32000, "message": "Method execution failed or not found"},
                        "id": request_id
                    }
                )

        except Exception as e:
            self.log(level='error', message=f"JSON-RPC Error: {e}")
            return JSONResponse(
                status_code=400,
                content={
                    "jsonrpc": "2.0",
                    "error": {"code": -32700, "message": "Invalid JSON payload or internal error"},
                    "data": str(e),
                    "id": request_id
                }
            )

    def initialize_server(self) -> bool:
        """
        Setup FastAPI routes and Uvicorn configuration.
        """
        route_path = f"/{self._path}" if self._path else "/"
        # Ensure path doesn't have double slashes if self._path was empty
        if route_path == "//": 
            route_path = "/"
            
        self._app.add_api_route(
            path=route_path, 
            endpoint=self._jsonrpc_handler, 
            methods=["POST"]
        )

        self._config = Config(
            app=self._app, 
            host=self._host, 
            port=self._port, 
            log_level="error"
        )
        self._server = Server(self._config)
        return True

    def start_server(self) -> bool:
        if self._server is not None:
            self._server_thread = threading.Thread(target=self._server.run, daemon=True)
            self._server_thread.start()
            return True
        else:
            self.log(level='error', message="Server not initialized. Cannot start server.")
            return False

    def stop_server(self) -> bool:
        try:
            if self._server is None:
                return False
            
            self._server.should_exit = True
            
            if self._server_thread is not None:
                self._server_thread.join()
            return True
        except Exception as e:
            self.log(level='error', message=f"Error stopping server: {e}")
            return False

    async def ping(self) -> JSONResponse:
        return JSONResponse(content={"message": "pong"})