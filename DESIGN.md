# H5 游戏通用逆向工具 — 完整设计文档 v3

## 〇、工具概述

**名称**: GameReverser  
**用途**: 对任意 H5 游戏页面进行自动化逆向分析，提取完整技术架构、运行参数、资源文件、网络通信数据  
**运行方式**: Windows .exe，双击运行，自动启动 Chrome → 用户打开游戏 → 实时监听并分类 → 按回车导出完整报告  
**输出**: 结构化 JSON 报告 + 所有资源文件下载到本地，文件名全部关联可追溯  

---

## 一、启动与浏览器连接（方案 B）

### 1.1 自动查找 Chrome 安装路径

按优先级扫描：
```
Windows:
  1. HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe
  2. %ProgramFiles%\Google\Chrome\Application\chrome.exe
  3. %ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe  
  4. %LocalAppData%\Google\Chrome\Application\chrome.exe
  5. 用户自定义路径（--chrome-path 参数）

Mac:
  1. /Applications/Google Chrome.app/Contents/MacOS/Google Chrome
  2. ~/Applications/Google Chrome.app/Contents/MacOS/Google Chrome
```

找不到时提示用户手动指定路径。

### 1.2 启动 Chrome 实例

```
chrome.exe --remote-debugging-port=9222 
           --user-data-dir=<临时目录>     # 隔离profile，不影响用户正常Chrome
           --no-first-run
           --disable-default-apps
           --window-size=430,932          # 手机竖屏比例（适配移动端游戏）
```

- 如果 9222 端口被占用，自动尝试 9223-9230
- 启动后自动打开空白标签页
- 控制台提示：`Chrome 已启动，请在浏览器中打开游戏链接，然后回来按回车开始分析...`

### 1.3 CDP 连接

- 通过 `http://localhost:9222/json` 获取所有标签页
- 用户按回车后，扫描所有标签页，过滤掉 `chrome://`、`about:blank` 等
- 如果只有一个有效页面，直接连接
- 如果有多个，列出让用户选择
- 通过 WebSocket 建立 CDP 连接，启用以下域：
  - `Network` — 网络抓包
  - `Runtime` — JS 执行
  - `Debugger` — 脚本源码获取
  - `Page` — 页面截图
  - `DOM` — DOM 树访问
  - `Audits` — 性能审计

### 1.4 实时监听模式

连接成功后进入**持续监听模式**：
- 后台持续记录所有网络请求/响应
- 后台持续记录新加载的资源
- 后台持续记录 WebSocket 帧
- 控制台实时显示事件日志：
```
[13:01:05] [NET] POST /game-api/prosper-ftree/v4/Spin → 200 (528B) 
[13:01:05] [RES] 新资源: bonus_effect.png (45KB)
[13:01:06] [WS]  ← 收到 WebSocket 消息 (1024B)
[13:01:10] [NET] POST /game-api/prosper-ftree/v4/Spin → 200 (384B)
```
- 用户随时按回车 → 触发完整分析 + 导出

---

## 二、引擎自动检测

### 2.1 检测脚本（注入到页面执行）

按优先级依次检测：

```javascript
// 1. Cocos Creator 2.x
if (window.cc && cc.ENGINE_VERSION && parseFloat(cc.ENGINE_VERSION) < 3) 
  → "cocos_creator_2x"

// 2. Cocos Creator 3.x  
if (window.cc && cc.ENGINE_VERSION && parseFloat(cc.ENGINE_VERSION) >= 3)
  → "cocos_creator_3x"

// 3. Cocos2d-JS (非 Creator)
if (window.cc && !cc.ENGINE_VERSION && cc.game)
  → "cocos2d_js"

// 4. Pixi.js
if (window.PIXI && PIXI.VERSION)
  → "pixi"

// 5. Phaser 3.x
if (window.Phaser && Phaser.VERSION && parseInt(Phaser.VERSION) >= 3)
  → "phaser3"

// 6. Phaser 2.x / CE
if (window.Phaser && Phaser.VERSION && parseInt(Phaser.VERSION) < 3)
  → "phaser2"

// 7. Egret / 白鹭
if (window.egret && egret.Capabilities)
  → "egret"

// 8. LayaAir
if (window.Laya || window.laya)
  → "layaair"

// 9. Three.js
if (window.THREE && THREE.REVISION)
  → "threejs"

// 10. Babylon.js
if (window.BABYLON && BABYLON.Engine)
  → "babylon"

// 11. Unity WebGL
if (window.unityInstance || window.UnityLoader || document.querySelector('[src*="UnityLoader"]'))
  → "unity_webgl"

// 12. CreateJS
if (window.createjs && createjs.Stage)
  → "createjs"

// 13. PixiJS + Spine (GSAP)
if (window.gsap || window.TweenMax)
  → 标记有 GSAP 动画库

// 14. 未知引擎（兜底）
  → "unknown" (使用通用提取逻辑)
```

### 2.2 输出引擎信息

```json
{
  "engine": {
    "name": "Cocos Creator",
    "version": "2.4.14",
    "renderType": "WebGL 1.0",
    "glVersion": "WebGL 1.0 (OpenGL ES 2.0 Chromium)",
    "glRenderer": "ANGLE (Intel, ...)",
    "glVendor": "WebKit",
    "maxTextureSize": 16384,
    "maxViewportDims": [16384, 16384],
    "extensions": ["OES_texture_float", "WEBGL_compressed_texture_s3tc", ...],
    "antialias": true,
    "stencil": true,
    "premultipliedAlpha": false
  },
  "canvas": {
    "width": 558,
    "height": 993,
    "cssWidth": 430,
    "cssHeight": 765,
    "devicePixelRatio": 1.3,
    "designResolution": {"width": 558, "height": 993},
    "fitMode": "SHOW_ALL"
  },
  "performance": {
    "frameRate": 30,
    "targetFrameRate": 60,
    "drawCalls": 45,
    "triangles": 1200,
    "currentFPS": 29.8
  },
  "platform": {
    "isMobile": false,
    "isBrowser": true,
    "os": "Windows",
    "browser": "Chrome",
    "browserVersion": "125.0",
    "language": "zh-CN"
  }
}
```

---

## 三、通用功能（不依赖引擎，所有游戏都适用）

### 3.1 全页面 JavaScript 源码提取

**目标**: 获取页面加载的每一行 JS 代码

**方式**: CDP `Debugger.enable` + 监听 `Debugger.scriptParsed` 事件

每个脚本提取：
```json
{
  "scriptId": "142",
  "url": "https://static.xxx.com/shared/b4d9192613/321ac46ae6.89499.js",
  "startLine": 0,
  "endLine": 3500,
  "sourceLength": 185432,
  "hash": "abc123...",
  "hasSourceMap": false,
  "sourceMapURL": null,
  "executionContextId": 1,
  "source": "<完整JS源码>",
  "localPath": "scripts/b4d9192613_321ac46ae6.js"
}
```

**深层处理**:
- 如果有 SourceMap（`.map` 文件），自动下载并还原原始源码目录结构
- 对 inline `<script>` 标签的代码也提取
- 对 `eval()` / `new Function()` 动态生成的代码，通过 `Debugger.scriptParsed` 也能捕获
- Worker 线程的脚本也捕获（CDP `Target.getTargets` 找 worker → 附加 → 提取）

### 3.2 全局变量深度扫描

**目标**: 找到所有游戏相关的全局对象、状态、配置

**扫描策略**:

```javascript
// 第一层：window 直接属性
Object.keys(window).filter(key => {
  // 过滤掉浏览器内置的（通过与空白页对比）
  // 保留游戏添加的全局变量
})

// 第二层：对每个全局对象，递归扫描属性（最多3层深度）
function deepScan(obj, depth) {
  for (const key of Object.keys(obj)) {
    const val = obj[key];
    记录: { path, type, value/preview, constructorName, protoChain }
    if (depth < 3 && isPlainObject(val)) {
      deepScan(val, depth + 1);
    }
  }
}
```

**自动分类**:
| 分类 | 判定规则 | 示例 |
|------|---------|------|
| `game_instance` | 含 scene/stage/renderer/canvas | `cc.director`, `PIXI.Application` |
| `game_config` | 含 config/settings/options + 纯数据对象 | `GameConfig`, `BetConfig` |
| `game_state` | 含 state/status/balance/score | `PlayerModel`, `WalletState` |
| `communication` | 含 fetch/xhr/socket/api/request | `APIClient`, `WebSocketHandler` |
| `module_system` | 含 System/require/define/exports | `System`, `__webpack_modules__` |
| `framework` | 含 cc/PIXI/Phaser/egret/Laya | 引擎全局对象 |
| `vendor_lib` | 含 React/Vue/jQuery/lodash | 第三方库 |
| `unknown` | 以上都不匹配 | 其他全局变量 |

每个全局变量输出：
```json
{
  "name": "shell",
  "path": "window.shell",
  "type": "object",
  "constructorName": "Object",
  "prototypeChain": ["Object"],
  "category": "framework",
  "properties": {
    "context": {
      "type": "object",
      "keys": ["bundleInfo", "manager", "component", "event", "plugin", "view", "cocos", "resource"],
      "deep": { ... }
    },
    "fetch": {
      "type": "function",
      "paramCount": 2,
      "codePreview": "function t1(G5e,n4t){..."
    }
  }
}
```

### 3.3 事件监听器完整枚举

**目标**: 找到页面上所有注册的事件监听器

**方式 1**: CDP `DOMDebugger.getEventListeners(objectId)` — 精确获取任意对象的监听器

**方式 2**: Hook 注入（在分析开始时注入，捕获后续新增的监听器）

```javascript
// Hook addEventListener
const origAdd = EventTarget.prototype.addEventListener;
window.__eventListeners = [];
EventTarget.prototype.addEventListener = function(type, fn, options) {
  window.__eventListeners.push({
    target: this.constructor.name + (this.id ? '#'+this.id : '') + (this.className ? '.'+this.className : ''),
    targetNodeName: this.nodeName || this.constructor.name,
    type: type,
    handler: fn.toString().substring(0, 500),
    handlerName: fn.name || '<anonymous>',
    options: options,
    stack: new Error().stack.split('\n').slice(1, 5).join('\n'),
    timestamp: Date.now()
  });
  return origAdd.call(this, type, fn, options);
};
```

**同时 Hook**:
- `window.addEventListener` / `document.addEventListener`
- `cc.eventManager` (Cocos)
- `node.on` / `node.off` (Cocos)
- `emitter.on` / `emitter.off` (通用 EventEmitter)
- `WebSocket.onmessage` / `WebSocket.onopen` / `WebSocket.onclose`

输出：
```json
{
  "eventListeners": [
    {
      "target": "HTMLCanvasElement#GameCanvas",
      "type": "touchstart",
      "handlerName": "onTouchStart",
      "handlerPreview": "function(e){var t=e.changedTouches...",
      "useCapture": false,
      "passive": true,
      "registeredAt": "scripts/b4d9192613_321ac46ae6.js:1542"
    },
    {
      "target": "WebSocket",
      "type": "message",
      "handlerName": "<anonymous>",
      "handlerPreview": "function(msg){var data=JSON.parse(msg.data)...",
      "registeredAt": "scripts/0dd866175d_d22297d156.js:893"
    }
  ]
}
```

### 3.4 定时器 / 调度器完整枚举

**Hook 所有定时器创建**:
```javascript
// setInterval
const origSetInterval = window.setInterval;
window.__intervals = [];
window.setInterval = function(fn, ms, ...args) {
  const id = origSetInterval.call(this, fn, ms, ...args);
  window.__intervals.push({
    id, interval: ms,
    handler: (typeof fn === 'function') ? fn.toString().substring(0, 300) : String(fn).substring(0, 300),
    handlerName: fn.name || '<anonymous>',
    stack: new Error().stack.split('\n').slice(1, 4).join('\n'),
    timestamp: Date.now()
  });
  return id;
};

// setTimeout (同理)
// requestAnimationFrame (同理)
```

**引擎调度器**:
- Cocos: `cc.director.getScheduler()._updatesNegList` + `_updates0List` + `_updatesPosList` + `_hashForTimers`
- Pixi: `app.ticker.count` + 所有 listener
- Phaser: `scene.time.addEvent` 列表

输出：
```json
{
  "timers": {
    "intervals": [
      {"id": 5, "interval": 1000, "handlerName": "updateWallet", "source": "framework.js:2341"}
    ],
    "timeouts": [
      {"id": 42, "delay": 3000, "handlerName": "hideMessage", "source": "ui.js:156"}
    ],
    "rafs": [
      {"handlerName": "gameLoop", "source": "engine.js:89"}
    ],
    "engineSchedulers": [
      {"target": "spin_button_controller", "method": "update", "interval": 0, "paused": false}
    ]
  }
}
```

### 3.5 Prototype Chain 分析（类继承树）

**目标**: 还原所有自定义类的继承关系

对所有组件/控制器的 constructor，递归提取 prototype chain：

```json
{
  "classes": [
    {
      "name": "E",  // 混淆后的类名
      "inferredName": "MainController",  // 根据属性/方法推测的语义名
      "prototypeChain": ["E", "cc.Component", "cc.Object"],
      "ownMethods": ["onLoad", "start", "update", "spin", "onSpinResult", "enterBonusState"],
      "ownProperties": ["clickAreaNode", "sceneNode", "Qn"],
      "staticMethods": [],
      "staticProperties": [],
      "instances": ["Canvas/main_holder → component #1"],
      "methodSignatures": {
        "spin": { "params": 0, "codePreview": "function(){this.Qn.B[0]()...", "codeLength": 342 },
        "onSpinResult": { "params": 1, "codePreview": "function(e){var t=this.Qn.O...", "codeLength": 1205 }
      }
    }
  ]
}
```

**推测语义名的规则**:
- 含 `spin/bet/slot` → SlotController
- 含 `balance/wallet/coin` → WalletController
- 含 `multiplier/bonus/free` → BonusController
- 含 `background/ambient` → BackgroundController
- 含 `sound/audio/music` → AudioController
- 含 `particle/effect/vfx` → EffectController

### 3.6 闭包变量提取（通过 Debugger）

**目标**: 提取闭包内的私有变量（模块内部状态）

**方式**: CDP `Debugger.enable` → 在关键函数设断点 → 断点命中时用 `Runtime.getProperties` 获取 scope chain 中所有变量

对每个关键模块的入口函数：
1. 解析函数体，找到内部的 `var`/`let`/`const` 声明
2. 设断点（如果函数会被调用的话）
3. 断点命中时，遍历所有 scope：
   - Local scope — 局部变量
   - Closure scope — 闭包变量（**关键：模块私有状态在这里**）
   - Global scope — 全局变量

