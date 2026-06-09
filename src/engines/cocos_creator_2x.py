"""Deep extractor for Cocos Creator 2.x games."""

# ─────────────────── Scene Tree ───────────────────
SCENE_TREE_JS = r"""
((maxDepth) => {
  if (!window.cc || !cc.director) return null;
  const scene = cc.director.getScene();
  if (!scene) return null;

  let nodeId = 0;
  function dumpNode(node, depth, parentId) {
    if (!node) return null;
    const id = 'node_' + (nodeId++);
    const comps = [];
    if (node._components) {
      for (const c of node._components) {
        if (!c) continue;
        const compId = 'comp_' + comps.length + '_' + id;
        const className = c.constructor ? c.constructor.name : 'Unknown';
        const props = {};
        const methods = [];
        // Extract properties
        try {
          for (const k of Object.keys(c)) {
            if (k.startsWith('_') && k !== '_name') continue;
            try {
              const v = c[k];
              const t = typeof v;
              if (t === 'function') continue;
              if (v === null || v === undefined) { props[k] = {type: 'null', value: null}; continue; }
              if (t === 'number' || t === 'boolean' || t === 'string') {
                props[k] = {type: t, value: t === 'string' ? v.substring(0, 500) : v};
              } else if (v instanceof cc.Node) {
                props[k] = {type: 'cc.Node', value: v.name, nodePath: getPath(v)};
              } else if (v && v._uuid) {
                props[k] = {type: v.constructor ? v.constructor.name : 'Asset', uuid: v._uuid, name: v.name || v._name || ''};
              } else if (Array.isArray(v)) {
                props[k] = {type: 'Array', length: v.length, preview: v.slice(0, 3).map(x => typeof x === 'object' ? (x && x.name || x && x.constructor && x.constructor.name || 'obj') : String(x).substring(0, 50))};
              } else if (t === 'object') {
                const ok = Object.keys(v).slice(0, 10);
                props[k] = {type: v.constructor ? v.constructor.name : 'Object', keys: ok};
              }
            } catch(e) {}
          }
        } catch(e) {}
        // Extract methods from prototype
        try {
          const proto = Object.getPrototypeOf(c);
          if (proto) {
            for (const m of Object.getOwnPropertyNames(proto)) {
              if (m === 'constructor' || m.startsWith('_')) continue;
              if (typeof proto[m] === 'function') {
                const fn = proto[m];
                methods.push({name: m, params: fn.length, codeLength: fn.toString().length, codePreview: fn.toString().substring(0, 300)});
              }
            }
          }
        } catch(e) {}
        comps.push({id: compId, className, enabled: c.enabled !== false, properties: props, methods});
      }
    }

    const result = {
      id,
      name: node.name || '',
      active: node.active !== false,
      transform: {
        position: {x: node.x || 0, y: node.y || 0},
        scale: {x: node.scaleX || 1, y: node.scaleY || 1},
        rotation: node.angle || node.rotation || 0,
        anchor: node.anchorX !== undefined ? {x: node.anchorX, y: node.anchorY} : null,
        size: {width: node.width || 0, height: node.height || 0},
        skew: {x: node.skewX || 0, y: node.skewY || 0},
      },
      rendering: {
        opacity: node.opacity !== undefined ? node.opacity : 255,
        color: node.color ? {r: node.color.r, g: node.color.g, b: node.color.b} : null,
        zIndex: node.zIndex || 0,
      },
      parentId: parentId,
      childCount: node.childrenCount || (node.children ? node.children.length : 0),
      components: comps,
    };

    if (depth < maxDepth && node.children) {
      result.children = [];
      for (const child of node.children) {
        const c = dumpNode(child, depth + 1, id);
        if (c) result.children.push(c);
      }
    }
    return result;
  }

  function getPath(node) {
    const parts = [];
    let n = node;
    while (n) { parts.unshift(n.name || ''); n = n.parent; }
    return parts.join('/');
  }

  return dumpNode(scene, 0, null);
})(100)
"""

