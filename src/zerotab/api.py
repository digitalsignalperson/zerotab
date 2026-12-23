"""The browser extension API from Python.

    import zerotab
    b = zerotab.connect()                    # or connect('vivaldi')
    b.tabs.query(audible=True)               # keyword arguments become the last {object}
    b.tabs.move([12, 15], index=-1)
    b.bookmarks.create(parentId='1', title='Audio')
    b.history.search(text='sokol', maxResults=20)
    pathlib.Path('page.png').write_bytes(b.screenshot())

Names and arguments are those of the WebExtensions documentation. Results are dicts and lists;
the fields of a dict also work as attributes (`tab.url`).
"""

import base64
import json
import os
import pathlib
import socket

# Calls that need an object also when there is nothing to say.
DEFAULTS = {'tabs.query': {}, 'tabGroups.query': {}, 'history.search': {'text': ''}}


class Error(Exception):
    """The browser refused a call, or no browser is there."""


class Object(dict):
    def __getattr__(self, name):
        try:
            return self[name]
        except KeyError:
            raise AttributeError(name) from None


class Namespace:
    """`b.tabs`: each attribute is a function of the browser API."""

    def __init__(self, browser, name):
        self._browser, self._name = browser, name

    def __getattr__(self, function):
        if function.startswith('_'):
            raise AttributeError(function)
        name = f'{self._name}.{function}'

        def call(*args, **fields):
            if fields:
                args = (*args, {**DEFAULTS.get(name, {}), **fields})
            elif not args and name in DEFAULTS:
                args = (DEFAULTS[name],)
            return self._browser.call(name, *args)
        call.__name__ = call.__qualname__ = name
        return call

    def __dir__(self):  # completion in the console
        return self._browser.call('zerotab.api')[self._name]

    def __repr__(self):
        return f'<{self._browser.name} {self._name}>'


class Browser:
    def __init__(self, path):
        self.name = path.stem
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.connect(str(path))
        self._stream = sock.makefile('rwb')
        self.tabs = Namespace(self, 'tabs')
        self.windows = Namespace(self, 'windows')
        self.tabGroups = Namespace(self, 'tabGroups')
        self.bookmarks = Namespace(self, 'bookmarks')
        self.sessions = Namespace(self, 'sessions')
        self.history = Namespace(self, 'history')

    def __repr__(self):
        return f'<Browser {self.name}>'

    def call(self, name, *args):
        """One API call by its name: call('tabs.query', {'active': True})."""
        request = json.dumps({'call': name, 'args': args}).encode() + b'\n'
        try:
            self._stream.write(request)
            self._stream.flush()
            line = self._stream.readline()
        except (OSError, ValueError):  # ValueError: the stream is closed
            line = b''
        if not line:
            raise Error('the browser closed the connection: connect again')
        answer = json.loads(line, object_hook=Object)
        if 'error' in answer:
            raise Error(f'{name}: {answer["error"]}')
        return answer['result']

    def screenshot(self, window_id=None):
        """The visible tab of a window (default: the last focused one) as PNG bytes."""
        if window_id is None:
            window_id = self.windows.getLastFocused(windowTypes=['normal']).id
        url = self.tabs.captureVisibleTab(window_id, format='png')
        return base64.b64decode(url.partition('base64,')[2])


def browsers():
    """The connected browsers."""
    found = []
    folder = pathlib.Path(os.environ.get('XDG_RUNTIME_DIR', '/nonexistent')) / 'zerotab'
    for path in sorted(folder.glob('*.sock')):
        try:
            found.append(Browser(path))
        except ConnectionRefusedError:
            path.unlink(missing_ok=True)  # its host was killed
    return found


def connect(name=''):
    """The connected browser whose name starts with `name`."""
    found = [b for b in browsers() if b.name.startswith(name)]
    if not found:
        raise Error('no browser is connected (is the extension loaded? it retries every 30 s)')
    if len(found) > 1:
        raise Error('more than one browser: ' + ', '.join(b.name for b in found))
    return found[0]
