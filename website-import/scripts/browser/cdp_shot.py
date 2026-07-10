#!/usr/bin/env python3
"""CDP-driven full-page screenshot that removes Wix popups/lightboxes first.
Usage: python3 cdp_shot.py <url> <out.png> [extra_wait_ms]
Assumes a chrome running with --remote-debugging-port=9222."""
import json, sys, time, urllib.request, websocket

PORT = 9222
url, out = sys.argv[1], sys.argv[2]
extra_wait = int(sys.argv[3]) if len(sys.argv) > 3 else 4000

# open a fresh tab (newer Chrome requires PUT for /json/new)
req = urllib.request.Request(f'http://localhost:{PORT}/json/new?about:blank', method='PUT')
tab = json.load(urllib.request.urlopen(req))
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
cmd('Emulation.setDeviceMetricsOverride',
    {'width': 1440, 'height': 1200, 'deviceScaleFactor': 1, 'mobile': False})
cmd('Page.navigate', {'url': url})
time.sleep(9)  # let JS/Wix render

# dismiss popups: click a Close/X control, press Escape, then remove leftover overlays
cmd('Runtime.evaluate', {'expression': r'''
(function(){
  // 1) click any button/link whose text is Close / X / No thanks
  var btns=[...document.querySelectorAll('button,a,[role="button"],[data-hook*="close"],[aria-label*="close" i]')];
  var close=btns.find(e=>/^\s*(close|x|no thanks|no,? thanks)\s*$/i.test((e.innerText||e.getAttribute('aria-label')||'').trim()));
  if(close) close.click();
})();
'''})
# real mouse click on the overlay background (Wix lightbox closes on backdrop click)
for (x, y) in [(1400, 400), (1400, 1000), (30, 1150)]:
    cmd('Input.dispatchMouseEvent', {'type': 'mousePressed', 'x': x, 'y': y, 'button': 'left', 'clickCount': 1})
    cmd('Input.dispatchMouseEvent', {'type': 'mouseReleased', 'x': x, 'y': y, 'button': 'left', 'clickCount': 1})
# Escape key too
cmd('Input.dispatchKeyEvent', {'type': 'keyDown', 'key': 'Escape', 'code': 'Escape', 'windowsVirtualKeyCode': 27})
cmd('Input.dispatchKeyEvent', {'type': 'keyUp', 'key': 'Escape', 'code': 'Escape', 'windowsVirtualKeyCode': 27})
time.sleep(2)
cmd('Runtime.evaluate', {'expression': r'''
(function(){
  // 2) remove any leftover full-viewport overlay containing a form/newsletter text
  document.querySelectorAll('div,section,aside').forEach(function(e){
    var c=getComputedStyle(e);
    if((c.position==='fixed'||c.position==='absolute') && e.offsetHeight>=window.innerHeight*0.7 && e.offsetWidth>=window.innerWidth*0.6){
      var t=(e.innerText||'').toLowerCase();
      if(t.includes('newsletter')||t.includes('subscribe')||t.includes('sign up')) e.remove();
    }
  });
  document.documentElement.style.overflow='auto'; document.body.style.overflow='auto';
})();
'''})
time.sleep(extra_wait / 1000)

metrics = cmd('Page.getLayoutMetrics')
cs = metrics.get('cssContentSize') or metrics.get('contentSize')
h = min(int(cs['height']), 20000)
cmd('Emulation.setDeviceMetricsOverride',
    {'width': 1440, 'height': h, 'deviceScaleFactor': 1, 'mobile': False})
time.sleep(1)
res = cmd('Page.captureScreenshot', {'format': 'png', 'captureBeyondViewport': True})
import base64
open(out, 'wb').write(base64.b64decode(res['data']))
print(f"saved {out} ({h}px tall)")
cmd('Page.close') if False else None
ws.close()
