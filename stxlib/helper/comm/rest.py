import asyncio
import aiohttp
from typing import Optional, Dict, Any, Tuple, Union
from .. import CommunicationInterface

class SREST(CommunicationInterface):
    """
    Asynchronous REST API Client wrapper based on aiohttp.
    """

    def __init__(
        self,
        name: Optional[str] = None,
        ip: str = 'localhost',
        port: int = 80,
        header: Optional[Dict[str, str]] = None,
        base_path: Optional[str] = None,
        timeout: int = 1000,  # Timeout in milliseconds
        keep_alive: bool = False,
        keep_alive_time: int = 5,
        use_https: bool = False,
    ) -> None:
        super().__init__()
        self._ip = ip
        self._port = port
        self._header = header or {}
        
        # Construct Base URL
        protocol = "https" if use_https else "http"
        path = f"/{base_path}" if base_path else ""
        self._baseurl = f"{protocol}://{ip}:{port}{path}"

        # Convert timeout from ms to seconds for aiohttp
        self._timeout_sec = timeout / 1000.0
        self._client_timeout = aiohttp.ClientTimeout(total=self._timeout_sec)
        
        self._keep_alive = keep_alive
        self._keep_alive_time = keep_alive_time
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        """
        Returns an existing session if keep_alive is True, otherwise returns a new session.
        """
        if self._keep_alive:
            if self._session is None or self._session.closed:
                connector = aiohttp.TCPConnector(keepalive_timeout=self._keep_alive_time)
                self._session = aiohttp.ClientSession(
                    connector=connector, 
                    timeout=self._client_timeout
                )
            return self._session
        else:
            return aiohttp.ClientSession(timeout=self._client_timeout)

    async def _request(
        self, 
        method: str, 
        path: str, 
        header: Optional[Dict[str, str]] = None, 
        body: Optional[Union[Dict, Any]] = None
    ) -> Tuple[bool, Optional[int], Any]:
        """
        Internal generic handler for HTTP requests.
        """
        url = f"{self._baseurl}{path}"
        req_headers = header if header is not None else self._header
        
        # Determine if body is JSON or raw data
        kwargs = {}
        if body is not None:
            if isinstance(body, dict):
                kwargs['json'] = body
            else:
                kwargs['data'] = body

        session = await self._get_session()
        # If not keep-alive, we must ensure the session is closed after use
        should_close = not self._keep_alive

        try:
            async with session.request(method, url, headers=req_headers, **kwargs) as response:
                content = await response.read()
                return True, response.status, content
        except asyncio.TimeoutError as e:
            return False, None, e
        except aiohttp.ClientError as e:
            return False, None, e
        except Exception as e:
            return False, None, e
        finally:
            if should_close:
                await session.close()

    # --- Public Async Interface ---

    async def get_async(self, header: Optional[Dict] = None, path: str = "") -> Tuple[bool, Optional[int], Any]:
        return await self._request('GET', path, header, None)

    async def post_async(self, header: Optional[Dict] = None, path: str = "", body: Any = None) -> Tuple[bool, Optional[int], Any]:
        return await self._request('POST', path, header, body)

    async def put_async(self, header: Optional[Dict] = None, path: str = "", body: Any = None) -> Tuple[bool, Optional[int], Any]:
        return await self._request('PUT', path, header, body)

    async def close_async(self) -> None:
        """Closes the persistent session if it exists."""
        if self._session and not self._session.closed:
            await self._session.close()

    # --- Interface Implementation & Synchronous Wrappers ---

    def transact(
        self,
        *,
        path: str,
        method: str,
        header: Optional[Dict[str, str]] = None,
        body: Optional[Union[Dict, object]] = None,
    ) -> Tuple[bool, Optional[int], object]:
        """
        Synchronous wrapper for async requests. 
        Note: Using asyncio.run() prevents this from being called inside an already running event loop.
        """
        method = method.upper()
        if method not in ['GET', 'POST', 'PUT']:
            return False, None, ValueError(f"Unsupported method: {method}")

        return asyncio.run(self._request(method, path, header, body))

    def open(self, *args, **kwargs):
        pass

    def close(self, *args, **kwargs):
        # Synchronous close wrapper
        if self._session:
             asyncio.run(self._session.close())

    def send(self, *args, **kwargs):
        pass

    def receive(self, *args, **kwargs):
        pass

    def encode(self, *args, **kwargs):
        pass

    def decode(self, *args, **kwargs):
        pass