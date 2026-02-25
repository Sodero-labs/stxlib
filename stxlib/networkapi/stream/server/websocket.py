import asyncio
import itertools
import threading
import time
from contextlib import asynccontextmanager
from typing import List, Optional, Any, Dict

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from uvicorn import Config, Server

from ...server import LoggableStreamServer, Logger


class JSONStreamOverWebsocketServer(LoggableStreamServer):
    """
    A server class that streams JSON data over WebSockets using FastAPI and Uvicorn.
    It inherits from LoggableStreamServer to handle data queuing and logging.
    """

    def __init__(
        self,
        *,
        name: str,
        logger: Optional[Logger] = None,
        update_period: float = -1,
        flag_single_queue: bool = False,
        port: int,
        path: str,
        host: str
    ):
        super().__init__(
            name=name,
            logger=logger,
            update_period=update_period,
            flag_single_queue=flag_single_queue
        )
        self._port = port
        self._path = path
        self._host = host

        # Generates unique IDs for each packet sent
        self._id_generator = itertools.count(start=1)

        # Initialize FastAPI app
        self._app = FastAPI()
        self._setup_middleware()

        self._config: Optional[Config] = None
        self._server: Optional[Server] = None
        self._server_thread: Optional[threading.Thread] = None
        self._flag_stop = False

        # Queues
        self._data_queue: List[Any] = []  # Inherited usage
        self._connection_queue: List[WebSocket] = []

    def _setup_middleware(self) -> None:
        """Configures CORS middleware for the FastAPI application."""
        self._app.add_middleware(
            CORSMiddleware,
            allow_origins=["*"],
            allow_methods=["*"],
            allow_headers=["*"],
            allow_credentials=True,
        )

    @asynccontextmanager
    async def _lifespan(self, _app: FastAPI):
        """
        Manages the lifespan of the application.
        Starts the background streaming task on startup and cancels it on shutdown.
        """
        task = asyncio.create_task(self._stream())
        try:
            yield
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            self.log(level='debug', message='Server shutdown complete')

    async def _stream(self) -> None:
        """
        Background task to process data from the queue and broadcast it to connected clients.
        """
        while not self._flag_stop:
            start_time = time.time()
            
            # Process all available data in the queue
            while True:
                try:
                    if not self._data_queue:
                        break
                    data = self._data_queue.pop(0)
                except IndexError:
                    break

                if data:
                    await self._broadcast_data(data)

            # Rate limiting logic
            elapsed_time = time.time() - start_time
            if self._update_period > 0:
                sleep_time = self._update_period - elapsed_time
                await asyncio.sleep(max(sleep_time, 0.01))
            else:
                await asyncio.sleep(0.01)

    async def _broadcast_data(self, data: Any) -> None:
        """Sends a JSON packet to all connected WebSockets."""
        packet: Dict[str, Any] = {
            'id': next(self._id_generator),
            'data': data
        }
        
        # Iterate over a copy to allow safe removal during iteration if needed (though remove happens in handler)
        # Using simple iteration here as removal is handled by the connection handler upon disconnect
        for websocket in self._connection_queue:
            try:
                await websocket.send_json(packet)
            except Exception as e:
                self.log(level='error', message=f"Failed to send data: {e}")

    async def _handle_connection(self, websocket: WebSocket) -> None:
        """
        Handles individual WebSocket connections.
        Keeps the connection alive until the client disconnects.
        """
        await websocket.accept()
        self._connection_queue.append(websocket)
        
        try:
            while True:
                # Keep the connection open and check for disconnects
                # receive_text() waits for a message; if connection closes, it raises WebSocketDisconnect
                await websocket.receive_text() 
        except WebSocketDisconnect:
            self.log(level='warning', message=f'Client disconnected: {websocket.client}')
        except Exception as e:
            self.log(level='error', message=f'Connection error: {e}')
        finally:
            if websocket in self._connection_queue:
                self._connection_queue.remove(websocket)

    def initialize_server(self) -> bool:
        """Configures the Uvicorn server and routes."""
        self._app.add_api_websocket_route(
            path=self._path if self._path else '/',
            endpoint=self._handle_connection
        )
        
        self._config = Config(
            app=self._app, 
            host=self._host, 
            port=self._port, 
            log_level='error'
        )
        self._server = Server(self._config)
        
        # Override lifespan to include our custom streaming task
        self._app.router.lifespan_context = self._lifespan
        return True

    def start_server(self) -> bool:
        """Starts the Uvicorn server in a separate thread."""
        self._flag_stop = False
        if self._server is None:
            self.log(level='error', message="Server not initialized.")
            return False
            
        self._server_thread = threading.Thread(target=self._server.run, daemon=True)
        self._server_thread.start()
        return True

    def stop_server(self) -> bool:
        """Signals the server to stop and waits for the thread to join."""
        self._flag_stop = True
        
        if self._server is None or self._server_thread is None:
            return False
            
        try:
            self._server.should_exit = True
            self._server_thread.join(timeout=5.0) # Wait max 5 seconds
            return True
        except Exception as e:
            self.log(level='error', message=f"Error stopping server: {e}")
            return False