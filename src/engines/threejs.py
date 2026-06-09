"""Deep extractor for Three.js games."""

THREEJS_EXTRACT_JS = r"""
(() => {
  if (!window.THREE) return null;
  const result = {sceneGraph: null, rendererInfo: {}, materials: [], textures: []};

  // Find scene and renderer
  let scene = null, renderer = null;
  for (const k of Object.keys(window)) {
    try {
      const v = window[k];
      if (v instanceof THREE.Scene) scene = v;
      if (v instanceof THREE.WebGLRenderer) renderer = v;
    } catch(e) {}
  }

  // Renderer info
  if (renderer) {
    try {
      const info = renderer.info;
      result.rendererInfo = {
        type: 'WebGL',
        width: renderer.domElement ? renderer.domElement.width : 0,
        height: renderer.domElement ? renderer.domElement.height : 0,
        pixelRatio: renderer.getPixelRatio(),
        drawCalls: info.render ? info.render.calls : 0,
        triangles: info.render ? info.render.triangles : 0,
        points: info.render ? info.render.points : 0,
        lines: info.render ? info.render.lines : 0,
        textureCount: info.memory ? info.memory.textures : 0,
        geometryCount: info.memory ? info.memory.geometries : 0,
        programs: info.programs ? info.programs.length : 0,
      };
    } catch(e) {}
  }

  // Scene graph
  if (scene) {
    let nodeId = 0;
    function dumpObject(obj, depth) {
      if (!obj || depth > 30) return null;
      const type = obj.type || (obj.constructor ? obj.constructor.name : 'Unknown');
      const d = {
        id: 'three_' + (nodeId++),
        type,
        name: obj.name || '',
        visible: obj.visible !== false,
        position: obj.position ? {x: obj.position.x, y: obj.position.y, z: obj.position.z} : null,
        rotation: obj.rotation ? {x: obj.rotation.x, y: obj.rotation.y, z: obj.rotation.z} : null,
        scale: obj.scale ? {x: obj.scale.x, y: obj.scale.y, z: obj.scale.z} : null,
        castShadow: obj.castShadow || false,
        receiveShadow: obj.receiveShadow || false,
      };
      // Geometry
      if (obj.geometry) {
        d.geometry = {
          type: obj.geometry.type || 'BufferGeometry',
          vertices: obj.geometry.attributes && obj.geometry.attributes.position ? obj.geometry.attributes.position.count : 0,
          index: obj.geometry.index ? obj.geometry.index.count : 0,
        };
      }
      // Material
      if (obj.material) {
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        d.materials = mats.map(m => ({
          type: m.type || 'Material',
          color: m.color ? '#' + m.color.getHexString() : null,
          opacity: m.opacity,
          transparent: m.transparent,
          wireframe: m.wireframe,
          side: m.side,
          map: m.map ? (m.map.image ? m.map.image.src || true : true) : false,
        }));
      }
      // Light
      if (type.includes('Light')) {
        d.lightColor = obj.color ? '#' + obj.color.getHexString() : null;
        d.lightIntensity = obj.intensity;
        if (obj.distance) d.distance = obj.distance;
        if (obj.decay) d.decay = obj.decay;
      }
      // Camera
      if (type.includes('Camera')) {
        d.fov = obj.fov;
        d.near = obj.near;
        d.far = obj.far;
        d.aspect = obj.aspect;
      }
      // Children
      if (obj.children && obj.children.length > 0) {
        d.children = [];
        for (const child of obj.children) {
          const c = dumpObject(child, depth + 1);
          if (c) d.children.push(c);
        }
      }
      return d;
    }
    result.sceneGraph = dumpObject(scene, 0);
  }

  return result;
})()
"""


class ThreeJSExtractor:
    def __init__(self, cdp):
        self.cdp = cdp

    async def extract_all(self) -> dict:
        result = await self.cdp.evaluate(THREEJS_EXTRACT_JS)
        return result or {}
