"""Deep extractor for Egret games."""

EGRET_EXTRACT_JS = r"""
(() => {
  if (!window.egret) return null;
  const result = {displayTree: null, resources: [], dragonBones: [], renderInfo: {}};

  // Render info
  try {
    result.renderInfo = {
      engineVersion: egret.Capabilities.engineVersion || 'unknown',
      renderMode: egret.Capabilities.renderMode,
      language: egret.Capabilities.language,
      os: egret.Capabilities.os,
      isMobile: egret.Capabilities.isMobile,
    };
    const stage = egret.lifecycle && egret.lifecycle.stage ? egret.lifecycle.stage : null;
    if (stage) {
      result.renderInfo.stageWidth = stage.stageWidth;
      result.renderInfo.stageHeight = stage.stageHeight;
      result.renderInfo.frameRate = stage.frameRate;
    }
  } catch(e) {}

  // Display tree
  try {
    const stage = egret.lifecycle && egret.lifecycle.stage ? egret.lifecycle.stage : null;
    if (stage) {
      let nodeId = 0;
      function dumpDisplay(obj, depth) {
        if (!obj || depth > 50) return null;
        const type = obj instanceof egret.Bitmap ? 'Bitmap'
          : obj instanceof egret.TextField ? 'TextField'
          : obj instanceof egret.Shape ? 'Shape'
          : obj instanceof egret.Sprite ? 'Sprite'
          : obj instanceof egret.DisplayObjectContainer ? 'Container'
          : 'DisplayObject';
        const d = {
          id: 'egret_' + (nodeId++),
          type,
          name: obj.name || '',
          visible: obj.visible !== false,
          x: obj.x || 0, y: obj.y || 0,
          scaleX: obj.scaleX || 1, scaleY: obj.scaleY || 1,
          rotation: obj.rotation || 0,
          alpha: obj.alpha,
          width: obj.width || 0, height: obj.height || 0,
        };
        if (type === 'Bitmap' && obj.texture) {
          d.textureUrl = obj.texture._bitmapData ? obj.texture._bitmapData.source : '';
        }
        if (type === 'TextField') {
          d.text = obj.text || '';
          d.textColor = obj.textColor;
          d.size = obj.size;
          d.fontFamily = obj.fontFamily;
        }
        if (obj.$children && obj.$children.length > 0) {
          d.children = [];
          for (const child of obj.$children) {
            const c = dumpDisplay(child, depth + 1);
            if (c) d.children.push(c);
          }
        }
        return d;
      }
      result.displayTree = dumpDisplay(stage, 0);
    }
  } catch(e) {}

  // Resources (RES)
  try {
    if (window.RES && RES.config) {
      const groups = RES.config.config ? RES.config.config.groups : [];
      const resources = RES.config.config ? RES.config.config.resources : {};
      result.resources = Object.values(resources || {}).map(r => ({
        name: r.name, type: r.type, url: r.url,
      }));
    }
  } catch(e) {}

  // DragonBones
  try {
    if (window.dragonBones && dragonBones.EgretFactory) {
      const factory = dragonBones.EgretFactory.factory;
      if (factory && factory._dragonBonesDataMap) {
        for (const [key, data] of Object.entries(factory._dragonBonesDataMap)) {
          const armatures = data.armatures ? Object.keys(data.armatures) : [];
          result.dragonBones.push({key, armatureCount: armatures.length, armatures});
        }
      }
    }
  } catch(e) {}

  return result;
})()
"""


class EgretExtractor:
    def __init__(self, cdp):
        self.cdp = cdp

    async def extract_all(self) -> dict:
        result = await self.cdp.evaluate(EGRET_EXTRACT_JS)
        return result or {}
