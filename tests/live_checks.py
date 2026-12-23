"""The checks of live.sh: the Python API, a dump, a plan, and the refusals."""
import json
import os
import pathlib
import re
import stat
import struct
import subprocess
import time

import zerotab

BASE = os.environ['BASE']
b = zerotab.connect()


def zt(*args, ok=True, text=None):
    done = subprocess.run(['zt', *args], capture_output=True, text=True, input=text)
    assert (done.returncode == 0) == ok, (args, done.stdout, done.stderr)
    return done.stdout if ok else done.stderr


def call(name, *args):
    return b.call(name, *args)


def apply(dump, *steps, ok=True):
    lines = [{'dump': dump}, *steps]
    return zt('apply', '-', '--yes', ok=ok, text='\n'.join(map(json.dumps, lines)))


def tabs():
    return [t for t in b.tabs.query() if t.url.startswith(BASE)]


sock = next(pathlib.Path(os.environ['XDG_RUNTIME_DIR'], 'zerotab').glob('*.sock'))
assert stat.S_IMODE(sock.stat().st_mode) == 0o600
if len(tabs()) != 4:  # Vivaldi shows its first-run page instead of the addresses
    for tab in tabs():
        call('tabs.remove', tab['id'])
    for page in ('/a.html', '/b.html', '/c.html?secret=1', '/a.html'):
        call('tabs.create', {'url': BASE + page})
    time.sleep(2)
root = call('bookmarks.getTree')[0]['children'][0]['id']
mark = call('bookmarks.create', {'parentId': root, 'title': 'Page b', 'url': BASE + '/b.html'})

# The Python API
assert len(b.tabs.query(active=True)) == 1
assert {'query', 'move', 'remove'} <= set(dir(b.tabs)) and 'search' in dir(b.history)
found = b.history.search(text='', startTime=0)
assert any(item.url == BASE + '/b.html' for item in found), found
assert b.history.getVisits(url=BASE + '/b.html')
assert any(item.url.startswith(BASE) for item in b.history.search())
for name in ('tabs.nothing', 'runtime.reload', 'tabs.query.call'):
    try:
        b.call(name)
        raise SystemExit(f'{name} was accepted')
    except zerotab.Error as err:
        print('refused:', err)
b.tabs.update(tabs()[1].id, active=True)
time.sleep(1)
png = b.screenshot()
assert png.startswith(b'\x89PNG')
print('screenshot', struct.unpack('>II', png[16:24]), len(png), 'bytes')
pathlib.Path('screenshot.png').write_bytes(png)
assert zt('run', '-', text='print(len(b.tabs.query()))').strip().isdigit()
shown = zt('console', text='print("TABS", len(b.tabs.query()))\nexit\n')
assert re.search(r'TABS \d', shown), shown

# Dump and plan
text = zt('dump', '--prompt')
dump = re.search(r'^dump (dump-\S+)', text, re.M)[1]
assert 'secret=1' not in text and '/c.html?…' in text
assert 'secret=1' in zt('dump', '--full-urls')
print(text[text.index('\ndump '):])
by_url = {}
for tab in tabs():
    by_url.setdefault(tab['url'], []).append(tab['id'])
a, dup = by_url[BASE + '/a.html']
second = by_url[BASE + '/b.html'][0]

print('refused:', apply(dump, {'call': 'tabs.remove', 'args': [[999999]]}, ok=False))
print('refused:', apply(dump, {'call': 'tabs.create', 'args': [{'url': 'file:///etc/passwd'}]}, ok=False))
print('refused:', apply(dump, {'call': 'sessions.restore', 'args': ['1']}, ok=False))
print('refused:', zt('apply', '-', ok=False, text=json.dumps({'dump': dump}) + '\n'
                     + json.dumps({'call': 'tabs.remove', 'args': [[dup]]})).strip())
assert len(tabs()) == 4

print(apply(dump,
    {'call': 'tabs.remove', 'args': [[dup]], 'why': 'duplicate'},
    {'call': 'bookmarks.create', 'args': [{'parentId': root, 'title': 'Letters'}], 'as': 'f'},
    {'call': 'bookmarks.move', 'args': [mark['id'], {'parentId': '$f.id'}]}))
assert len(tabs()) == 3
folder = next(n for n in call('bookmarks.getChildren', root) if n['title'] == 'Letters')
assert [n['title'] for n in call('bookmarks.getChildren', folder['id'])] == ['Page b']
print('stale:', apply(dump, {'call': 'tabs.remove', 'args': [[dup]]}, ok=False))
dump = re.search(r'^dump (dump-\S+)', zt('dump'), re.M)[1]
group = {'call': 'tabs.group', 'args': [{'tabIds': [a, second]}], 'as': 'g'}
if sock.name.startswith('vivaldi'):
    assert 'tabs.group' not in text
    print('refused:', apply(dump, group, ok=False))
else:
    assert 'tabs.group' in text
    print(apply(dump, group,
                {'call': 'tabGroups.update', 'args': ['$g', {'title': 'Letters', 'color': 'blue'}]}))
    assert [g['title'] for g in call('tabGroups.query', {})] == ['Letters']
print(apply(dump, {'call': 'windows.create', 'args': [{'tabId': a}], 'as': 'w'},
            {'call': 'tabs.move', 'args': [[second], {'windowId': '$w.id', 'index': -1}]}))
moved = {t['id']: t['windowId'] for t in tabs()}
assert moved[a] == moved[second] and len(set(moved.values())) == 2
print('ALL OK')
