const maxVertices = 65535, maxIndices = 393216;
function record(value, label) {
  if (!value || typeof value !== 'object' || Array.isArray(value) || ArrayBuffer.isView(value))
    throw new TypeError(`${label} must be an object`);
  return value;
}
function choice(value, options, label) {
  const code = options.indexOf(value);
  if (code < 0) throw new RangeError(`${label}: expected ${options.join(', ')}`);
  return code;
}
function lengthOf(a, label, min, max, stride) {
  if (!Array.isArray(a) && !ArrayBuffer.isView(a)) throw new TypeError(`${label} must be an array`);
  const n = integer(a.length, `${label}.length`, min, max);
  if (n % stride) throw new RangeError(`${label} must contain groups of ${stride}`);
  return n;
}
// Check the original numbers (including integral indices) before narrowing to floats.
function pack(dst, offset, src, count, label, min, max, fallback, whole = false) {
  if (src === undefined && fallback !== undefined) {
    dst.fill(fallback, offset, offset + count);
    return;
  }
  lengthOf(src, label, count, count, 1);
  for (let i = 0; i < count; ++i) {
    const v = src[i];
    if (!Number.isFinite(v) || v < min || v > max || (whole && !Number.isInteger(v)))
      throw new RangeError(`invalid ${label}[${i}]`);
    dst[offset + i] = v;
  }
}
function customMesh(w, { positions, indices, normals, pins, leashes, gaps, regions, uv, stitches = [] }) {
  const n = lengthOf(positions, 'positions', 9, 3 * maxVertices, 3) / 3;
  const m = lengthOf(indices, 'indices', 3, maxIndices, 3);
  const k = lengthOf(stitches, 'stitches', 0, n, 2);
  const count = n * 12 + m + k;
  const ptr = w.allocate(count);
  const a = new Float32Array(w.memory.buffer, ptr, count);
  pack(a, 0, positions, 3 * n, 'positions', -500, 500);
  pack(a, 3 * n, normals, 3 * n, 'normals', -1, 1, 0);
  pack(a, 6 * n, pins, n, 'pins', 0, 1, 0);
  pack(a, 7 * n, leashes, n, 'leashes', 0, 5, .18);
  pack(a, 8 * n, gaps, n, 'gaps', 0, 1, .01);
  pack(a, 9 * n, regions, n, 'regions', -1, 31, -1, true);
  pack(a, 10 * n, uv, 2 * n, 'uv', -1e6, 1e6, 0);
  pack(a, 12 * n, indices, m, 'indices', 0, n - 1, undefined, true);
  pack(a, 12 * n + m, stitches, k, 'stitches', 0, n - 1, undefined, true);
  const mesh = {
    vertexCount: n, indices: Uint32Array.from(a.subarray(12 * n, 12 * n + m)),
    stitches: Uint32Array.from(a.subarray(12 * n + m)), rest: a.slice(0, 3 * n),
    uv: a.slice(10 * n, 12 * n),
  };
  if (!w.mesh(n, m, k / 2)) throw new RangeError('invalid cloth topology or stitches');
  return mesh;
}

