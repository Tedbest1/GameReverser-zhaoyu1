"""Deep extractor for Pixi.js games."""

PIXI_DISPLAY_TREE_JS = r"""
(() => {
  if (!window.PIXI) return null;
  // Find app instance
  let app = null;
  for (const k of Object.keys(window)) {
    try {
      const v = window[k];
      if (v && v.renderer && v.stage && v.stage instanceof PIXI.Container) { app = v; break; }
    } catch(e) {}
  }
  if (!app) return null;

  let nodeId = 0;
  function dumpObject(obj, depth) {
    if (!obj || depth > 50) return null;
    const id = 'pixi_' + (nodeId++);
    const type = obj.constructor ? obj.constructor.name : 'Unknown';
    const result = {
      id,
      name: obj.name || '',
      type,
      visible: obj.visible !== false,
      transform: {
        x: obj.x || 0, y: obj.y || 0,
        scaleX: obj.scale ? obj.scale.x : 1, scaleY: obj.scale ? obj.scale.y : 1,
        rotation: obj.rotation || 0,
        pivot: obj.pivot ? {x: obj.pivot.x, y: obj.pivot.y} : null,
        skew: obj.skew ? {x: obj.skew.x, y: obj.skew.y} : null,
      },
      alpha: obj.alpha,
      worldAlpha: obj.worldAlpha,
      interactive: obj.interactive || false,
      buttonMode: obj.buttonMode || false,
    };

    // Sprite texture
    if (obj.texture) {
      try {
        result.texture = {
          valid: obj.texture.valid,
          width: obj.texture.width,
          height: obj.texture.height,
          frameX: obj.texture.frame ? obj.texture.frame.x : 0,
          frameY: obj.texture.frame ? obj.texture.frame.y : 0,
          frameWidth: obj.texture.frame ? obj.texture.frame.width : 0,
          frameHeight: obj.texture.frame ? obj.texture.frame.height : 0,
        };
        if (obj.texture.baseTexture && obj.texture.baseTexture.resource) {
          result.texture.url = obj.texture.baseTexture.resource.url || '';
        }
      } catch(e) {}
    }

    // Text
    if (type === 'Text' || type === 'BitmapText') {
      result.text = obj.text || '';
      if (obj.style) {
        result.textStyle = {
          fontFamily: obj.style.fontFamily,
          fontSize: obj.style.fontSize,
          fill: obj.style.fill,
          align: obj.style.align,
          wordWrap: obj.style.wordWrap,
        };
      }
    }

    // Filters
    if (obj.filters && obj.filters.length > 0) {
      result.filters = obj.filters.map(f => ({
        type: f.constructor ? f.constructor.name : 'Filter',
        enabled: f.enabled !== false,
      }));
    }

    // Mask
    if (obj.mask) {
      result.hasMask = true;
    }

    // Children
    if (obj.children && obj.children.length > 0) {
      result.children = [];
      for (const child of obj.children) {
        const c = dumpObject(child, depth + 1);
        if (c) result.children.push(c);
      }
      result.childCount = obj.children.length;
    }

    return result;
  }

  const tree = dumpObject(app.stage, 0);

  // Renderer info
  const rendererInfo = {
    type: app.renderer.type === 1 ? 'WebGL' : 'Canvas',
    width: app.renderer.width,
    height: app.renderer.height,
    resolution: app.renderer.resolution,
    backgroundColor: app.renderer.backgroundColor,
    roundPixels: app.renderer.roundPixels || false,
  };

  // Texture cache
  const textures = [];
  try {
    const tc = PIXI.utils.TextureCache || {};
    for (const [key, tex] of Object.entries(tc)) {
      textures.push({
        key,
        width: tex.width,
        height: tex.height,
        valid: tex.valid,
        url: tex.baseTexture && tex.baseTexture.resource ? tex.baseTexture.resource.url : '',
      });
    }
  } catch(e) {}

  // Loader resources
  const loaderResources = [];
  try {
    const lr = PIXI.Loader && PIXI.Loader.shared ? PIXI.Loader.shared.resources : {};
    for (const [name, res] of Object.entries(lr)) {
      loaderResources.push({
        name,
        url: res.url,
        type: res.type,
        loadType: res.loadType,
        metadata: res.metadata || {},
      });
    }
  } catch(e) {}

  // Ticker
  const tickerInfo = {};
  try {
    if (app.ticker) {
      tickerInfo.FPS = Math.round(app.ticker.FPS);
      tickerInfo.deltaTime = app.ticker.deltaTime;
      tickerInfo.elapsedMS = app.ticker.elapsedMS;
      tickerInfo.speed = app.ticker.speed;
    }
  } catch(e) {}

  return {displayTree: tree, rendererInfo, textures, loaderResources, tickerInfo};
})()
"""


class PixiExtractor:
    def __init__(self, cdp):
        self.cdp = cdp

    async def extract_all(self) -> dict:
        result = await self.cdp.evaluate(PIXI_DISPLAY_TREE_JS)
        if result is None:
            return {"displayTree": None, "rendererInfo": {}, "textures": [], "loaderResources": [], "tickerInfo": {}}
        return result
