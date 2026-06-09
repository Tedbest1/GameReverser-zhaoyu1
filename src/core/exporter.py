"""Export all collected data to structured output directory."""
import os
import json
import base64
import time
from typing import Dict, Any, Optional


class Exporter:
    """Writes all analysis data to output directory with cross-references."""

    def __init__(self, output_dir: str):
        self.output_dir = output_dir
        self.cross_refs: Dict[str, Dict] = {}
        self._ensure_dirs()

    def _ensure_dirs(self):
        dirs = [
            "", "engine", "scene", "globals", "render", "render/shaders",
            "render/screenshots", "audio", "network", "storage", "scripts",
            "workers", "assets", "assets/images", "assets/images/standalone",
            "assets/images/atlas", "assets/audio", "assets/audio/original",
            "assets/spine", "assets/dragonbones", "assets/fonts",
            "assets/configs", "assets/configs/raw", "assets/configs/parsed",
            "assets/scripts", "assets/shaders", "assets/video", "assets/other",
        ]
        for d in dirs:
            os.makedirs(os.path.join(self.output_dir, d), exist_ok=True)

    def save_json(self, relative_path: str, data: Any, compact: bool = False):
        path = os.path.join(self.output_dir, relative_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            if compact:
                json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
            else:
                json.dump(data, f, ensure_ascii=False, indent=2)

    def save_binary(self, relative_path: str, data: bytes):
        path = os.path.join(self.output_dir, relative_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)

    def save_text(self, relative_path: str, text: str):
        path = os.path.join(self.output_dir, relative_path)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)

    def save_base64_image(self, relative_path: str, b64data: str):
        raw = base64.b64decode(b64data)
        self.save_binary(relative_path, raw)

    def export_engine_info(self, engine_data: dict):
        self.save_json("engine/engine_info.json", engine_data)

    def export_scene_tree(self, scene_data):
        self.save_json("scene/scene_tree.json", scene_data)

    def export_components(self, components: list):
        self.save_json("scene/components.json", components)

    def export_assets(self, assets: list):
        self.save_json("scene/assets.json", assets)

    def export_globals(self, globals_data: list):
        self.save_json("globals/global_variables.json", globals_data)

    def export_storage(self, storage_data: dict):
        self.save_json("storage/browser_storage.json", storage_data)

    def export_audio(self, audio_data: dict):
        self.save_json("audio/audio_state.json", audio_data)

    def export_webgl_state(self, webgl_data):
        self.save_json("render/render_state.json", webgl_data)

    def export_network(self, requests: list, ws_connections: dict):
        self.save_json("network/all_requests.json", [
            {k: v for k, v in r.items() if k != "responseBody"} for r in requests
        ])
        # Save individual spin requests
        spin_idx = 0
        for r in requests:
            if r.get("category") == "spin":
                spin_idx += 1
                self.save_json(f"network/spin_{spin_idx:03d}.json", r)
                # Save binary data
                if r.get("requestBody"):
                    try:
                        raw = base64.b64decode(r["requestBody"])
                        self.save_binary(f"network/spin_{spin_idx:03d}_req.bin", raw)
                    except Exception:
                        self.save_text(f"network/spin_{spin_idx:03d}_req.txt", str(r["requestBody"]))
                if r.get("responseBody"):
                    try:
                        raw = base64.b64decode(r["responseBody"])
                        self.save_binary(f"network/spin_{spin_idx:03d}_resp.bin", raw)
                    except Exception:
                        self.save_text(f"network/spin_{spin_idx:03d}_resp.txt", str(r["responseBody"]))
        # Save WebSocket data
        if ws_connections:
            self.save_json("network/websocket_frames.json", ws_connections)

    def export_scripts(self, scripts: list):
        self.save_json("scripts/script_index.json", [
            {k: v for k, v in s.items() if k != "source"} for s in scripts
        ])
        for s in scripts:
            if s.get("source"):
                fname = s.get("url", "").split("/")[-1] or f"script_{s.get('scriptId', 'unknown')}.js"
                # Sanitize filename
                fname = "".join(c for c in fname if c.isalnum() or c in "._-")
                if not fname.endswith(".js"):
                    fname += ".js"
                self.save_text(f"scripts/{fname}", s["source"])

    def export_spine(self, spine_data: list):
        self.save_json("scene/spine_instances.json", spine_data)

    def export_particles(self, particle_data: list):
        self.save_json("scene/particles.json", particle_data)

    def export_modules(self, modules: list):
        self.save_json("scene/system_modules.json", modules)

    def export_game_state(self, state_data):
        self.save_json("scene/game_state.json", state_data)

    def export_screenshot(self, b64data: str, name: str = "snapshot_001"):
        self.save_base64_image(f"render/screenshots/{name}.png", b64data)

    def build_cross_references(self, data: dict):
        """Build unified cross-reference index from all extracted data."""
        refs = {}
        eng = data.get("engineSpecific", {})

        # Scene nodes → assets
        tree = eng.get("sceneTree") or eng.get("displayTree") or eng.get("sceneGraph")
        if tree:
            self._xref_tree(tree, refs)

        # Assets → files
        for a in eng.get("assets", []):
            aid = f"asset_{a.get('uuid', '')[:8]}"
            refs[aid] = {
                "type": "asset",
                "name": a.get("name", ""),
                "assetType": a.get("type", ""),
                "file": a.get("nativeUrl", ""),
                "referencedBy": [],
            }

        # Scripts
        for s in data.get("scripts", []):
            sid = f"script_{s.get('scriptId', '')}"
            refs[sid] = {
                "type": "script",
                "url": s.get("url", ""),
                "file": f"scripts/{s.get('url', '').split('/')[-1] or sid}.js",
                "size": s.get("sourceLength", 0),
            }

        # Network requests
        for i, r in enumerate(data.get("networkRequests", [])):
            rid = f"req_{r.get('category', 'other')}_{i:03d}"
            refs[rid] = {
                "type": "network_request",
                "category": r.get("category", ""),
                "url": r.get("url", ""),
                "method": r.get("method", ""),
                "status": r.get("responseStatus"),
            }

        # Spine instances → assets
        for s in eng.get("spineInstances", []):
            sid = f"spine_{s.get('nodePath', '').replace('/', '_')}"
            refs[sid] = {
                "type": "spine_instance",
                "path": s.get("nodePath", ""),
                "animation": s.get("currentAnimation", ""),
                "skins": s.get("skins", []),
            }

        self.cross_refs = refs

    def _xref_tree(self, node, refs, parent_id=None):
        nid = node.get("id", f"node_{id(node)}")
        refs[nid] = {
            "type": "scene_node",
            "name": node.get("name", ""),
            "parentId": parent_id,
            "componentCount": len(node.get("components", [])),
            "childCount": len(node.get("children", [])),
        }
        for ch in node.get("children", []):
            self._xref_tree(ch, refs, nid)

    def export_cross_references(self):
        self.save_json("cross_references.json", self.cross_refs)

    def export_report(self, report: dict):
        self.save_json("report.json", report)

    def export_stats(self, stats: dict):
        self.save_json("stats.json", stats)

    def export_readme(self, engine_name: str, game_url: str):
        text = f"""GameReverser@zhaoyu18 — 逆向分析报告
========================================

游戏 URL: {game_url}
引擎: {engine_name}
导出时间: {time.strftime('%Y-%m-%d %H:%M:%S')}

目录结构:
  engine/       — 引擎与渲染信息
  scene/        — 场景树、组件、状态机
  globals/      — 全局变量扫描
  render/       — WebGL渲染状态、着色器、截图
  audio/        — 音频系统状态
  network/      — 网络抓包（HTTP + WebSocket）
  storage/      — Cookie / LocalStorage
  scripts/      — JS脚本源码
  assets/       — 所有资源文件
  cross_references.json — 文件关联索引
  report.json   — 完整汇总报告
  stats.json    — 统计摘要
"""
        self.save_text("README.txt", text)