function fromPattern(w, options) {
  const { pattern, corners } = options;
  for (const key of ['positions', 'indices', 'stitches', 'pins', 'leashes', 'gaps', 'normals', 'uv', 'regions']) {
    if (options[key] !== undefined) throw new TypeError(`cannot mix pattern with ${key}`);
  }
  if (!(pattern instanceof Uint8Array) || (corners !== undefined && !(corners instanceof Uint8Array)))
    throw new TypeError('expected Uint8Array pattern and optional corners');
  const bytes = integer(pattern.byteLength, 'pattern size', 20, 7 * 1024 * 1024);
  const extra = corners === undefined ? 0 : integer(corners.byteLength, 'corners size', 8, 8 + 8 * maxIndices);
  const ptr = w.bytes(bytes, extra);
  const data = new Uint8Array(w.memory.buffer, ptr, bytes + extra);
  data.set(pattern);
  if (extra) data.set(corners, bytes);
  const [n, m, rows, b] = new Uint32Array(w.memory.buffer, ptr + 4, 4);
  if (!w.loadPattern(bytes)) throw new RangeError('invalid AFW1 pattern or AFU1 corners');
  // Read only from the parsed pattern. No allocations in these pointer getters.
  const memory = w.memory.buffer;
  const bones = [];
  for (let i = 0; i < b; ++i) {
    const name = new Uint8Array(memory, w.bone(i), 32);
    bones.push(String.fromCharCode(...name.subarray(0, name.indexOf(0))));
  }
  const indices = new Uint32Array(memory, w.triangles(), m).slice();
  const stitches = new Uint32Array(memory, w.pairs(), 2 * rows).slice();
  const rest = new Float32Array(3 * n), uv = new Float32Array(2 * n);
  const joints = new Uint8Array(4 * n), weights = new Float32Array(4 * n);
  const v = new Float32Array(memory, w.vertices(), n * 17);
  const raw = new Uint8Array(memory, w.vertices(), n * 68);
  for (let i = 0; i < n; ++i) {
    const off = i * 17;
    for (let j = 0; j < 3; ++j) rest[3 * i + j] = v[off + j] * .01;
    uv[2 * i] = v[off + 6];
    uv[2 * i + 1] = v[off + 7];
    for (let j = 0; j < 4; ++j) {
      joints[4 * i + j] = raw[68 * i + 48 + j];
      weights[4 * i + j] = v[off + 13 + j];
    }
  }
  const mesh = { vertexCount: n, indices, stitches, rest, uv, bones: Object.freeze(bones), joints, weights };
  if (extra) {
    const size = w.cornerCount();
    const ids = new Uint32Array(memory, w.cornerNodes(), 3 * size);
    const coord = new Float32Array(memory, w.cornerNodes(), 3 * size);
    mesh.owners = new Uint32Array(size);
    mesh.drawUV = new Float32Array(2 * size);
    mesh.drawIndices = new Uint32Array(memory, w.cornerIndices(), m).slice();
    for (let i = 0; i < size; ++i) {
      mesh.owners[i] = ids[3 * i];
      mesh.drawUV[2 * i] = coord[3 * i + 1];
      mesh.drawUV[2 * i + 1] = coord[3 * i + 2];
    }
  }
  return mesh;
}

function axis(value, label) {
  const d = vector(value, label);
  const len = Math.hypot(...d);
  if (len < 1e-6) throw new RangeError(`${label} must be nonzero`);
  return d.map(x => x / len);
}
function list(value, label, max) {
  if (!Array.isArray(value)) throw new TypeError(`${label} must be an array`);
  return integer(value.length, label, 0, max);
}
function packContacts(a, j, shapes) {
  const count = list(shapes, 'capsules', 32);
  a[j++] = count;
  for (let i = 0; i < count; ++i) {
    const { a: start, b = start, radius } = record(shapes[i], 'capsule');
    a.set(vector(start, 'capsule.a', 3, 1000), j);
    a.set(vector(b, 'capsule.b', 3, 1000), j + 3);
    a[j + 6] = scalar(radius, 'radius', 1e-6, 10);
    j += 7;
  }
  return j;
}
const poseFields = [
  ['guides', 3, -1000, 1000], ['normals', 3, -1, 1], ['skin', 3, -1000, 1000],
  ['pins', 1, 0, 1], ['leashes', 1, 0, 5], ['regions', 1, -1, 31],
];
function packPose(a, j, pose, n, bones) {
  let fields = 0;
  const palette = pose.palette;
  if (palette !== undefined) {
    if (!bones) throw new TypeError('palette requires an AFW1 pattern');
    pack(a, j, palette, 16 * bones, 'palette', -1000, 1000);
    for (let i = 0; i < bones; ++i, j += 16) {
      if (a[j + 3] || a[j + 7] || a[j + 11] || a[j + 15] !== 1)
        throw new RangeError('expected affine column-major matrices');
      for (let k = 0; k < 12; k += 4) {
        if (Math.abs(Math.hypot(a[j + k], a[j + k + 1], a[j + k + 2]) - 1) > .001)
          throw new RangeError('joint transforms must not scale cloth');
        for (let l = 0; l < k; l += 4) {
          const dot = a[j + k] * a[j + l] + a[j + k + 1] * a[j + l + 1] + a[j + k + 2] * a[j + l + 2];
          if (Math.abs(dot) > .001) throw new RangeError('joint axes must be orthogonal');
        }
      }
    }
    fields = 64;
  }
  for (let i = 0; i < poseFields.length; ++i) {
    const [name, stride, min, max] = poseFields[i];
    const data = pose[name];
    if (data === undefined) continue;
    if (i < 3 && palette !== undefined) throw new TypeError(`cannot combine palette with ${name}`);
    pack(a, j, data, stride * n, name, min, max, undefined, name === 'regions');
    fields |= 1 << i;
    j += stride * n;
  }
  return [fields, j];
}

