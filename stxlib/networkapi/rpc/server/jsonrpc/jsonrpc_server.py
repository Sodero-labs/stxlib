from typing import Any, Dict, Optional
from ....server import LoggableRPCServer

class LoggableJSONRPCServer(LoggableRPCServer):
    """
    Base class for JSON-RPC servers. 
    Handles the parsing and execution of JSON-RPC requests.
    """

    def __init__(self, flag_allow_private_method: bool = False, **kwargs):
        super().__init__(**kwargs)
        self._flag_allow_private_method = flag_allow_private_method

    def _handle_jsonrpc(self, *, jsonrpc_request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Process a JSON-RPC request and return the response.
        """
        request_id = jsonrpc_request.get("id")
        method_name = str(jsonrpc_request.get("method", ""))
        params = jsonrpc_request.get("params", {})
        
        response: Dict[str, Any] = {}

        try:
            # 1. Check for private method access
            if method_name.startswith('_') and not self._flag_allow_private_method:
                return {
                    "jsonrpc": "2.0",
                    "error": {"code": -32601, "message": "Method not allowed"},
                    "id": request_id
                }

            # 2. Get method from API instance
            method = getattr(self._api_instance, method_name, None)

            # 3. Execute method
            if callable(method):
                result = method(**params) if isinstance(params, dict) else method(*params)
                response = {
                    "jsonrpc": "2.0",
                    "result": result,
                    "id": request_id
                }
            else:
                # Handle special ping or method not found
                if method_name == '_ping':
                    response = {
                        "jsonrpc": "2.0",
                        "result": "pong",
                        "id": request_id
                    }
                else:
                    response = {
                        "jsonrpc": "2.0",
                        "error": {"code": -32601, "message": "Method not found"},
                        "id": request_id
                    }

        except Exception as e:
            self.log(level='error', message=f"JSON-RPC Execution Error: {e}")
            response = {
                "jsonrpc": "2.0",
                "error": {"code": -32603, "message": "Internal Error (Execution Failed)"},
                "error_message": str(e),
                "id": request_id
            }

        return response