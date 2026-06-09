"""GameReverser@zhaoyu18 — PyQt5 GUI Application."""
import sys
import os
import asyncio
import json
import threading
import time
from typing import Optional

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QTreeWidget, QTreeWidgetItem, QTextEdit, QSplitter, QPushButton,
    QLabel, QStatusBar, QTabWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QMessageBox, QFileDialog, QGroupBox, QProgressBar,
    QAction, QMenuBar, QMenu, QToolBar, QFrame, QScrollArea,
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject, QThread
from PyQt5.QtGui import QFont, QColor, QIcon, QPixmap, QImage

APP_NAME = "GameReverser@zhaoyu18"
APP_VERSION = "1.0.0"


class WorkerSignals(QObject):
    """Signals for async worker thread."""
    log = pyqtSignal(str)
    status = pyqtSignal(str)
    data = pyqtSignal(str, object)  # category, data
    error = pyqtSignal(str)
    finished = pyqtSignal()
    progress = pyqtSignal(int, int)  # current, total


class AsyncWorker(QThread):
    """Runs async analyzer operations in a background thread with shared loop."""

    # Shared event loop for all workers (keeps websocket connections alive)
    _shared_loop = None
    _loop_lock = threading.Lock()

    def __init__(self, coro_factory):
        super().__init__()
        self.coro_factory = coro_factory
        self.signals = WorkerSignals()

    @classmethod
    def get_loop(cls):
        with cls._loop_lock:
            if cls._shared_loop is None or cls._shared_loop.is_closed():
                cls._shared_loop = asyncio.new_event_loop()
            return cls._shared_loop

    def run(self):
        loop = self.get_loop()
        asyncio.set_event_loop(loop)
        try:
            loop.run_until_complete(self.coro_factory())
        except Exception as e:
            self.signals.error.emit(str(e))
        finally:
            self.signals.finished.emit()


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        self.setMinimumSize(1100, 750)
        self.resize(1280, 850)

        self.analyzer = None  # Created in worker thread
        self._worker: Optional[AsyncWorker] = None
        self._collected_data = {}
        self._monitoring = False
        self._port = 9222
        self._chrome_path = None

        self._init_ui()
        self._apply_style()

    def _init_ui(self):
        # Menu bar
        menubar = self.menuBar()
        file_menu = menubar.addMenu("文件(&F)")
        file_menu.addAction("导出全部(&E)", self._on_export)
        file_menu.addSeparator()
        file_menu.addAction("退出(&Q)", self.close)

        help_menu = menubar.addMenu("帮助(&H)")
        help_menu.addAction("关于(&A)", self._show_about)

        # Toolbar
        toolbar = QToolBar("主工具栏")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        self.btn_launch = QPushButton("🔗 启动Chrome")
        self.btn_launch.clicked.connect(self._on_launch_chrome)
        toolbar.addWidget(self.btn_launch)

        self.btn_connect = QPushButton("📡 连接页面")
        self.btn_connect.clicked.connect(self._on_connect)
        self.btn_connect.setEnabled(True)
        toolbar.addWidget(self.btn_connect)

        self.btn_analyze = QPushButton("🔍 开始分析")
        self.btn_analyze.clicked.connect(self._on_analyze)
        self.btn_analyze.setEnabled(False)
        toolbar.addWidget(self.btn_analyze)

        self.btn_monitor = QPushButton("▶ 开始监听")
        self.btn_monitor.clicked.connect(self._on_toggle_monitor)
        self.btn_monitor.setEnabled(False)
        toolbar.addWidget(self.btn_monitor)

        self.btn_export = QPushButton("📁 导出全部")
        self.btn_export.clicked.connect(self._on_export)
        self.btn_export.setEnabled(False)
        toolbar.addWidget(self.btn_export)

        # Central widget
        central = QWidget()
        self.setCentralWidget(central)
        layout = QHBoxLayout(central)
        layout.setContentsMargins(4, 4, 4, 4)

        splitter = QSplitter(Qt.Horizontal)
        layout.addWidget(splitter)

        # Left panel — Category tree
        left_panel = QWidget()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(0, 0, 0, 0)

        left_label = QLabel("📂 分类导航")
        left_label.setFont(QFont("", 11, QFont.Bold))
        left_layout.addWidget(left_label)

        self.category_tree = QTreeWidget()
        self.category_tree.setHeaderHidden(True)
        self.category_tree.setMinimumWidth(220)
        self.category_tree.currentItemChanged.connect(self._on_category_changed)
        left_layout.addWidget(self.category_tree)

        self._init_category_tree()

        splitter.addWidget(left_panel)

        # Right panel — Content area
        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)

        # Content tabs
        self.content_tabs = QTabWidget()
        right_layout.addWidget(self.content_tabs, stretch=3)

        # Data viewer (JSON tree / table)
        self.data_viewer = QTreeWidget()
        self.data_viewer.setHeaderLabels(["属性", "值", "类型"])
        self.data_viewer.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.data_viewer.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.content_tabs.addTab(self.data_viewer, "📋 数据查看")

        # Table viewer (for lists)
        self.table_viewer = QTableWidget()
        self.table_viewer.setAlternatingRowColors(True)
        self.content_tabs.addTab(self.table_viewer, "📊 表格视图")

        # Log panel
        log_group = QGroupBox("📝 日志")
        log_layout = QVBoxLayout(log_group)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(200)
        self.log_text.setFont(QFont("Consolas", 9))
        log_layout.addWidget(self.log_text)
        right_layout.addWidget(log_group, stretch=1)

        splitter.addWidget(right_panel)
        splitter.setSizes([250, 1000])

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_label = QLabel("● 就绪")
        self.status_bar.addWidget(self.status_label)
        self.stats_label = QLabel("")
        self.status_bar.addPermanentWidget(self.stats_label)

    def _init_category_tree(self):
        tree = self.category_tree
        tree.clear()

        self.cat_engine = QTreeWidgetItem(tree, ["🔧 引擎信息"])
        self.cat_engine_version = QTreeWidgetItem(self.cat_engine, ["版本"])
        self.cat_engine_render = QTreeWidgetItem(self.cat_engine, ["渲染"])
        self.cat_engine_canvas = QTreeWidgetItem(self.cat_engine, ["画布"])

        self.cat_scene = QTreeWidgetItem(tree, ["🌳 场景树"])
        self.cat_scene_nodes = QTreeWidgetItem(self.cat_scene, ["节点 (0)"])
        self.cat_scene_components = QTreeWidgetItem(self.cat_scene, ["组件 (0)"])
        self.cat_scene_state = QTreeWidgetItem(self.cat_scene, ["游戏状态"])

        self.cat_resources = QTreeWidgetItem(tree, ["📦 资源"])
        self.cat_res_images = QTreeWidgetItem(self.cat_resources, ["🖼 图片 (0)"])
        self.cat_res_audio = QTreeWidgetItem(self.cat_resources, ["🔊 音频 (0)"])
        self.cat_res_spine = QTreeWidgetItem(self.cat_resources, ["💀 Spine (0)"])
        self.cat_res_configs = QTreeWidgetItem(self.cat_resources, ["📄 配置 (0)"])
        self.cat_res_scripts = QTreeWidgetItem(self.cat_resources, ["📜 脚本 (0)"])
        self.cat_res_other = QTreeWidgetItem(self.cat_resources, ["📎 其他 (0)"])

        self.cat_network = QTreeWidgetItem(tree, ["🌐 网络抓包"])
        self.cat_net_spin = QTreeWidgetItem(self.cat_network, ["🎰 Spin (0)"])
        self.cat_net_api = QTreeWidgetItem(self.cat_network, ["📡 API (0)"])
        self.cat_net_ws = QTreeWidgetItem(self.cat_network, ["🔌 WebSocket (0)"])

        self.cat_audio = QTreeWidgetItem(tree, ["🎵 音频系统"])
        self.cat_audio_playing = QTreeWidgetItem(self.cat_audio, ["播放中 (0)"])
        self.cat_audio_timeline = QTreeWidgetItem(self.cat_audio, ["时间线"])

        self.cat_globals = QTreeWidgetItem(tree, ["🔬 全局变量"])
        self.cat_globals_game = QTreeWidgetItem(self.cat_globals, ["游戏 (0)"])
        self.cat_globals_framework = QTreeWidgetItem(self.cat_globals, ["框架 (0)"])
        self.cat_globals_other = QTreeWidgetItem(self.cat_globals, ["其他 (0)"])

        self.cat_render = QTreeWidgetItem(tree, ["🎨 渲染状态"])
        self.cat_render_webgl = QTreeWidgetItem(self.cat_render, ["WebGL"])
        self.cat_render_shaders = QTreeWidgetItem(self.cat_render, ["着色器 (0)"])
        self.cat_render_screenshot = QTreeWidgetItem(self.cat_render, ["截图"])

        self.cat_modules = QTreeWidgetItem(tree, ["📦 模块系统"])

        self.cat_storage = QTreeWidgetItem(tree, ["💾 存储"])

        tree.expandAll()

    def _apply_style(self):
        self.setStyleSheet("""
            QMainWindow { background: #1e1e2e; color: #cdd6f4; }
            QTreeWidget { background: #181825; color: #cdd6f4; border: 1px solid #313244; font-size: 13px; }
            QTreeWidget::item:selected { background: #45475a; }
            QTreeWidget::item:hover { background: #313244; }
            QTextEdit { background: #11111b; color: #a6e3a1; border: 1px solid #313244; }
            QTableWidget { background: #181825; color: #cdd6f4; border: 1px solid #313244; gridline-color: #313244; }
            QTableWidget::item:selected { background: #45475a; }
            QHeaderView::section { background: #313244; color: #cdd6f4; padding: 4px; border: 1px solid #45475a; }
            QPushButton { background: #313244; color: #cdd6f4; border: 1px solid #45475a; padding: 6px 14px; border-radius: 4px; font-size: 12px; }
            QPushButton:hover { background: #45475a; }
            QPushButton:pressed { background: #585b70; }
            QPushButton:disabled { background: #1e1e2e; color: #585b70; }
            QGroupBox { color: #cdd6f4; border: 1px solid #313244; border-radius: 4px; margin-top: 8px; padding-top: 16px; }
            QGroupBox::title { subcontrol-origin: margin; left: 8px; padding: 0 4px; }
            QLabel { color: #cdd6f4; }
            QStatusBar { background: #181825; color: #a6adc8; }
            QMenuBar { background: #181825; color: #cdd6f4; }
            QMenuBar::item:selected { background: #313244; }
            QMenu { background: #1e1e2e; color: #cdd6f4; border: 1px solid #313244; }
            QMenu::item:selected { background: #45475a; }
            QToolBar { background: #181825; border-bottom: 1px solid #313244; spacing: 4px; padding: 4px; }
            QTabWidget::pane { background: #1e1e2e; border: 1px solid #313244; }
            QTabBar::tab { background: #181825; color: #a6adc8; padding: 6px 12px; border: 1px solid #313244; }
            QTabBar::tab:selected { background: #313244; color: #cdd6f4; }
            QSplitter::handle { background: #313244; width: 2px; }
        """)

    # ─────────────────── Category Navigation ───────────────────
    def _on_category_changed(self, current, previous):
        if not current:
            return
        self._show_category_data(current)

    def _show_category_data(self, item):
        """Display data for the selected category in the content panel."""
        self.data_viewer.clear()
        data = self._collected_data

        if item == self.cat_engine or item == self.cat_engine_version:
            self._show_dict_in_tree(data.get("engineInfo", {}), "引擎信息")
        elif item == self.cat_engine_render:
            ei = data.get("engineInfo", {})
            render_data = {k: v for k, v in ei.get("extras", {}).items() if "render" in k.lower() or "gl" in k.lower() or "gpu" in k.lower()}
            render_data["renderType"] = ei.get("extras", {}).get("renderType", "")
            self._show_dict_in_tree(render_data, "渲染信息")
        elif item == self.cat_engine_canvas:
            ei = data.get("engineInfo", {}).get("extras", {})
            canvas_data = {k: v for k, v in ei.items() if "canvas" in k.lower() or "frame" in k.lower() or "width" in k.lower() or "height" in k.lower()}
            self._show_dict_in_tree(canvas_data, "画布信息")
        elif item == self.cat_scene or item == self.cat_scene_nodes:
            tree = data.get("engineSpecific", {}).get("sceneTree")
            if tree:
                self._show_scene_tree(tree)
        elif item == self.cat_scene_components:
            tree = data.get("engineSpecific", {}).get("sceneTree")
            if tree:
                self._show_all_components(tree)
        elif item == self.cat_scene_state:
            state = data.get("engineSpecific", {}).get("gameState")
            if state:
                self._show_dict_in_tree(state, "游戏状态")
        elif item == self.cat_resources or item == self.cat_res_images:
            assets = data.get("engineSpecific", {}).get("assets", [])
            imgs = [a for a in assets if a.get("type") in ("SpriteFrame", "Texture2D", "SpriteAtlas")]
            self._show_list_in_table(imgs, ["uuid", "name", "type", "nativeUrl"])
        elif item == self.cat_res_audio:
            assets = data.get("engineSpecific", {}).get("assets", [])
            auds = [a for a in assets if a.get("type") == "AudioClip"]
            self._show_list_in_table(auds, ["uuid", "name", "type", "duration", "nativeUrl"])
        elif item == self.cat_res_spine:
            spine = data.get("engineSpecific", {}).get("spineInstances", [])
            self._show_list_in_table(spine, ["nodePath", "currentAnimation", "timeScale", "skeletonDataName"])
        elif item == self.cat_res_configs:
            assets = data.get("engineSpecific", {}).get("assets", [])
            cfgs = [a for a in assets if "Json" in a.get("type", "")]
            self._show_list_in_table(cfgs, ["uuid", "name", "type", "jsonKeys"])
        elif item == self.cat_res_scripts:
            scripts = data.get("scripts", [])
            self._show_list_in_table(scripts, ["scriptId", "url", "sourceLength", "hash"])
        elif item == self.cat_network:
            reqs = data.get("network_requests", [])
            self._show_list_in_table(reqs, ["id", "method", "url", "responseStatus", "category", "responseSize"])
        elif item == self.cat_net_spin:
            reqs = [r for r in data.get("network_requests", []) if r.get("category") == "spin"]
            self._show_list_in_table(reqs, ["id", "method", "url", "responseStatus", "responseSize"])
        elif item == self.cat_net_api:
            reqs = [r for r in data.get("network_requests", []) if r.get("category") not in ("image", "script", "style", "font", "spin", "")]
            self._show_list_in_table(reqs, ["id", "method", "url", "responseStatus", "category"])
        elif item == self.cat_net_ws:
            ws = data.get("network_ws", {})
            self._show_dict_in_tree(ws, "WebSocket")
        elif item == self.cat_audio or item == self.cat_audio_playing:
            audio = data.get("common", {}).get("audio", {})
            self._show_dict_in_tree(audio, "音频系统")
        elif item == self.cat_globals or item == self.cat_globals_game:
            gvars = data.get("common", {}).get("globalVariables", [])
            game_vars = [g for g in gvars if g.get("category") in ("game_instance", "game_config", "game_state", "game_object")]
            self._show_list_in_table(game_vars, ["name", "type", "category", "constructorName", "preview"])
        elif item == self.cat_globals_framework:
            gvars = data.get("common", {}).get("globalVariables", [])
            fw_vars = [g for g in gvars if g.get("category") in ("framework", "module_system")]
            self._show_list_in_table(fw_vars, ["name", "type", "category", "constructorName", "preview"])
        elif item == self.cat_globals_other:
            gvars = data.get("common", {}).get("globalVariables", [])
            other = [g for g in gvars if g.get("category") not in ("game_instance", "game_config", "game_state", "game_object", "framework", "module_system")]
            self._show_list_in_table(other, ["name", "type", "category", "preview"])
        elif item == self.cat_render or item == self.cat_render_webgl:
            webgl = data.get("common", {}).get("webglState")
            if webgl:
                self._show_dict_in_tree(webgl, "WebGL 渲染状态")
        elif item == self.cat_modules:
            modules = data.get("engineSpecific", {}).get("systemModules", [])
            self._show_list_in_table(modules, ["key", "exportCount", "exports"])
        elif item == self.cat_storage:
            storage = data.get("common", {}).get("storage", {})
            self._show_dict_in_tree(storage, "浏览器存储")
        elif item == self.cat_render_screenshot:
            # TODO: show screenshot as image
            self._add_log("[INFO] 截图将在导出时保存为PNG文件")

    # ─────────────────── Data Display Helpers ───────────────────
    def _show_dict_in_tree(self, data: dict, root_name: str = "root"):
        self.data_viewer.clear()
        self.content_tabs.setCurrentIndex(0)
        root = QTreeWidgetItem(self.data_viewer, [root_name, "", "dict"])
        self._populate_tree_item(root, data)
        root.setExpanded(True)

    def _populate_tree_item(self, parent: QTreeWidgetItem, data):
        if isinstance(data, dict):
            for k, v in data.items():
                child = QTreeWidgetItem(parent, [str(k), "", type(v).__name__])
                if isinstance(v, (dict, list)):
                    self._populate_tree_item(child, v)
                    child.setText(1, f"({len(v)} items)" if isinstance(v, list) else f"({len(v)} keys)")
                else:
                    child.setText(1, str(v)[:500])
        elif isinstance(data, list):
            for i, item in enumerate(data[:500]):
                child = QTreeWidgetItem(parent, [f"[{i}]", "", type(item).__name__])
                if isinstance(item, (dict, list)):
                    self._populate_tree_item(child, item)
                else:
                    child.setText(1, str(item)[:500])

    def _show_scene_tree(self, node: dict, parent_item: QTreeWidgetItem = None):
        self.data_viewer.clear()
        self.content_tabs.setCurrentIndex(0)

        def add_node(n, parent):
            name = n.get("name", "?")
            comp_count = len(n.get("components", []))
            child_count = n.get("childCount", 0)
            label = f"{name} [{comp_count}c, {child_count}ch]"
            item = QTreeWidgetItem(parent, [label, n.get("id", ""), "Node"])
            # Add components as children
            for c in n.get("components", []):
                cn = c.get("className", "?")
                ci = QTreeWidgetItem(item, [f"📎 {cn}", c.get("id", ""), "Component"])
                for pk, pv in c.get("properties", {}).items():
                    val_str = str(pv.get("value", ""))[:200] if isinstance(pv, dict) else str(pv)[:200]
                    ptype = pv.get("type", "?") if isinstance(pv, dict) else type(pv).__name__
                    QTreeWidgetItem(ci, [pk, val_str, ptype])
                if c.get("methods"):
                    mi = QTreeWidgetItem(ci, ["methods", f"({len(c['methods'])})", "list"])
                    for m in c["methods"]:
                        QTreeWidgetItem(mi, [m["name"], f"params:{m.get('params', 0)}", "Function"])
            # Recurse children
            for ch in n.get("children", []):
                add_node(ch, item)
            return item

        root = add_node(node, self.data_viewer)
        root.setExpanded(True)
        # Expand first 3 levels
        for i in range(root.childCount()):
            child = root.child(i)
            child.setExpanded(True)
            for j in range(child.childCount()):
                child.child(j).setExpanded(True)

    def _show_all_components(self, tree_node: dict):
        """Flatten scene tree and show all components in table."""
        components = []

        def collect(n, path=""):
            p = path + "/" + n.get("name", "") if path else n.get("name", "")
            for c in n.get("components", []):
                c["_nodePath"] = p
                components.append(c)
            for ch in n.get("children", []):
                collect(ch, p)

        collect(tree_node)
        self._show_list_in_table(
            components,
            ["_nodePath", "className", "enabled", "id"],
        )

    def _show_list_in_table(self, items: list, columns: list):
        self.content_tabs.setCurrentIndex(1)
        self.table_viewer.clear()
        self.table_viewer.setRowCount(len(items))
        self.table_viewer.setColumnCount(len(columns))
        self.table_viewer.setHorizontalHeaderLabels(columns)

        for row, item in enumerate(items):
            for col, key in enumerate(columns):
                val = item.get(key, "") if isinstance(item, dict) else ""
                text = str(val)[:300] if val is not None else ""
                self.table_viewer.setItem(row, col, QTableWidgetItem(text))

        self.table_viewer.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        if columns:
            self.table_viewer.horizontalHeader().setSectionResizeMode(len(columns) - 1, QHeaderView.Stretch)

    # ─────────────────── Update Category Counts ───────────────────
    def _update_category_counts(self):
        data = self._collected_data
        eng = data.get("engineSpecific", {})
        common = data.get("common", {})

        # Scene
        tree = eng.get("sceneTree")
        if tree:
            nc = self._count_tree_nodes(tree)
            self.cat_scene_nodes.setText(0, f"节点 ({nc})")
            cc_count = self._count_tree_components(tree)
            self.cat_scene_components.setText(0, f"组件 ({cc_count})")

        # Assets
        assets = eng.get("assets", [])
        imgs = len([a for a in assets if a.get("type") in ("SpriteFrame", "Texture2D", "SpriteAtlas")])
        auds = len([a for a in assets if a.get("type") == "AudioClip"])
        spines = len([a for a in assets if a.get("type") == "SkeletonData"]) + len(eng.get("spineInstances", []))
        cfgs = len([a for a in assets if a.get("type") in ("JsonAsset", "Prefab")])
        scripts = len(data.get("scripts", []))
        others = len(assets) - imgs - auds - cfgs

        self.cat_res_images.setText(0, f"🖼 图片 ({imgs})")
        self.cat_res_audio.setText(0, f"🔊 音频 ({auds})")
        self.cat_res_spine.setText(0, f"💀 Spine ({spines})")
        self.cat_res_configs.setText(0, f"📄 配置 ({cfgs})")
        self.cat_res_scripts.setText(0, f"📜 脚本 ({scripts})")
        self.cat_res_other.setText(0, f"📎 其他 ({others})")

        # Network
        reqs = data.get("network_requests", [])
        spins = len([r for r in reqs if r.get("category") == "spin"])
        apis = len([r for r in reqs if r.get("category") not in ("image", "script", "style", "font", "spin", "")])
        ws_count = len(data.get("network_ws", {}))
        self.cat_net_spin.setText(0, f"🎰 Spin ({spins})")
        self.cat_net_api.setText(0, f"📡 API ({apis})")
        self.cat_net_ws.setText(0, f"🔌 WebSocket ({ws_count})")

        # Globals
        gvars = common.get("globalVariables", [])
        game_g = len([g for g in gvars if g.get("category") in ("game_instance", "game_config", "game_state", "game_object")])
        fw_g = len([g for g in gvars if g.get("category") in ("framework", "module_system")])
        other_g = len(gvars) - game_g - fw_g
        self.cat_globals_game.setText(0, f"游戏 ({game_g})")
        self.cat_globals_framework.setText(0, f"框架 ({fw_g})")
        self.cat_globals_other.setText(0, f"其他 ({other_g})")

        # Modules
        modules = eng.get("systemModules", [])
        self.cat_modules.setText(0, f"📦 模块系统 ({len(modules)})")

        # Stats label
        self.stats_label.setText(
            f"资源 {len(assets)} | 脚本 {scripts} | 请求 {len(reqs)} | Spin {spins}"
        )

    def _count_tree_nodes(self, node):
        c = 1
        for ch in node.get("children", []):
            c += self._count_tree_nodes(ch)
        return c

    def _count_tree_components(self, node):
        c = len(node.get("components", []))
        for ch in node.get("children", []):
            c += self._count_tree_components(ch)
        return c

    # ─────────────────── Actions ───────────────────
    def _on_launch_chrome(self):
        self._add_log("[SYS] 正在启动 Chrome...")
        from src.core.chrome_launcher import launch_chrome, find_chrome
        try:
            chrome_path = find_chrome()
            if not chrome_path:
                QMessageBox.critical(self, "错误", "未找到 Chrome 浏览器！\n请安装 Google Chrome。")
                return
            proc, port = launch_chrome(chrome_path, self._port)
            self._port = port
            self._add_log(f"[SYS] Chrome 已启动 (端口 {port})")
            self._add_log("[SYS] 请在 Chrome 中打开游戏链接，然后点击 '连接页面'")
            self.btn_connect.setEnabled(True)
            self.status_label.setText(f"Chrome 已启动 (:{port})")
        except Exception as e:
            self._add_log(f"[ERR] 启动失败: {e}")
            QMessageBox.critical(self, "错误", f"Chrome 启动失败: {e}")

    def _on_connect(self):
        self._add_log("[SYS] 正在连接...")
        # Auto-detect CDP port
        from src.core.cdp_client import CDPClient
        detect_ports = [self._port, 9222, 9223, 9224, 29229]
        found_port = None
        for p in detect_ports:
            try:
                tabs = CDPClient.list_tabs(p)
                if tabs:
                    found_port = p
                    break
            except Exception:
                continue
        if not found_port:
            self._add_log("[ERR] 未找到 Chrome 调试端口！请先启动 Chrome 或手动启动: chrome --remote-debugging-port=9222")
            QMessageBox.critical(self, "错误", "未找到 Chrome 调试端口！\n请先点击'启动Chrome'或手动启动带调试端口的Chrome。")
            return
        self._port = found_port
        self._add_log(f"[SYS] 找到 Chrome 调试端口: {found_port}")

        def work():
            from src.core.analyzer import GameAnalyzer
            self._analyzer_instance = GameAnalyzer()
            self._analyzer_instance.set_callbacks(
                log_cb=lambda msg: self._worker.signals.log.emit(msg),
                status_cb=lambda s: self._worker.signals.status.emit(s),
                data_cb=lambda cat, d: self._worker.signals.data.emit(cat, d),
            )

            async def do_connect():
                await self._analyzer_instance.connect(self._port)
                await self._analyzer_instance.start_monitoring()

            return do_connect()

        self._run_async(work, on_finished=self._on_connected)

    def _on_connected(self):
        self.btn_analyze.setEnabled(True)
        self.btn_monitor.setEnabled(True)
        self.btn_monitor.setText("⏹ 停止监听")
        self._monitoring = True

    def _on_analyze(self):
        self._add_log("[SYS] 开始完整分析...")
        self.btn_analyze.setEnabled(False)

        async def do_analyze():
            await self._analyzer_instance.run_full_analysis()

        self._run_async(lambda: do_analyze(), on_finished=self._on_analysis_complete)

    def _on_analysis_complete(self):
        self.btn_analyze.setEnabled(True)
        self.btn_export.setEnabled(True)
        # Collect data from analyzer
        a = self._analyzer_instance
        self._collected_data = {
            "engineInfo": a.data.get("engineInfo", {}),
            "common": a.data.get("common", {}),
            "engineSpecific": a.data.get("engineSpecific", {}),
            "scripts": a.data.get("scripts", []),
            "cookies": a.data.get("cookies", []),
            "network_requests": a.network_monitor.requests if a.network_monitor else [],
            "network_ws": {k: v for k, v in (a.network_monitor.ws_connections.items() if a.network_monitor else {})},
        }
        self._update_category_counts()
        # Auto-select engine info
        self.category_tree.setCurrentItem(self.cat_engine)

    def _on_toggle_monitor(self):
        if not hasattr(self, '_analyzer_instance') or not self._analyzer_instance:
            return
        if self._monitoring:
            self._monitoring = False
            self.btn_monitor.setText("▶ 开始监听")
            self._add_log("[SYS] 监听已停止")
        else:
            self._monitoring = True
            self.btn_monitor.setText("⏹ 停止监听")
            self._add_log("[SYS] 监听已恢复")

    def _on_export(self):
        if not self._collected_data:
            QMessageBox.information(self, "提示", "还没有分析数据，请先连接并分析游戏")
            return
        dir_path = QFileDialog.getExistingDirectory(self, "选择导出目录")
        if not dir_path:
            return
        try:
            output = self._analyzer_instance.export(dir_path)
            self._add_log(f"[SYS] 导出完成: {output}")
            QMessageBox.information(self, "导出完成", f"数据已导出到:\n{output}")
        except Exception as e:
            self._add_log(f"[ERR] 导出失败: {e}")
            QMessageBox.critical(self, "导出错误", str(e))

    def _show_about(self):
        QMessageBox.about(
            self,
            f"关于 {APP_NAME}",
            f"{APP_NAME} v{APP_VERSION}\n\n"
            "H5 游戏通用逆向工具\n"
            "支持引擎: Cocos Creator 2.x/3.x, Pixi.js, Phaser, Egret, LayaAir, Three.js, Unity WebGL\n\n"
            "功能: 引擎检测 / 场景树提取 / 资源导出 / 网络抓包 / 深层解包",
        )

    # ─────────────────── Async Worker ───────────────────
    def _run_async(self, coro_factory, on_finished=None):
        self._worker = AsyncWorker(coro_factory)
        self._worker.signals.log.connect(self._add_log)
        self._worker.signals.status.connect(lambda s: self.status_label.setText(s))
        self._worker.signals.error.connect(lambda e: self._add_log(f"[ERR] {e}"))
        if on_finished:
            self._worker.signals.finished.connect(on_finished)
        self._worker.start()

    # ─────────────────── Logging ───────────────────
    def _add_log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        colored = msg
        if "[ERR]" in msg:
            colored = f'<span style="color: #f38ba8;">{ts} {msg}</span>'
        elif "[NET]" in msg:
            colored = f'<span style="color: #89b4fa;">{ts} {msg}</span>'
        elif "[WS]" in msg:
            colored = f'<span style="color: #a6e3a1;">{ts} {msg}</span>'
        elif "[ENGINE]" in msg:
            colored = f'<span style="color: #fab387;">{ts} {msg}</span>'
        elif "[SYS]" in msg:
            colored = f'<span style="color: #cba6f7;">{ts} {msg}</span>'
        else:
            colored = f'<span style="color: #cdd6f4;">{ts} {msg}</span>'
        self.log_text.append(colored)

    # ─────────────────── Cleanup ───────────────────
    def closeEvent(self, event):
        if hasattr(self, '_analyzer_instance') and self._analyzer_instance:
            try:
                loop = asyncio.new_event_loop()
                loop.run_until_complete(self._analyzer_instance.disconnect())
                loop.close()
            except Exception:
                pass
        event.accept()


def run_app():
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