# ─────────────────── Assets ───────────────────
EXTRACT_ASSETS_JS = r"""
(() => {
  if (!window.cc || !cc.assetManager) return [];
  const assets = [];
  cc.assetManager.assets.forEach((asset, uuid) => {
    if (!asset) return;
    // Determine real type via instanceof (constructor names are obfuscated)
    let realType = 'Unknown';
    try {
      if (asset instanceof cc.SpriteFrame) realType = 'SpriteFrame';
      else if (asset instanceof cc.Texture2D) realType = 'Texture2D';
      else if (asset instanceof cc.AudioClip) realType = 'AudioClip';
      else if (asset instanceof cc.AnimationClip) realType = 'AnimationClip';
      else if (asset instanceof cc.JsonAsset) realType = 'JsonAsset';
      else if (asset instanceof cc.Prefab) realType = 'Prefab';
      else if (asset instanceof cc.SpriteAtlas) realType = 'SpriteAtlas';
      else if (asset instanceof cc.BitmapFont) realType = 'BitmapFont';
      else if (asset instanceof cc.LabelAtlas) realType = 'LabelAtlas';
      else if (asset instanceof cc.Material) realType = 'Material';
      else if (asset instanceof cc.EffectAsset) realType = 'EffectAsset';
      else if (asset instanceof cc.TextAsset) realType = 'TextAsset';
      else if (asset instanceof cc.BufferAsset) realType = 'BufferAsset';
      else if (asset instanceof cc.SceneAsset) realType = 'SceneAsset';
      else if (asset instanceof cc.Asset) realType = 'Asset';
      else realType = asset.constructor ? asset.constructor.name : 'Unknown';
    } catch(e) {
      realType = asset.constructor ? asset.constructor.name : 'Unknown';
    }
    // Also try sp.SkeletonData
    try { if (window.sp && asset instanceof sp.SkeletonData) realType = 'SkeletonData'; } catch(e) {}
    try { if (window.dragonBones && asset instanceof dragonBones.DragonBonesAsset) realType = 'DragonBonesAsset'; } catch(e) {}

    const entry = {
      uuid: uuid,
      name: asset.name || asset._name || '',
      type: realType,
      nativeUrl: asset.nativeUrl || null,
      loaded: asset.loaded !== false,
      refCount: asset.refCount || 0,
    };
    // Type-specific fields
    const typeName = realType;
    if (typeName === 'SpriteFrame') {
      try {
        const rect = asset._rect || asset.rect;
        entry.rect = rect ? {x: rect.x, y: rect.y, width: rect.width, height: rect.height} : null;
        entry.rotated = asset._rotated || asset.rotated || false;
        entry.offset = asset._offset ? {x: asset._offset.x, y: asset._offset.y} : null;
        entry.originalSize = asset._originalSize ? {width: asset._originalSize.width, height: asset._originalSize.height} : null;
        if (asset._texture) {
          entry.textureUuid = asset._texture._uuid || '';
          entry.textureWidth = asset._texture.width || 0;
          entry.textureHeight = asset._texture.height || 0;
        }
      } catch(e) {}
    } else if (typeName === 'Texture2D') {
      entry.width = asset.width || 0;
      entry.height = asset.height || 0;
      entry.hasMipmap = asset._hasMipmap || false;
    } else if (typeName === 'AudioClip') {
      entry.duration = asset.duration || asset._duration || 0;
      entry.loadMode = asset.loadMode || 0;
    } else if (typeName === 'AnimationClip') {
      entry.duration = asset.duration || asset._duration || 0;
      entry.sample = asset.sample || 60;
      entry.speed = asset.speed || 1;
      entry.wrapMode = asset.wrapMode || 0;
      try {
        entry.curveCount = asset._curves ? asset._curves.length : (asset.curveData ? Object.keys(asset.curveData).length : 0);
      } catch(e) { entry.curveCount = 0; }
      try {
        entry.events = asset.events ? asset.events.map(e => ({time: e.frame, func: e.func, params: e.params})) : [];
      } catch(e) { entry.events = []; }
    } else if (typeName === 'SkeletonData' || typeName.includes('Skeleton') || typeName.includes('spine')) {
      try {
        entry.skeletonDataName = asset.name;
        if (asset._skeletonJson) {
          const sj = asset._skeletonJson;
          entry.boneCount = sj.bones ? sj.bones.length : 0;
          entry.slotCount = sj.slots ? sj.slots.length : 0;
          entry.skinCount = sj.skins ? sj.skins.length : 0;
          entry.animationNames = sj.animations ? Object.keys(sj.animations) : [];
        }
      } catch(e) {}
    } else if (typeName === 'JsonAsset') {
      try {
        entry.jsonKeys = asset.json ? Object.keys(asset.json).slice(0, 20) : [];
        entry.jsonPreview = JSON.stringify(asset.json).substring(0, 500);
      } catch(e) {}
    } else if (typeName === 'Prefab') {
      try {
        entry.prefabName = asset.data ? asset.data.name : '';
      } catch(e) {}
    }
    assets.push(entry);
  });
  return assets;
})()
"""

