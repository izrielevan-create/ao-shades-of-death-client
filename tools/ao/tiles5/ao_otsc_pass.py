"""v5 editor pass: the Python painter writes the base street, then OTS Creator (headless, `otscreator mcp`) opens it with the
exported 8.60 editor client and does the map-editor work: town + houses (house tiles, entrances), backyard dressing, a
validate_map / find_path check, an editor render, and saves the street (OTBM for the client, OTMAP text sectors for git).
usage: ao_otsc_pass.py <v5 out/things dir> <editor client dir> <report dir>   (env OTSC = path of the otscreator binary)"""
import sys, os, json, base64
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from otsc_mcp import MCP
THINGS, CLIENT, REP = sys.argv[1:4]; os.makedirs(REP, exist_ok=True)
OTSC = os.environ.get('OTSC', '/workspace/ao-tools/otsc/usr/bin/otscreator')
world = json.load(open(os.path.join(THINGS, 'world.json')))
X0, Y0 = world['X0'], world['Y0']
def A(x, y, z=7): return dict(x=X0 + x, y=Y0 + y, z=z)
m = MCP([OTSC, 'mcp']); log = []
def T(_tool, **a):
    name = _tool; r = m.tool(_tool, **a); res = r.get('result', r); txt = []; img = None
    for c in (res.get('content', []) if isinstance(res, dict) else []):
        if c['type'] == 'text': txt.append(c['text'])
        elif c['type'] == 'image': img = base64.b64decode(c['data'])
    if 'error' in r or (isinstance(res, dict) and res.get('isError')): txt.append('ERROR ' + json.dumps(r.get('error', res))[:400])
    log.append(dict(tool=name, args=a, out='\n'.join(txt)[:3000])); print('##', name, '\n'.join(txt)[:600]); return '\n'.join(txt), img
T('open_client', path=os.path.join(CLIENT, 'Tibia.dat'), discardChanges=True)
T('set_server_data', otbPath=os.path.join(CLIENT, 'items.otb'), xmlPath=os.path.join(CLIENT, 'items.xml'))
out, _ = T('open_map', path=os.path.join(THINGS, 'street.otbm'), itemIds='server')
mid = json.loads(out)['map']['id']
# ---- town + houses: every enterable building becomes a house with its interior tiles and its entrance (door step outside)
T('save_town', mapId=mid, id=0, name='Ao Street', temple=A(world['spawn']['x'], world['spawn']['y']))
for b in world['buildings']:
    if not b['enter']: continue
    d = next(d for d in world['doors'] if d['building'] == b['id'])
    step = (d['x'], d['y'] + 1) if b['side'] == 'N' else (d['x'], d['y'] - 1)
    out, _ = T('save_house', mapId=mid, id=0, name=b['id'].capitalize(), townId=1, rent=0, exit=A(*step))
    hid = json.loads(out).get('count')
    ys = range(b['y0'] + 1, b['y1']) if b['side'] == 'N' else range(b['y0'] + 1, b['y1'])
    pts = [A(x, y) for x in range(b['x0'] + 1, b['x1']) for y in ys] + [A(d['x'], d['y'])]
    T('draw', mapId=mid, kind='house', house=hid, points=pts)
# ---- backyard dressing south of the south row (rows 22-23) with props already in the item set
def first(q):
    out, _ = T('search_items', query=q, limit=3)
    try:
        r = json.loads(out); r = r['items'] if isinstance(r, dict) else r
        return next(i['id'] for i in r if i['name'] == q)
    except Exception: return None
fir, bush, flowers, grass = first('fir'), first('bush'), first('flowers'), first('tallgrass')
dress = [(3, 23, fir), (11, 22, bush), (14, 23, fir), (19, 22, flowers), (24, 23, bush), (27, 22, grass), (32, 23, fir), (40, 22, bush), (42, 23, flowers)]
for x, y, it in dress:
    if it: T('add_item', mapId=mid, pos=A(x, y), item=it)
# ---- checks
T('validate_map', mapId=mid)
T('get_statistics', mapId=mid)
paths = {}
for b in world['buildings']:
    if not b['enter']: continue
    d = next(d for d in world['doors'] if d['building'] == b['id'])
    step = (d['x'], d['y'] + 1) if b['side'] == 'N' else (d['x'], d['y'] - 1)
    out, _ = T('find_path', mapId=mid, **{'from': A(world['spawn']['x'], world['spawn']['y']), 'to': A(*step)})
    paths[b['id']] = out[:300]
# ---- editor views + save
_, img = T('render_area', mapId=mid, x=X0 - 4, y=Y0, z=7, width=world['W'] + 8, height=world['H'], grid=False, maxPixels=2048)
if img: open(os.path.join(REP, 'otsc_editor_floor7.png'), 'wb').write(img)
_, img = T('render_area', mapId=mid, x=X0 + 6, y=Y0 + 2, z=7, width=24, height=21, grid=True, maxPixels=1600)
if img: open(os.path.join(REP, 'otsc_editor_grid.png'), 'wb').write(img)
T('save_map', mapId=mid, path=os.path.join(THINGS, 'street_otsc.otbm'))
T('save_map', mapId=mid, path=os.path.join(REP, 'otmap', 'street.otmap'))
json.dump(dict(log=log, paths=paths), open(os.path.join(REP, 'otsc_pass_log.json'), 'w'), indent=1)
