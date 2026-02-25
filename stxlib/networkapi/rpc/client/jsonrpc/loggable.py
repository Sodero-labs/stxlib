import itertools
from typing import Any, Dict, Optional

from .....helper.logger import Logger
from ....client import LoggableRPCClient

class LoggableJSONRPCAPIClient(LoggableRPCClient):
    """
    A client for generating JSON-RPC 2.0 compliant command objects.
    Inherits from LoggableRPCClient to support logging capabilities.
    """

    JSON_RPC_VERSION = "2.0"

    def __init__(
        self,
        *,
        name: str,
        logger: Optional[Logger] = None
    ) -> None:
        """
        Initialize the JSON-RPC client.

        Args:
            name: The identifier name for this client.
            logger: An optional Logger instance.
        """
        super().__init__(name=name, logger=logger)
        self._id_generator = itertools.count(start=1)

    def generate_rpc_command(
        self,
        *,
        method_name: str,
        **kwargs: Any
    ) -> Dict[str, Any]:
        """
        Constructs a JSON-RPC 2.0 request dictionary.

        Args:
            method_name: The name of the RPC method to call.
            **kwargs: Named parameters for the RPC call.

        Returns:
            A dictionary representing the JSON-RPC request payload.
        """
        return {
            "jsonrpc": self.JSON_RPC_VERSION,
            "method": method_name,
            "params": kwargs,
            "id": next(self._id_generator),
        }