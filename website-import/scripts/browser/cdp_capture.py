#!/usr/bin/env python3
"""Attach to an ALREADY-OPEN Chrome tab (no navigate/reload) and full-page screenshot it,
so user-dismissed popups stay dismissed.
Usage: python3 cdp_capture.py <tab_id> <out.png>
       python3 cdp_capture.py --nav <tab_id> <url> <out.png>   # navigate first, then shot
Assumes chrome running with --remote-debugging-port=9222 --remote-allow-origins=*."""
import base64, json, sys, time, urllib.request, websocket

PORT = 9222
nav = False
argv = sys.argv[1:]
if argv and argv[0] == '--nav':
    nav = True
    argv = argv[1:]
tab_id = argv[0]
if nav:
    nav_url, out = argv[1], argv[2]
else:
    out = argv[1]

tabs = json.load(urllib.request.urlopen(f'http://localhost:{PORT}/json'))
tab = next(t for t in tabs if t['id'] == tab_id)
ws = websocket.create_connection(tab['webSocketDebuggerUrl'], max_size=None)
_id = [0]
def cmd(method, params=None):
    _id[0] += 1
    ws.send(json.dumps({'id': _id[0], 'method': method, 'params': params or {}}))
    while True:
        m = json.loads(ws.recv())
        if m.get('id') == _id[0]:
            return m.get('result', {})

cmd('Page.enable')
cmd('Runtime.enable')
if nav:
    cmd('Page.navigate', {'url': nav_url})
    time.sleep(9)

metrics = cmd('Page.getLayoutMetrics')
cs = metrics.get('cssContentSize') or metrics.get('contentSize')
w = min(int(cs['width']), 1600)
h = min(int(cs['height']), 20000)
cmd('Emulation.setDeviceMetricsOverride',
    {'width': w, 'height': h, 'deviceScaleFactor': 1, 'mobile': False})
time.sleep(1)
res = cmd('Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': True})
cmd('Emulation.clearDeviceMetricsOverride')
open(out, 'wb').write(base64.b64decode(res['data']))
print(f"saved {out} ({w}x{h})")
ws.close()
