"""Auto-detect game engine running in the page."""
from typing import Dict, Any, Optional

# JS snippet that returns engine detection result
DETECT_JS = r"""
(() => {
  const result = {engine: null, version: null, subtype: null, extras: {}};

  // 1. Cocos Creator 2.x
  if (window.cc && typeof cc.ENGINE_VERSION === 'string') {
    const major = parseInt(cc.ENGINE_VERSION.split('.')[0]);
    result.engine = major >= 3 ? 'cocos_creator_3x' : 'cocos_creator_2x';
    result.version = cc.ENGINE_VERSION;
    try {
      const rt = cc.game._renderContext ? 'WebGL' : 'Canvas';
      result.extras.renderType = cc.game.renderType === 1 ? 'WebGL' : 'Canvas';
      result.extras.frameRate = cc.game.getFrameRate();
      const canvas = cc.game.canvas;
      if (canvas) {
        result.extras.canvasWidth = canvas.width;
        result.extras.canvasHeight = canvas.height;
      }
      const gl = cc.game._renderContext;
      if (gl && gl.getParameter) {
        result.extras.glVersion = gl.getParameter(gl.VERSION);
        result.extras.glRenderer = gl.getParameter(gl.RENDERER || 0x1F01);
        result.extras.glVendor = gl.getParameter(gl.VENDOR || 0x1F00);
        const dtex = gl.getExtension('WEBGL_debug_renderer_info');
        if (dtex) {
          result.extras.gpuRenderer = gl.getParameter(dtex.UNMASKED_RENDERER_WEBGL);
          result.extras.gpuVendor = gl.getParameter(dtex.UNMASKED_VENDOR_WEBGL);
        }
        result.extras.maxTextureSize = gl.getParameter(gl.MAX_TEXTURE_SIZE);
        result.extras.maxViewportDims = gl.getParameter(gl.MAX_VIEWPORT_DIMS);
        result.extras.antialias = gl.getContextAttributes().antialias;
        result.extras.stencil = gl.getContextAttributes().stencil;
        const exts = gl.getSupportedExtensions();
        result.extras.extensions = exts ? exts.slice() : [];
      }
    } catch(e) {}
    return result;
  }

  // Cocos2d-JS (non-Creator)
  if (window.cc && !cc.ENGINE_VERSION && cc.game) {
    result.engine = 'cocos2d_js';
    result.version = cc.ENGINE_VERSION || 'unknown';
    return result;
  }

  // Pixi.js
  if (window.PIXI && PIXI.VERSION) {
    result.engine = 'pixi';
    result.version = PIXI.VERSION;
    try {
      // try to find application instance
      const apps = [];
      for (const k of Object.keys(window)) {
        try { if (window[k] && window[k].renderer && window[k].stage) apps.push(k); } catch(e) {}
      }
      result.extras.appGlobals = apps;
      if (apps.length > 0) {
        const app = window[apps[0]];
        result.extras.rendererType = app.renderer.type === 1 ? 'WebGL' : 'Canvas';
        result.extras.width = app.renderer.width;
        result.extras.height = app.renderer.height;
      }
    } catch(e) {}
    return result;
  }

  // Phaser
  if (window.Phaser && Phaser.VERSION) {
    const major = parseInt(Phaser.VERSION.split('.')[0]);
    result.engine = major >= 3 ? 'phaser3' : 'phaser2';
    result.version = Phaser.VERSION;
    try {
      for (const k of Object.keys(window)) {
        try { if (window[k] instanceof Phaser.Game) { result.extras.gameGlobal = k; break; } } catch(e) {}
      }
    } catch(e) {}
    return result;
  }

  // Egret
  if (window.egret && egret.Capabilities) {
    result.engine = 'egret';
    result.version = egret.Capabilities.engineVersion || 'unknown';
    try {
      result.extras.renderMode = egret.Capabilities.renderMode;
      const stage = egret.MainContext && egret.MainContext.instance && egret.MainContext.instance.stage;
      if (stage) {
        result.extras.stageWidth = stage.stageWidth;
        result.extras.stageHeight = stage.stageHeight;
      }
    } catch(e) {}
    return result;
  }

  // LayaAir
  if (window.Laya || window.laya) {
    const L = window.Laya || window.laya;
    result.engine = 'layaair';
    result.version = L.version || L.VERSION || 'unknown';
    try {
      if (L.stage) {
        result.extras.stageWidth = L.stage.width;
        result.extras.stageHeight = L.stage.height;
        result.extras.frameRate = L.stage.frameRate;
        result.extras.renderType = L.stage._renderType;
      }
    } catch(e) {}
    return result;
  }

  // Three.js
  if (window.THREE && THREE.REVISION) {
    result.engine = 'threejs';
    result.version = THREE.REVISION;
    return result;
  }

  // Babylon.js
  if (window.BABYLON && BABYLON.Engine) {
    result.engine = 'babylon';
    result.version = BABYLON.Engine.Version || 'unknown';
    return result;
  }

  // Unity WebGL
  if (window.unityInstance || window.UnityLoader || document.querySelector('[src*="UnityLoader"]') || document.querySelector('[src*="unity"]')) {
    result.engine = 'unity_webgl';
    result.version = 'unknown';
    try {
      if (window.unityInstance && unityInstance.Module) {
        result.extras.wasmMemory = unityInstance.Module.HEAPU8 ? unityInstance.Module.HEAPU8.length : 0;
      }
    } catch(e) {}
    return result;
  }

  // CreateJS
  if (window.createjs && createjs.Stage) {
    result.engine = 'createjs';
    result.version = createjs.version || 'unknown';
    return result;
  }

  // Check for GSAP
  if (window.gsap || window.TweenMax) {
    result.extras.hasGSAP = true;
  }

  // Unknown engine — gather what we can
  result.engine = 'unknown';
  result.version = null;
  // Check for canvas
  const canvases = document.querySelectorAll('canvas');
  if (canvases.length > 0) {
    result.extras.canvasCount = canvases.length;
    const c = canvases[0];
    result.extras.canvasWidth = c.width;
    result.extras.canvasHeight = c.height;
    const ctx = c.getContext('webgl') || c.getContext('webgl2') || c.getContext('2d');
    if (ctx && ctx.getParameter) {
      result.extras.renderType = ctx.getParameter(ctx.VERSION) ? 'WebGL' : 'Canvas';
      result.extras.glVersion = ctx.getParameter(ctx.VERSION);
    } else if (ctx) {
      result.extras.renderType = 'Canvas2D';
    }
  }
  return result;
})()
"""


async def detect_engine(cdp) -> Dict[str, Any]:
    """Detect which game engine is running. Returns detection result dict."""
    result = await cdp.evaluate(DETECT_JS)
    if result is None:
        return {"engine": "unknown", "version": None, "subtype": None, "extras": {}}
    return result
