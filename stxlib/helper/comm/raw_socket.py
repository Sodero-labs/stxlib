import socket

from typing import Optional, Any

from .. import CommunicationInterface

class SRawSocket(CommunicationInterface):
    """
    This class handles connection management, data encoding/decoding, and 
    provides a context manager interface for safe resource handling.
    """

    def __init__(
        self,
        *,
        ip: str,
        port: int,
        timeout: float = 3.0,
        keep_alive: bool = True,
        buffer_size: int = 1024
    ) -> None:
        """
        Initialize the SRawSocket instance.

        Args:
            ip (str): The target IP address.
            port (int): The target port number.
            timeout (float): Socket operation timeout in seconds. Defaults to 3.0.
            keep_alive (bool): Whether to enable TCP Keep-Alive. Defaults to True.
            buffer_size (int): Read buffer size in bytes. Defaults to 1024.
        """
        self._ip = ip
        self._port = port
        self._timeout = timeout
        self._keep_alive = keep_alive
        self._buffer_size = buffer_size
        self._socket: Optional[socket.socket] = None

    def __enter__(self) -> 'SRawSocket':
        """Context manager entry point."""
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit point to ensure socket closure."""
        self.close()

    def open(self, *args, **kwargs) -> None:
        """
        Establishes a TCP connection to the specified IP and port.
        
        Raises:
            ConnectionError: If the connection attempt fails.
        """
        if self._socket is not None:
            print("Socket is already open. Closing and reopening.")
            self.close()

        try:
            self._socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self._socket.settimeout(self._timeout)

            if self._keep_alive:
                self._socket.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)

            self._socket.connect((self._ip, self._port))
            print(f"Connected to {self._ip}:{self._port}")

        except socket.error as e:
            print(f"Failed to connect to {self._ip}:{self._port} - {e}")
            if self._socket:
                self._socket.close()
                self._socket = None
            raise ConnectionError(f"Could not connect to {self._ip}:{self._port}") from e

    def close(self, *args, **kwargs) -> None:
        """
        Closes the socket connection and releases resources.
        Safe to call multiple times.
        """
        if self._socket:
            try:
                # Gracefully shut down the connection
                self._socket.shutdown(socket.SHUT_RDWR)
            except (OSError, socket.error):
                # Socket might already be closed or not connected
                pass
            finally:
                self._socket.close()
                self._socket = None
                print("Socket connection closed.")

    def send(self, *args, **kwargs) -> None:
        """
        Encodes and sends data through the socket.
        
        Args:
            *args: Arguments passed to the encode method.
            **kwargs: Keyword arguments passed to the encode method (must include 'data').
        """
        if self._socket is None:
            raise ConnectionError("Socket is not connected. Call open() first.")

        try:
            packet = self.encode(*args, **kwargs)
            self._socket.sendall(packet)
        except Exception as e:
            print(f"Error sending data: {e}")
            raise

    def receive(self, *args, **kwargs) -> Any:
        """
        Receives data from the socket and decodes it.
        
        Args:
            *args: Arguments passed to the decode method.
            **kwargs: Keyword arguments passed to the decode method.
            
        Returns:
            The decoded data.
        """
        if self._socket is None:
            raise ConnectionError("Socket is not connected. Call open() first.")

        try:
            response = self._socket.recv(self._buffer_size)
            if not response:
                # An empty byte string implies the server closed the connection
                raise ConnectionResetError("Connection closed by peer.")
            
            return self.decode(response, *args, **kwargs)
        except Exception as e:
            print(f"Error receiving data: {e}")
            raise

    def transact(self, *args, **kwargs) -> Any:
        """
        Performs a transaction: sends data and waits for a response.
        """
        self.send(*args, **kwargs)
        return self.receive(*args, **kwargs)

    def encode(self, *args, **kwargs) -> bytes:
        """
        Encodes input data into bytes based on the specified type.
        
        Kwargs:
            data (Any): The data to encode.
            type (str): The type of data ('string', 'int', 'byte_array').
            encoding (str, optional): Encoding for strings (default: 'utf-8').
            
        Returns:
            bytes: The encoded byte stream.
        """
        data = kwargs.get('data')
        data_type = kwargs.get('type')  # Renamed from 'type' to avoid shadowing built-in

        if data is None:
            raise ValueError("Data cannot be None for encoding.")

        if data_type == 'string':
            encoding = kwargs.get('encoding', 'utf-8')
            return data.encode(encoding)
        
        elif data_type == 'int':
            # Calculate minimum required bytes. (0 requires at least 1 byte if we follow strict logic, but usually handled as 1)
            byte_length = (data.bit_length() + 7) // 8 or 1
            return data.to_bytes(byte_length, byteorder='big')
        
        elif data_type == 'byte_array':
            return bytes(data)
        
        else:
            return str(data).encode('utf-8')

    def decode(self, response: bytes, *args, **kwargs) -> Any:
        """
        Decodes raw bytes into the specified type.

        Args:
            response (bytes): The raw data received from the socket.
            
        Kwargs:
            type (str): The expected data type ('string', 'int', 'byte_array').
            decoding (str, optional): Encoding for strings (default: 'utf-8').

        Returns:
            Any: The decoded data.
        """
        data_type = kwargs.get('type')

        if data_type == 'string':
            decoding = kwargs.get('decoding', 'utf-8')
            return response.decode(decoding)
        
        elif data_type == 'int':
            return int.from_bytes(response, byteorder='big')
        
        elif data_type == 'byte_array':
            # Optimized conversion: bytes objects are already iterable integers
            return list(response)
        
        # Return raw bytes if no type is matched
        return response