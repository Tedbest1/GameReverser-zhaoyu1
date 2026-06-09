"""Network monitor — captures all HTTP requests/responses and WebSocket frames via CDP."""
import asyncio
import base64
import time
import json
from typing import Dict, Any, List, Optional, Callable


class NetworkMonitor:
    """Captures HTTP and WebSocket traffic via CDP Network domain."""

    def __init__(self, cdp):
        self.cdp = cdp
        self.requests: List[Dict[str, Any]] = []
        self.ws_connections: Dict[str, Dict[str, Any]] = {}
        self._request_map: Dict[str, Dict[str, Any]] = {}
        self._on_request_cb: Optional[Callable] = None
        self._on_response_cb: Optional[Callable] = None
        self._on_ws_frame_cb: Optional[Callable] = None
        self._running = False
        self._req_counter = 0

    async def start(self):
        """Start network monitoring."""
        self._running = True
        # Register CDP event handlers
        self.cdp.on("Network.requestWillBeSent", self._on_request_will_be_sent)
        self.cdp.on("Network.responseReceived", self._on_response_received)
        self.cdp.on("Network.loadingFinished", self._on_loading_finished)
        self.cdp.on("Network.loadingFailed", self._on_loading_failed)
        self.cdp.on("Network.webSocketCreated", self._on_ws_created)
        self.cdp.on("Network.webSocketFrameSent", self._on_ws_frame_sent)
        self.cdp.on("Network.webSocketFrameReceived", self._on_ws_frame_received)
        self.cdp.on("Network.webSocketClosed", self._on_ws_closed)

    def stop(self):
        self._running = False
        self.cdp.off("Network.requestWillBeSent")
        self.cdp.off("Network.responseReceived")
        self.cdp.off("Network.loadingFinished")
        self.cdp.off("Network.loadingFailed")
        self.cdp.off("Network.webSocketCreated")
        self.cdp.off("Network.webSocketFrameSent")
        self.cdp.off("Network.webSocketFrameReceived")
        self.cdp.off("Network.webSocketClosed")

    def set_callbacks(self, on_request=None, on_response=None, on_ws_frame=None):
        self._on_request_cb = on_request
        self._on_response_cb = on_response
        self._on_ws_frame_cb = on_ws_frame

    # ---- HTTP ----
    def _on_request_will_be_sent(self, params):
        if not self._running:
            return
        req_id = params.get("requestId", "")
        request = params.get("request", {})
        self._req_counter += 1
        entry = {
            "id": f"req_{self._req_counter:04d}",
            "requestId": req_id,
            "timestamp": time.time(),
            "method": request.get("method", ""),
            "url": request.get("url", ""),
            "requestHeaders": request.get("headers", {}),
            "requestBody": request.get("postData", None),
            "hasPostData": request.get("hasPostData", False),
            "initiator": params.get("initiator", {}),
            "resourceType": params.get("type", ""),
            "responseStatus": None,
            "responseHeaders": {},
            "responseBody": None,
            "timing": None,
            "responseSize": 0,
            "category": self._categorize_url(request.get("url", "")),
        }
        self._request_map[req_id] = entry
        if self._on_request_cb:
            self._on_request_cb(entry)

    def _on_response_received(self, params):
        if not self._running:
            return
        req_id = params.get("requestId", "")
        response = params.get("response", {})
        if req_id in self._request_map:
            entry = self._request_map[req_id]
            entry["responseStatus"] = response.get("status")
            entry["responseHeaders"] = response.get("headers", {})
            entry["timing"] = response.get("timing")
            entry["responseMimeType"] = response.get("mimeType", "")
            entry["responseSize"] = response.get("encodedDataLength", 0)

    async def _on_loading_finished(self, params):
        if not self._running:
            return
        req_id = params.get("requestId", "")
        if req_id not in self._request_map:
            return
        entry = self._request_map[req_id]
        # Try to get response body
        try:
            body_result = await self.cdp.send("Network.getResponseBody", {"requestId": req_id})
            if body_result:
                entry["responseBody"] = body_result.get("body", "")
                entry["responseBodyBase64Encoded"] = body_result.get("base64Encoded", False)
        except Exception:
            entry["responseBody"] = None
        # Try to get request post data if not already captured
        if entry["hasPostData"] and not entry["requestBody"]:
            try:
                pd = await self.cdp.send("Network.getRequestPostData", {"requestId": req_id})
                if pd:
                    entry["requestBody"] = pd.get("postData", "")
            except Exception:
                pass
        self.requests.append(entry)
        if self._on_response_cb:
            self._on_response_cb(entry)

    def _on_loading_failed(self, params):
        req_id = params.get("requestId", "")
        if req_id in self._request_map:
            entry = self._request_map[req_id]
            entry["error"] = params.get("errorText", "unknown")
            self.requests.append(entry)

    # ---- WebSocket ----
    def _on_ws_created(self, params):
        ws_id = params.get("requestId", "")
        self.ws_connections[ws_id] = {
            "id": f"ws_{len(self.ws_connections) + 1:03d}",
            "url": params.get("url", ""),
            "timestamp": time.time(),
            "status": "open",
            "frames": [],
        }

    def _on_ws_frame_sent(self, params):
        ws_id = params.get("requestId", "")
        if ws_id in self.ws_connections:
            payload = params.get("response", {}).get("payloadData", "")
            frame = {
                "direction": "sent",
                "opcode": params.get("response", {}).get("opcode", 1),
                "data": payload,
                "size": len(payload),
                "timestamp": time.time(),
            }
            self.ws_connections[ws_id]["frames"].append(frame)
            if self._on_ws_frame_cb:
                self._on_ws_frame_cb(ws_id, frame)

    def _on_ws_frame_received(self, params):
        ws_id = params.get("requestId", "")
        if ws_id in self.ws_connections:
            payload = params.get("response", {}).get("payloadData", "")
            frame = {
                "direction": "received",
                "opcode": params.get("response", {}).get("opcode", 1),
                "data": payload,
                "size": len(payload),
                "timestamp": time.time(),
            }
            self.ws_connections[ws_id]["frames"].append(frame)
            if self._on_ws_frame_cb:
                self._on_ws_frame_cb(ws_id, frame)

    def _on_ws_closed(self, params):
        ws_id = params.get("requestId", "")
        if ws_id in self.ws_connections:
            self.ws_connections[ws_id]["status"] = "closed"

    # ---- Categorization ----
    @staticmethod
    def _categorize_url(url: str) -> str:
        url_lower = url.lower()
        if "/spin" in url_lower:
            return "spin"
        if "/gameinfo" in url_lower or "/game-info" in url_lower or "gameinfo/get" in url_lower:
            return "game_info"
        if "/wallet" in url_lower or "gamewallet" in url_lower:
            return "wallet"
        if "/login" in url_lower or "verifysession" in url_lower:
            return "auth"
        if "/resource" in url_lower:
            return "resource"
        if "/gamename" in url_lower:
            return "game_name"
        # Resource types
        for ext in [".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"]:
            if ext in url_lower:
                return "image"
        for ext in [".mp3", ".ogg", ".wav", ".m4a", ".aac"]:
            if ext in url_lower:
                return "audio"
        for ext in [".js"]:
            if ext in url_lower:
                return "script"
        for ext in [".json"]:
            if ext in url_lower:
                return "config"
        for ext in [".skel", ".atlas"]:
            if ext in url_lower:
                return "spine"
        for ext in [".css"]:
            if ext in url_lower:
                return "style"
        for ext in [".woff", ".woff2", ".ttf", ".fnt"]:
            if ext in url_lower:
                return "font"
        return "other"

    def get_summary(self) -> Dict[str, Any]:
        cats = {}
        for r in self.requests:
            c = r["category"]
            cats[c] = cats.get(c, 0) + 1
        ws_frame_count = sum(len(ws["frames"]) for ws in self.ws_connections.values())
        return {
            "totalRequests": len(self.requests),
            "categories": cats,
            "websocketConnections": len(self.ws_connections),
            "websocketFrames": ws_frame_count,
        }