输出：
```json
{
  "closures": [
    {
      "module": "0dd866175d_communication",
      "functionName": "APIEncryptor",
      "scopes": [
        {
          "type": "closure",
          "variables": {
            "encryptKey": { "type": "string", "value": "a3f2..." },
            "protoSchema": { "type": "object", "keys": ["Spin", "GameInfo", "Wallet"] },
            "baseUrl": { "type": "string", "value": "https://api.xxx.com" }
          }
        }
      ]
    }
  ]
}
```

### 3.7 Fetch / XHR / WebSocket 完整 Hook

**不仅记录请求/响应，还记录调用栈（追踪是哪段代码发起的请求）**

```json
{
  "network": {
    "http": [
      {
        "id": "req_001",
        "timestamp": 1781013789,
        "method": "POST",
        "url": "https://api.xxx.com/game-api/prosper-ftree/v4/Spin",
        "requestHeaders": {
          "Content-Type": "application/octet-stream",
          "Authorization": "Bearer xxx...",
          "X-Operator-Token": "ca7094..."
        },
        "requestBody": {
          "raw": "<base64 string>",
          "hexDump": "0A 04 12 1E CC F8 09 3C...",
          "size": 128,
          "localPath": "network/spin_001_req.bin"
        },
        "responseStatus": 200,
        "responseHeaders": { ... },
        "responseBody": {
          "raw": "<base64 string>",
          "hexDump": "CC 04 52 1E CC F8...",
          "size": 528,
          "isBase64Encoded": true,
          "localPath": "network/spin_001_resp.bin"
        },
        "timing": {
          "dns": 0,
          "connect": 0,
          "ssl": 0,
          "send": 1.2,
          "wait": 45.3,
          "receive": 2.1,
          "total": 48.6
        },
        "initiator": {
          "type": "script",
          "url": "shared/b4d9192613/321ac46ae6.89499.js",
          "lineNumber": 2341,
          "callStack": [
            "RequestHandler.send (framework.js:2341)",
            "APIClient.spin (framework.js:1892)",
            "SpinState.execute (game_logic.js:456)"
          ]
        },
        "category": "spin",
        "linkedFiles": {
          "requestBinary": "network/spin_001_req.bin",
          "responseBinary": "network/spin_001_resp.bin",
          "protocolAnalysis": "network/spin_001_analysis.json"
        }
      }
    ],
    "websocket": [
      {
        "connectionId": "ws_001",
        "url": "wss://ws.xxx.com/game/prosper-ftree",
        "status": "open",
        "frames": [
          {
            "direction": "sent",
            "opcode": "text",
            "data": "{\"type\":\"ping\"}",
            "size": 15,
            "timestamp": 1781013800
          },
          {
            "direction": "received",
            "opcode": "binary",
            "data": "<base64>",
            "hexDump": "08 01 12 0A...",
            "size": 256,
            "timestamp": 1781013801,
            "localPath": "network/ws_frame_001.bin"
          }
        ]
      }
    ]
  }
}
```

### 3.8 二进制协议自动分析

对每次 Spin 的请求/响应二进制数据：

**Protobuf 启发式解析**:
```
尝试按 Protobuf varint 编码解析字段:
  field 1 (varint): 4
  field 2 (length-delimited, 30 bytes): [12, 1E, CC, F8, ...]
  field 3 (varint): 1200  → 可能是 bet amount (12.00 * 100)
  field 4 (varint): 99988  → 可能是 balance (999.88 * 100)
  field 5 (length-delimited, 30 bytes): → 可能是 reel data
```

**多次 Spin 对比分析**:
```json
{
  "protocolAnalysis": {
    "requestFormat": "binary_base64",
    "responseFormat": "binary_base64",
    "fieldComparison": [
      {
        "offset": "0-3",
        "spin1": "0A 04 12 1E",
        "spin2": "0A 04 12 1E",
        "spin3": "0A 04 12 1E",
        "verdict": "CONSTANT — 可能是消息头/类型标识"
      },
      {
        "offset": "4-7",
        "spin1": "CC F8 09 3C",
        "spin2": "30 07 00 A2",  
        "spin3": "36 0A 00 38",
        "verdict": "VARIABLE — 可能是随机种子/序列号"
      },
      {
        "offset": "120-123",
        "spin1": "B0 04 00 00",
        "spin2": "9E 04 00 00",
        "spin3": "92 04 00 00",
        "verdict": "DECREASING — 可能是余额（每次减少 bet 金额）"
      }
    ]
  }
}
```

### 3.9 Cookie / LocalStorage / SessionStorage 导出

```json
{
  "storage": {
    "cookies": [
      {"name": "session_id", "value": "abc123...", "domain": ".eajzzxhro.com", "httpOnly": true, "secure": true, "expires": "2026-06-10T13:00:00Z"}
    ],
    "localStorage": {
      "game_settings": "{\"sound\":true,\"music\":true,\"quality\":\"high\"}",
      "last_bet": "12.00"
    },
    "sessionStorage": { ... }
  }
}
```

### 3.10 Canvas 渲染状态完整快照

每次用户按回车导出时，捕获当前渲染状态：

```json
{
  "renderState": {
    "screenshot": "screenshots/game_snapshot.png",
    "screenshotBase64": false,
    "webglState": {
      "activeTexture": "TEXTURE0",
      "blendEnabled": true,
      "blendSrc": "SRC_ALPHA",
      "blendDst": "ONE_MINUS_SRC_ALPHA",
      "depthTest": false,
      "stencilTest": true,
      "scissorTest": false,
      "currentProgram": "shader_program_3",
      "viewport": [0, 0, 558, 993],
      "clearColor": [0, 0, 0, 1],
      "boundTextures": [
        {"unit": 0, "textureId": 5, "size": "2048x2048", "format": "RGBA"}
      ],
      "boundFramebuffer": null,
      "boundBuffers": {
        "ARRAY_BUFFER": 12,
        "ELEMENT_ARRAY_BUFFER": 8
      }
    },
    "shaderPrograms": [
      {
        "id": 3,
        "vertexShaderSource": "attribute vec4 a_position;\nuniform mat4 u_MVPMatrix;\n...",
        "fragmentShaderSource": "precision mediump float;\nuniform sampler2D u_texture;\n...",
        "attributes": ["a_position", "a_texCoord", "a_color"],
        "uniforms": [
          {"name": "u_MVPMatrix", "type": "mat4", "value": [1,0,0,0, 0,1,0,0, ...]},
          {"name": "u_texture", "type": "sampler2D", "value": 0},
          {"name": "u_opacity", "type": "float", "value": 1.0}
        ],
        "localPath": "shaders/program_3.glsl"
      }
    ]
  }
}
```

### 3.11 Worker 线程提取

```javascript
// 通过 CDP Target.getTargets 获取所有 worker
// 对每个 worker 附加调试器
// 提取 worker 的脚本源码 + 消息通信
```

输出：
```json
{
  "workers": [
    {
      "id": "worker_1",
      "type": "dedicated",  // dedicated / shared / service
      "url": "audio-worker.js",
      "status": "running",
      "scriptSource": "<完整源码>",
      "localPath": "scripts/audio-worker.js",
      "messages": [
        {"direction": "main→worker", "data": {"type": "play", "audioId": 3}, "timestamp": 1781013800},
        {"direction": "worker→main", "data": {"type": "ended", "audioId": 3}, "timestamp": 1781013805}
      ]
    }
  ]
}
```

