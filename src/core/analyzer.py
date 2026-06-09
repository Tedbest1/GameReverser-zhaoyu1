"""Core analyzer — orchestrates CDP, detection, extraction, and export."""
import asyncio
import os
import time
from typing import Optional, Dict, Any, Callable

from src.core.cdp_client import CDPClient
from src.core.chrome_launcher import launch_chrome, find_chrome, is_port_in_use
from src.core.engine_detector import detect_engine
from src.core.network_monitor import NetworkMonitor
from src.core.exporter import Exporter
from src.extractors.common_extractor import CommonExtractor
from src.engines.cocos_creator_2x import CocosCreator2xExtractor
from src.engines.pixi import PixiExtractor
from src.engines.phaser3 import Phaser3Extractor
from src.engines.egret import EgretExtractor
from src.engines.layaair import LayaAirExtractor
from src.engines.threejs import ThreeJSExtractor


class GameAnalyzer:
    """Main analysis orchestrator."""

    def __init__(self):
        self.cdp = CDPClient()
        self.network_monitor: Optional[NetworkMonitor] = None
        self.common_extractor: Optional[CommonExtractor] = None
        self.engine_extractor = None
        self.engine_info: Dict[str, Any] = {}
        self.chrome_proc = None
        self.port = 9222
        self.game_url = ""
        self._log_cb: Optional[Callable] = None
        self._status_cb: Optional[Callable] = None
        self._data_cb: Optional[Callable] = None
        self.monitoring = False

        # Collected data
        self.data = {
            "engineInfo": {},
            "common": {},
            "engineSpecific": {},
            "scripts": [],
            "cookies": [],
            "screenshot": None,
        }

    def set_callbacks(self, log_cb=None, status_cb=None, data_cb=None):
        self._log_cb = log_cb
        self._status_cb = status_cb
        self._data_cb = data_cb

    def log(self, msg: str, category: str = "INFO"):
        if self._log_cb:
            self._log_cb(f"[{category}] {msg}")

    def update_status(self, status: str):
        if self._status_cb:
            self._status_cb(status)

    # ─────────────────── Chrome Launch ───────────────────
    def launch_chrome(self, chrome_path=None, port=9222, mobile=True):
        self.log("正在查找 Chrome...", "SYS")
        if chrome_path is None:
            chrome_path = find_chrome()
        if chrome_path is None:
            raise FileNotFoundError("未找到 Chrome，请安装 Chrome 或指定路径")
        self.log(f"Chrome: {chrome_path}", "SYS")
        self.chrome_proc, self.port = launch_chrome(chrome_path, port, mobile)
        self.log(f"Chrome 已启动，调试端口: {self.port}", "SYS")
        self.update_status(f"Chrome 已启动 (:{self.port})")

    # ─────────────────── Connect ───────────────────
    async def connect(self, port=None):
        if port:
            self.port = port
        self.log(f"正在连接 Chrome (端口 {self.port})...", "SYS")
        tabs = CDPClient.list_tabs(self.port)
        if not tabs:
            raise ConnectionError("没有找到可调试的页面，请在 Chrome 中打开游戏")
        # Find game tab (non-blank)
        game_tabs = [t for t in tabs if t.get("url", "").startswith("http")]
        if not game_tabs:
            raise ConnectionError("没有找到游戏页面，请在 Chrome 中打开游戏链接")
        tab = game_tabs[0]
        self.game_url = tab.get("url", "")
        ws_url = tab.get("webSocketDebuggerUrl", "")
        if not ws_url:
            raise ConnectionError(f"无法获取调试 WebSocket URL: {tab}")
        self.log(f"连接到: {tab.get('title', '')} ({self.game_url[:80]}...)", "SYS")
        await self.cdp.connect(ws_url)
        await self.cdp.enable_domains(["Network", "Runtime", "Page", "DOM"])
        self.log("CDP 连接成功", "SYS")
        self.update_status("已连接")

    # ─────────────────── Start Monitoring ───────────────────
    async def start_monitoring(self):
        self.monitoring = True
        self.network_monitor = NetworkMonitor(self.cdp)
        self.network_monitor.set_callbacks(
            on_request=lambda r: self.log(f"{r['method']} {r['url'][:80]}", "NET"),
            on_response=lambda r: self.log(
                f"← {r['responseStatus']} {r['url'].split('/')[-1][:50]} ({r.get('responseSize', 0)}B) [{r['category']}]",
                "NET"
            ),
            on_ws_frame=lambda ws_id, f: self.log(
                f"WS {f['direction']} ({f['size']}B)", "WS"
            ),
        )
        await self.network_monitor.start()
        self.log("网络监听已启动 — 请在游戏中操作", "SYS")
        self.update_status("● 监听中")

    def stop_monitoring(self):
        if self.network_monitor:
            self.network_monitor.stop()
        self.monitoring = False
        self.log("网络监听已停止", "SYS")

    # ─────────────────── Full Analysis ───────────────────
    async def run_full_analysis(self):
        self.log("开始完整分析...", "SYS")
        self.update_status("分析中...")

        # 1. Detect engine
        self.log("检测游戏引擎...", "SYS")
        self.engine_info = await detect_engine(self.cdp)
        self.data["engineInfo"] = self.engine_info
        engine = self.engine_info.get("engine", "unknown")
        version = self.engine_info.get("version", "?")
        self.log(f"引擎: {engine} {version}", "ENGINE")
        if self._data_cb:
            self._data_cb("engine", self.engine_info)

        # 2. Common extraction
        self.log("提取通用数据...", "SYS")
        self.common_extractor = CommonExtractor(self.cdp)
        self.data["common"] = await self.common_extractor.extract_all()
        if self._data_cb:
            self._data_cb("common", self.data["common"])
        self.log(f"全局变量: {len(self.data['common'].get('globalVariables', []))}个", "SYS")
        self.log(f"资源URL: {len(self.data['common'].get('resourceUrls', []))}个", "SYS")

        # 3. Engine-specific extraction
        extractors = {
            "cocos_creator_2x": CocosCreator2xExtractor,
            "cocos_creator_3x": CocosCreator2xExtractor,  # 3.x uses similar API
            "pixi": PixiExtractor,
            "phaser3": Phaser3Extractor,
            "phaser2": Phaser3Extractor,  # similar enough
            "egret": EgretExtractor,
            "layaair": LayaAirExtractor,
            "threejs": ThreeJSExtractor,
        }
        extractor_cls = extractors.get(engine)
        if extractor_cls:
            self.log(f"提取 {engine} 引擎数据...", "ENGINE")
            self.engine_extractor = extractor_cls(self.cdp)
            self.data["engineSpecific"] = await self.engine_extractor.extract_all()
            if self._data_cb:
                self._data_cb("engineSpecific", self.data["engineSpecific"])
            # Log stats based on available data
            tree = self.data["engineSpecific"].get("sceneTree") or self.data["engineSpecific"].get("displayTree") or self.data["engineSpecific"].get("sceneGraph")
            if tree:
                node_count = self._count_nodes(tree)
                self.log(f"场景节点: {node_count}个", "ENGINE")
            assets = self.data["engineSpecific"].get("assets", [])
            if assets:
                self.log(f"引擎资源: {len(assets)}个", "ENGINE")
            spine = self.data["engineSpecific"].get("spineInstances", [])
            if spine:
                self.log(f"Spine实例: {len(spine)}个", "ENGINE")
            particles = self.data["engineSpecific"].get("particleSystems", [])
            if particles:
                self.log(f"粒子系统: {len(particles)}个", "ENGINE")
        else:
            self.log(f"引擎 {engine} 使用通用提取", "ENGINE")
            self.data["engineSpecific"] = {}

        # 4. Script sources
        self.log("提取脚本源码...", "SYS")
        try:
            self.data["scripts"] = await self.common_extractor.extract_all_script_sources()
            self.log(f"脚本: {len(self.data['scripts'])}个", "SYS")
        except Exception as e:
            self.log(f"脚本提取失败: {e}", "ERR")
            self.data["scripts"] = []

        # 5. Cookies
        try:
            self.data["cookies"] = await self.common_extractor.extract_cookies()
        except Exception:
            self.data["cookies"] = []

        # 6. Screenshot
        self.log("截图...", "SYS")
        try:
            self.data["screenshot"] = await self.cdp.take_screenshot()
        except Exception:
            self.data["screenshot"] = None

        self.log("分析完成！", "SYS")
        self.update_status("分析完成")
        if self._data_cb:
            self._data_cb("complete", self.data)

    def _count_nodes(self, node: dict) -> int:
        count = 1
        for child in node.get("children", []):
            count += self._count_nodes(child)
        return count

    # ─────────────────── Export ───────────────────
    def export(self, output_dir: str = None):
        if output_dir is None:
            # Extract game ID from URL if possible
            game_id = "game"
            try:
                parts = self.game_url.split("/")
                for p in parts:
                    if p.isdigit() and len(p) > 4:
                        game_id = p
                        break
            except Exception:
                pass
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            output_dir = os.path.join(os.getcwd(), f"GameReverser_{game_id}_{timestamp}")

        self.log(f"导出到: {output_dir}", "SYS")
        exporter = Exporter(output_dir)

        # Engine info
        exporter.export_engine_info(self.data.get("engineInfo", {}))

        # Common data
        common = self.data.get("common", {})
        exporter.export_globals(common.get("globalVariables", []))
        exporter.export_storage(common.get("storage", {}))
        exporter.export_audio(common.get("audio", {}))
        exporter.export_webgl_state(common.get("webglState"))

        # Engine-specific
        eng = self.data.get("engineSpecific", {})
        if eng.get("sceneTree"):
            exporter.export_scene_tree(eng["sceneTree"])
        if eng.get("assets"):
            exporter.export_assets(eng["assets"])
        if eng.get("spineInstances"):
            exporter.export_spine(eng["spineInstances"])
        if eng.get("particleSystems"):
            exporter.export_particles(eng["particleSystems"])
        if eng.get("systemModules"):
            exporter.export_modules(eng["systemModules"])
        if eng.get("gameState"):
            exporter.export_game_state(eng["gameState"])

        # Scripts
        exporter.export_scripts(self.data.get("scripts", []))

        # Network
        if self.network_monitor:
            exporter.export_network(
                self.network_monitor.requests,
                {k: v for k, v in self.network_monitor.ws_connections.items()},
            )

        # Cookies
        if self.data.get("cookies"):
            exporter.save_json("storage/cookies.json", self.data["cookies"])

        # Screenshot
        if self.data.get("screenshot"):
            exporter.export_screenshot(self.data["screenshot"])

        # Stats
        net_summary = self.network_monitor.get_summary() if self.network_monitor else {}
        stats = {
            "engine": self.data.get("engineInfo", {}).get("engine", "unknown"),
            "engineVersion": self.data.get("engineInfo", {}).get("version"),
            "gameUrl": self.game_url,
            "exportTime": time.strftime("%Y-%m-%d %H:%M:%S"),
            "sceneNodeCount": self._count_nodes(eng["sceneTree"]) if eng.get("sceneTree") else 0,
            "assetCount": len(eng.get("assets", [])),
            "scriptCount": len(self.data.get("scripts", [])),
            "globalVariableCount": len(common.get("globalVariables", [])),
            "resourceUrlCount": len(common.get("resourceUrls", [])),
            "network": net_summary,
        }
        exporter.export_stats(stats)
        exporter.export_report({**stats, "data": "See individual files for details."})
        exporter.export_readme(
            f"{self.data.get('engineInfo', {}).get('engine', 'unknown')} {self.data.get('engineInfo', {}).get('version', '')}",
            self.game_url,
        )

        # Build and export cross-references
        xref_data = {**self.data}
        xref_data["networkRequests"] = self.network_monitor.requests if self.network_monitor else []
        exporter.build_cross_references(xref_data)
        exporter.export_cross_references()

        self.log(f"导出完成: {output_dir}", "SYS")
        self.update_status("导出完成")
        return output_dir

    async def disconnect(self):
        self.stop_monitoring()
        await self.cdp.disconnect()
        self.log("已断开连接", "SYS")
        self.update_status("已断开")
