// Compile once per layer. Mutable state, callbacks and memory belong to one instance only.
let solverCompilation;
async function openSolver(imports = {}) {
    solverCompilation ??= WebAssembly.compile(Uint8Array.from(atob(solverBinary), c => c.charCodeAt(0)));
    const module = await solverCompilation;
    for (const entry of WebAssembly.Module.imports(module)) {
        const allowed = (entry.module === 'wasi_snapshot_preview1' && entry.name === 'random_get') ||
            (entry.module === 'game' && Object.hasOwn(imports, entry.name) && typeof imports[entry.name] === 'function');
        if (entry.kind !== 'function' || !allowed) {
            throw Error(`Unexpected Afterform import: ${entry.module}.${entry.name}`);
        }
    }
    let memory;
    function random_get(offset, size) {
        crypto.getRandomValues(new Uint8Array(memory.buffer, offset, size));
        return 0;
    }
    const instance = await WebAssembly.instantiate(module, {wasi_snapshot_preview1: {random_get}, game: imports});
    const api = instance.exports;
    memory = api.memory;
    api._initialize();
    return api;
}

function scalar(value, label, min = -1e6, max = 1e6) {
    if (!Number.isFinite(value)) throw new TypeError(`${label} must be a finite number`);
    if (value < min || value > max) throw new RangeError(`${label} outside [${min}, ${max}]`);
    return value;
}
function integer(value, label, min, max) {
    if (!Number.isSafeInteger(value)) throw new TypeError(`${label} must be an integer`);
    return scalar(value, label, min, max);
}
function vector(value, label, size = 3, limit = 1e6) {
    if (!(Array.isArray(value) || ArrayBuffer.isView(value)) || value.length !== size) {
        throw new TypeError(`${label} needs ${size} components`);
    }
    const copy = new Array(size);
    for (let i = 0; i < size; ++i) copy[i] = scalar(value[i], label, -limit, limit);
    return copy;
}
