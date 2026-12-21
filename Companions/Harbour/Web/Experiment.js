// One owner, one clock: no inferred moisture, water or drag in JS.
async function startBench() {
    const api = await openStation(binary), clock = frameClock();
    const $ = id => document.getElementById(id);
    const stream = $('stream'), height = $('height'), air = $('air'), flow = $('flow');
    const play = $('play'), rack = $('cycle'), body = document.body;
    const paint = drawHarbour({stream, history: $('history'), weave: $('weave'), coating: $('coating')});
    const signed = (n, d = 2) => `${n < 0 ? '−' : n > 0 ? '+' : ''}${Math.abs(n).toFixed(d)}`;
    const set = (el, text) => {
        if (el.textContent !== text) el.textContent = text;
    };
    let playing = false, cycle = false, complete = false, pointer = null, frame = 0;
    let across = 0, velocity = 0, travel = 0, rows = [];
    function sample(x, z) {
        const address = api.testPoint(x, z);
        if (!address) throw Error('The probe is outside the surveyed channel.');
        const result = new Float32Array(api.memory.buffer, address, 10).slice();
        if (!result.every(Number.isFinite)) throw Error('Invalid water reading.');
        return result;
    }
    function survey() {
        if (!api.survey(flow.valueAsNumber / 10)) throw Error('Survey rejected.');
        velocity = sample(0, 0)[1];
    }
    function measure() {
        const tick = api.ticks(), p = sample(across, height.valueAsNumber);
        return {
            tick,
            time_s: tick / 60,
            across_cm: across,
            height_cm: height.valueAsNumber,
            wind_m_s: air.valueAsNumber / 10,
            discharge_m3_s: flow.valueAsNumber / 10,
            current_m_s: p[1] / 100,
            depth_cm: p[2],
            immersed: p[3],
            drag_n: p[4],
            vertical_n: p[5],
            cotton: p[6],
            shell: p[7],
            cotton_load: p[8],
            shell_load: p[9]
        };
    }
    function show() {
        const tick = api.ticks(), z = height.valueAsNumber, p = sample(across, z), wet = p[0] === 2;
        const water = wet ? 'water' : 'bank';
        if (height.disabled === wet) height.disabled = !wet;
        const area = !wet ? 'On the bank' :
            p[3] === 0    ? (z < 0 ? 'Below bed' : 'Above water') :
            p[3] === 1    ? 'Submerged' :
                            'In water';
        const position =
            across === 0 ? 'Centre line' : `${Math.abs(across)} cm ${across < 0 ? 'left' : 'right'}`;
        const ds = {
            tick,
            playing,
            zone: water,
            across,
            wind: air.valueAsNumber / 10,
            drag: p[4],
            immersion: p[3],
            cotton: p[6],
            shell: p[7],
            cycle
        };
        for (const [key, val] of Object.entries(ds))
            if (body.dataset[key] !== String(val)) body.dataset[key] = val;
        stream.setAttribute('aria-valuenow', across);
        stream.setAttribute('aria-valuetext', position + ', ' + area.toLowerCase());
        set($('position'), position);
        set($('zone'), area);
        set($('time'), (tick / 60).toFixed(2) + ' s');
        set($('current'), signed(p[1] / 100));
        set($('wet'), (p[3] * 100).toFixed(0));
        set($('drag'), signed(p[4]));
        set($('depth'), p[2].toFixed(1));
        set($('cotton'), (100 * p[6]).toFixed(1) + '%');
        set($('shell'), (100 * p[7]).toFixed(1) + '%');
        set($('cottonLoad'), p[8].toFixed(2) + '× dry load');
        set($('shellLoad'), p[9].toFixed(2) + '× dry load');
        set($('volume'), signed(flow.valueAsNumber / 10, 1) + ' m³/s');
        set($('datum'),
            !wet        ? 'On bank' :
                z === 0 ? 'At surface' :
                          `${Math.abs(z)} cm ${z < 0 ? 'below' : 'above'}`);
        set($('airValue'), (air.valueAsNumber / 10).toFixed(1) + ' m/s');
        air.setAttribute('aria-valuetext', $('airValue').textContent);
        flow.setAttribute('aria-valuetext', $('volume').textContent);
        height.setAttribute(
            'aria-valuetext', wet ? $('datum').textContent : `On bank. Return height ${z} cm`);
        set(play.querySelector('span'), playing ? 'Pause' : 'Play');
        play.setAttribute('aria-pressed', String(playing));
        const note = complete ?
            'Three seconds on the bank: the shell is almost dry. Cotton still holds most of its water.' :
            cycle ?
            (playing ? '' : 'Paused. ') +
                (tick <= 120 ? 'Soaking both samples for two seconds.' :
                               'On the bank for three seconds. Compare the curves as they fall.') :
            !wet ?
            'Dry bank. Drag back to the river to set probe height.' :
            area === 'Below bed' ?
            'The probe is below this shallow riverbed. Raise it or move it towards the centre.' :
            !playing ?
            'Press Play or try the five-second test.' :
            p[3] === 0 ?
            'The probe is above the surface. Lower its centre to wet the samples.' :
            'Move towards a bank to find slower water. Reverse the current to change the direction of drag.';
        set($('note'), note);
        paint({probe: p, across, travel, velocity, rows});
    }
    function stop() {
        playing = false;
        clock.reset();
        cancelAnimationFrame(frame);
        frame = 0;
    }
    function release() {
        if (pointer !== null && stream.hasPointerCapture(pointer)) stream.releasePointerCapture(pointer);
        pointer = null;
    }
    function tickOnce() {
        if (cycle && api.ticks() === 120) across = 165;
        if (!api.advanceProbe(across, height.valueAsNumber, air.valueAsNumber * 10))
            throw Error('Step rejected. Reset to restart.');
        travel += velocity / 60;
        rows.push(measure());
        if (rows.length > 301) rows.shift();
        if (cycle && api.ticks() === 300) {
            cycle = false;
            complete = true;
            stop();
        }
    }
    function animate(now) {
        if (!playing) return;
        const count = clock.due(now);
        try {
            for (let k = 0; k < count && playing; k++) tickOnce();
            if (count) show();
            if (playing) frame = requestAnimationFrame(animate);
        } catch (e) {
            stop();
            fault(e);
        }
    }
    function run() {
        if (!playing) {
            complete = false;
            playing = true;
            clock.reset();
            frame = requestAnimationFrame(animate);
        }
        show();
    }
    function reset(forTest = false) {
        stop();
        release();
        api.restart();
        across = 0;
        travel = 0;
        cycle = forTest;
        complete = false;
        flow.value = 12;
        air.value = 20;
        height.value = forTest ? -15 : 0;
        survey();
        rows = [measure()];
        if (forTest)
            run();
        else
            show();
    }
    function manual() {
        cycle = false;
        complete = false;
        if (!api.ticks()) rows = [measure()];
        show();
    }
    function move(cm) {
        across = Math.round(Math.min(180, Math.max(-180, cm)));
        manual();
    }
    function drag(e) {
        const rect = stream.getBoundingClientRect();
        if (rect.width > 0) move(400 * ((e.clientX - rect.left) / rect.width - .5));
    }
    stream.addEventListener('pointerdown', e => {
        if (pointer !== null || !e.isPrimary || e.button !== 0) return;
        pointer = e.pointerId;
        stream.setPointerCapture(pointer);
        drag(e);
    });
    stream.addEventListener('pointermove', e => {
        if (e.pointerId === pointer) drag(e);
    });
    stream.addEventListener('pointerup', e => {
        if (e.pointerId === pointer) {
            drag(e);
            release();
        }
    });
    for (const ev of ['pointercancel', 'lostpointercapture'])
        stream.addEventListener(ev, e => {
            if (e.pointerId === pointer) release();
        });
    stream.addEventListener('keydown', e => {
        if (e.metaKey || e.ctrlKey || e.altKey) return;
        const step = e.shiftKey ? 1 : 5;
        const x = {
            ArrowLeft: across - step,
            ArrowRight: across + step,
            ArrowUp: across + step,
            ArrowDown: across - step,
            Home: -180,
            End: 180,
            '0': 0
        }[e.key];
        if (typeof x === 'number') {
            e.preventDefault();
            move(x);
        }
    });
    for (const node of [flow, height, air])
        node.addEventListener('input', () => {
            if (node === flow) survey();
            manual();
        });
    $('reverse').onclick = () => {
        flow.value = -flow.valueAsNumber;
        survey();
        manual();
    };
    play.onclick = () => {
        if (playing) {
            stop();
            show();
        } else
            run();
    };
    $('reset').onclick = () => reset();
    rack.onclick = () => reset(true);
    $('step').onclick = () => {
        stop();
        complete = false;
        tickOnce();
        show();
    };
    $('save').onclick = () => {
        const fields = Object.keys(rows[0]);
        const text =
            [fields.join(','), ...rows.map(row => fields.map(k => row[k]).join(','))].join('\r\n') + '\r\n';
        const url = URL.createObjectURL(new Blob([text], {type: 'text/csv;charset=utf-8'}));
        const link = document.createElement('a');
        link.download = 'Harbour.csv';
        link.href = url;
        document.body.append(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 2000);
    };
    function pause() {
        release();
        stop();
        show();
    }
    window.addEventListener('keydown', e => {
        if (e.defaultPrevented || e.metaKey || e.ctrlKey || e.altKey || e.repeat) return;
        if (e.key === 'Escape') {
            pause();
            return;
        }
        if (e.code === 'Space' && !e.target.closest('button,summary,input')) {
            e.preventDefault();
            play.click();
        }
        if (e.code === 'Period') {
            $('step').click();
            e.preventDefault();
        }
        if (e.code === 'KeyR') reset();
    });
    document.addEventListener('visibilitychange', () => {
        if (document.hidden) pause();
    });
    window.addEventListener('blur', pause);
    reset();
    body.dataset.ready = 'yes';
    const observer = new ResizeObserver(() => show());
    for (const node of [stream, $('history'), $('weave'), $('coating')]) observer.observe(node);
    window.addEventListener('resize', show);
}
function fault(reason) {
    const error = document.getElementById('error');
    error.hidden = false;
    error.textContent =
        'Dry dock could not run. Open the complete offline page with WebAssembly enabled. ' + reason.message;
    document.body.dataset.ready = 'error';
}
startBench().catch(fault);