# ─────────────────── Spine Instances ───────────────────
EXTRACT_SPINE_JS = r"""
(() => {
  if (!window.cc) return [];
  const results = [];
  function findSpine(node, path) {
    if (!node) return;
    const p = path ? path + '/' + node.name : node.name;
    if (node._components) {
      for (const c of node._components) {
        if (!c) continue;
        const cn = c.constructor ? c.constructor.name : '';
        if (cn.includes('Skeleton') || cn.includes('spine') || (c.skeletonData)) {
          const info = {
            nodePath: p,
            className: cn,
            enabled: c.enabled !== false,
          };
          try {
            info.currentAnimation = c.animation || (c._state && c._state.getCurrent && c._state.getCurrent(0) ? c._state.getCurrent(0).animation.name : null);
            info.loop = c.loop || false;
            info.timeScale = c.timeScale || 1.0;
            info.premultipliedAlpha = c.premultipliedAlpha || false;
            if (c.skeletonData) {
              info.skeletonDataName = c.skeletonData.name || '';
              info.skeletonDataUuid = c.skeletonData._uuid || '';
            }
            // Get animation list
            if (c._skeleton && c._skeleton.data && c._skeleton.data.animations) {
              info.animations = c._skeleton.data.animations.map(a => ({name: a.name, duration: a.duration}));
            }
            // Get skin list
            if (c._skeleton && c._skeleton.data && c._skeleton.data.skins) {
              info.skins = c._skeleton.data.skins.map(s => s.name);
            }
            info.currentSkin = c._skeleton ? (c._skeleton.skin ? c._skeleton.skin.name : 'default') : null;
          } catch(e) {}
          results.push(info);
        }
      }
    }
    if (node.children) {
      for (const child of node.children) findSpine(child, p);
    }
  }
  const scene = cc.director.getScene();
  if (scene) findSpine(scene, '');
  return results;
})()
"""

# ─────────────────── Particle Systems ───────────────────
EXTRACT_PARTICLES_JS = r"""
(() => {
  if (!window.cc) return [];
  const results = [];
  function findParticles(node, path) {
    if (!node) return;
    const p = path ? path + '/' + node.name : node.name;
    if (node._components) {
      for (const c of node._components) {
        if (!c) continue;
        const cn = c.constructor ? c.constructor.name : '';
        if (cn.includes('Particle') || c.totalParticles !== undefined) {
          results.push({
            nodePath: p,
            totalParticles: c.totalParticles,
            duration: c.duration,
            emissionRate: c.emissionRate,
            life: c.life,
            lifeVar: c.lifeVar,
            startSize: c.startSize,
            startSizeVar: c.startSizeVar,
            endSize: c.endSize,
            speed: c.speed,
            speedVar: c.speedVar,
            angle: c.angle,
            angleVar: c.angleVar,
            playOnLoad: c.playOnLoad,
            autoRemoveOnFinish: c.autoRemoveOnFinish,
            emitterMode: c.emitterMode,
            positionType: c.positionType,
          });
        }
      }
    }
    if (node.children) for (const child of node.children) findParticles(child, p);
  }
  const scene = cc.director.getScene();
  if (scene) findParticles(scene, '');
  return results;
})()
"""

