from abc import ABC, abstractmethod
from typing import Any, List

from ..helper.logger import Logger


class LoggableServer(ABC):
    """
    Abstract base class for servers with built-in logging capabilities.
    """

    def __init__(
        self,
        *,
        name: str,
        logger: Logger | None = None,
    ) -> None:
        """
        Initialize the server base.

        Args:
            name (str): The name of the server instance.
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
    def initialize_server(self) -> bool:
        """Initialize server resources."""
        pass

    @abstractmethod
    def start_server(self) -> bool:
        """Start the server loop or listener."""
        pass

    @abstractmethod
    def stop_server(self) -> bool:
        """Stop the server and release resources."""
        pass


class LoggableRPCServer(LoggableServer):
    """
    Base class for RPC servers.
    """

    def __init__(
        self,
        *,
        name: str,
        logger: Logger | None = None,
        api_instance: object
    ) -> None:
        super().__init__(name=name, logger=logger)
        self._api_instance = api_instance


class LoggableStreamServer(LoggableServer):
    """
    Base class for Stream servers managing data queues.
    """

    def __init__(
        self,
        *,
        name: str,
        logger: Logger | None = None,
        update_period: float = -1,
        flag_single_queue: bool = False
    ) -> None:
        super().__init__(name=name, logger=logger)
        self._update_period = update_period
        self._flag_single_queue = flag_single_queue
        self._data_queue: List[Any] = []

    def update_data(self, data: object) -> None:
        """
        Update the data queue with new information.

        Args:
            data (object): The data to append or update.
        """
        if self._flag_single_queue:
            if self._data_queue:
                self._data_queue[0] = data
            else:
                self._data_queue.append(data)
        else:
            self._data_queue.append(data)