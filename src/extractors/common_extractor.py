"""Common (engine-agnostic) extractors — JS sources, globals, events, timers, WebGL, storage, audio."""

# ─────────────────── JS Source Extraction ───────────────────
EXTRACT_SCRIPTS_JS = r"""
(() => {
  // Gather all script info from performance API
  const entries = performance.getEntriesByType('resource').filter(r => r.initiatorType === 'script' || r.name.endsWith('.js'));
  return entries.map(e => ({
    url: e.name,
    duration: Math.round(e.duration * 100) / 100,
    transferSize: e.transferSize || 0,
    encodedBodySize: e.encodedBodySize || 0,
    decodedBodySize: e.decodedBodySize || 0,
  }));
})()
"""

# ─────────────────── Global Variable Scan ───────────────────
SCAN_GLOBALS_JS = r"""
(() => {
  // Baseline browser globals (approximate)
  const builtins = new Set([
    'window','self','document','location','navigator','screen','history',
    'chrome','performance','console','alert','confirm','prompt',
    'setTimeout','setInterval','clearTimeout','clearInterval',
    'requestAnimationFrame','cancelAnimationFrame',
    'fetch','XMLHttpRequest','WebSocket','Worker',
    'Array','Object','String','Number','Boolean','Function','Symbol',
    'Map','Set','WeakMap','WeakSet','Promise','Proxy','Reflect',
    'JSON','Math','Date','RegExp','Error','TypeError','RangeError',
    'parseInt','parseFloat','isNaN','isFinite','undefined','NaN','Infinity',
    'encodeURIComponent','decodeURIComponent','encodeURI','decodeURI',
    'atob','btoa','eval','escape','unescape',
    'Blob','File','FileReader','FormData','URL','URLSearchParams',
    'HTMLElement','HTMLDocument','Element','Node','Event','EventTarget',
    'MutationObserver','ResizeObserver','IntersectionObserver',
    'Image','Audio','Video','Canvas','CanvasRenderingContext2D',
    'WebGLRenderingContext','WebGL2RenderingContext',
    'AudioContext','OfflineAudioContext',
    'TextEncoder','TextDecoder','crypto','caches','indexedDB','localStorage','sessionStorage',
    'getComputedStyle','matchMedia','open','close','focus','blur','print','scroll','scrollTo',
    'postMessage','onmessage','onerror','onload',
    'visualViewport','devicePixelRatio','innerWidth','innerHeight','outerWidth','outerHeight',
    'screenX','screenY','scrollX','scrollY','pageXOffset','pageYOffset',
    'frames','parent','top','opener','length','name','closed','status','toolbar','menubar','personalbar','scrollbars','statusbar',
    'customElements','cdc_adoQpoasnfa76pfcZLmcfl_Array','cdc_adoQpoasnfa76pfcZLmcfl_JSON','cdc_adoQpoasnfa76pfcZLmcfl_Object','cdc_adoQpoasnfa76pfcZLmcfl_Promise','cdc_adoQpoasnfa76pfcZLmcfl_Proxy','cdc_adoQpoasnfa76pfcZLmcfl_Symbol',
  ]);
  const results = [];
  for (const key of Object.getOwnPropertyNames(window)) {
    if (builtins.has(key)) continue;
    if (key.startsWith('__') && key.endsWith('__')) continue;
    if (key.startsWith('on')) continue; // event handlers
    if (key.startsWith('webkit') || key.startsWith('chrome')) continue;
    try {
      const val = window[key];
      if (val === undefined || val === null) continue;
      const t = typeof val;
      let category = 'unknown';
      let preview = '';
      let constructorName = '';
      let keys = [];

      if (t === 'function') {
        constructorName = 'Function';
        preview = `function ${val.name || 'anonymous'}(${val.length} params)`;
        category = 'function';
      } else if (t === 'object') {
        constructorName = val.constructor ? val.constructor.name : 'Object';
        try { keys = Object.keys(val).slice(0, 30); } catch(e) {}
        preview = `${constructorName} {${keys.slice(0, 5).join(', ')}${keys.length > 5 ? ', ...' : ''}}`;
        // categorize
        const allKeys = keys.join(' ').toLowerCase();
        if (allKeys.includes('scene') || allKeys.includes('stage') || allKeys.includes('renderer') || allKeys.includes('canvas'))
          category = 'game_instance';
        else if (allKeys.includes('config') || allKeys.includes('setting') || allKeys.includes('option'))
          category = 'game_config';
        else if (allKeys.includes('state') || allKeys.includes('status') || allKeys.includes('balance') || allKeys.includes('score'))
          category = 'game_state';
        else if (allKeys.includes('fetch') || allKeys.includes('xhr') || allKeys.includes('socket') || allKeys.includes('api') || allKeys.includes('request'))
          category = 'communication';
        else if (allKeys.includes('system') || allKeys.includes('require') || allKeys.includes('define') || allKeys.includes('exports') || allKeys.includes('register'))
          category = 'module_system';
        else if (constructorName.includes('cc') || constructorName.includes('PIXI') || constructorName.includes('Phaser'))
          category = 'framework';
        else
          category = 'game_object';
      } else {
        preview = String(val).substring(0, 200);
        category = 'primitive';
      }

      results.push({
        name: key,
        type: t,
        constructorName: constructorName,
        category: category,
        preview: preview,
        keyCount: keys.length,
        keys: keys,
      });
    } catch(e) {}
  }
  return results;
})()
"""

