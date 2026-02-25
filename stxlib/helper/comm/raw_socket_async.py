import asyncio

from typing import Optional, Any, Tuple

from .. import CommunicationInterface


class SRawSocketStringAsync(CommunicationInterface):
    """
    Async implementation of a raw socket communication interface for string data.
    
    This class handles TCP socket connections asynchronously using asyncio.
    It inherits from CommunicationInterface but overrides methods to be async.
    """

    def __init__(
        self,
        *,
        ip: str,
        port: str,
        keep_connection: bool = True,
        auto_connection: bool = True,
        max_receive_size: int = 1024,
    ) -> None:
        """
        Initializes the SRawSocketStringAsync instance.

        Args:
            ip (str): The target IP address.
            port (str): The target port number (as a string).
            keep_connection (bool, optional): If True, keeps the connection open after sending. Defaults to True.
            auto_connection (bool, optional): If True, automatically attempts to connect before sending. Defaults to True.
            max_receive_size (int, optional): The maximum buffer size for receiving data. Defaults to 1024.
        """
        super().__init__()
        self._ip = ip
        self._port = port
        self._keep_connection = keep_connection
        self._auto_connection = auto_connection
        self._max_receive_size = max_receive_size
        
        self._isconnected: bool = False
        self._reader: Optional[asyncio.StreamReader] = None
        self._writer: Optional[asyncio.StreamWriter] = None

    async def open(self, **kwargs: Any) -> bool:
        """
        Opens the TCP connection asynchronously.

        Returns:
            bool: True if connected successfully, False otherwise.
        """
        try:
            self._reader, self._writer = await asyncio.open_connection(self._ip, self._port)
            self._isconnected = True
            print(f"Connected to {self._ip}:{self._port}")
            return True
        except Exception as e:
            print(f"Failed to open connection to {self._ip}:{self._port}. Error: {e}")
            self._isconnected = False
            return False

    async def close(self, **kwargs: Any) -> bool:
        """
        Closes the TCP connection asynchronously.

        Returns:
            bool: True if closed successfully, False otherwise.
        """
        self._isconnected = False
        if self._writer is None:
            return True

        try:
            self._writer.close()
            await self._writer.wait_closed()
            print("Connection closed.")
            return True
        except Exception as e:
            print(f"Error while closing connection: {e}")
            return False

    async def send(self, *, message: str, **kwargs: Any) -> bool:
        """
        Sends a string message asynchronously.

        Args:
            message (str): The message string to send.

        Returns:
            bool: True if sent successfully, False otherwise.
        """
        if not self._isconnected:
            if self._auto_connection:
                success_reconnect = await self.open()
                if not success_reconnect:
                    return False
            else:
                print("Attempted to send while disconnected and auto_connection is False.")
                return False

        try:
            # Protocol encode: expects (success, data)
            success, data = self.encode(message=message)
            if not success or data is None:
                print("Failed to encode message.")
                return False

            if self._writer is None:
                return False
                
            self._writer.write(data)
            await self._writer.drain()
            
        except Exception as e:
            print(f"Failed to send data: {e}")
            # Attempt to close if socket error occurred
            await self.close()
            return False

        if not self._keep_connection:
            if not await self.close():
                return False
                
        return True

    async def receive(self, *, size: Optional[int] = None, **kwargs: Any) -> Tuple[bool, Optional[str]]:
        """
        Receives data asynchronously.

        Args:
            size (int, optional): The number of bytes to read. Defaults to self._max_receive_size.

        Returns:
            Tuple[bool, Optional[str]]: (True, Decoded Message) if successful, (False, None) otherwise.
        """
        if self._reader is None or not self._isconnected:
            return False, None

        if size is None:
            size = self._max_receive_size

        try:
            data = await self._reader.read(size)
            if not data: # EOF or empty read
                return False, None
                
            # Protocol decode: returns (success, decoded_object)
            return self.decode(data=data)
        except Exception as e:
            print(f"Failed to receive data: {e}")
            return False, None

    async def transact(self, *, message: str, receive_size: Optional[int] = None, **kwargs: Any) -> Tuple[bool, Optional[str]]:
        """
        Sends a message and waits for a response (Atomic transaction).

        Args:
            message (str): The message to send.
            receive_size (int, optional): The size of data to receive.

        Returns:
            Tuple[bool, Optional[str]]: The response from the server.
        """
        # Ensure strict keyword usage for send
        success = await self.send(message=message)
        if success:
            # Ensure receive_size is passed correctly
            return await self.receive(size=receive_size)
        return False, None

    def encode(self, *, message: str, **kwargs: Any) -> Tuple[bool, Any]:
        """
        Encodes the string message to bytes.
        Matches Protocol.encode signature.
        """
        try:
            return True, message.encode()
        except Exception as e:
            print(f"Encoding error: {e}")
            return False, None

    def decode(self, *, data: bytes, **kwargs: Any) -> Tuple[bool, Any]:
        """
        Decodes bytes to string.
        Matches Protocol.decode signature.
        """
        try:
            return True, data.decode()
        except Exception as e:
            print(f"Decoding error: {e}")
            return False, None