# ─────────────────── System.js Modules ───────────────────
EXTRACT_SYSTEMJS_MODULES_JS = r"""
(() => {
  if (typeof System === 'undefined') return [];
  const modules = [];
  // System.entries() or System._loader._modules
  try {
    const entries = System.entries ? System.entries() : null;
    if (entries) {
      for (const [key, mod] of entries) {
        const exp = mod ? Object.keys(mod) : [];
        modules.push({
          key: key,
          exports: exp.slice(0, 50),
          exportCount: exp.length,
        });
      }
    }
  } catch(e) {}
  // Also check for import map / register
  try {
    if (System.constructor && System.constructor.prototype) {
      const proto = Object.getOwnPropertyNames(System.constructor.prototype);
      // Not much more we can do
    }
  } catch(e) {}
  return modules;
})()
"""

# ─────────────────── Game State (Cocos-specific) ───────────────────
EXTRACT_GAME_STATE_JS = r"""
(() => {
  if (!window.cc || !cc.director) return null;
  const result = {};
  // Get scheduler info
  try {
    const sched = cc.director.getScheduler();
    if (sched) {
      result.schedulerPaused = sched._paused || false;
      result.scheduledTimers = 0;
      if (sched._hashForTimers) {
        let count = 0;
        for (const el of sched._hashForTimers._hash) {
          if (el && el.timers) count += el.timers.length;
        }
        result.scheduledTimers = count;
      }
    }
  } catch(e) {}
  // Get running actions
  try {
    const am = cc.director.getActionManager();
    if (am) {
      result.runningActions = 0;
      // Approximate — count from hash targets
    }
  } catch(e) {}
  // Get canvas component on Canvas node
  try {
    const canvasNode = cc.find('Canvas');
    if (canvasNode) {
      const comps = canvasNode._components || [];
      for (const c of comps) {
        if (!c) continue;
        // Try to extract game controller state
        const keys = Object.keys(c);
        for (const k of keys) {
          try {
            const v = c[k];
            if (v && typeof v === 'object' && !Array.isArray(v)) {
              const vk = Object.keys(v);
              if (vk.length > 0 && vk.length < 50) {
                result['controller_' + k] = {};
                for (const vki of vk.slice(0, 20)) {
                  try {
                    const vv = v[vki];
                    const tt = typeof vv;
                    if (tt === 'number' || tt === 'string' || tt === 'boolean') {
                      result['controller_' + k][vki] = vv;
                    } else if (vv && typeof vv === 'object') {
                      result['controller_' + k][vki] = Object.keys(vv).slice(0, 10);
                    }
                  } catch(e) {}
                }
              }
            }
          } catch(e) {}
        }
      }
    }
  } catch(e) {}
  return result;
})()
"""


class CocosCreator2xExtractor:
    """Deep data extractor for Cocos Creator 2.x games."""

    def __init__(self, cdp):
        self.cdp = cdp

    async def extract_all(self) -> dict:
        """Run all Cocos 2.x extractions."""
        import asyncio
        scene_t = self.cdp.evaluate(SCENE_TREE_JS)
        assets_t = self.cdp.evaluate(EXTRACT_ASSETS_JS)
        spine_t = self.cdp.evaluate(EXTRACT_SPINE_JS)
        particles_t = self.cdp.evaluate(EXTRACT_PARTICLES_JS)
        modules_t = self.cdp.evaluate(EXTRACT_SYSTEMJS_MODULES_JS)
        state_t = self.cdp.evaluate(EXTRACT_GAME_STATE_JS)

        results = await asyncio.gather(
            scene_t, assets_t, spine_t, particles_t, modules_t, state_t,
            return_exceptions=True,
        )

        def safe(idx):
            r = results[idx]
            if isinstance(r, Exception):
                return None
            return r

        return {
            "sceneTree": safe(0),
            "assets": safe(1) or [],
            "spineInstances": safe(2) or [],
            "particleSystems": safe(3) or [],
            "systemModules": safe(4) or [],
            "gameState": safe(5),
        }
