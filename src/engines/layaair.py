"""Deep extractor for LayaAir games."""

LAYAAIR_EXTRACT_JS = r"""
(() => {
  const L = window.Laya || window.laya;
  if (!L) return null;
  const result = {displayTree: null, loaderResources: [], renderInfo: {}, animations: []};

  // Render info
  try {
    result.renderInfo = {
      version: L.version || L.VERSION || 'unknown',
      stageWidth: L.stage ? L.stage.width : 0,
      stageHeight: L.stage ? L.stage.height : 0,
      frameRate: L.stage ? L.stage.frameRate : 0,
      renderType: L.stage ? L.stage._renderType : 'unknown',
      designWidth: L.stage ? L.stage.designWidth : 0,
      designHeight: L.stage ? L.stage.designHeight : 0,
    };
  } catch(e) {}

  // Display tree
  try {
    if (L.stage) {
      let nodeId = 0;
      function dumpNode(obj, depth) {
        if (!obj || depth > 50) return null;
        const type = obj.constructor ? obj.constructor.name : 'Unknown';
        const d = {
          id: 'laya_' + (nodeId++),
          type,
          name: obj.name || '',
          visible: obj.visible !== false,
          x: obj.x || 0, y: obj.y || 0,
          scaleX: obj.scaleX || 1, scaleY: obj.scaleY || 1,
          rotation: obj.rotation || 0,
          alpha: obj.alpha,
          width: obj.width || 0, height: obj.height || 0,
        };
        // Image/texture
        if (obj.skin) d.skin = obj.skin;
        if (obj.texture) d.hasTexture = true;
        // Text
        if (obj.text !== undefined && type.includes('Label') || type.includes('Text')) {
          d.text = obj.text;
          d.fontSize = obj.fontSize;
          d.color = obj.color;
          d.font = obj.font;
        }
        // Children
        if (obj._children && obj._children.length > 0) {
          d.children = [];
          for (const child of obj._children) {
            const c = dumpNode(child, depth + 1);
            if (c) d.children.push(c);
          }
        }
        return d;
      }
      result.displayTree = dumpNode(L.stage, 0);
    }
  } catch(e) {}

  // Loader resources
  try {
    if (L.loader && L.loader._loadedMap) {
      for (const [url, res] of Object.entries(L.loader._loadedMap)) {
        result.loaderResources.push({url, type: typeof res});
      }
    }
  } catch(e) {}

  return result;
})()
"""


class LayaAirExtractor:
    def __init__(self, cdp):
        self.cdp = cdp

    async def extract_all(self) -> dict:
        result = await self.cdp.evaluate(LAYAAIR_EXTRACT_JS)
        return result or {}
