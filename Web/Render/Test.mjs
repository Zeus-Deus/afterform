// Palette checks need no graphics context; run the same contract in Node and workers.
export async function test({createPalette}) {
    const check = (v, msg) => { if (!v) throw Error(msg); };
    const palette = createPalette(['a','b'], {a:[0,0,0], b:[0,0,0]});
    const joint = x => ({position:[x,0,0], rotation:[0,0,0,1]});
    const other = {joints:{a:joint(7), b:joint(8)}};
    const out = new Float32Array(32);
    let rejected = false;
    const pose = {joints:{a:joint(1), get b() {
        try { palette(other); } catch { rejected = true; }
        return joint(2);
    }}};
    check(palette(pose, out)===out && out[12]===1 && out[28]===2, 'nested palette mixed poses');
    check(rejected, 'accepted nested palette');
    out.fill(-1);
    let failed = false;
    try {
        palette({joints:{a:joint(3), get b() { palette(other, out); throw Error('bad joint'); }}}, out);
    } catch { failed = true; }
    check(failed && out.every(v => v===-1), 'failed palette changed destination');
    check(palette(other, out)===out && out[12]===7 && out[28]===8, 'palette recovery');
    return {first:out[12], second:out[28]};
}