# ─────────────────── Event Listeners (via CDP) ───────────────────
# We use CDP DOMDebugger.getEventListeners after getting document node

# ─────────────────── Storage ───────────────────
EXTRACT_STORAGE_JS = r"""
(() => {
  const result = { localStorage: {}, sessionStorage: {}, cookies: document.cookie };
  try {
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      result.localStorage[k] = localStorage.getItem(k);
    }
  } catch(e) {}
  try {
    for (let i = 0; i < sessionStorage.length; i++) {
      const k = sessionStorage.key(i);
      result.sessionStorage[k] = sessionStorage.getItem(k);
    }
  } catch(e) {}
  return result;
})()
"""

# ─────────────────── Audio System ───────────────────
EXTRACT_AUDIO_JS = r"""
(() => {
  const result = {audioContexts: [], htmlAudioElements: []};
  // Check for AudioContext instances on common paths
  const ctxPaths = [];
  try {
    if (window.cc && cc.audioEngine) {
      ctxPaths.push({path: 'cc.audioEngine', obj: cc.audioEngine});
    }
  } catch(e) {}
  // Find AudioContext via prototype
  try {
    const origAC = window.AudioContext || window.webkitAudioContext;
    // Check if we can find the context
    if (origAC) {
      // Try to find it on common globals
      for (const key of Object.keys(window)) {
        try {
          const val = window[key];
          if (val instanceof origAC) {
            result.audioContexts.push({
              globalName: key,
              state: val.state,
              sampleRate: val.sampleRate,
              currentTime: val.currentTime,
              baseLatency: val.baseLatency || null,
            });
          }
        } catch(e) {}
      }
    }
  } catch(e) {}
  // HTML Audio elements
  try {
    document.querySelectorAll('audio').forEach((el, i) => {
      result.htmlAudioElements.push({
        index: i,
        src: el.src,
        currentTime: el.currentTime,
        duration: el.duration,
        paused: el.paused,
        loop: el.loop,
        volume: el.volume,
        muted: el.muted,
      });
    });
  } catch(e) {}
  return result;
})()
"""

# ─────────────────── WebGL Render State ───────────────────
EXTRACT_WEBGL_STATE_JS = r"""
(() => {
  const canvases = document.querySelectorAll('canvas');
  if (!canvases.length) return null;
  const canvas = canvases[0];
  const gl = canvas.getContext('webgl') || canvas.getContext('webgl2');
  if (!gl) return {renderType: 'Canvas2D', canvasWidth: canvas.width, canvasHeight: canvas.height};

  const result = {
    renderType: gl instanceof WebGL2RenderingContext ? 'WebGL2' : 'WebGL',
    canvasWidth: canvas.width,
    canvasHeight: canvas.height,
    viewport: gl.getParameter(gl.VIEWPORT),
    clearColor: gl.getParameter(gl.COLOR_CLEAR_VALUE),
    blendEnabled: gl.isEnabled(gl.BLEND),
    depthTestEnabled: gl.isEnabled(gl.DEPTH_TEST),
    stencilTestEnabled: gl.isEnabled(gl.STENCIL_TEST),
    scissorTestEnabled: gl.isEnabled(gl.SCISSOR_TEST),
    activeTexture: gl.getParameter(gl.ACTIVE_TEXTURE) - gl.TEXTURE0,
    maxTextureUnits: gl.getParameter(gl.MAX_TEXTURE_IMAGE_UNITS),
    currentProgram: gl.getParameter(gl.CURRENT_PROGRAM) ? true : false,
    boundFramebuffer: gl.getParameter(gl.FRAMEBUFFER_BINDING) ? true : false,
  };

  // Get blend func
  if (result.blendEnabled) {
    const blendNames = {0: 'ZERO', 1: 'ONE', 0x0300: 'SRC_COLOR', 0x0301: 'ONE_MINUS_SRC_COLOR',
      0x0302: 'SRC_ALPHA', 0x0303: 'ONE_MINUS_SRC_ALPHA', 0x0304: 'DST_ALPHA',
      0x0305: 'ONE_MINUS_DST_ALPHA', 0x0306: 'DST_COLOR', 0x0307: 'ONE_MINUS_DST_COLOR'};
    result.blendSrcRGB = blendNames[gl.getParameter(gl.BLEND_SRC_RGB)] || gl.getParameter(gl.BLEND_SRC_RGB);
    result.blendDstRGB = blendNames[gl.getParameter(gl.BLEND_DST_RGB)] || gl.getParameter(gl.BLEND_DST_RGB);
  }

  return result;
})()
"""

