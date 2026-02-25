from abc import ABC, abstractmethod
from typing import Any, Tuple

class Transceiver(ABC):
    """
    Abstract base class representing a device or component capable of 
    sending and receiving data.
    """

    def __init__(self) -> None:
        super().__init__()

    @abstractmethod
    def open(self, **kwargs: Any) -> bool:
        """
        Opens the connection for communication.

        Args:
            **kwargs: Arbitrary keyword arguments required for opening the connection.

        Returns:
            bool: True if the connection was successfully opened, False otherwise.
        """
        pass

    @abstractmethod
    def close(self, **kwargs: Any) -> bool:
        """
        Closes the connection.

        Args:
            **kwargs: Arbitrary keyword arguments required for closing the connection.

        Returns:
            bool: True if the connection was successfully closed, False otherwise.
        """
        pass

    @abstractmethod
    def send(self, **kwargs: Any) -> bool:
        """
        Sends data.

        Args:
            **kwargs: Arbitrary keyword arguments containing the data to send.

        Returns:
            bool: True if the data was successfully sent, False otherwise.
        """
        pass

    @abstractmethod
    def receive(self, **kwargs: Any) -> Tuple[bool, Any]:
        """
        Receives data.

        Args:
            **kwargs: Arbitrary keyword arguments for receiving configuration.

        Returns:
            Tuple[bool, Any]: A tuple containing:
                - bool: True if data was successfully received, False otherwise.
                - Any: The received data object, or None if failed.
        """
        pass

    @abstractmethod
    def transact(self, **kwargs: Any) -> Tuple[bool, Any]:
        """
        Sends data and waits for an immediate response.
        
        This method should guarantee an atomic transaction where no interruption 
        occurs except for timeouts or disconnections.

        Args:
            **kwargs: Arbitrary keyword arguments for the transaction.

        Returns:
            Tuple[bool, Any]: A tuple containing:
                - bool: True if the transaction was successful, False otherwise.
                - Any: The response data object, or None if failed.
        """
        pass


class Protocol(ABC):
    """
    Abstract base class representing a protocol capable of encoding and decoding data.
    """

    def __init__(self) -> None:
        super().__init__()

    @abstractmethod
    def encode(self, **kwargs: Any) -> Tuple[bool, Any]:
        """
        Encodes the provided data.

        Args:
            **kwargs: Arbitrary keyword arguments containing data to encode.

        Returns:
            Tuple[bool, Any]: A tuple containing:
                - bool: True if encoding was successful, False otherwise.
                - Any: The encoded data object, or None if failed.
        """
        pass

    @abstractmethod
    def decode(self, **kwargs: Any) -> Tuple[bool, Any]:
        """
        Decodes the provided data.

        Args:
            **kwargs: Arbitrary keyword arguments containing data to decode.

        Returns:
            Tuple[bool, Any]: A tuple containing:
                - bool: True if decoding was successful, False otherwise.
                - Any: The decoded data object, or None if failed.
        """
        pass


class CommunicationInterface(Transceiver, Protocol):
    """
    Abstract base class representing a complete communication interface.
    
    This class inherits from both Transceiver and Protocol, enforcing the implementation
    of both transport (send/receive) and data handling (encode/decode) mechanisms.
    """

    def __init__(self) -> None:
        # Initialize both parent classes explicitly if needed, 
        # though standard MRO handles super() calls if designed cooperatively.
        super().__init__()