### 3.12 CSS / 样式完整提取

- 所有 `<style>` 和 `<link rel="stylesheet">` 内容
- Computed styles of key elements (canvas, game containers)
- CSS 动画 / transition 定义

---

## 四、引擎深层提取 — Cocos Creator 2.x

### 4.1 完整场景树（含深层参数）

对每个节点提取：

```json
{
  "id": "node_142",
  "name": "slot_scroller",
  "path": "Canvas/main_holder/slot/holder/slot_holder_mask/slot_holder/slot_mask/slot_scroller",
  "active": true,
  "transform": {
    "position": {"x": 0, "y": 0, "z": 0},
    "rotation": 0,
    "scale": {"x": 1, "y": 1},
    "skew": {"x": 0, "y": 0},
    "anchor": {"x": 0.5, "y": 0.5},
    "size": {"width": 888, "height": 712},
    "worldPosition": {"x": 279, "y": 496.5},
    "worldScale": {"x": 1, "y": 1}
  },
  "rendering": {
    "opacity": 255,
    "color": {"r": 255, "g": 255, "b": 255, "a": 255},
    "zIndex": 0,
    "groupIndex": 0,
    "cascadeOpacity": true
  },
  "parent": "node_138",
  "childCount": 30,
  "children": ["node_143", "node_144", ...],
  "components": [ ... ],  // 详见 4.2
  "linkedFiles": {
    "sceneTree": "scene_tree.json#node_142"
  }
}
```

### 4.2 组件深层参数提取

对每个组件：

```json
{
  "componentId": "comp_256",
  "nodeId": "node_143",
  "nodePath": "Canvas/.../slot_scroller/slot_item_0",
  "className": "D",
  "inferredName": "SlotItemController",
  "enabled": true,
  "properties": {
    "symbolIndex": {
      "type": "number",
      "value": 0,
      "editorType": "Integer"
    },
    "normalSpriteFrame": {
      "type": "cc.SpriteFrame",
      "value": {
        "uuid": "50245e74-61d0-4019-8...",
        "name": "s_wild",
        "linkedAsset": "assets/images/atlas_specials/s_wild.png"
      }
    },
    "blurSpriteFrame": {
      "type": "cc.SpriteFrame",
      "value": {
        "uuid": "83d0ee3c-8a50-40c9-9...",
        "name": "s_wild_blur",
        "linkedAsset": "assets/images/atlas_specials/s_wild_blur.png"
      }
    },
    "row": {"type": "number", "value": 1},
    "col": {"type": "number", "value": 1},
    "posIdx": {"type": "number", "value": 0}
  },
  "methods": [
    {
      "name": "setSymbol",
      "paramCount": 1,
      "codeLength": 245,
      "codePreview": "function(e){this.symbolIndex=e;this.node.getComponent(cc.Sprite).spriteFrame=this.normalSpriteFrame...",
      "fullCode": "scripts/b85c56d865_game_logic.js → line 342"
    }
  ],
  "prototypeChain": ["D", "cc.Component", "cc.Object"],
  "linkedFiles": {
    "classSource": "scripts/b85c56d865_game_logic.js",
    "normalSprite": "assets/images/atlas_specials/s_wild.png",
    "blurSprite": "assets/images/atlas_specials/s_wild_blur.png"
  }
}
```

### 4.3 Cocos 资源管理器完整导出

```javascript
cc.assetManager.assets.forEach((asset, uuid) => {
  提取: {
    uuid,
    name: asset.name || asset._name,
    type: asset.constructor.name,  // SpriteFrame, Texture2D, AudioClip, AnimationClip, ...
    nativeUrl: asset.nativeUrl,    // 原始文件URL
    refCount: asset.refCount,      // 引用计数
    loaded: asset.loaded,
    // 按类型提取特有参数:
    // SpriteFrame → rect, offset, originalSize, rotated, texture UUID
    // Texture2D → width, height, format, hasMipmap, wrapMode, filterMode
    // AudioClip → duration, loadMode (WEB_AUDIO / DOM_AUDIO)
    // AnimationClip → duration, sample, speed, wrapMode, events
    // SkeletonData → (Spine) skeletonJSON, atlasText, textures
    // Prefab → data (节点结构)
    // JsonAsset → json (原始数据)
  }
});
```

输出每个资源的完整参数，类型特有字段：

**SpriteFrame**:
```json
{
  "uuid": "50245e74-61d0-4019-8...",
  "name": "s_wild",
  "type": "cc.SpriteFrame",
  "rect": {"x": 0, "y": 0, "width": 180, "height": 180},
  "offset": {"x": 0, "y": 0},
  "originalSize": {"width": 180, "height": 180},
  "rotated": false,
  "texture": {
    "uuid": "abc123...",
    "name": "special_symbols",
    "width": 2048,
    "height": 2048,
    "format": "RGBA8888",
    "hasMipmap": false,
    "wrapMode": "CLAMP_TO_EDGE",
    "filterMode": "BILINEAR",
    "premultiplyAlpha": true,
    "nativeUrl": "https://static.xxx.com/.../special_symbols.png",
    "localPath": "assets/images/atlas_specials/_atlas_source.png"
  },
  "localPath": "assets/images/atlas_specials/s_wild.png",
  "usedBy": ["node_143 (slot_item_0)", "node_144 (slot_item_1)", ...]
}
```

**AudioClip**:
```json
{
  "uuid": "def456...",
  "name": "bgm_normal",
  "type": "cc.AudioClip",
  "duration": 45.32,
  "loadMode": "WEB_AUDIO",
  "nativeUrl": "https://static.xxx.com/.../bgm_normal.mp3",
  "localPath": "assets/audio/original/bgm_normal.mp3",
  "localPathConverted": "assets/audio/mp3/bgm_normal.mp3",
  "sampleRate": 44100,
  "channels": 2,
  "bitRate": 128000,
  "format": "mp3"
}
```

**AnimationClip**:
```json
{
  "uuid": "ghi789...",
  "name": "spin_start",
  "type": "cc.AnimationClip",
  "duration": 0.5,
  "sample": 60,
  "speed": 1.0,
  "wrapMode": "Normal",
  "curveCount": 12,
  "curves": [
    {
      "property": "position",
      "target": "arrow_holder",
      "keyframes": [
        {"time": 0, "value": {"x": 0, "y": 0}, "easing": "cubicInOut"},
        {"time": 0.25, "value": {"x": 0, "y": -10}},
        {"time": 0.5, "value": {"x": 0, "y": 0}}
      ]
    },
    {
      "property": "opacity",
      "target": "arrow_holder",
      "keyframes": [
        {"time": 0, "value": 255},
        {"time": 0.5, "value": 255}
      ]
    }
  ],
  "events": [
    {"time": 0.0, "func": "onSpinStart", "params": []},
    {"time": 0.5, "func": "onSpinStartComplete", "params": []}
  ]
}
```

### 4.4 Cocos 状态机/游戏流程提取

```json
{
  "stateMachine": {
    "currentState": "NormalState",
    "controllerClass": "E",
    "controllerNode": "Canvas",
    "stateProperty": "Qn.O.stateName",
    "states": [
      {
        "name": "NormalState",
        "className": "observed from Qn.O",
        "methods": ["receiveEvent", "Qn.B[0..4]", "M", "AC"],
        "transitions": {
          "→ SpinState": "触发条件: 点击 Spin 按钮",
          "→ BonusState": "触发条件: 3+ scatter 出现"
        }
      }
    ],
    "previousState": null,
    "stateHistory": ["NormalState", "SpinState", "NormalState", "SpinState", "BonusState"]
  }
}
```

