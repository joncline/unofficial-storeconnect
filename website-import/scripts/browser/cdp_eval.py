#!/usr/bin/env python3
"""Navigate an open tab and run a JS expression, printing the JSON result.
Usage: python3 cdp_eval.py <tab_id> <url> <expr_file>"""
import json, sys, time, urllib.request, websocket
PORT = 9222
tab_id, url, expr_file = sys.argv[1], sys.argv[2], sys.argv[3]
expr = open(expr_file).read()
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
cmd('Page.enable'); cmd('Runtime.enable')
if url != '-':
    cmd('Page.navigate', {'url': url}); time.sleep(9)
r = cmd('Runtime.evaluate', {'expression': expr, 'returnByValue': True})
print(json.dumps(r.get('result', {}).get('value'), indent=2))
ws.close()
