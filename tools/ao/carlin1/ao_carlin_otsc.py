"""Carlin editor pass (same pipeline as the v5 street): OTS Creator (headless `otscreator mcp`) opens the painter's carlin.otbm with
the exported 8.60 editor client and does the map-editor work: town + the Obsidian Temple as a house (interior tiles + door entrance),
validate_map / get_statistics / find_path checks, editor renders of the square and the crown, and saves the map (OTBM for the client,
OTMAP text sectors for git). Free tool only, no Market / publish features.
usage: ao_carlin_otsc.py <out/things dir> <editor client dir> <report dir>   (env OTSC = path of the otscreator binary)"""
import sys, os, json, base64
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'tiles5'))
from otsc_mcp import MCP
THINGS, CLIENT, REP = sys.argv[1:4]; os.makedirs(REP, exist_ok=True)
OTSC = os.environ.get('OTSC', '/workspace/ao-tools/otsc/usr/bin/otscreator')
world = json.load(open(os.path.join(THINGS, 'world.json')))
X0, Y0 = world['X0'], world['Y0']
def A(x, y, z): return dict(x=X0 + x, y=Y0 + y, z=z)
m = MCP([OTSC, 'mcp']); log = []
def T(_tool, **a):
    r = m.tool(_tool, **a); res = r.get('result', r); txt = []; img = None
    for c in (res.get('content', []) if isinstance(res, dict) else []):
        if c['type'] == 'text': txt.append(c['text'])
        elif c['type'] == 'image': img = base64.b64decode(c['data'])
    if 'error' in r or (isinstance(res, dict) and res.get('isError')): txt.append('ERROR ' + json.dumps(r.get('error', res))[:400])
    log.append(dict(tool=_tool, args=a, out='\n'.join(txt)[:3000])); print('##', _tool, '\n'.join(txt)[:600]); return '\n'.join(txt), img
T('open_client', path=os.path.join(CLIENT, 'Tibia.dat'), discardChanges=True)
T('set_server_data', otbPath=os.path.join(CLIENT, 'items.otb'), xmlPath=os.path.join(CLIENT, 'items.xml'))
out, _ = T('open_map', path=os.path.join(THINGS, 'carlin.otbm'), itemIds='server')
mid = json.loads(out)['map']['id']
sp = world['spawn']
T('save_town', mapId=mid, id=0, name='Carlin', temple=A(sp['x'], sp['y'], sp['z']))
for b in world['buildings']:
    if not b['enter']: continue
    d = next(d for d in world['doors'] if d['building'] == b['id'])
    out, _ = T('save_house', mapId=mid, id=0, name='Obsidian Temple', townId=1, rent=0, exit=A(d['x'], d['y'] + 1, b['z']))
    hid = json.loads(out).get('count')
    pts = [A(x, y, b['z']) for x in range(b['x0'] + 1, b['x1']) for y in range(b['y0'] + 1, b['y1'])] + [A(d['x'], d['y'], b['z'])]
    T('draw', mapId=mid, kind='house', house=hid, points=pts)
T('validate_map', mapId=mid)
T('get_statistics', mapId=mid)
paths = {}
d = next(d for d in world['doors'] if d['building'] == 'temple')
for nm, a, b in [('spawn->temple door', (sp['x'], sp['y'], sp['z']), (d['x'], d['y'] + 1, 4)), ('temple door -> altar aisle (door open)', (52, 25, 4), (52, 16, 4)),
                 ('square->dais lane', (52, 46, 5), (52, 34, 5)), ('East gate -> West gate road (z6)', (114, 46, 6), (6, 48, 6))]:
    out, _ = T('find_path', mapId=mid, **{'from': A(*a), 'to': A(*b)}); paths[nm] = out[:300]
for nm, (x, y, w, h, z) in dict(editor_square=(36, 28, 33, 25, 5), editor_crown=(36, 4, 33, 30, 4), editor_east_gate=(100, 38, 22, 14, 6)).items():
    _, img = T('render_area', mapId=mid, x=X0 + x, y=Y0 + y, z=z, width=w, height=h, grid=False, maxPixels=1800)
    if img: open(os.path.join(REP, nm + '.png'), 'wb').write(img)
T('save_map', mapId=mid, path=os.path.join(THINGS, 'carlin_otsc.otbm'))
T('save_map', mapId=mid, path=os.path.join(REP, 'otmap', 'carlin.otmap'))
json.dump(dict(log=log, paths=paths), open(os.path.join(REP, 'otsc_pass_log.json'), 'w'), indent=1)