### 4.5 Cocos Spine 动画运行参数

```json
{
  "spineInstances": [
    {
      "nodeId": "node_025",
      "nodePath": "Canvas/main_holder/character_holder/character_controller/mask/character_spine",
      "skeletonData": "character_skeleton",
      "currentAnimation": "idle",
      "animationList": ["idle", "spin_start", "spin_loop", "win", "big_win", "bonus_enter", "bonus_idle"],
      "currentSkin": "default",
      "skinList": ["default"],
      "timeScale": 1.0,
      "loop": true,
      "premultipliedAlpha": true,
      "boneCount": 45,
      "slotCount": 32,
      "localPath": "assets/spine/character/",
      "linkedFiles": {
        "skeleton": "assets/spine/character/character.skel",
        "skeletonJSON": "assets/spine/character/character.json",
        "atlas": "assets/spine/character/character.atlas",
        "texture": "assets/spine/character/character.png"
      }
    }
  ]
}
```

### 4.6 Cocos 粒子系统参数

```json
{
  "particleSystems": [
    {
      "nodeId": "node_067",
      "nodePath": "Canvas/.../leaf_drop_particle",
      "totalParticles": 150,
      "duration": -1,
      "emissionRate": 10,
      "life": 3.0,
      "lifeVar": 1.0,
      "startSize": 20,
      "startSizeVar": 5,
      "endSize": 0,
      "startColor": {"r": 100, "g": 200, "b": 50, "a": 255},
      "endColor": {"r": 100, "g": 200, "b": 50, "a": 0},
      "gravity": {"x": 0, "y": -50},
      "speed": 100,
      "speedVar": 20,
      "angle": 270,
      "angleVar": 15,
      "emitterMode": "GRAVITY",
      "positionType": "RELATIVE",
      "blendFunc": {"src": "SRC_ALPHA", "dst": "ONE"},
      "playOnLoad": true,
      "autoRemoveOnFinish": false,
      "textureUUID": "xxx",
      "linkedTexture": "assets/images/particle_leaf.png"
    }
  ]
}
```

### 4.7 Cocos Tween / Action 系统

```json
{
  "activeTweens": [
    {
      "targetNode": "node_051 (multiplier_node_controller)",
      "property": "scale",
      "from": {"x": 1, "y": 1},
      "to": {"x": 1.2, "y": 1.2},
      "duration": 0.3,
      "easing": "cubicOut",
      "repeat": 0,
      "yoyo": true
    }
  ],
  "activeActions": [
    {
      "targetNode": "node_120 (infoboard_message)",
      "actionType": "cc.Sequence",
      "children": [
        {"type": "cc.FadeIn", "duration": 0.5},
        {"type": "cc.DelayTime", "duration": 2.0},
        {"type": "cc.FadeOut", "duration": 0.5}
      ]
    }
  ]
}
```

---

## 五、引擎深层提取 — Pixi.js

### 5.1 显示对象树

```json
{
  "id": "disp_001",
  "type": "Container",  // Container, Sprite, AnimatedSprite, Text, Graphics, Mesh, ParticleContainer
  "name": "gameStage",
  "transform": {
    "position": {"x": 0, "y": 0},
    "scale": {"x": 1, "y": 1},
    "rotation": 0,
    "pivot": {"x": 0, "y": 0},
    "skew": {"x": 0, "y": 0},
    "worldTransform": [1, 0, 0, 1, 0, 0],
    "alpha": 1,
    "visible": true,
    "renderable": true,
    "zIndex": 0,
    "sortableChildren": true
  },
  // Sprite 特有
  "sprite": {
    "texture": {
      "baseTextureUrl": "symbols.png",
      "frame": {"x": 100, "y": 200, "width": 64, "height": 64},
      "trim": null,
      "orig": {"width": 64, "height": 64},
      "rotate": 0,
      "valid": true,
      "linkedFile": "assets/images/symbols.png"
    },
    "tint": "0xFFFFFF",
    "blendMode": "NORMAL",
    "anchor": {"x": 0.5, "y": 0.5}
  },
  // Text 特有
  "text": {
    "content": "99,988.00",
    "style": {
      "fontFamily": "Arial",
      "fontSize": 24,
      "fontWeight": "bold",
      "fill": "#FFD700",
      "stroke": "#000000",
      "strokeThickness": 2,
      "dropShadow": true,
      "dropShadowColor": "#000000",
      "dropShadowDistance": 2,
      "align": "center",
      "wordWrap": false
    }
  },
  // Graphics 特有
  "graphics": {
    "geometry": {
      "drawCalls": 3,
      "batchSize": 150,
      "graphicsData": [
        {"type": "rect", "x": 0, "y": 0, "width": 100, "height": 50, "fillColor": "0xFF0000", "fillAlpha": 1}
      ]
    }
  },
  // AnimatedSprite 特有
  "animation": {
    "currentFrame": 3,
    "totalFrames": 12,
    "animationSpeed": 0.15,
    "loop": true,
    "playing": true,
    "textures": ["frame_0.png", "frame_1.png", ...]
  },
  // 滤镜
  "filters": [
    {"type": "BlurFilter", "strength": 4, "quality": 3},
    {"type": "ColorMatrixFilter", "matrix": [1,0,0,0,0, ...]}
  ],
  // 遮罩
  "mask": {
    "type": "Graphics",  // Graphics or Sprite
    "shape": "rect",
    "bounds": {"x": 0, "y": 0, "width": 400, "height": 600}
  },
  "interactiveEvents": ["pointerdown", "pointerup", "pointertap"],
  "childCount": 5,
  "children": ["disp_002", ...],
  "linkedFiles": {}
}
```

### 5.2 Pixi Ticker（游戏循环）

```json
{
  "ticker": {
    "FPS": 60,
    "minFPS": 10,
    "speed": 1,
    "deltaTime": 1,
    "elapsedMS": 16.67,
    "lastTime": 1781013900,
    "listeners": [
      {
        "priority": 0,
        "functionName": "gameUpdate",
        "codePreview": "function(delta){this.updateSlots(delta);this.updateEffects(delta)...}",
        "context": "GameManager",
        "once": false
      },
      {
        "priority": 25,
        "functionName": "render",
        "codePreview": "bound render()",
        "context": "Application",
        "once": false
      }
    ]
  }
}
```

### 5.3 Pixi 交互管理器

```json
{
  "interactionManager": {
    "eventsRegistered": [
      {"target": "disp_023 (spinButton)", "events": ["pointertap"], "cursor": "pointer"},
      {"target": "disp_045 (betMinus)", "events": ["pointertap"], "cursor": "pointer"},
      {"target": "disp_046 (betPlus)", "events": ["pointertap"], "cursor": "pointer"}
    ]
  }
}
```

---

## 六、引擎深层提取 — Phaser 3

### 6.1 场景系统

