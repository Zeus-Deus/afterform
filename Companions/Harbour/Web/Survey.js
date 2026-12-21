// The illustration is game code. The channel section, currents and wet/dry state come from C++.
// A surveyed transect runs across the middle of a tapered mill race, seen from above.
function drawHarbour(elements) {
    const {stream, history, weave, coating} = elements;
    const tau = 2 * Math.PI, {sin, cos} = Math;
    const ink = '#113a3b';
    const type = '12px "Liberation Mono",Consolas,monospace';
    const motion = matchMedia('(prefers-reduced-motion: reduce)');
    const rockColours = ['#867962', '#b49b74', '#857d66', '#726656', '#c0ab82', '#a79271', '#81775b'];
    const grassColours = ['#74823b', '#c4b65d', '#979945', '#c3bd79', '#53652f', '#8b8b34'];
    const plate = document.createElement('canvas');
    let lastSize = '', ribbons = [], border;
    // A cached stone plate and hundreds of small paths per frame run best on the
    // CPU here. Avoid submitting every stone and canvas clip to a software GL driver.
    const brush = c => c.getContext('2d', {willReadFrequently: true});
    function measure(node) {
        const d = Math.min(2, window.devicePixelRatio || 1);
        const {width: w, height: h} = node.getBoundingClientRect();
        // Collapsing an embed can briefly leave only a few CSS pixels. Wait for
        // the next resize rather than constructing a probe with a negative radius.
        if (!(w >= 1 && h >= 1) || (node === stream && w < 32)) return null;
        const a = Math.round(d * w), b = Math.round(d * h);
        if (node.width !== a || node.height !== b) {
            node.width = a;
            node.height = b;
        }
        const ctx = brush(node);
        ctx.setTransform(a / w, 0, 0, b / h, 0, 0);
        ctx.lineJoin = 'round';
        ctx.lineCap = 'round';
        return {ctx, w, h};
    }
    function randomSequence(seed) {
        let n = seed;
        return () => {
            n = (Math.imul(n, 1664525) + 1013904223) >>> 0;
            return n / 4294967296;
        };
    }
    function blob(ctx, x, y, r, s, angle, fill) {
        ctx.fillStyle = fill;
        ctx.beginPath();
        ctx.ellipse(x, y, r, s, angle, 0, tau);
        ctx.fill();
    }
    function stroke(ctx, p, q, x, y, c, t) {
        ctx.strokeStyle = c;
        ctx.lineWidth = t;
        ctx.beginPath();
        ctx.moveTo(p, q);
        ctx.lineTo(x, y);
        ctx.stroke();
    }
    function land(ctx, w, h) {
        const rand = randomSequence(32771), pick = a => a[Math.floor(rand() * a.length)];
        const f = Math.max(.69, Math.min(1.3, w / 710));
        // 4 m across the viewport. The clear width is exactly 3 m at the gauge, and narrows downstream.
        const margin = y => .125 * w + .10 * (y - h * .5);
        const left = y => margin(y) +
            (sin(y * .036) + .5 * sin(y * .107) + .31 * cos(y * .29)) * f * 5 *
                Math.min(1, Math.abs(y - h / 2) / 40);
        const right = y => w - margin(y) +
            (cos(y * .048) - .8 * sin(y * .136) + .22 * cos(y * .22)) * f * 4 *
                Math.min(1, Math.abs(y - h / 2) / 40);
        const gravel = ctx.createLinearGradient(0, 0, w, h);
        gravel.addColorStop(0, '#847848');
        gravel.addColorStop(.51, '#998155');
        gravel.addColorStop(1, '#9b955c');
        ctx.fillStyle = gravel;
        ctx.fillRect(0, 0, w, h);
        border = new Path2D();
        for (let y = -4; y < h + 4; y += 2) border.lineTo(left(y), y);
        for (let y = h + 4; y >= -4; y -= 2) border.lineTo(right(y), y);
        border.closePath();
        function cobble(x, y, size, wet) {
            ctx.save();
            ctx.translate(x, y);
            ctx.rotate((rand() - .5) * 2.1);
            const r = size * (.81 + .41 * rand()), b = size * (.36 + .5 * rand());
            const shape = new Path2D(), count = 7 + Math.floor(4 * rand());
            for (let k = 0; k < count; k++) {
                const angle = (k + rand() * .32) * tau / count;
                shape.lineTo(cos(angle) * r * (.78 + .22 * rand()), sin(angle) * b * (.79 + .21 * rand()));
            }
            shape.closePath();
            ctx.save();
            ctx.translate(.13 * r, .21 * b);
            ctx.fillStyle = wet ? '#07313673' : '#2e302188';
            ctx.fill(shape);
            ctx.restore();
            ctx.fillStyle = pick(rockColours);
            ctx.fill(shape);
            ctx.clip(shape);
            const shade = ctx.createLinearGradient(-r, -b, .85 * r, .8 * b);
            shade.addColorStop(0, '#ffecb4a6');
            shade.addColorStop(.56, '#9f85520a');
            shade.addColorStop(1, '#222927a8');
            ctx.fillStyle = shade;
            ctx.fillRect(-r, -b, 2 * r, 2 * b);
            if (size > 7) {
                stroke(ctx, -r * .73, -b * .48, -r * .08, -b * .72, '#fff1c496', 1.45 * f);
                for (let j = 0; j < size * .46; j++)
                    blob(
                        ctx, (rand() * 2 - 1) * r, (rand() * 2 - 1) * b, rand() * 1.5 + .25, rand() * .9 + .2,
                        0, rand() > .42 ? '#f5e1b14a' : '#342d2645');
            }
            ctx.restore();
        }
        for (let i = 0; i < 2200; i++) {
            const y = rand() * h, x = rand() < .5 ? rand() * left(y) : w - rand() * (w - right(y));
            blob(
                ctx, x, y, .3 + rand() * 2, .3 + rand() * 1.3, rand() * 3,
                rand() < .63 ? '#301d1957' : '#f9d59085');
        }
        ctx.save();
        ctx.clip(border);
        ctx.fillStyle = '#956f48';
        ctx.fillRect(0, 0, w, h);
        for (let i = 0; i < 1750; i++) cobble(rand() * w, rand() * h, (1.6 + rand() ** 2 * 9) * f, true);
        for (let i = 0; i < 58; i++)
            cobble((.06 + .88 * rand()) * w, rand() * h, (6 + rand() * 17) * f, true);
        const sea = ctx.createLinearGradient(0, 0, w, 0);
        for (const [x, c] of [
                 [0, '#426d57d2'], [.13, '#69ab8daf'], [.23, '#238c86ca'], [.42, '#08616beb'],
                 [.61, '#094c5dec'], [.76, '#16757cdc'], [.87, '#65aa97b8'], [1, '#2c6e60d3']])
            sea.addColorStop(x, c);
        ctx.fillStyle = sea;
        ctx.fillRect(0, 0, w, h);
        // A diagonal shaft and the cool shadow of a tree, not additional mass in the channel.
        const sun = ctx.createLinearGradient(0, 0, w * .85, h * .66);
        for (const [x, c] of [
                 [0, '#0c323b5a'], [.24, '#11444c41'], [.32, '#b8e4ae26'], [.51, '#e5e8a43c'],
                 [.62, '#d7f0bc16'], [.70, '#0d344536'], [.9, '#001d283f'], [1, '#0a38412b']])
            sun.addColorStop(x, c);
        ctx.fillStyle = sun;
        ctx.fillRect(0, 0, w, h);
        ctx.lineWidth = f * 13;
        ctx.strokeStyle = '#072f355c';
        ctx.stroke(border);
        for (let j = 0; j < 320; j++) {
            const x = rand() * w, y = rand() * h, len = rand() * 70 + 10;
            ctx.lineWidth = f * (.7 + rand() * 4);
            ctx.strokeStyle = rand() < .4 ? '#b8f5dc14' : '#00344512';
            ctx.beginPath();
            ctx.moveTo(x, y);
            ctx.quadraticCurveTo(x + (rand() - .5) * 10, y + len * .34, x + (rand() - .5) * 7, y + len);
            ctx.stroke();
        }
        ctx.restore();
        for (const side of [-1, 1]) {
            const edge = side === -1 ? left : right;
            for (let i = 0; i < 250; i++) {
                const y = rand() * h;
                const r = (2 + rand() ** 3 * 16) * f;
                cobble(edge(y) + side * (rand() * .125 * w + r * .3), y, r, false);
            }
            for (let y = 0; y < h + 18;) {
                const r = f * (4 + rand() ** 2 * 20), x = edge(y) + side * (r * .69 + rand() * 8);
                cobble(x, y, r, false);
                y += r * (.59 + .72 * rand());
            }
            for (let i = 0; i < 62; i++) {
                const y = rand() * h, x = edge(y) + side * (rand() * .125 * w + 10);
                blob(ctx, x + 3, y + 3, 10 * f, 6 * f, .3, '#212b1e60');
                const stems = 6 + rand() * 9;
                for (let j = 0; j < stems; j++) {
                    const a = rand() * tau, length = (3 + rand() ** 2 * 16) * f;
                    blob(
                        ctx, x + .46 * length * cos(a), y + .46 * length * sin(a), .68 * length,
                        f * (.64 + rand() * 2.2), a, pick(grassColours));
                    if (j % 3 === 0)
                        stroke(
                            ctx, x, y, x + .83 * length * cos(a), y + .83 * length * sin(a), '#fbe7a361',
                            .7 * f);
                }
            }
        }
        // Dappled branches crossing the downstream corner.
        for (let cluster = 0; cluster < 28; cluster++) {
            const x = (rand() * .3 + .78) * w, y = (1.03 - rand() * .61) * h;
            for (let j = 0; j < 17; j++)
                blob(
                    ctx, x + (rand() - .5) * 86 * f, y + (rand() - .5) * 68 * f, (5 + rand() * 10) * f,
                    (2 + rand() * 5) * f, rand() * 3, '#062b3626');
        }
        for (let i = 0; i < Math.round(w * h * .032); i++) {
            ctx.fillStyle = rand() < .5 ? '#ffecbd25' : '#0e232825';
            ctx.fillRect(rand() * w, rand() * h, rand() + .32, rand() + .32);
        }
        ribbons = Array.from({length: Math.max(85, Math.round(w * .34))}, (_, j) => ({
                                                                              u: (rand() * 2 - 1) * .988,
                                                                              phase: rand(),
                                                                              seed: rand() * tau,
                                                                              length: rand(),
                                                                              opacity: .1 + .61 * rand(),
                                                                              width: rand() ** 3 * 1.6 + .44,
                                                                              leaf: j % 37 === 0
                                                                          }));
    }
    function view(probe, xCm, advanceCm, midVelocity) {
        const m = measure(stream);
        if (!m) return;
        const {ctx: g, w, h} = m;
        const size = [w, h, stream.width, stream.height].join(':');
        if (size !== lastSize) {
            plate.width = stream.width;
            plate.height = stream.height;
            const base = brush(plate);
            base.setTransform(plate.width / w, 0, 0, plate.height / h, 0, 0);
            land(base, w, h);
            lastSize = size;
        }
        g.drawImage(plate, 0, 0, w, h);
        const s = Math.max(.65, Math.min(1.3, w / 730)), centre = h * .5;
        const x = (.5 + xCm / 400) * w, r = Math.min(w * .039, Math.max(11, w * .025));
        g.save();
        g.clip(border);
        const sign = Math.sign(midVelocity), speed = Math.abs(midVelocity) / 150;
        const shift = motion.matches ? 0 : advanceCm * w / 400;
        if (speed > 0)
            for (const e of ribbons) {
                const z = 1 - e.u * e.u, period = h + 148;
                const y = ((e.phase * period + z * shift) % period + period) % period - 74;
                const cx = w * .5 + e.u * (.375 * w - .10 * (y - centre)) +
                    s * (3 * sin(y * .036 + e.seed) + 1.5 * sin(y * .084 + e.seed));
                const length = (2 + e.length * 28) * (1 + .46 * speed) * s * sign;
                const dx = -.10 * length * e.u + s * sin(e.seed + y * .066) * 2;
                g.lineWidth = e.width * s;
                g.globalAlpha = e.opacity * (.7 + .3 * z);
                const line = g.createLinearGradient(cx, y - length, cx + dx, y);
                line.addColorStop(0, '#e2ffdf00');
                line.addColorStop(1, '#d2f9e3b8');
                g.strokeStyle = line;
                g.beginPath();
                g.moveTo(cx - dx, y - length);
                g.quadraticCurveTo(cx - dx * .5 + sin(y * .048 + e.seed) * 1.6, y - length * .5, cx, y);
                g.stroke();
                if (e.leaf) {
                    g.globalAlpha = .9;
                    const a = e.seed + sin(y * .04);
                    blob(g, cx + 1, y + 1, 5 * s, 2.4 * s, a, '#062730a8');
                    blob(g, cx, y, 5 * s, 2 * s, a, '#edc16d');
                    stroke(
                        g, cx - 3 * cos(a) * s, y - 3 * sin(a) * s, cx + 5 * cos(a) * s, y + 5 * sin(a) * s,
                        '#884725a1', .6);
                }
            }
        g.globalAlpha = 1;
        // Direction glyphs stay readable while paused or with reduced motion.
        if (sign)
            for (const [u, v] of [[-.49, .29], [.46, .75], [.56, .25], [-.27, .8]]) {
                const a = (.5 + u * .36) * w, b = h * v, delta = 13 * s * sign;
                stroke(g, a, b - delta, a, b + delta, '#dbffedb5', 1.65);
                for (const dir of [-1, 1])
                    stroke(g, a, b + delta, a + dir * 6 * s, b + delta * .42, '#dbffedb5', 1.65);
            }
        g.restore();
        // Thin calibrated steel line with two timber posts on land.
        for (const t of [.05, .95]) {
            const a = t * w;
            blob(g, a + 3, centre + 4, 10 * s, 10 * s, .1, '#142b2e88');
            for (const [size, col] of [
                     [10, '#32291e'], [8, '#92613b'], [6.4, '#ddb176'], [4.4, '#936b42'], [3.1, '#c7af86']])
                blob(g, a, centre, size * s, size * s, 0, col);
        }
        stroke(g, .05 * w, centre + 2, .95 * w, centre + 2, '#06263279', 2);
        stroke(g, .05 * w, centre, .95 * w, centre, '#fff2c9df', 1.45);
        for (let i = -150; i <= 150; i += 10) {
            const b = (.5 + i / 400) * w, L = i % 50 === 0 ? 7 : 2.5;
            stroke(g, b, centre - L, b, centre + L, '#fff6dfcf', i % 50 === 0 ? 1.5 : 1);
        }
        // Mark metres from the centre, so a dragged reading can be checked against the gauge.
        g.font = type;
        g.textAlign = 'center';
        g.textBaseline = 'middle';
        for (const [n, label] of [[-100, '−1 m'], [0, '0'], [100, '+1 m']]) {
            const tx = w * (.5 + n / 400), ty = centre + 22 + s * 3;
            if (Math.abs(x - tx) < r + 18) continue;
            const width = g.measureText(label).width + 11;
            g.fillStyle = '#0c3839bc';
            g.beginPath();
            g.roundRect(tx - .5 * width, ty - 9, width, 18, 3);
            g.fill();
            g.fillStyle = '#fff9e0';
            g.fillText(label, tx, ty + .6);
        }
        // A cutaway on the orange instrument indicates its sampled volume fraction.
        g.save();
        g.translate(x, centre);
        blob(g, 2, 4, r + 4, r + 4, 0, '#00192177');
        for (const [dist, col] of [[4, ink], [2, '#fff4cd'], [0, '#dd531b']])
            blob(g, 0, 0, r + dist, r + dist, 0, col);
        g.save();
        g.beginPath();
        g.arc(0, 0, r - .5, 0, tau);
        g.clip();
        const top = r * (1 - 2 * probe[3]);
        g.fillStyle = '#943311';
        g.fillRect(-r, top, 2 * r, 2 * r);
        if (probe[3] > .005 && probe[3] < .995) stroke(g, -r, top, r, top, '#fff1ae', 2.2);
        const gloss = g.createRadialGradient(-r * .36, -r * .55, 0, 0, 0, r);
        gloss.addColorStop(0, '#ffe390bd');
        gloss.addColorStop(.56, '#ff93203a');
        gloss.addColorStop(1, '#9f240031');
        g.fillStyle = gloss;
        g.fillRect(-r, -r, 2 * r, 2 * r);
        g.restore();
        blob(g, -r * .37, -r * .55, r * .21, r * .091, -.48, '#fff1bbdd');
        for (const d of [-1, 1])
            if (x + (r + 14 * s) * d > 5 && x + (r + 14 * s) * d < w - 5) {
                const t = d * (r + 13 * s);
                for (const k of [-1, 1]) {
                    stroke(g, t - d * 5 * s, k * 6 * s, t, 0, '#0e3542ad', 4.5 * s);
                    stroke(g, t - d * 5 * s, k * 6 * s, t, 0, '#fff8e4', 2.6 * s);
                }
            }
        g.restore();
    }
    function textile(node, value, cotton) {
        const m = measure(node);
        if (!m) return;
        const {ctx: g, w, h} = m;
        const t = Math.sqrt(value);
        g.clearRect(0, 0, w, h);
        g.save();
        g.beginPath();
        g.moveTo(2, 2);
        for (let i = 2; i < w - 3; i += 4) {
            g.lineTo(i, 1);
            g.lineTo(i + 2, 3);
        }
        g.lineTo(w - 2, 2);
        g.lineTo(w - 2, h - 2);
        for (let i = w - 2; i > 3; i -= 4) {
            g.lineTo(i, h - 1);
            g.lineTo(i - 2, h - 3);
        }
        g.lineTo(2, h - 2);
        g.closePath();
        g.clip();
        const base = cotton ? [211, 128, 78] : [80, 155, 157];
        g.fillStyle = `rgb(${base.map(v => v * (1 - .56 * t)).join(',')})`;
        g.fillRect(0, 0, w, h);
        for (let j = 0; j < w + h; j += cotton ? 3 : 6) {
            stroke(g, j, 0, cotton ? j - h : j, h, '#fff0c04d', .87);
            stroke(g, 0, j, w, cotton ? j - w * .26 : j, '#00293446', 1);
        }
        g.setLineDash([2.5, 2.5]);
        stroke(g, 5, 6, w - 5, 6, '#ffeec7b0', 1);
        stroke(g, 5, h - 6, w - 5, h - 6, '#ffeec7b0', 1);
        g.setLineDash([]);
        const rnd = randomSequence(7612);
        g.globalAlpha = t;
        for (let i = 0; i < (cotton ? 7 : 28); i++) {
            const x = rnd() * (w - 14) + 7, y = rnd() * (h - 10) + 5,
                  radius = (.48 + rnd() * 1.65) * (cotton ? .62 : 1);
            blob(g, x, y, radius, radius * 1.14, 0, '#152c2cc9');
            blob(g, x + .31, y + .36, radius * .76, radius * .86, 0, '#addbcca8');
            blob(g, x - .32, y - .4, radius * .46, radius * .36, 0, '#fff8d5');
        }
        g.restore();
    }
    function plot(rows) {
        const m = measure(history);
        if (!m) return;
        const {ctx: g, w, h} = m;
        g.clearRect(0, 0, w, h);
        const l = 40, r = w - 9, b = h - 22, t = 10;
        const first = rows[0].tick, xx = n => l + (r - l) * (n - first) / 300, yy = a => b - (b - t) * a;
        g.font = type;
        g.textAlign = 'right';
        g.textBaseline = 'middle';
        g.fillStyle = '#486567';
        for (const a of [1, .5, 0]) {
            stroke(g, l, yy(a), r, yy(a), '#14363738', 1);
            g.fillText(`${100 * a}%`, l - 6, yy(a));
        }
        for (let k = 0; k <= 5; k++) {
            const x = xx(first + 60 * k);
            stroke(g, x, t, x, b, '#1436371e', 1);
            g.textAlign = k === 0 ? 'left' : k === 5 ? 'right' : 'center';
            if (k === 0 || k === 5 || first < 600)
                g.fillText(`${(first / 60 + k).toFixed(first % 60 ? 1 : 0)}s`, x, h - 7);
        }
        for (const [key, col, dash] of [['cotton', '#b24b24', []], ['shell', '#006e79', [4, 4]]]) {
            g.lineWidth = 2.35;
            g.strokeStyle = col;
            g.setLineDash(dash);
            g.beginPath();
            for (const row of rows) g.lineTo(xx(row.tick), yy(row[key]));
            g.stroke();
            g.setLineDash([]);
            const end = rows.at(-1);
            blob(g, xx(end.tick), yy(end[key]), 3.4, 3.4, 0, col);
        }
    }
    return ({probe, across, travel, velocity, rows}) => {
        view(probe, across, travel, velocity);
        textile(weave, probe[6], true);
        textile(coating, probe[7], false);
        plot(rows);
    };
}
