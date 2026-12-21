const {summarize, recommend} = window.waterCosts;
const $ = id => document.getElementById(id);
const body = document.body;
const profiles = ['low', 'medium', 'high'];
const label = name => name[0].toUpperCase() + name.slice(1);
const colors = ['#00675c', '#106285', '#a43b14'];
const dashes = [[], [6, 4], [1.5, 3.5]];
const figure = $('trace');
const initialText = $('legend').textContent;
let data = null, live = null;

for (const [i, detail] of profiles.entries()) {
    const tr = document.createElement('tr');
    tr.dataset.row = detail;
    const width = [64,96,144][i];
    tr.innerHTML = `<td><div class="detail"><span class="swatch ${detail}"></span>${label(detail)}
        <span class="grid">${width} × ${width/2}</span></div></td>
        <td><span class="track" aria-hidden="true"><b></b><em></em><i></i></span></td>
        <td class="median"></td><td class="tail"></td><td class="max"></td><td class="status"></td>`;
    $('results').append(tr);
}
const rows = [...$('results').children];
function renderResults() {
    const budget = $('budget').valueAsNumber;
    $('allow').textContent = budget.toFixed(2) + ' ms';
    $('budget').setAttribute('aria-valuetext', budget.toFixed(2) + ' milliseconds');
    const fit = data ? recommend(data, budget) : null;
    body.dataset.choice = data ? fit ?? 'none' : '';
    $('choice').parentNode.dataset.empty = data && !fit ? 'yes' : 'no';
    const stats = data?.map(r => summarize(r.ms));
    const axis = stats && Math.max(budget, ...stats.map(s => s.p95)) * 1.03;
    $('axis').textContent = stats ? `· 0–${axis.toFixed(2)} ms` : '';
    for (const [i, row] of rows.entries()) {
        const detail = row.dataset.row;
        const s = stats?.[i];
        const fits = s && s.p95 <= budget;
        row.className = detail === fit ? 'best' : s && !fits ? 'over' : '';
        row.querySelector('.median').textContent = s ? s.median.toFixed(2) : '—';
        row.querySelector('.tail').textContent = s ? s.p95.toFixed(2) : '—';
        row.querySelector('.max').textContent = s ? s.max.toFixed(2) : '—';
        row.querySelector('.status').textContent = !s ? '—' : detail === fit ? 'Pick' : fits ? 'Fits' : 'Over';
        const bar = row.querySelector('.track');
        bar.classList.toggle('active', !!s);
        bar.querySelector('b').style.width = (s ? s.p95 * 100 / axis : 0) + '%';
        bar.querySelector('em').style.width = (s ? s.median * 100 / axis : 0) + '%';
        bar.querySelector('i').style.left = (s ? budget * 100 / axis : 0) + '%';
    }
    if (!data) return;
    $('choice').textContent = fit ? `Start with ${label(fit)}` : 'No setting fits';
    if (!fit) {
        $('status').textContent = 'Try a higher allowance, fewer probes or a simpler source.';
    } else {
        const cost = stats[profiles.indexOf(fit)].p95;
        $('status').textContent = `P95 is ${cost.toFixed(2)} ms per step. Try ${label(fit)} in Station, then check your own scene.`;
    }
}

function draw() {
    const w = figure.clientWidth, h = figure.clientHeight;
    if (!w || !h) return;
    const scale = Math.min(3, devicePixelRatio || 1);
    figure.width = Math.round(w * scale);
    figure.height = Math.round(h * scale);
    const ctx = figure.getContext('2d');
    ctx.scale(figure.width / w, figure.height / h);
    const left=39, right=w-16, top=14, bottom=h-29;
    const X = f => left + f * (right - left);
    const peak = data ? Math.max(...data.flatMap(r => r.signal.map(v => Math.abs(v[0])*100))) : 25;
    const span = Math.max(5, Math.ceil(peak / 5) * 5);
    const Y = cm => top + (bottom-top) * (.5 - .5 * cm / span);
    ctx.font = '12px "Liberation Mono", monospace';
    ctx.fillStyle = '#45605e';
    ctx.textAlign = 'right';
    for (const cm of [span,0,-span]) {
        ctx.strokeStyle = cm === 0 ? '#99b1a7' : '#c5d1c7';
        ctx.beginPath(); ctx.moveTo(left, Y(cm)); ctx.lineTo(right, Y(cm)); ctx.stroke();
        ctx.fillText((cm > 0 ? '+' : '') + cm, left-7, Y(cm)+4);
    }
    ctx.textAlign = 'center';
    for (const sec of [0,2,4,6,8]) {
        const x = X(sec/8);
        ctx.strokeStyle = '#d1d9cf'; ctx.beginPath(); ctx.moveTo(x,top);ctx.lineTo(x,bottom);ctx.stroke();
        ctx.fillText(sec + 's',x,h-7);
    }
    if (!data) {
        const text = body.dataset.state === 'running' ? 'Sampling the coast…' : 'No run yet';
        ctx.font = '15px "Adwaita Sans", sans-serif';
        const width = ctx.measureText(text).width + 26;
        ctx.fillStyle='#f6f4ea';ctx.fillRect(X(.5)-width/2,Y(0)-15,width,30);
        ctx.fillStyle='#45605e';ctx.fillText(text,X(.5),Y(0)+5);
        figure.setAttribute('aria-label', text);
        $('legend').textContent=initialText;
        return;
    }
    const ranges=[];
    for (const [i, r] of data.entries()) {
        ctx.strokeStyle=colors[i];ctx.lineWidth=2;ctx.lineJoin='round';ctx.lineCap='round';
        ctx.setLineDash(dashes[i]);ctx.beginPath();
        const z=r.signal.map(v=>v[0]*100);
        for (const [j,cm] of z.entries()) ctx.lineTo(X((j+1)/z.length),Y(cm));
        ctx.stroke();ranges.push(`${label(r.detail)} ${Math.min(...z).toFixed(1)} to ${Math.max(...z).toFixed(1)} cm`);
    }
    figure.setAttribute('aria-label','Float ranges over eight seconds: ' + ranges.join('; '));
    $('legend').replaceChildren(...ranges.map((text,i)=>{
        const note=document.createElement('span');
        note.textContent=text;note.style.color=colors[i];return note;
    }));
}