```json
{
  "scenes": [
    {
      "key": "GameScene",
      "status": "RUNNING",  // PENDING, INIT, START, LOADING, RUNNING, PAUSED, SLEEPING, SHUTDOWN, DESTROYED
      "cameras": [{
        "x": 0, "y": 0, "width": 800, "height": 600,
        "zoom": 1, "rotation": 0, "scrollX": 0, "scrollY": 0,
        "backgroundColor": "rgba(0,0,0,0)"
      }],
      "gameObjects": { ... },  // 完整显示列表
      "physics": {
        "type": "arcade",
        "gravity": {"x": 0, "y": 0},
        "bodies": 15,
        "staticBodies": 5
      },
      "registry": {
        "data": {
          "balance": 99988,
          "betAmount": 1200,
          "currentWin": 0,
          "gameMode": "normal"
        }
      },
      "tweens": [
        {"target": "spinButton", "property": "scaleX", "from": 1, "to": 1.1, "duration": 200, "ease": "Sine.easeInOut", "yoyo": true}
      ],
      "timers": [
        {"delay": 1000, "callback": "updateBalance", "loop": true, "elapsed": 450}
      ],
      "input": {
        "pointers": 1,
        "keyboard": {"enabled": true, "keysListening": ["SPACE", "ENTER"]},
        "gameObjectsListening": ["spinButton", "betMinus", "betPlus", "autoSpinButton"]
      }
    }
  ]
}
```

### 6.2 Phaser 资源缓存

```json
{
  "cache": {
    "image": {"count": 85, "items": [{"key": "symbols", "width": 2048, "height": 2048, "url": "...", "localPath": "..."}]},
    "audio": {"count": 8, "items": [{"key": "bgm", "duration": 45.3, "url": "...", "localPath": "..."}]},
    "json": {"count": 12, "items": [{"key": "game_config", "data": {...}, "localPath": "..."}]},
    "spritesheet": {"count": 5, "items": [{"key": "symbols_sheet", "frameWidth": 128, "frameHeight": 128, "totalFrames": 48, "url": "..."}]},
    "atlas": {"count": 3, "items": [{"key": "ui_atlas", "frameCount": 65, "url": "...", "jsonUrl": "..."}]},
    "bitmapFont": {"count": 1, "items": [{"key": "goldFont", "size": 32, "url": "..."}]},
    "spine": {"count": 2, "items": [{"key": "character", "bones": 45, "animations": 7}]}
  }
}
```

---

## 七、引擎深层提取 — Egret / 白鹭

### 7.1 显示树

```json
{
  "stage": {
    "type": "egret.Stage",
    "stageWidth": 640,
    "stageHeight": 1136,
    "frameRate": 60,
    "scaleMode": "showAll",
    "orientation": "portrait",
    "children": [...]
  },
  "displayObjects": [
    {
      "type": "egret.Bitmap",
      "name": "symbol_wild",
      "x": 100, "y": 200,
      "width": 128, "height": 128,
      "scaleX": 1, "scaleY": 1,
      "rotation": 0,
      "alpha": 1,
      "visible": true,
      "texture": {
        "textureWidth": 128, "textureHeight": 128,
        "bitmapWidth": 2048, "bitmapHeight": 2048,
        "offsetX": 256, "offsetY": 512,
        "url": "resource/symbols.png",
        "localPath": "assets/images/symbols.png"
      },
      "blendMode": "normal",
      "filters": [],
      "touchEnabled": false,
      "touchChildren": false
    },
    {
      "type": "egret.TextField",
      "name": "balanceText",
      "text": "99,988.00",
      "textColor": 0xFFD700,
      "size": 28,
      "fontFamily": "Arial",
      "bold": true,
      "italic": false,
      "textAlign": "center",
      "lineSpacing": 0,
      "stroke": 2,
      "strokeColor": 0x000000
    }
  ]
}
```

### 7.2 Egret DragonBones 参数

```json
{
  "dragonBones": [
    {
      "name": "character",
      "armatureCount": 1,
      "armature": {
        "name": "Armature",
        "boneCount": 38,
        "slotCount": 25,
        "animationCount": 6,
        "animations": [
          {"name": "idle", "duration": 2.0, "playTimes": 0, "fadeInTime": 0.2},
          {"name": "win", "duration": 1.5, "playTimes": 1, "fadeInTime": 0.1}
        ],
        "currentAnimation": "idle",
        "timeScale": 1.0
      },
      "linkedFiles": {
        "skeleton": "assets/dragonbones/character/character_ske.dbbin",
        "skeletonJSON": "assets/dragonbones/character/character_ske.json",
        "textureAtlas": "assets/dragonbones/character/character_tex.json",
        "texture": "assets/dragonbones/character/character_tex.png"
      }
    }
  ]
}
```

---

## 八、引擎深层提取 — LayaAir

### 8.1 显示树 + 运行参数

```json
{
  "stage": {
    "width": 750, "height": 1334,
    "frameRate": "fast",  // fast=60fps, slow=30fps, mouse=跟随鼠标事件, sleep=1fps
    "scaleMode": "fixedwidth",
    "alignH": "center", "alignV": "middle",
    "bgColor": "#000000",
    "renderType": "webgl",
    "children": [...]
  },
  "displayObjects": [
    {
      "type": "Laya.Sprite",
      "name": "reel_0",
      "x": 50, "y": 200,
      "width": 128, "height": 640,
      "scaleX": 1, "scaleY": 1,
      "rotation": 0,
      "alpha": 1,
      "visible": true,
      "scrollRect": {"x": 0, "y": 0, "width": 128, "height": 640},
      "texture": {
        "url": "res/atlas/symbols.png",
        "uv": [0.0, 0.0, 0.0625, 0.0625],
        "localPath": "assets/images/symbols.png"
      },
      "filters": [],
      "blendMode": "lighter",
      "mouseEnabled": false
    },
    {
      "type": "Laya.Skeleton",
      "name": "character",
      "url": "res/spine/character.sk",
      "currentAnimation": "idle",
      "animations": ["idle", "win", "bonus"],
      "playbackRate": 1.0,
      "loop": true
    }
  ]
}
```

---

## 九、引擎深层提取 — Three.js

### 9.1 3D 场景图

```json
{
  "scene": {
    "type": "Scene",
    "background": {"type": "Color", "value": "#1a1a2e"},
    "fog": {"type": "Fog", "color": "#1a1a2e", "near": 10, "far": 100},
    "children": [
      {
        "type": "Mesh",
        "name": "slot_reel_0",
        "geometry": {
          "type": "CylinderGeometry",
          "parameters": {"radiusTop": 5, "radiusBottom": 5, "height": 20, "radialSegments": 32},
          "vertexCount": 1056,
          "faceCount": 320,
          "boundingBox": {"min": [-5, -10, -5], "max": [5, 10, 5]}
        },
        "material": {
          "type": "MeshStandardMaterial",
          "color": "#ffffff",
          "map": {"url": "textures/reel_symbols.jpg", "localPath": "assets/images/reel_symbols.jpg"},
          "normalMap": null,
          "roughness": 0.5,
          "metalness": 0.1,
          "transparent": false,
          "opacity": 1.0,
          "side": "FrontSide",
          "blending": "NormalBlending"
        },
        "position": {"x": -10, "y": 0, "z": 0},
        "rotation": {"x": 0, "y": 0, "z": 0},
        "scale": {"x": 1, "y": 1, "z": 1},
        "castShadow": true,
        "receiveShadow": true
      },
      {
        "type": "PointLight",
        "color": "#ffaa00",
        "intensity": 1.5,
        "distance": 50,
        "decay": 2,
        "position": {"x": 0, "y": 20, "z": 10},
        "castShadow": true,
        "shadow": {"mapSize": [1024, 1024], "bias": -0.001}
      },
      {
        "type": "PerspectiveCamera",
        "fov": 75,
        "aspect": 0.5625,
        "near": 0.1,
        "far": 1000,
        "position": {"x": 0, "y": 15, "z": 30},
        "lookAt": {"x": 0, "y": 0, "z": 0}
      }
    ]
  },
  "renderer": {
    "type": "WebGLRenderer",
    "size": {"width": 558, "height": 993},
    "pixelRatio": 1.3,
    "antialias": true,
    "shadowMap": {"enabled": true, "type": "PCFSoftShadowMap"},
    "toneMapping": "ACESFilmicToneMapping",
    "toneMappingExposure": 1.0,
    "info": {
      "render": {"calls": 25, "triangles": 15000, "points": 0, "lines": 0},
      "memory": {"geometries": 12, "textures": 8},
      "programs": 5
    }
  }
}
```