# ─────────────────── Resource URLs from Performance API ───────────────────
EXTRACT_RESOURCE_URLS_JS = r"""
(() => {
  return performance.getEntriesByType('resource').map(r => ({
    url: r.name,
    type: r.initiatorType,
    transferSize: r.transferSize || 0,
    decodedBodySize: r.decodedBodySize || 0,
    duration: Math.round(r.duration * 100) / 100,
  }));
})()
"""


class CommonExtractor:
    """Engine-agnostic data extractor."""

    def __init__(self, cdp):
        self.cdp = cdp

    async def extract_all(self) -> dict:
        """Run all common extractions in parallel where possible."""
        import asyncio
        scripts_t = self.cdp.evaluate(EXTRACT_SCRIPTS_JS)
        globals_t = self.cdp.evaluate(SCAN_GLOBALS_JS)
        storage_t = self.cdp.evaluate(EXTRACT_STORAGE_JS)
        audio_t = self.cdp.evaluate(EXTRACT_AUDIO_JS)
        webgl_t = self.cdp.evaluate(EXTRACT_WEBGL_STATE_JS)
        resources_t = self.cdp.evaluate(EXTRACT_RESOURCE_URLS_JS)

        results = await asyncio.gather(
            scripts_t, globals_t, storage_t, audio_t, webgl_t, resources_t,
            return_exceptions=True,
        )

        def safe(idx):
            r = results[idx]
            if isinstance(r, Exception):
                return None
            return r

        return {
            "scripts": safe(0) or [],
            "globalVariables": safe(1) or [],
            "storage": safe(2) or {},
            "audio": safe(3) or {},
            "webglState": safe(4),
            "resourceUrls": safe(5) or [],
        }

    async def extract_all_script_sources(self) -> list:
        """Use CDP Debugger to get full source of all scripts."""
        # Enable debugger to get scriptParsed events
        scripts = []
        collected = []

        def on_parsed(params):
            url = params.get("url", "")
            if url and not url.startswith("chrome") and not url.startswith("devtools"):
                collected.append({
                    "scriptId": params["scriptId"],
                    "url": url,
                    "startLine": params.get("startLine", 0),
                    "endLine": params.get("endLine", 0),
                    "hash": params.get("hash", ""),
                    "sourceMapURL": params.get("sourceMapURL", ""),
                    "hasSourceURL": params.get("hasSourceURL", False),
                    "length": params.get("length", 0),
                })

        self.cdp.on("Debugger.scriptParsed", on_parsed)
        await self.cdp.send("Debugger.enable")
        # Wait a bit for events
        import asyncio
        await asyncio.sleep(1)
        self.cdp.off("Debugger.scriptParsed")

        # Get source for each script
        for info in collected:
            try:
                result = await self.cdp.send("Debugger.getScriptSource", {"scriptId": info["scriptId"]})
                if result:
                    info["source"] = result.get("scriptSource", "")
                    info["sourceLength"] = len(info["source"])
            except Exception:
                info["source"] = None
                info["sourceLength"] = 0
            scripts.append(info)

        await self.cdp.send("Debugger.disable")
        return scripts

    async def extract_cookies(self) -> list:
        """Get all cookies via CDP."""
        result = await self.cdp.send("Network.getAllCookies")
        return result.get("cookies", []) if result else []

    async def take_screenshot(self) -> str:
        """Take game screenshot, return base64 PNG."""
        return await self.cdp.take_screenshot()
