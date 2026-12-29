"""Run the same behavioral checks on the exact modules in Node, browsers and module workers."""

import argparse
import base64
import contextlib
import http.server
import json
import math
import os
import shutil
import subprocess as sp
import tempfile
import threading
from pathlib import Path

if not __debug__:
    raise SystemExit('Assertions must be enabled')

ROOT = Path(__file__).resolve().parents[2]
SUITES = ('Core', 'Hair', 'Dynamics', 'Motion', 'Face', 'Cloth', 'Environment', 'Extensions', 'Render')
RUN = """async layers => {
    const result = {};
    for (const layer of layers) {
        const {test} = await import(`./check${layer}.mjs`);
        result[layer] = await test(await import(`./Afterform${layer}.mjs`));
    }
    return result;
}"""
WORKER = f"""const run = {RUN};
self.onmessage = async e => {{
    try {{ self.postMessage({{result:await run(e.data)}}); }}
    catch (err) {{ self.postMessage({{error:String(err)+' '+err.stack}}); }}
}};"""
IN_WORKER = """layers => new Promise((resolve,reject) => {
    const w = new Worker('./worker.mjs',{type:'module'});
    const timer = setTimeout(()=>{w.terminate();reject(Error('worker timeout'));},60000);
    w.onmessage = ({data}) => { clearTimeout(timer); w.terminate(); if(data.error) reject(Error(data.error)); else resolve(data.result); };
    w.onerror = e => { clearTimeout(timer); w.terminate(); reject(Error(e.message)); };
    w.postMessage(layers);
})"""


@contextlib.contextmanager
def serve(files):
    """A closed in-memory allowlist. No directory listing, writes, CORS or internet access."""
    unexpected = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path not in files:
                unexpected.append(self.path)
                self.send_error(404)
                return
            body = files[self.path]
            self.send_response(200)
            self.send_header('Content-Type', 'text/html' if self.path == '/' else 'text/javascript')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Content-Security-Policy',
                             "default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; img-src data:")
            self.end_headers()
            self.wfile.write(body)

    with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as server:
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        try:
            yield f'http://127.0.0.1:{server.server_port}/'
        finally:
            server.shutdown()
            t.join()
    assert not unexpected, unexpected


def native(layer, tmp, sanitize):
    include = [f'-I{ROOT}/Plugins/Afterform{name}/Source/Afterform{name}/{side}'
               for name in ('Core','Hair','Cloth','Face','Motion','Interaction','Dynamics','Environment')
               for side in ('Public','Private')]
    source = ROOT / 'Web' / layer / 'Native.cpp'
    flags = ['-O1', '-fsanitize=address,undefined,float-cast-overflow', '-fno-sanitize-recover=all'] if sanitize else ['-O3']
    exe = tmp / ('native' + layer)
    sp.run([os.environ.get('CXX', 'clang++'), '-std=c++20', '-ffp-contract=off', '-UNDEBUG', '-Wall', '-Wextra',
            '-Werror', *flags, *include, source, '-o', exe], check=True, timeout=100)
    return json.loads(sp.check_output([exe], text=True, timeout=60, cwd=tmp))


def compare(expected, actual, label):
    assert set(actual) == set(expected), (label, list(actual))
    for layer, metrics in expected.items():
        assert metrics and isinstance(metrics, dict) and isinstance(actual[layer], dict), layer
        assert set(metrics) <= set(actual[layer]), (label, layer, set(metrics) - set(actual[layer]))
        for key, n in metrics.items():
            measured = actual[layer][key]
            assert all(isinstance(v, (int,float)) and math.isfinite(v) for v in (n, measured)), (layer, key)
            assert math.isclose(n, measured, rel_tol=2e-4, abs_tol=2e-5), (label, layer, key, n, measured)
    print('PASS', label, sum(map(len, expected.values())), 'measurements:', ', '.join(expected), flush=True)


def run(args, tmp):
    files = {'/': b'<!doctype html><link rel="icon" href="data:,">', '/worker.mjs': WORKER.encode()}
    expected = {}
    for name in args.layers:
        path = args.kit / f'Afterform{name}.mjs'
        assert path.is_file(), f'Missing {path.name}'
        files['/' + path.name] = path.read_bytes()
        files[f'/check{name}.mjs'] = (ROOT / 'Web' / name / 'Test.mjs').read_bytes()
        if name not in ('Extensions', 'Render'):
            expected[name] = native(name, tmp, args.sanitize)
    if set(args.layers) == set(SUITES):
        # The host provides garment bytes. Even under connect-src 'none', the SDK never fetches anything.
        for name in ('', 'Three', 'Steps', 'Water', 'Keel'):
            file = f'Afterform{name}.mjs'
            files['/' + file] = (args.kit / file).read_bytes()
        files['/AfterformIntegration.mjs'] = b"export * from './Afterform.mjs';"
        source = (ROOT / 'Web/Integration.mjs').read_bytes()
        payload = [base64.b64encode((args.kit / f'TideCape.{ext}').read_bytes()).decode() for ext in ('afw', 'afu')]
        source += f"\nconst assets = {json.dumps(payload)};\n".encode()
        source += b"export const test = sdk => play(sdk, ...assets.map(s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0))));"
        files['/Route.mjs'] = (ROOT / 'Web/Steps/Route.mjs').read_bytes()
        files['/checkSteps.mjs'] = (ROOT / 'Web/Steps/Test.mjs').read_bytes()
        args.layers.append('Steps')
        files['/checkIntegration.mjs'] = source
        args.layers.append('Integration')
    for key, data in files.items():
        if key.endswith('.mjs'):
            (tmp / key[1:]).write_bytes(data)
    node = f'const run = {RUN};\nconsole.log(JSON.stringify(await run({json.dumps(args.layers)})));'
    (tmp / 'run.mjs').write_text(node)
    baseline = json.loads(sp.check_output(['node', 'run.mjs'], cwd=tmp, timeout=90, text=True))
    if expected:
        compare(expected, {k: baseline[k] for k in expected}, 'native C++20 vs Node/Wasm')
    if not args.browsers:
        return
    from playwright.sync_api import sync_playwright
    with serve(files) as origin, sync_playwright() as pw:
        for name in args.browsers:
            engine = getattr(pw, name)
            executable = os.getenv(name.upper()) or (shutil.which('chromium') if name == 'chromium' else None)
            browser = engine.launch(executable_path=executable, headless=True,
                                    args=['--disable-gpu', '--disable-background-networking'] if name=='chromium' else [])
            errors = []
            try:
                page = browser.new_page()
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.on('console', lambda m: errors.append(m.text[:256]) if m.type == 'error' else None)
                page.on('request', lambda r: errors.append('remote request') if not r.url.startswith(origin) else None)
                page.goto(origin)
                for context, script in (('page', RUN), ('worker', IN_WORKER)):
                    result = page.evaluate(script, args.layers)
                    assert not errors, errors[:2]
                    compare(baseline, result, f'{name} {browser.version} {context}')
            finally:
                browser.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('kit', type=Path, help='Extracted Afterform-Web folder')
    parser.add_argument('--layers', choices=SUITES, nargs='+', default=list(SUITES))
    parser.add_argument('--browsers', choices=('chromium', 'firefox', 'webkit'), nargs='*', default=['chromium'])
    parser.add_argument('--sanitize', action='store_true')
    with tempfile.TemporaryDirectory() as basedir:
        run(parser.parse_args(), Path(basedir))