function packFastener(a, j, input, mode, rows, grabs) {
  const { zipper, pull, cord, tear } = input;
  const actions = Number(zipper !== undefined) + Number(pull !== undefined) +
    Number(cord !== undefined) + Number(tear !== undefined);
  if (!actions) { a[j] = 0; return j + 1; }
  if (!rows || actions > 1) throw new RangeError('expected one action on an authored seam');
  if (mode === 0 && zipper !== undefined) {
    if (typeof zipper === 'number') {
      a[j++] = 1;
      a[j++] = scalar(zipper, 'zipper', 0, 1);
    } else {
      if (rows < 2) throw new RangeError('slider projection needs two rows');
      a[j++] = 2;
      a.set(vector(zipper, 'zipper', 3, 1000), j);
      j += 3;
    }
  } else if (mode === 1 && pull !== undefined) {
    a[j++] = 3;
    a[j++] = scalar(pull, 'pull', 0, 10);
  } else if (mode === 1 && cord !== undefined) {
    const { side, target } = record(cord, 'cord');
    a[j++] = 4;
    a[j++] = integer(side, 'side', 0, 1);
    a.set(vector(target, 'target', 3, 1000), j);
    j += 3;
  } else if (mode === 2 && tear !== undefined) {
    if (grabs) throw new RangeError('tear already uses both grabs');
    const { row, axis: direction, span, lift = 0 } = record(tear, 'tear');
    a[j++] = 5;
    a[j++] = integer(row, 'row', 0, rows - 1);
    a.set(axis(direction, 'axis'), j);
    j += 3;
    a[j++] = scalar(span, 'span', 1e-6, 1);
    a[j++] = scalar(lift, 'lift', -1, 1);
  } else throw new RangeError('action does not match closure');
  return j;
}

function packBath(a, j, input, n) {
  const { waterline, wetness, airSpeed = 0, soaked = false } = input;
  if (typeof soaked !== 'boolean') throw new TypeError('soaked must be a boolean');
  const override = wetness !== undefined;
  if (override && (waterline !== undefined || soaked)) throw new RangeError('wetness overrides the bath');
  a[j++] = scalar(airSpeed, 'airSpeed', 0, 1000);
  a[j++] = Number(soaked);
  const value = override ? wetness : waterline;
  if (value === undefined) { a[j] = 0; return; }
  const label = override ? 'wetness' : 'waterline', lo = override ? 0 : -1000, hi = override ? 1 : 1000;
  if (typeof value === 'number') {
    a[j++] = override ? 3 : 1;
    a[j] = scalar(value, label, lo, hi);
  } else {
    a[j++] = override ? 4 : 2;
    pack(a, j, value, n, label, lo, hi);
  }
}

