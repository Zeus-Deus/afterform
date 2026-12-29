// JS counterpart of the world-local extension subsystem. No implicit ticks or module loading.
const kinds = new Set(['contact', 'tissue', 'guides', 'fasteners', 'materials', 'water']);
const token = s => typeof s === 'string' && /^[A-Za-z0-9_.:-]{1,64}$/.test(s);
const synchronous = f => typeof f === 'function' && Object.prototype.toString.call(f) === '[object Function]';
function tokens(input, max) {
    if (!Array.isArray(input) || !input.length || input.length > max) return null;
    const result = Array.from(input);
    if (result.length > max || !result.length || !result.every(token) || new Set(result).size !== result.length) return null;
    return Object.freeze(result);
}
function snapshot(desc) {
    if (!desc || typeof desc !== 'object' || Object.keys(desc).length !== 4 ||
        !['id','version','capabilities','providers'].every(k => Object.hasOwn(desc, k))) return null;
    const {id, version} = desc;
    if (!token(id) || !Number.isInteger(version) || version < 1 || version > 2147483647) return null;
    const capabilities = tokens(desc.capabilities, 6), providers = tokens(desc.providers, 64);
    if (!providers || !capabilities || !capabilities.every(c => kinds.has(c))) return null;
    return Object.freeze({id, version, capabilities, providers});
}

export function createExtensions() {
    const entries = new Map();
    let busy = false, fault = false;
    function guard(fn) {
        if (busy) return false;
        busy = true;
        try { return fn(); } finally { busy = false; }
    }
    // A thrown error during commit cannot be undone. Explicitly require recovery rather
    // than inviting the caller to repeat a partially integrated interval.
    function commit(fn, ...args) {
        try {
            if (fn(...args) !== undefined) throw new TypeError('Commit/reset must be synchronous and return void');
        } catch (error) {
            fault = true;
            throw error;
        }
    }
    function list() {
        return Array.from(entries.values(), v => v.descriptor).sort((a,b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    }
    return Object.freeze({
        list,
        has(id) { return list().some(d => d.id === id); },
        register(provider) {
            return guard(() => {
                if (!provider || entries.has(provider) || fault) return false;
                const descriptor = snapshot(provider.descriptor);
                const {canAdvance, advance, reset} = provider;
                if (!descriptor || ![canAdvance, advance, reset].every(synchronous)) return false;
                if (list().some(d => d.id === descriptor.id || d.providers.some(n => descriptor.providers.includes(n)))) return false;
                entries.set(provider, {descriptor, check: canAdvance.bind(provider),
                    advance: advance.bind(provider), reset: reset.bind(provider)});
                return true;
            });
        },
        unregister(provider) {
            return guard(() => {
                if (!entries.has(provider)) return false;
                commit(entries.get(provider).reset);
                return entries.delete(provider);
            });
        },
        step(dt) {
            return guard(() => {
                if (fault || !Number.isFinite(dt) || dt <= 0 || dt > .125) return false;
                for (const item of entries.values()) if (item.check(dt) !== true) return false;
                for (const item of entries.values()) commit(item.advance, dt);
                return true;
            });
        },
        reset() {
            return guard(() => {
                for (const item of entries.values()) commit(item.reset);
                fault = false;
                return true;
            });
        },
    });
}

// A game that already owns a fixed clock doesn't need this adapter. Input is *elapsed seconds*,
// not an absolute animation-frame timestamp. A rejected preflight can be retried with advance(0,...).
export function createClock({hz = 60, maxSteps = 6} = {}) {
    if (!Number.isInteger(hz) || hz < 8 || hz > 1000 || !Number.isInteger(maxSteps) || maxSteps < 1 || maxSteps > 120) {
        throw new RangeError('Expected 8–1000 Hz and a cap of 1–120 ticks');
    }
    const dt = 1 / hz;
    let tick = 0, pending = 0, busy = false, fault = false;
    return Object.freeze({
        get tick() { return tick; },
        get timeS() { return tick / hz; },
        dt,
        reset() {
            if (busy) throw Error('Cannot reset a running clock');
            tick = pending = 0;
            fault = false;
        },
        advance(seconds, run) {
            if (busy || fault) throw Error('Clock is busy or needs a reset');
            busy = true;
            let validated = false;
            try {
                // Reading the callback's Symbol.toStringTag can run game code.
                if (!Number.isFinite(seconds) || seconds < 0 || !synchronous(run)) throw new TypeError('Expected elapsed seconds and a synchronous tick');
                validated = true;
                const elapsed = pending + seconds;
                const due = Math.floor(elapsed * hz + 1e-10);
                const dropped = due > maxSteps ? (Number.isSafeInteger(due) ? (due - maxSteps) / hz : elapsed - maxSteps * dt) : 0;
                pending = Number.isSafeInteger(due) ? Math.max(0, elapsed - dropped) : maxSteps * dt;
                let steps = 0, blocked = false;
                while (steps < Math.min(maxSteps, due)) {
                    const result = run(dt, tick);
                    if (result === false) { blocked = true; break; }
                    if (result !== true && result !== undefined) throw new TypeError('Tick must return void or boolean');
                    ++steps;
                    ++tick;
                    pending = Math.max(0, pending - dt);
                }
                return {steps, blocked, dropped, alpha: Math.min(1, pending * hz)};
            } catch (error) {
                if (validated) fault = true;
                throw error;
            } finally { busy = false; }
        },
    });
}
