"""CPU equivalence, no engine, no network. Compile the exact C++ station for native and browser."""

import argparse
import base64
import json
import math
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

if not __debug__:
    raise RuntimeError("Run water QA with assertions enabled")

root = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--wasm", type=Path, required=True)
parser.add_argument("--page", type=Path)
parser.add_argument("--shots", type=Path)
args = parser.parse_args()
source = root / "Examples/Water/Web/Module.cpp"
assert source.is_file() and args.wasm.is_file(), "Missing browser physics module"
inc = [
    "-I" + str(root / f"Plugins/Afterform{s}/Source/Afterform{s}/Public") for s in ("Core", "Environment")
]
inc.append("-I" + str(root / "Source/Afterform"))
inc.append("-I" + str(root / "Examples/Water"))
with tempfile.TemporaryDirectory(dir=os.getenv("TMPDIR")) as d, sync_playwright() as pw:
    exe = Path(d) / "probe"
    subprocess.run(
        [
            os.environ.get("CXX", "clang++"),
            "-std=c++20",
            "-O3",
            "-ffp-contract=off",
            "-Wall",
            "-Wextra",
            "-Werror",
            *inc,
            source,
            "-o",
            exe,
        ],
        check=True,
    )
    expected = json.loads(subprocess.check_output([exe], text=True, timeout=60))
    errors = []

    def clean(page):
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text[:500]) if m.type == "error" else None)
        page.on(
            "request",
            lambda r: errors.append(r.url[:255]) if r.url.startswith(("http:", "https:")) else None,
        )

    chromium = os.environ.get("CHROMIUM") or shutil.which("chromium") or None
    browser = pw.chromium.launch(
        executable_path=chromium,
        headless=True,
        args=[
            "--disable-background-networking",
            "--disable-component-update",
            "--no-first-run",
            "--disable-dev-shm-usage",
            "--disable-extensions",
            "--enable-unsafe-swiftshader",
            "--use-angle=swiftshader",
        ],
    )
    page = browser.new_page(offline=True)
    clean(page)
    runtime = (source.parent / "Runtime.js").read_text()
    actual, fronts = page.evaluate(
        "async blob=>{\n"
        + runtime
        + """
        const e=await openStation(blob);
        if(e.step(1) || e.step(-1) || e.step(121) || e.start(3,1) || e.start(1,2))throw Error('invalid inputs accepted');
        if(typeof e.drag!=="function"||typeof e.lift!=="function")throw Error("No fixed-step stroke");
        const list=[];
        for (let profile=0;profile<3;profile++) {
          if(!e.start(profile,1)||e.width()!==[64,96,144][profile] || e.height()*2!==e.width())throw Error('profile mismatch');
          for (let i=0;i<60;i++) {
            if(i===17&&!e.splash(.5,0,1.2)) throw Error('impact failed');
            if(i>=30 && i<41 && !e.drag(.4+.125*(i-30),-.85))throw Error('stroke failed');
            if(i===41)e.lift();
            if(!e.step(10))throw Error('solver failure');
            const grid=new Float32Array(e.memory.buffer,e.pixels(),e.width()*e.height()*4);
            let air=0,mass=0;
            for(let j=0;j<grid.length;j+=4){air+=grid[j+3];mass+=grid[j+1];}
            list.push([profile,e.seconds(),e.front(),e.buoy(),e.peak(),air,mass]);
          }
        }
        // Feed the exported face straight back to Wasm, then test its adjacent doubles.
        function roundTrip(){
            const x=e.front(), at=p=>[stationProbe(e,p,0,0,0,0,0,0,false).kind,e.drag(p,0),e.splash(p,0,1)];
            function adjacent(direction){
                const value=new Float64Array([x]);
                new BigUint64Array(value.buffer)[0]+=BigInt(Math.sign(x)*direction);
                return value[0];
            }
            return [x,at(x),at(adjacent(-1)),at(adjacent(1))];
        }
        if(!e.start(1,1)||!e.step(120)||!e.step(120)||!e.step(9))throw Error('coast front replay');
        const fronts=[roundTrip()];
        for(const firstWet of [3,17]){
            const n=e.columns(0), address=e.gameBed(0);
            if(!address)throw Error('survey allocation');
            const bed=new Float32Array(e.memory.buffer,address,n*n);
            for(let i=0;i<bed.length;i+=2)bed.set((i/2)%n<firstWet?[1,1]:[-1,0],i);
            if(!e.gameStart(0,0,0,1))throw Error('survey front replay');
            fronts.push(roundTrip());
        }
        return [list,fronts];
    }""",
        base64.b64encode(args.wasm.read_bytes()).decode(),
    )
    wet, dry = ["column", 1, 1], ["dry", 0, 0]
    assert fronts == [[x, wet, dry, wet] for x in (-3.4, -3.9, 0.3)], ("front, at, left, right", fronts)

    def compare(traces, reference):
        assert len(traces) == len(reference) == 180
        tolerances = (0, 1e-9, 1e-4, 0.001, 0.005, 0.05, 0.05)
        worst = [0.0] * len(tolerances)
        for row, (actual_row, native_row) in enumerate(zip(traces, reference, strict=True)):
            for i, (a, b, tol) in enumerate(zip(actual_row, native_row, tolerances, strict=True)):
                if not (math.isfinite(a) and math.isfinite(b)):
                    raise ValueError(f"Non-finite reading at {row=}, column {i}: wasm={a}, native={b}")
                delta = abs(a - b)
                assert delta <= tol, (row, i, a, b, delta, tol)
                worst[i] = max(worst[i], delta)
        return worst

    worst = compare(actual, expected)
    # A late NaN used to disappear in max() after a valid first reading.
    for side in range(2):
        pair = [actual, expected]
        pair[side] = [row.copy() for row in pair[side]]
        pair[side][20][5] = float("nan")
        try:
            compare(*pair)
        except ValueError:
            pass
        else:
            raise AssertionError(f"Accepted NaN air reading in trace {side} at row 20")
    print(f"PASS native vs Chromium WebAssembly across {len(actual)} readings. Max differences: {worst}")
    assert not errors, errors[:5]
    if args.page:
        assert args.page.is_file(), "Missing self-contained station"
        html = args.page.read_text()
        assert base64.b64encode(args.wasm.read_bytes()).decode() in html
        assert "musl as a whole is licensed" in html and "LLVM Exceptions" in html, (
            "C/C++ runtime notices omitted"
        )
        detail = [("wide", 1300, 881), ("phone", 385, 782), ("compact", 930, 520), ("cpu", 970, 655)]

        def view(page):
            return page.evaluate("""() => ({t: Number(document.body.dataset.step),fps:document.body.dataset.renderer,
                live:document.querySelector('#play').getAttribute('aria-pressed'),
                splash:Number(document.body.dataset.impacts), peak:Number(document.body.dataset.peak),
                mode:document.body.dataset.mode, profile:document.body.dataset.profile, view:document.body.dataset.view,
                dz:Number(document.body.dataset.buoy),wide:document.documentElement.scrollWidth>innerWidth+1,
                hidden:[...document.querySelectorAll('button,select')].filter(a=>a.offsetWidth && (a.getBoundingClientRect().right>innerWidth+1 || a.getBoundingClientRect().left<0)).map(a=>a.id)})""")

        def save(p, filename):
            if args.shots:
                args.shots.mkdir(exist_ok=True, parents=True)
                p.screenshot(path=args.shots / (filename + ".png"), full_page=True)

        import io

        from PIL import Image, ImageChops

        def capture(page, selector):
            return Image.open(io.BytesIO(page.locator(selector).screenshot())).convert("RGB")

        def check_snapshot(p):
            # Replay in a separate instance. Check wake nodes before either renderer filters them.
            dry, wet = p.evaluate("""async () => {
                const e=await openStation(binary);
                if(!e.start(2,0)||!e.splash(-2.4667,.06667,1.7)||!e.step(5))throw Error('shore replay');
                const src=new Float32Array(e.memory.buffer,e.ripples(),e.side()**2*3);
                const original=src.slice();
                const m=snapshot(e,new Float32Array(src.length));
                if(!src.every((x,i)=>x===original[i]))throw Error('display changed solver memory');
                const node=x=>{
                    const i=3*(73*m.n+x);
                    return Array.from(m.waves.slice(i,i+3));
                };
                return [node(33),node(35)];
            }""")
            assert dry == [0, 0, 0] and abs(wet[0]) > 0.1 and wet[2] > 0.1, (dry, wet)

        def check_peak(p):
            # A paddle parallel to the shore can leave the strongest node on dry land.
            p.locator("#profile").select_option("medium")
            p.locator("#reset").click()
            box = p.locator("#ocean").bounding_box()
            scale = box["width"] / 9.2
            x = box["x"] + box["width"] / 2 - 2.565 * scale
            y = box["y"] + box["height"] / 2
            p.mouse.move(x, y)
            p.mouse.down()
            for i in range(1, 14):
                p.mouse.move(x, y + 0.04 * i * scale)
                p.keyboard.press(".")
            p.mouse.up()
            raw, wet = p.evaluate("""async ()=>{
                // Independent oracle: raw solver heights at public column probes, not
                // snapshot's own mask. Form physical node coordinates in one division.
                function columnPeak(e,checkNodes=false){
                    const n=e.side(),src=new Float32Array(e.memory.buffer,e.ripples(),n*n*3);
                    const metres=i=>(2*i-n+1)*24/(5*(n-1));
                    // Light every node in a private copy, including the normally zero
                    // border. Never modify the live solver or derive expected coverage
                    // from pixels or from the displayed field.
                    let diagnostic;
                    if(checkNodes){
                        e.pixels();
                        const buffer=e.memory.buffer.slice(0);
                        new Float32Array(buffer,e.ripples(),src.length).fill(1);
                        diagnostic=snapshot({...e,memory:{buffer}},new Float32Array(src.length));
                    }
                    let peak=0;
                    for(let j=0,k=0;j<n;j++)for(let i=0;i<n;i++,k+=3){
                        const q=stationProbe(e,metres(i),metres(j),0,0,0,0,0,false);
                        const wet=q.kind==='column';
                        if(wet)peak=Math.max(peak,Math.abs(src[k]));
                        if(diagnostic && diagnostic.waves[k]!==Number(wet))
                            throw Error(`${n} nodes at (${metres(i)},${metres(j)}): mask disagrees with ${q.kind}`);
                    }
                    return peak;
                }
                const e=await openStation(binary);
                for(let profile=0;profile<3;profile++){
                    if(!e.start(profile,0)||!e.splash(-2.39,.2,1.7)||!e.step(1))throw Error('node replay');
                    const expected=columnPeak(e,true),m=snapshot(e,new Float32Array(e.side()**2*3));
                    if(m.peak!==expected)throw Error(`profile ${profile}: displayed ${m.peak} vs column ${expected} cm`);
                }
                e.start(1,0); e.splash(-2.565,0,1.7); e.drag(-2.565,0);
                for(let i=1;i<=13;i++){e.drag(-2.565,i*.04);e.step(1);}
                return [e.peak(),columnPeak(e)];
            }""")
            state = view(p)
            assert state["t"] == 13 and state["splash"] == 1, state
            assert raw > wet + 0.1 and abs(state["peak"] - raw) < 0.001, (state, raw, wet)
            displayed = p.locator("#peak").inner_text()
            assert displayed == f"{wet:.1f} cm", ("unmasked peak", displayed, raw, wet)

        def check_coverage(p):
            # At Low the dry cell ends at -2.4 m. Filtered depth already looks wet at -2.46.
            sites = [-2.46, -2.25]
            # Isolate foam from changing depth: light up both cells' air
            # channel in a display copy, not the solver. Read actual rendered pixels.
            kinds, samples = p.evaluate(
                """async sites=>{
                const e=await openStation(binary);
                if(!e.start(0,0))throw Error('Low Still replay');
                const kinds=sites.map(x=>stationProbe(e,x,.15,0,0,0,0,0,false).kind);
                const m=snapshot(e,new Float32Array(e.side()**2*3));
                m.rough=0; m.pixels=m.pixels.slice();
                const tile=document.createElement('canvas'), read=document.createElement('canvas').getContext('2d');
                tile.width=920; tile.height=240;
                const renderer=location.hash==='#canvas'?plotRenderer(tile):surface(tile);
                function draw(field,air){
                    for(const col of [7,8])m.pixels[4*(16*m.w+col)+3]=air;
                    renderer.draw(m,[9.2,2.4],field);
                    return sites.map(x=>{
                        read.drawImage(tile,Math.round(460+x*100),135,1,1,0,0,1,1);
                        return Array.from(read.getImageData(0,0,1,1).data);
                    });
                }
                return [kinds,[false,true].map(field=>[draw(field,0),draw(field,1)])];
            }""",
                sites,
            )
            assert kinds == ["dry", "column"]
            for before, after in samples:
                assert before[0] == after[0] and before[1] != after[1], ("shore foam", before, after)
            for mode in ("coast", "field"):
                assert view(p)["view"] == mode
                img = capture(p, "#ocean")
                scale = img.width / 9.2
                y = round(img.height / 2 + 0.15 * scale)
                dry, wet = [img.getpixel((round(img.width / 2 + x * scale), y)) for x in sites]
                assert dry[0] > dry[1] + 8 and dry[1] > dry[2] + 15, (mode, "not sand", dry, wet)
                if mode == "field":
                    assert wet[1] > wet[0] + 50, (mode, "missing adjacent water", wet)
                p.locator("#data").click()

        def check_shore(p):
            # High detail: neighbouring cell centres at x=-2.6 (dry) and -2.4667 (wet).
            p.locator("#profile").select_option("high")
            box = p.locator("#ocean").bounding_box()
            scale = box["width"] / 9.2

            def x(metres):
                return box["width"] / 2 + metres * scale

            def peak(change, at):
                u, v = round(x(at)), round(y)
                crop = change.crop((u - 1, v - 1, u + 2, v + 2))
                return max(hi for lo, hi in crop.getextrema())

            y = box["height"] / 2 + 0.06667 * scale
            p.mouse.click(box["x"] + x(-2.6), box["y"] + y)
            assert view(p)["splash"] == 0, "Dry shore admitted a splash"
            coast = capture(p, "#ocean")
            p.locator("#data").click()
            field = capture(p, "#ocean")
            p.mouse.click(box["x"] + x(-2.4667), box["y"] + y)
            assert view(p)["splash"] == 1
            for _ in range(5):
                p.keyboard.press(".")
            assert view(p)["t"] == 5
            for mode, before in (("field", field), ("coast", coast)):
                assert view(p)["view"] == mode
                change = ImageChops.difference(before, capture(p, "#ocean"))

                for dry in (-2.6, -2.57):
                    assert peak(change, dry) == 0, (mode, "wake on dry sand", dry, peak(change, dry))
                wet = peak(change, -2.4667)
                assert wet > 12, (mode, "missing adjacent wet wake", wet)
                if mode == "field":
                    p.locator("#data").click()

        def check_focus(p, name):
            canvas = p.locator("#ocean")

            def ring():
                # The computed outline can exist but be entirely clipped by .water.
                image = capture(p, "#ocean")
                strip = image.crop((0, 0, image.width, 8))
                colors = strip.getcolors(strip.width * strip.height)
                return sum(n for n, rgb in colors if rgb == (227, 134, 63)) / image.width

            for key in ("Tab", "Escape"):
                p.locator("#reset").click()
                p.keyboard.press(key)
                expect(canvas).to_be_focused()
                assert ring() >= 2, (name, key, "keyboard focus clipped")
                if key == "Escape":
                    save(p, name + "-focus")
                canvas.click(position={"x": 55, "y": 90})
                assert ring() < 0.1, (name, key, "pointer focus obscures map")
                expect(canvas).to_be_focused()

        def check_centreline(p):
            # Low swell, vertex 66: the two shore rows differ at tick 378. Use a
            # 1 px/vertex, 100 px/m plot to measure the paths before raster rounding.
            plotted, expected = p.evaluate("""async ()=>{
                const e=await openStation(binary);
                if(!e.start(0,1)||![120,120,120,18].every(n=>e.step(n)))throw Error('section replay');
                const m=snapshot(e,new Float32Array(e.side()**2*3));
                const plot=document.createElement('canvas'), ctx=plot.getContext('2d');
                plot.style.cssText='width:310px;height:178px';
                document.body.append(plot);
                const heights=[];
                for(const op of ['moveTo','lineTo']){
                    const draw=ctx[op].bind(ctx);
                    ctx[op]=(x,y)=>{if(Math.abs(x-104)<1e-6)heights.push((66-y)/100);draw(x,y);};
                }
                section(plot,m); plot.remove();
                const x=9.2*(66/260-.5), centre=x+4.8;
                const sample=(row,col)=>{
                    const i=4*(row*64+col);
                    return [m.pixels[i],m.pixels[i]-m.pixels[i+1]];
                };
                // Cell centres at -2.55 and -2.25 m, y = +/-0.15 m.
                const f=(x+2.55)/.3;
                const expected=[0,1].map(k=>[15,16].reduce((sum,j)=>
                    sum+.5*((1-f)*sample(j,7)[k]+f*sample(j,8)[k]),0));
                const u=centre/.2, i=Math.floor(u), k=3*(24*49+i);
                expected[0]+=.01*(m.waves[k]*(1-u+i)+m.waves[k+3]*(u-i));
                return [heights,expected];
            }""")
            assert len(plotted) == 2 and all(abs(a - b) < 1e-6 for a, b in zip(plotted, expected)), (
                "A–B surface and bed at y=0",
                plotted,
                expected,
            )

        def check_section(p):
            # Start from still water: only the Enter impact can move the section.
            p.locator("#reset").click()
            p.keyboard.press("Escape")
            plot = capture(p, "#profilePlot")
            colors = plot.getcolors(plot.width * plot.height)
            water = sum(n for n, (r, g, b) in colors if g > r + 22 and b > r + 16)
            bed = sum(n for n, (r, g, b) in colors if r > b + 27 and g > b + 15)
            assert min(water, bed) > plot.width, ("missing water or bed", water, bed)
            impacts = view(p)["splash"]
            p.keyboard.press("Enter")
            assert view(p)["splash"] == impacts + 1, "Enter missed the water"
            p.keyboard.press(".")
            assert view(p)["t"] == 1
            delta = ImageChops.difference(plot, capture(p, "#profilePlot"))
            # The keyboard splash is at +0.6 m on A–B. Ignore labels and grid margins.
            x = round(38 + (0.5 + 0.6 / 9.2) * (plot.width - 50))
            crest = delta.crop((x - 5, 10, x + 5, plot.height - 20))
            assert max(hi for lo, hi in crest.getextrema()) > 20, "Section did not respond to impact"

        def check_context_loss(p):
            # Interrupt live play with an unfinished stroke. Compare the last
            # presented measurements at event dispatch, not at a racy prior frame.
            p.locator("#data").click()
            p.locator("#play").click()
            ocean = p.locator("#ocean")
            box = ocean.bounding_box()
            p.mouse.move(box["x"] + box["width"] * 0.6, box["y"] + 100)
            p.mouse.down()
            expect(p.locator("body")).to_have_attribute("data-step", re.compile(r"^[1-9]\d+$"))
            readings = """()=>[document.body.dataset.step,document.body.dataset.impacts,
                ...['clock','front','marker','peak','tag'].map(id=>document.getElementById(id).textContent)]"""
            assert view(p)["live"] == "true"
            before = p.evaluate(f"""()=>new Promise(resolve=>{{
                const canvas=document.getElementById('ocean'), read={readings};
                const ext=canvas.getContext('webgl2').getExtension('WEBGL_lose_context');
                canvas.addEventListener('webglcontextlost',()=>resolve(read()),{{once:true,capture:true}});
                ext.loseContext();
            }})""")
            state = view(p)
            assert state["live"] == "false" and state["fps"] == "Canvas 2D", state
            assert state["splash"] == 1 and state["view"] == "field" and state["profile"] == "high", state
            expect(p.locator("#details")).to_contain_text("Canvas 2D")
            expect(p.locator("#error")).to_be_hidden()
            expect(ocean).to_be_focused()
            image = capture(p, "#ocean")
            # Exclude labels and the transect; overlays can still draw over a blank canvas.
            band = image.crop((10, 90, image.width - 10, 125))
            lo, hi = band.getextrema()[0]
            assert lo < 60 and hi > 140, "blank after context loss"
            assert p.evaluate(readings) == before
            save(p, "recovered")
            # A new touch must work even before the interrupted mouse button comes up.
            p.touchscreen.tap(box["x"] + box["width"] * 0.45, box["y"] + 110)
            p.mouse.up()
            assert view(p)["splash"] == 2, "lost pointer capture left stroke latched"
            p.keyboard.press(".")
            assert view(p)["t"] == state["t"] + 1
            expect(p.locator("#clock")).to_have_text(f"{(state['t'] + 1) / 60:.2f} s")
            p.keyboard.press("r")
            assert view(p)["splash"] == view(p)["t"] == 0
            expect(p.locator("#peak")).to_have_text("0.0 cm")
            p.keyboard.press("d")
            p.locator("#scenario").select_option("calm")
            # Reuse the resize + localized splash test on the replacement canvas.
            check_ultrawide(p, "recovered")
            p.keyboard.press("Space")
            expect(p.locator("body")).to_have_attribute("data-step", re.compile(r"^[1-9]\d+$"))
            p.keyboard.press("Escape")
            assert view(p)["live"] == "false" and view(p)["peak"] > 0.1

        def check_ultrawide(p, name):
            p.set_viewport_size({"width": 1600, "height": 420})
            p.locator("#reset").click()
            assert not view(p)["wide"] and not view(p)["hidden"]
            box = p.locator("#ocean").bounding_box()
            width, height = box["width"], box["height"]
            metre = p.locator("#metre").bounding_box()["width"]
            assert abs(metre - width / 9.2) < 1
            before = capture(p, "#ocean")
            # Search near the mooring, excluding the orange dot in the legend.
            centre = round(width / 2 + 1.35 * metre)
            marker = before.crop((centre - 24, 2, centre + 24, round(height / 2)))
            colors = marker.getcolors(marker.width * marker.height)
            orange = sum(n for n, (r, g, b) in colors if r > 160 and r > g + 75 and b < 90)
            assert orange > 90, (name, "float missing", orange)
            save(p, name + "-ultrawide")
            # An off-centre click must disturb the water under the pointer.
            u, v = round(0.56 * width), round(0.16 * height)
            p.mouse.click(box["x"] + u, box["y"] + v)
            assert view(p)["splash"] == 1
            diff = ImageChops.difference(before, capture(p, "#ocean"))
            hit = diff.crop((u - 3, v - 3, u + 4, v + 4))
            assert max(hi for lo, hi in hit.getextrema()) > 30, (name, "pointer misaligned")

        for name, w, h in detail:
            p = browser.new_page(offline=True, has_touch=True, viewport={"width": w, "height": h})
            clean(p)
            p.goto(args.page.resolve().as_uri() + ("#canvas" if name == "cpu" else ""))
            expect(p.locator("body")).to_have_attribute(
                "data-step", re.compile(r"^(?:[4-9]|[1-9]\d+)$"), timeout=12000
            )
            p.locator("#play").click()
            state = view(p)
            assert state["live"] == "false" and not state["wide"] and not state["hidden"], state
            assert state["mode"] == "coast" and state["fps"] in ("WebGL 2", "Canvas 2D"), state
            assert state["fps"] == ("Canvas 2D" if name == "cpu" else "WebGL 2"), state
            save(p, name)
            if name == "wide":
                check_snapshot(p)
                check_centreline(p)
            if name in ("wide", "cpu"):
                initial = capture(p, "#ocean")
                still = capture(p, "#ocean")
                assert not ImageChops.difference(initial, still).getbbox(), "Unclocked motion while paused"
                assert min(hi - lo for lo, hi in initial.getextrema()) > 60, "Blank water"
            p.locator("#next").click()
            assert view(p)["t"] == state["t"] + 1
            p.locator("#reset").click()
            assert view(p)["t"] == 0 and view(p)["live"] == "false"
            p.locator("#scenario").select_option("calm")
            assert view(p)["mode"] == "calm"
            if name == "wide":
                check_peak(p)
            if name in ("wide", "cpu"):
                check_focus(p, name)
                check_shore(p)
            p.locator("#profile").select_option("low")
            assert view(p)["profile"] == "low"
            if name in ("wide", "cpu"):
                check_coverage(p)
            p.locator("#next").click()
            if name in ("wide", "cpu"):
                pre = capture(p, "#ocean")
            assert abs(view(p)["dz"]) < 0.0001
            box = p.locator("#ocean").bounding_box()
            assert box
            cx, cy = box["x"] + box["width"] * 0.52, box["y"] + box["height"] * 0.43
            if name == "phone":
                p.touchscreen.tap(cx, cy)
            else:
                p.mouse.click(cx, cy)
            assert view(p)["splash"] == 1, view(p)
            p.locator("#next").click()
            assert view(p)["peak"] > 0.1
            if name in ("wide", "cpu"):
                post = capture(p, "#ocean")
                diff = ImageChops.difference(pre, post)
                assert diff.getbbox() and max(hi for lo, hi in diff.getextrema()) > 18, "No impact drew"
                # Every motion event used to spawn a separate drop. Step the same
                # held stroke through a turn, then confirm a local wake at its tip.
                p.locator("#reset").click()
                p.mouse.move(cx, cy)
                p.mouse.down()
                p.keyboard.press(".")
                for j in range(1, 13):
                    p.mouse.move(cx + j * 10, cy + j * 2, steps=2)
                    p.keyboard.press(".")
                p.mouse.up()
                state = view(p)
                assert state["t"] == 13 and state["splash"] == 1, "Drag repeated impacts or double-stepped"
                trail = ImageChops.difference(capture(p, "#ocean"), pre)
                x, y = round(cx - box["x"] + 114), round(cy - box["y"] + 22)
                tip = trail.crop((x - 26, y - 25, x + 26, y + 25))
                assert max(hi for lo, hi in tip.getextrema()) > 21, "No drawing at moving contact"
            check_section(p)
            if name in ("wide", "cpu"):
                check_ultrawide(p, name)
                p.set_viewport_size({"width": 555, "height": 700})
                assert not view(p)["wide"]
                p.set_viewport_size({"width": w, "height": h})
            p.locator("#data").click()
            assert view(p)["view"] == "field"
            save(p, name + "-field")
            p.locator("#data").click()
            p.locator("#play").click()
            expect(p.locator("body")).to_have_attribute(
                "data-step", re.compile(r"^[1-9]\d+$"), timeout=12000
            )
            p.locator("#play").click()
            assert view(p)["live"] == "false"
            p.locator("#scenario").select_option("coast")
            p.locator("#profile").select_option("high")
            assert view(p)["profile"] == "high" and view(p)["t"] == 0
            p.keyboard.press("Escape")
            # Space activates the focused HTML button, not the global play shortcut.
            p.locator("#next").focus()
            p.keyboard.press("Space")
            assert view(p)["live"] == "false" and view(p)["t"] == 1, "Space on Step started playback"
            p.keyboard.press("Escape")
            p.keyboard.press("Enter")
            assert view(p)["splash"] == 1
            p.keyboard.press("r")
            assert (
                view(p)["splash"] == 0
                and view(p)["t"] == 0
                and "Tap or drag" in p.locator("#prompt").inner_text()
            ), "reset left obsolete impact instructions"
            p.keyboard.press("Space")
            assert view(p)["live"] == "true", "No canvas play shortcut"
            p.keyboard.press("Escape")
            if name == "wide":
                check_context_loss(p)
                print("PASS A–B centre rows, masked peak, live WebGL loss to paused Canvas 2D and resume")
            expect(p.locator("#error")).to_be_hidden()
            assert not errors, errors[:5]
            print(
                "PASS",
                name,
                state["fps"],
                "drop, single-step, pause, controls, Enter, section pixels",
                "dry pixels + foam, focus ring, shore, ultrawide, resize + drag"
                if name in ("cpu", "wide")
                else "touch"
                if name == "phone"
                else "",
            )
            p.close()
    assert not errors, errors[:5]
    browser.close()