---

## 十、引擎深层提取 — Unity WebGL

### 10.1 可提取的数据

```json
{
  "unity": {
    "detected": true,
    "version": "2021.3.14f1",
    "companyName": "GameStudio",
    "productName": "SlotGame",
    "buildSettings": {
      "compressedSize": "25MB",
      "dataUrl": "Build/game.data",
      "frameworkUrl": "Build/game.framework.js",
      "codeUrl": "Build/game.wasm",
      "memorySize": 256
    },
    "sendMessageCapability": true,
    "wasmMemorySize": "256MB"
  },
  "limitation": "Unity WebGL 的游戏逻辑在 WASM 中，无法从 JS 层直接提取。以下数据通过网络抓包获得。"
}
```

### 10.2 Unity 主要靠网络抓包

Unity 游戏的价值主要在：
- 完整的 HTTP/WebSocket 通信记录
- Build 目录的 `.data`、`.wasm`、`.framework.js` 文件下载
- `StreamingAssets/` 下的配置文件
- `.framework.js` 中的引擎初始化参数

---

## 十一、音频系统深层提取

### 11.1 Web Audio API 状态

```json
{
  "audioContext": {
    "state": "running",
    "sampleRate": 44100,
    "currentTime": 125.45,
    "baseLatency": 0.01,
    "outputLatency": 0.02,
    "destination": {
      "maxChannelCount": 2,
      "numberOfInputs": 1,
      "channelCount": 2
    }
  }
}
```

### 11.2 音频节点图（AudioNode Graph）

Hook `AudioContext.createXxx` 和 `AudioNode.connect` 记录完整音频处理链：

```json
{
  "audioGraph": {
    "nodes": [
      {"id": "src_1", "type": "AudioBufferSourceNode", "buffer": "bgm_normal.mp3", "loop": true, "playbackRate": 1.0, "detune": 0},
      {"id": "gain_1", "type": "GainNode", "gain": 0.8},
      {"id": "gain_master", "type": "GainNode", "gain": 1.0},
      {"id": "src_2", "type": "AudioBufferSourceNode", "buffer": "spin_click.mp3", "loop": false},
      {"id": "gain_sfx", "type": "GainNode", "gain": 0.6},
      {"id": "panner_1", "type": "StereoPannerNode", "pan": -0.3},
      {"id": "analyser_1", "type": "AnalyserNode", "fftSize": 2048, "frequencyBinCount": 1024},
      {"id": "destination", "type": "AudioDestinationNode"}
    ],
    "connections": [
      {"from": "src_1", "to": "gain_1"},
      {"from": "gain_1", "to": "gain_master"},
      {"from": "src_2", "to": "gain_sfx"},
      {"from": "gain_sfx", "to": "panner_1"},
      {"from": "panner_1", "to": "gain_master"},
      {"from": "gain_master", "to": "analyser_1"},
      {"from": "analyser_1", "to": "destination"}
    ]
  }
}
```

### 11.3 当前播放的所有音频

```json
{
  "playingAudio": [
    {
      "id": "audio_001",
      "source": "bgm_normal",
      "type": "AudioBufferSource",
      "state": "playing",
      "currentTime": 32.5,
      "duration": 45.32,
      "loop": true,
      "loopStart": 0,
      "loopEnd": 45.32,
      "playbackRate": 1.0,
      "volume": 0.8,
      "pan": 0,
      "muted": false,
      "linkedFile": "assets/audio/original/bgm_normal.mp3"
    },
    {
      "id": "audio_002",
      "source": "ambient_birds",
      "state": "playing",
      "currentTime": 12.1,
      "duration": 30.0,
      "loop": true,
      "volume": 0.3,
      "pan": 0.5,
      "linkedFile": "assets/audio/original/ambient_birds.ogg"
    }
  ]
}
```

### 11.4 音频事件时间线（实时记录）

在监听期间，每次播放/暂停/停止音频都记录：

```json
{
  "audioTimeline": [
    {"time": 0.0, "event": "play", "audio": "bgm_normal", "volume": 0.8, "loop": true},
    {"time": 5.2, "event": "play", "audio": "spin_click", "volume": 0.6},
    {"time": 5.2, "event": "play", "audio": "reel_spin_loop", "volume": 0.5, "loop": true},
    {"time": 7.8, "event": "stop", "audio": "reel_spin_loop"},
    {"time": 7.8, "event": "play", "audio": "reel_stop_1", "volume": 0.7},
    {"time": 8.0, "event": "play", "audio": "reel_stop_2", "volume": 0.7},
    {"time": 8.2, "event": "play", "audio": "reel_stop_3", "volume": 0.7},
    {"time": 8.5, "event": "play", "audio": "win_normal", "volume": 0.9},
    {"time": 10.0, "event": "play", "audio": "coin_count", "volume": 0.4, "loop": true},
    {"time": 12.0, "event": "stop", "audio": "coin_count"},
    {"time": 15.3, "event": "play", "audio": "scatter_land", "volume": 1.0},
    {"time": 16.0, "event": "crossfade", "from": "bgm_normal", "to": "bgm_bonus", "duration": 1.5}
  ]
}
```

### 11.5 音频文件完整元数据

每个音频文件下载后提取：

```json
{
  "audioFiles": [
    {
      "id": "audio_bgm_normal",
      "name": "bgm_normal",
      "originalUrl": "https://static.xxx.com/.../bgm_normal.mp3",
      "localPath": "assets/audio/original/bgm_normal.mp3",
      "format": "mp3",
      "duration": 45.32,
      "sampleRate": 44100,
      "channels": 2,
      "bitRate": 128000,
      "fileSize": 725120,
      "category": "bgm",
      "usedIn": ["NormalState", "SpinState"],
      "playParameters": {
        "defaultVolume": 0.8,
        "loop": true,
        "fadeIn": 0.5,
        "fadeOut": 1.0
      }
    }
  ]
}
```

**音频分类规则**:
| 分类 | 判定规则 |
|------|---------|
| `bgm` | 时长 > 15s 且 loop=true |
| `sfx_spin` | 文件名含 spin/reel/slot |
| `sfx_win` | 文件名含 win/payout/coin |
| `sfx_ui` | 文件名含 click/button/menu |
| `sfx_special` | 文件名含 bonus/scatter/wild/free |
| `ambient` | 文件名含 ambient/bg/environment |
| `voice` | 文件名含 voice/narrator |
| `unknown` | 以上都不匹配 |

---

## 十二、资源完整导出 + 深层解包

（此部分与之前确认的设计一致，包含：纹理图集切割、Spine 解包、DragonBones 解包、场景 JSON 解析、音频格式转换、加密资源处理、BMFont 字符切割）

### 12.1 签名 URL 处理（关键）

