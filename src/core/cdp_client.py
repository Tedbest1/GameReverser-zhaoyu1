"""CDP (Chrome DevTools Protocol) client — async WebSocket connection to Chrome."""
import asyncio
import json
import http.client
import urllib.parse
from typing import Optional, Dict, Any, Callable, List

import websockets


class CDPClient:
    """Low-level CDP WebSocket client."""

    def __init__(self):
        self.ws: Optional[websockets.WebSocketClientProtocol] = None
        self._msg_id = 0
        self._pending: Dict[int, asyncio.Future] = {}
        self._event_handlers: Dict[str, List[Callable]] = {}
        self._listen_task: Optional[asyncio.Task] = None
        self.connected = False

    # ------------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------------
    @staticmethod
    def list_tabs(port: int = 9222, host: str = "127.0.0.1") -> list:
        """Return list of debuggable tabs via HTTP /json endpoint."""
        conn = http.client.HTTPConnection(host, port, timeout=5)
        conn.request("GET", "/json")
        resp = conn.getresponse()
        data = json.loads(resp.read().decode())
        conn.close()
        return [t for t in data if t.get("type") == "page"]

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------
    async def connect(self, ws_url: str):
        """Connect to a tab's debugger WebSocket URL."""
        self.ws = await websockets.connect(ws_url, max_size=50 * 1024 * 1024)
        self.connected = True
        self._listen_task = asyncio.ensure_future(self._listener())

    async def disconnect(self):
        if self._listen_task:
            self._listen_task.cancel()
        if self.ws:
            await self.ws.close()
        self.connected = False

    # ------------------------------------------------------------------
    # Messaging
    # ------------------------------------------------------------------
    async def send(self, method: str, params: dict = None) -> Any:
        """Send a CDP command and wait for its result."""
        self._msg_id += 1
        mid = self._msg_id
        msg = {"id": mid, "method": method}
        if params:
            msg["params"] = params
        future = asyncio.get_event_loop().create_future()
        self._pending[mid] = future
        await self.ws.send(json.dumps(msg))
        return await future

    def on(self, event: str, handler: Callable):
        """Register a handler for a CDP event."""
        self._event_handlers.setdefault(event, []).append(handler)

    def off(self, event: str, handler: Callable = None):
        if handler is None:
            self._event_handlers.pop(event, None)
        elif event in self._event_handlers:
            self._event_handlers[event] = [h for h in self._event_handlers[event] if h != handler]

    async def _listener(self):
        """Background task reading messages from WebSocket."""
        try:
            async for raw in self.ws:
                msg = json.loads(raw)
                # Response to a command
                if "id" in msg and msg["id"] in self._pending:
                    fut = self._pending.pop(msg["id"])
                    if "error" in msg:
                        fut.set_exception(RuntimeError(json.dumps(msg["error"])))
                    else:
                        fut.set_result(msg.get("result"))
                # Event
                elif "method" in msg:
                    method = msg["method"]
                    params = msg.get("params", {})
                    for handler in self._event_handlers.get(method, []):
                        try:
                            result = handler(params)
                            if asyncio.iscoroutine(result):
                                await result
                        except Exception:
                            pass
        except (websockets.ConnectionClosed, asyncio.CancelledError):
            pass

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    async def evaluate(self, expression: str, await_promise: bool = True, return_by_value: bool = True) -> Any:
        """Execute JS expression and return value."""
        params = {
            "expression": expression,
            "returnByValue": return_by_value,
            "awaitPromise": await_promise,
        }
        result = await self.send("Runtime.evaluate", params)
        if result and "exceptionDetails" in result:
            raise RuntimeError(f"JS Error: {result['exceptionDetails']}")
        if result and "result" in result:
            r = result["result"]
            if r.get("type") == "undefined":
                return None
            return r.get("value", r)
        return None

    async def enable_domains(self, domains: list):
        """Enable multiple CDP domains in parallel."""
        await asyncio.gather(*[self.send(f"{d}.enable") for d in domains])

    async def take_screenshot(self) -> str:
        """Take a PNG screenshot, return base64 data."""
        result = await self.send("Page.captureScreenshot", {"format": "png"})
        return result.get("data", "")
