from typing import Any, Dict, List, Optional, Type

from .server import LoggableRPCServer, LoggableStreamServer
from .rpc.server.jsonrpc.udp import JSONRPCOverUDPServer
from .rpc.server.jsonrpc.tcp import JSONRPCOverTCPServer
from .rpc.server.jsonrpc.zmq import JSONRPCOverZMQServer
from .rpc.server.jsonrpc.websocket import JSONRPCoverWebsocket
from .rpc.server.jsonrpc.http import JSONRPCOverHttpServer
from .stream.server.websocket import JSONStreamOverWebsocketServer

from ..helper.logger import Logger

# Mapping of configuration types to their respective server classes
_JSONRPC_CLASS_MAP: Dict[str, Type[LoggableRPCServer]] = {
    'tcp': JSONRPCOverTCPServer,
    'udp': JSONRPCOverUDPServer,
    'zmq': JSONRPCOverZMQServer,
    'websocket': JSONRPCoverWebsocket,
    'http': JSONRPCOverHttpServer
}

_JSONSTREAM_CLASS_MAP: Dict[str, Type[LoggableStreamServer]] = {
    'zmq': JSONRPCOverZMQServer,
    'websocket': JSONStreamOverWebsocketServer,
}


class APIServerManager:
    """
    Manager class that handles the lifecycle of network servers based on configuration.
    """

    def __init__(
        self,
        *,
        config: Dict[str, Any],
        logger_name: Optional[str] = None,
        api_instance: Optional[object] = None
    ) -> None:
        """
        Initialize the API Server Manager.

        Args:
            config (dict): Configuration dictionary containing 'rpc' and 'stream' settings.
            logger_name (str | None): Name for the logger.
            api_instance (object | None): The API instance to be exposed by RPC servers.
        """
        self._config = config
        self._api_instance = api_instance
        
        if logger_name:
            self._logger = Logger(name=logger_name)
        else:
            self._logger = None

        self._rpc_server_list: List[LoggableRPCServer] = []
        self._stream_server_list: List[LoggableStreamServer] = []

    def _initialize_jsonrpc_server(self, jsonrpc_config: List[Dict[str, Any]]) -> bool:
        """Initialize JSON RPC servers based on the provided list of configurations."""
        for config in jsonrpc_config:
            name = config.get('name', 'anonymous_rpc')
            interface_type = str(config.get('type'))
            params = config.get('params', {})
            
            server_class = _JSONRPC_CLASS_MAP.get(interface_type)
            
            if server_class:
                server_instance = server_class(
                    name=name,
                    logger=self._logger,
                    api_instance=self._api_instance,
                    **params
                )
                try:
                    server_instance.initialize_server()
                    self._rpc_server_list.append(server_instance)
                except Exception as e:
                    self._log_error(f"Failed to initialize RPC server '{name}' (type: {interface_type}): {e}")
                    return False
        return True

    def _initialize_jsonstream_server(self, jsonstream_config: List[Dict[str, Any]]) -> bool:
        """Initialize JSON Stream servers based on the provided list of configurations."""
        for config in jsonstream_config:
            # Note: Stream servers might use generated names or config names
            interface_type = str(config.get('type'))
            params = config.get('params', {})
            name = config.get('name', f'jsonstream_{interface_type}')

            server_class = _JSONSTREAM_CLASS_MAP.get(interface_type)

            if server_class:
                server_instance = server_class(
                    name=name,
                    logger=self._logger,
                    **params
                )
                try:
                    server_instance.initialize_server()
                    self._stream_server_list.append(server_instance)
                except Exception as e:
                    self._log_error(f"Failed to initialize Stream server '{name}' (type: {interface_type}): {e}")
                    return False
        return True

    def _initialize_rpc_server(self, rpc_config: Dict[str, Any]) -> None:
        """Parse RPC config and initialize servers."""
        jsonrpc_config = rpc_config.get('jsonrpc')
        if jsonrpc_config:
            self._initialize_jsonrpc_server(jsonrpc_config)

    def _initialize_stream_server(self, stream_config: Dict[str, Any]) -> None:
        """Parse Stream config and initialize servers."""
        jsonstream_config = stream_config.get('jsonstream')
        if jsonstream_config:
            self._initialize_jsonstream_server(jsonstream_config)

    def _log_error(self, message: str) -> None:
        """Internal helper to log errors safely."""
        if self._logger:
            self._logger.error('Interface Service Manager', message)
        else:
            print(f"[ERROR] Interface Service Manager: {message}")

    def initialize(self) -> None:
        """Read configuration and initialize all configured servers."""
        rpc_config = self._config.get('rpc')
        if rpc_config:
            self._initialize_rpc_server(rpc_config=rpc_config)

        stream_config = self._config.get('stream')
        if stream_config:
            self._initialize_stream_server(stream_config=stream_config)

    def start_interface(self) -> None:
        """Start all initialized servers."""
        for server_instance in self._rpc_server_list:
            server_instance.start_server()

        for server_instance in self._stream_server_list:
            server_instance.start_server()

    def stop_interface(self) -> None:
        """Stop all running servers."""
        for server_instance in self._rpc_server_list:
            server_instance.stop_server()

        for server_instance in self._stream_server_list:
            server_instance.stop_server()