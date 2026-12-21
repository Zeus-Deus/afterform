// No browser, renderer, wall clock, helper server or network. Test actual compiled game code.
import {strict as assert} from 'node:assert';
import {webcrypto} from 'node:crypto';
import {existsSync, readFileSync} from 'node:fs';

const [, , wasmFile, ...proofs] = process.argv;
assert(wasmFile && existsSync(wasmFile), 'Missing game-side water and material reactor');
const module = await WebAssembly.compile(readFileSync(wasmFile));
assert(WebAssembly.Module.imports(module).every(
    ({module, name, kind}) =>
        module === 'wasi_snapshot_preview1' && name === 'random_get' && kind === 'function'));
async function open() {
    const random_get = (p, n) => {
        webcrypto.getRandomValues(new Uint8Array(api.memory.buffer, p, n));
        return 0;
    };
    const api = (await WebAssembly.instantiate(module, {wasi_snapshot_preview1: {random_get}})).exports;
    api._initialize();
    api.restart();
    return api;
}
const a = await open(), b = await open();
const read = (e, x, height) => {
    const p = e.testPoint(x, height);
    assert(p > 0);
    const r = Array.from(new Float32Array(e.memory.buffer, p, 10));
    assert(r.every(Number.isFinite));
    return r;
};
const near = (x, y, tol = 2e-5) => assert(Math.abs(x - y) < tol, `Expected ${y}, got ${x}`);
const middle = read(a, 0, 0);
assert.equal(middle[0], 2);  // water column
near(middle[1], 150);
near(middle[2], 50);
near(middle[3], 0.5);
near(middle[4], 8.3074, .0001);
assert.equal(read(a, 150, -15)[0], 1);  // dry
near(read(a, -75, -15)[1], 112.5);
near(read(a, 0, -15)[3], 1);
near(read(a, 0, 15)[3], 0);
assert.equal(a.survey(-1.2), 1);
near(read(a, 0, 0)[4], -middle[4]);
for (const bad of [NaN, Infinity, -Infinity, 1e5]) {
    assert.equal(a.survey(bad), 0);
    assert.equal(a.testPoint(bad, 0), 0);
    assert.equal(a.testPoint(0, bad), 0);
    assert.equal(a.advanceProbe(0, 0, bad), 0);
    near(read(a, 0, 0)[4], -middle[4]);
}
assert.equal(a.survey(0), 1);
near(read(a, 0, 0)[4], 0);
assert.equal(a.advanceProbe(0, -15, -1), 0);
assert.equal(a.ticks(), 0);
a.restart();
assert.deepEqual(read(a, 0, 0), middle);
const samples = [];
for (let i = 0; i < 300; ++i) {
    const x = i < 120 ? 0 : 150;
    assert.equal(a.advanceProbe(x, -15, 200), 1);
    const r = read(a, x, -15);
    assert.equal(a.ticks(), i + 1);
    if (i % 30 === 29) samples.push([i + 1, ...r.slice(6)]);
}
near(samples.at(-1)[1], .770268);
near(samples.at(-1)[2], .046864);
assert.equal(b.ticks(), 0);
assert.deepEqual(read(b, 0, 0), middle);
const after = read(a, 0, 0);
for (const parameters of [[-1e4, 0, 200], [0, 1e4, 200], [0, 0, -.01], [0, 0, 1e4]]) {
    assert.equal(a.advanceProbe(...parameters), 0);
    assert.deepEqual(read(a, 0, 0), after);
    assert.equal(a.ticks(), 300);
}
for (const filename of proofs) {
    const proof = JSON.parse(readFileSync(filename, 'utf8'));
    assert(!proof.install_only && Object.keys(proof.runs).length > 0);
    for (const [phase, run] of Object.entries(proof.runs)) {
        assert.equal(run.readings.length, samples.length);
        for (const [i, row] of samples.entries()) {
            assert.equal(run.readings[i].length, row.length);
            row.forEach((v, j) => near(v, run.readings[i][j], 2e-6));
        }
        console.log('PASS paired outputs', proof.case, phase, run.version, samples.length);
    }
}
console.log(
    'PASS two isolated worlds, signed current, reject without advancing, bank, two fabrics', samples.at(-1));
