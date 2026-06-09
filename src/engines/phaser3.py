"""Deep extractor for Phaser 3 games."""

PHASER3_EXTRACT_JS = r"""
(() => {
  if (!window.Phaser) return null;
  // Find game instance
  let game = null;
  for (const k of Object.keys(window)) {
    try { if (window[k] instanceof Phaser.Game) { game = window[k]; break; } } catch(e) {}
  }
  if (!game) return null;

  const result = {scenes: [], rendererInfo: {}, textures: [], cache: {}, tweens: [], sounds: []};

  // Renderer
  try {
    result.rendererInfo = {
      type: game.renderer.type === Phaser.WEBGL ? 'WebGL' : 'Canvas',
      width: game.renderer.width,
      height: game.renderer.height,
      resolution: game.renderer.resolution,
      drawCount: game.renderer.drawCount || 0,
    };
  } catch(e) {}

  // Scenes
  try {
    for (const scene of game.scene.scenes) {
      const si = {
        key: scene.scene ? scene.scene.key : '',
        active: scene.scene ? scene.scene.active : false,
        visible: scene.scene ? scene.scene.visible : false,
        gameObjects: [],
        cameraInfo: null,
      };
      // Game objects
      if (scene.children && scene.children.list) {
        let objId = 0;
        function dumpObj(obj, depth) {
          if (!obj || depth > 30) return null;
          const o = {
            id: 'phaser_' + (objId++),
            type: obj.type || (obj.constructor ? obj.constructor.name : 'Unknown'),
            name: obj.name || '',
            active: obj.active !== false,
            visible: obj.visible !== false,
            x: obj.x || 0, y: obj.y || 0,
            scaleX: obj.scaleX || 1, scaleY: obj.scaleY || 1,
            rotation: obj.rotation || 0,
            alpha: obj.alpha,
            depth: obj.depth || 0,
          };
          if (obj.texture && obj.texture.key) {
            o.textureKey = obj.texture.key;
            o.textureFrame = obj.frame ? obj.frame.name : '';
          }
          if (obj.text !== undefined) o.text = obj.text;
          if (obj.children && obj.children.length > 0) {
            o.children = [];
            for (const child of obj.children) {
              const c = dumpObj(child, depth + 1);
              if (c) o.children.push(c);
            }
          }
          return o;
        }
        for (const obj of scene.children.list) {
          const o = dumpObj(obj, 0);
          if (o) si.gameObjects.push(o);
        }
      }
      // Camera
      try {
        if (scene.cameras && scene.cameras.main) {
          const cam = scene.cameras.main;
          si.cameraInfo = {x: cam.x, y: cam.y, width: cam.width, height: cam.height, zoom: cam.zoom, rotation: cam.rotation};
        }
      } catch(e) {}
      result.scenes.push(si);
    }
  } catch(e) {}

  // Textures
  try {
    const tm = game.textures;
    for (const key of tm.getTextureKeys()) {
      const tex = tm.get(key);
      result.textures.push({
        key,
        frameTotal: tex.frameTotal,
        source: tex.source && tex.source[0] ? {width: tex.source[0].width, height: tex.source[0].height} : null,
      });
    }
  } catch(e) {}

  // Cache stats
  try {
    const types = ['image', 'audio', 'json', 'text', 'binary', 'html', 'bitmapFont', 'shader'];
    for (const t of types) {
      try { result.cache[t] = game.cache[t] ? game.cache[t].entries.size : 0; } catch(e) {}
    }
  } catch(e) {}

  // Sounds
  try {
    if (game.sound && game.sound.sounds) {
      for (const s of game.sound.sounds) {
        result.sounds.push({
          key: s.key, playing: s.isPlaying, loop: s.loop,
          volume: s.volume, duration: s.duration, seek: s.seek,
        });
      }
    }
  } catch(e) {}

  return result;
})()
"""


class Phaser3Extractor:
    def __init__(self, cdp):
        self.cdp = cdp

    async def extract_all(self) -> dict:
        result = await self.cdp.evaluate(PHASER3_EXTRACT_JS)
        return result or {}
