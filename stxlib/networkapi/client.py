from abc import abstractmethod
from typing import Any

from ..helper.logger import Logger


class LoggableRPCClient:
    """
    Abstract base class for RPC clients with built-in logging capabilities.
    """

    def __init__(
        self,
        *,
        name: str,
        logger: Logger | None = None,
    ) -> None:
        """
        Initialize the RPC client.

        Args:
            name (str): The name of the client instance.
            logger (Logger | None): Optional logger instance.
        """
        self._name = name
        self._logger = logger

    def log(self, *, level: str, message: str) -> None:
        """
        Log a message at the specified level if a logger is configured.

        Args:
            level (str): Log level ('error', 'warning', 'info', 'debug').
            message (str): The message to log.
        """
        if self._logger is None:
            return

        if level == 'error':
            self._logger.error(self._name, message)
        elif level == 'warning':
            self._logger.warning(self._name, message)
        elif level == 'info':
            self._logger.info(self._name, message)
        elif level == 'debug':
            self._logger.debug(self._name, message)

    @abstractmethod
    def initialize(self) -> bool:
        """Initialize the client connection."""
        pass

    @abstractmethod
    def ping(self) -> bool:
        """Check if the server is reachable."""
        pass

    @abstractmethod
    def call(self, method_name: str, **kwargs: Any) -> Any:
        """
        Call a remote method.

        Args:
            method_name (str): The name of the method to call.
            **kwargs: Arguments for the method.
        """
        pass