export async function createCloth(options = {}) {
  record(options, 'options');
  const w = await openSolver();
  if (options.pattern === undefined && options.corners !== undefined) throw new TypeError('corners require pattern');
  const mesh = options.pattern === undefined ? customMesh(w, options) : fromPattern(w, options);
  const split = mesh.owners?.length ?? 0;
  mesh.bones ??= Object.freeze([]);
  mesh.joints ??= new Uint8Array();
  mesh.weights ??= new Float32Array();
  mesh.drawIndices ??= mesh.indices;
  mesh.drawUV ??= mesh.uv;
  mesh.owners ??= Uint32Array.from({ length: mesh.vertexCount }, (_, i) => i);
  const n = mesh.vertexCount, rows = mesh.stitches.length / 2;
  const { material = 'cotton', closure = 'zipper', cordRow = 0, breakDistance = .045, releaseTravel = .12, opening = 0 } = options;
  const mode = choice(closure, ['zipper', 'tie', 'tear'], 'closure');
  if (mode && !rows) throw new RangeError('closure requires stitches');
  if (!w.configure(mode, integer(cordRow, 'cordRow', 0, Math.max(0, rows - 1)),
    scalar(breakDistance, 'breakDistance', .001, 1), scalar(releaseTravel, 'releaseTravel', .005, .4),
    scalar(opening, 'opening', 0, .3), choice(material, ['cotton', 'shell'], 'material'))) throw new RangeError('invalid drawcord');
  const { stretch = .89, bend = .14, follow = 88, drag = 4.8, clearance = .0022, thickness = .0058 } = options;
  const settings = [scalar(stretch, 'stretch', 0, 1), scalar(bend, 'bend', 0, 1),
    scalar(follow, 'follow', 0, 1000), scalar(drag, 'drag', 0, 500),
    scalar(clearance, 'clearance', 0, 1), scalar(thickness, 'thickness', 0, .1)];
  // One owned backing store per snapshot; reuse it by passing the frame back.
  const stores = new WeakMap();
  const seam = n * 12 + 96, cordStart = seam + rows * 2;
  const stats = cordStart + (mode === 1 ? 72 : 0), draw = stats + 10, size = draw + 7 * split;
  function makeFrame() {
    const a = new Float32Array(size);
    const out = Object.freeze({
      drawPositions: split ? a.subarray(draw, draw + 3 * split) : a.subarray(0, 3 * n),
      drawNormals: split ? a.subarray(draw + 3 * split, draw + 6 * split) : a.subarray(3 * n, 6 * n),
      drawWetness: split ? a.subarray(draw + 6 * split) : a.subarray(9 * n, 10 * n),
      positions: a.subarray(0, 3 * n), normals: a.subarray(3 * n, 6 * n),
      velocities: a.subarray(6 * n, 9 * n), wetness: a.subarray(9 * n, 10 * n),
      immersion: a.subarray(10 * n, 11 * n), mass: a.subarray(11 * n, 12 * n),
      reactions: a.subarray(12 * n, seam), get meanWetness() { return a[stats + 9]; },
      damage: a.subarray(seam, seam + rows), closed: a.subarray(seam + rows, cordStart),
      cords: a.subarray(cordStart, stats),
      get engaged() { return a[stats + 3]; }, get aperture() { return a[stats + 4]; },
      get tearRow() { return a[stats + 5]; }, get held() { return a[stats + 6]; },
      get travel() { return a[stats + 7]; }, get tension() { return a[stats + 8]; },
      get steps() { return a[stats]; }, get separations() { return a[stats + 1]; },
      get pressureDepth() { return a[stats + 2]; },
    });
    stores.set(out, a);
    return out;
  }
  let busy = false;
  function guard(fn) {
    if (busy) throw new TypeError('reentrant cloth call');
    busy = true;
    try { return fn(); } finally { busy = false; }
  }
  function run(out, prepare) {
    return guard(() => {
      if (out === undefined) out = makeFrame();
      const a = stores.get(out);
      if (!a) throw new TypeError('expected a frame from this cloth');
      // Finish reading and validating *all* user data before touching the solver.
      const commit = prepare?.();
      if (a.length !== size) throw new TypeError('detached cloth frame');
      if (commit) commit();
      const ptr = w.snapshot();
      a.set(new Float32Array(w.memory.buffer, ptr, size));
      return out;
    });
  }
  const staging = () => new Float32Array(w.memory.buffer, w.input(), w.capacity());
  function pick(eye, direction) {
    return guard(() => {
      const v = w.pick(...vector(eye, 'eye', 3, 1000), ...axis(direction, 'direction'));
      if (v < 0) return null;
      const [x, y, z, distance] = staging();
      return { vertex: v, position: [x, y, z], distance };
    });
  }
  function rebase(pose = {}, out) {
    return run(out, () => {
      const [fields] = packPose(staging(), 0, record(pose, 'pose'), n, mesh.bones.length);
      return () => w.snap(fields);
    });
  }
  function step(dt, input = {}, out) {
    return run(out, () => {
      scalar(dt, 'dt', .0001, .05);
      const { gravity = [0, 0, -9.80665], wind = [0, 0, 0], inertia = [0, 0, 0],
        quality = 'hero', grabs = [], contacts = [], pressure } = record(input, 'input');
      const tier = 1 + choice(quality, ['lite', 'balanced', 'hero'], 'quality');
      const a = staging();
      a.set(vector(gravity, 'gravity', 3, 1000));
      a.set(vector(wind, 'wind', 3, 1000), 3);
      a.set(vector(inertia, 'inertia', 3, 1000), 6);
      const count = list(grabs, 'grabs', 2);
      let j = 9;
      for (let i = 0; i < 2; ++i) {
        if (i < count) {
          const { vertex, target, amount = 1 } = record(grabs[i], 'grab');
          a[j] = integer(vertex, 'vertex', 0, n - 1);
          a.set(vector(target, 'target', 3, 1000), j + 1);
          a[j + 4] = scalar(amount, 'amount', 0, 1);
        } else a[j] = -1;
        j += 5;
      }
      j = packContacts(a, j, contacts);
      const [fields, end] = packPose(a, j, input, n, mesh.bones.length);
      j = end;
      if (pressure !== undefined) {
        const { tips, hand, outward, depth } = record(pressure, 'pressure');
        if (hand !== undefined) {
          if (tips !== undefined) throw new RangeError('use tips or hand, not both');
          const { center, across, open = .5 } = record(hand, 'hand');
          a[j++] = -1;
          a.set(vector(center, 'center', 3, 1000), j);
          a.set(axis(across, 'across'), j + 3);
          a[j + 6] = scalar(open, 'open', 0, 1);
          j += 7;
        } else j = packContacts(a, j, tips);
        a.set(axis(outward, 'outward'), j);
        a[j + 3] = scalar(depth, 'depth', 0, .2);
        j += 4;
      } else {
        a.fill(0, j, j + 5);
        j += 5;
      }
      const bath = packFastener(a, j, input, mode, rows, count);
      packBath(a, bath, input, n);
      return () => w.tick(dt, tier, fields, ...settings);
    });
  }
  function seamFrame(row) {
    return guard(() => {
      const ptr = w.seamFrame(integer(row, 'row', 0, rows - 1));
      const xyz = i => Array.from(new Float32Array(w.memory.buffer, ptr + 12 * i, 3));
      return { center: xyz(0), normal: xyz(1), across: xyz(2), along: xyz(3) };
    });
  }
  function fastener() {
    return guard(() => {
      const ptr = w.fastener();
      return ptr ? Array.from(new Float32Array(w.memory.buffer, ptr, 3)) : null;
    });
  }
  function zipFraction(hand) {
    return guard(() => {
      if (rows < 2) throw new RangeError('slider projection needs two rows');
      return w.fraction(...vector(hand, 'hand', 3, 1000));
    });
  }
  return Object.freeze({ ...mesh, closure, step, pick, rebase, seamFrame, fastener, zipFraction, frame: () => run(), reset: out => run(out, () => w.restart) });
}