通过 CDP 在页面上下文中执行 fetch，复用游戏的认证态：

```python
# Python 端
async def download_via_browser(ws, url, save_path):
    js = f"""
    (async () => {{
        const resp = await fetch("{url}");
        const blob = await resp.blob();
        const reader = new FileReader();
        return new Promise(resolve => {{
            reader.onloadend = () => resolve(reader.result);
            reader.readAsDataURL(blob);
        }});
    }})()
    """
    result = await cdp_evaluate(ws, js)
    # result 是 data:image/png;base64,xxx...
    # 解码 base64 保存到本地
```

---

## 十三、文件名关联系统

### 13.1 统一 ID 体系

所有数据对象都有唯一 ID，跨文件引用时使用同一 ID：

| ID 前缀 | 含义 | 示例 |
|---------|------|------|
| `node_` | 场景节点 | `node_142` |
| `comp_` | 组件实例 | `comp_256` |
| `asset_` | 资源 | `asset_sf_wild` |
| `disp_` | 显示对象 (Pixi/Egret/Laya) | `disp_001` |
| `audio_` | 音频文件 | `audio_bgm_normal` |
| `req_` | 网络请求 | `req_spin_001` |
| `ws_` | WebSocket 连接 | `ws_001` |
| `class_` | 类定义 | `class_E_MainController` |
| `script_` | 脚本文件 | `script_b4d9192613` |
| `shader_` | 着色器程序 | `shader_program_3` |

### 13.2 关联索引文件

`cross_references.json`:
```json
{
  "node_143": {
    "type": "scene_node",
    "name": "slot_item_0",
    "definedIn": "scene_tree.json",
    "components": ["comp_256"],
    "referencedAssets": ["asset_sf_wild", "asset_sf_wild_blur"],
    "referencedClasses": ["class_D_SlotItemController"],
    "referencedAudio": [],
    "usedInRequests": []
  },
  "asset_sf_wild": {
    "type": "sprite_frame",
    "name": "s_wild",
    "definedIn": "resources.json",
    "localFile": "assets/images/atlas_specials/s_wild.png",
    "sourceAtlas": "assets/images/atlas_specials/_atlas_source.png",
    "usedByNodes": ["node_143", "node_144", "node_145"],
    "usedByComponents": ["comp_256", "comp_258", "comp_260"],
    "belongsToClass": "class_D_SlotItemController",
    "propertyName": "normalSpriteFrame"
  },
  "req_spin_001": {
    "type": "network_request",
    "definedIn": "network/spin_001.json",
    "requestBinary": "network/spin_001_req.bin",
    "responseBinary": "network/spin_001_resp.bin",
    "initiatedBy": "class_E_MainController.spin()",
    "initiatedFromScript": "script_b4d9192613",
    "triggeredAudio": ["audio_spin_click", "audio_reel_spin_loop"],
    "affectedNodes": ["node_142 (slot_scroller)", "node_051 (multiplier_bar)"]
  }
}
```

---

## 十四、最终输出结构

```
GameReverser_<gameId>_<timestamp>/
│
├── report.json                    # 完整汇总（所有数据的入口）
├── cross_references.json          # 文件名关联索引（核心！）
├── stats.json                     # 统计摘要
│
├── engine/
│   └── engine_info.json           # 引擎 + 渲染 + 画布 + 性能 + 平台
│
├── scene/
│   ├── scene_tree.json            # 完整场景树（节点+变换+渲染参数）
│   ├── components.json            # 所有组件详细参数
│   ├── classes.json               # 类继承树 + 方法签名
│   └── state_machine.json         # 状态机/游戏流程
│
├── globals/
│   ├── global_variables.json      # 全局变量扫描结果
│   ├── event_listeners.json       # 事件监听器列表
│   ├── timers.json                # 定时器/调度器列表
│   └── closures.json              # 闭包变量提取结果
│
├── render/
│   ├── render_state.json          # WebGL 渲染状态快照
│   ├── shaders/                   # 着色器源码
│   │   ├── program_0.vert
│   │   ├── program_0.frag
│   │   └── ...
│   ├── particles.json             # 粒子系统参数
│   ├── tweens.json                # 动画/补间参数
│   └── screenshots/               # 游戏截图
│       └── snapshot_001.png
│
├── audio/
│   ├── audio_state.json           # Web Audio API 状态 + 节点图
│   ├── audio_timeline.json        # 音频事件时间线
│   └── audio_files.json           # 音频文件元数据
│
├── network/
│   ├── all_requests.json          # 所有 API 请求记录
│   ├── websocket_frames.json      # WebSocket 帧记录
│   ├── protocol_analysis.json     # 二进制协议对比分析
│   ├── spin_001.json              # Spin #1 元数据
│   ├── spin_001_req.bin           # Spin #1 请求二进制
│   ├── spin_001_resp.bin          # Spin #1 响应二进制
│   └── ...
│
├── storage/
│   └── browser_storage.json       # Cookie + LocalStorage + SessionStorage
│
├── scripts/
│   ├── script_index.json          # 脚本清单
│   ├── b4d9192613_framework.js    # 各模块完整源码
│   ├── 0dd866175d_communication.js
│   ├── b85c56d865_game_logic.js
│   └── ...
│
├── workers/
│   ├── worker_index.json
│   └── audio-worker.js
│
├── assets/
│   ├── images/
│   │   ├── standalone/            # 独立图片
│   │   ├── atlas_symbols/         # 图集切割后
│   │   │   ├── _atlas_source.png
│   │   │   ├── _atlas_meta.json
│   │   │   ├── h_goldpot.png
│   │   │   └── ...
│   │   └── atlas_specials/
│   ├── audio/
│   │   ├── original/              # 原始格式
│   │   └── mp3/                   # 转换后
│   ├── spine/
│   │   └── character/
│   │       ├── character.skel
│   │       ├── character.json     # 解析后可读
│   │       ├── character.atlas
│   │       ├── character.png
│   │       └── regions/           # atlas 切割
│   ├── dragonbones/
│   ├── fonts/
│   ├── configs/
│   │   ├── raw/                   # 原始 JSON
│   │   └── parsed/                # 解析后可读
│   ├── shaders/
│   ├── video/
│   └── other/
│
├── download_errors.json           # 下载失败记录
└── README.txt                     # 使用说明
```

---

## 十五、命令行参数

```
GameReverser.exe [选项]

连接:
  --port 9222              Chrome 调试端口（默认 9222）
  --chrome-path "C:\..."   手动指定 Chrome 路径
  --no-launch              不自动启动 Chrome（连接已有实例）
  --mobile                 以移动端模式启动 Chrome（默认竖屏）
  --desktop                以桌面模式启动 Chrome（1920x1080）

分析:
  --max-depth 10           场景树最大深度（默认无限）
  --no-closures            不提取闭包变量（加快速度）
  --no-source              不导出模块源码（减小输出体积）
  --spins 10               自动等待 N 次 Spin 抓包

资源:
  --no-download            只列 URL，不下载资源文件
  --no-cut                 不切割图集（只下载原始合图）
  --no-audio-convert       不转换音频格式
  --no-spine-parse         不解析 Spine 二进制

输出:
  --output ./my_dir        输出目录（默认自动生成）
  --compact                JSON 不格式化（减小体积）
  --zip                    导出后自动打 zip 包

其他:
  --verbose                显示详细日志
  --help                   显示帮助
```

---

*设计文档完毕，确认后开始编码。*