function finish(state, title, copy, error = '') {
    if (live) {
        live.worker.terminate();
        live = null;
    }
    body.dataset.state=state;
    $('choice').textContent=title;
    $('status').textContent=copy;
    $('save').disabled=!data;
    $('notice').textContent=error;
    $('notice').hidden=!error;
    $('run').querySelector('span').textContent = data ? 'Run again' : 'Run test';
    $('progress').value=data ? 180 : 0;
    renderResults(); draw();
}
function cancel() {
    if (live) finish('cancelled','Test stopped','Run again for a complete comparison. Partial runs aren’t scored.');
}
function fail(error) {
    data=null;
    finish('error','No result','Use a browser with WebAssembly and module workers, then retry.',error);
}
function start() {
    if (live) return cancel();
    data=null;
    finish('running','Warming up','Keep this tab visible. Use Stop or Esc to cancel.');
    $('run').querySelector('span').textContent='Stop';
    const script = ['water','policy','trial'].map(id=>$(id).textContent).join('\n;\n');
    // A module worker with a blob:null origin can fail under file: in Chromium.
    // The source is fixed at build time. No form values or external URLs enter it.
    const url='data:text/javascript;charset=utf-8,' + encodeURIComponent(script);
    try {
        const worker = new Worker(url,{type:'module'});
        live={worker};
        worker.onerror = event => {
            if (worker === live?.worker) fail(event.message || 'This browser blocked the local worker.');
        };
        worker.onmessage = ({data: result}) => {
            if (worker !== live?.worker) return;
            if (result.error) return fail(result.error);
            if (!result.rows) {
                $('progress').value=result.completed;
                $('choice').textContent=`Testing ${label(result.detail)}`;
                $('status').textContent=`${result.completed} of ${result.total} timings. Keep this tab visible.`;
                return;
            }
            try {
                const next=result.rows;
                if (next.length !== 3 || !next.every((r,i) => r.detail===profiles[i] && r.signal.length===480))
                    throw Error('Incomplete water trace.');
                recommend(next,$('budget').valueAsNumber);
                data=next;
                finish('done','','');
            } catch (e) { fail(e.message); }
        };
    } catch (e) {
        fail(e.message);
    }
}
$('save').onclick = () => {
    if (!data) return;
    const lines=['detail,end_tick,ms_per_step,marker_m,total_vertical_n,sum_surface_m'];
    for (const row of data) {
        row.ms.forEach((value,i)=>{
            const end=(i+1)*8;
            lines.push([row.detail,120+end,value,...row.signal[end-1]].join(','));
        });
    }
    const href=URL.createObjectURL(new Blob([lines.join('\r\n')+'\r\n'],{type:'text/csv'}));
    const link=document.createElement('a');
    link.href=href; link.download='WaterBudget.csv'; link.click();
    setTimeout(()=>URL.revokeObjectURL(href),30000);
};
$('run').onclick=start;
$('budget').oninput=renderResults;
$('reset').onclick=()=>{ $('budget').value='2';renderResults(); };
window.addEventListener('keydown',e=>{ if(e.key==='Escape')cancel(); });
document.addEventListener('visibilitychange',()=>{ if (document.hidden) cancel(); });
window.addEventListener('pagehide',cancel);
new ResizeObserver(draw).observe(figure);
renderResults();draw();
