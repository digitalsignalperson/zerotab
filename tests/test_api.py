"""The Python API against a small socket server in place of the browser."""

import json
import socket
import threading

import pytest

import zerotab


@pytest.fixture
def server(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_RUNTIME_DIR', str(tmp_path))
    (tmp_path / 'zerotab').mkdir()
    sock = socket.socket(socket.AF_UNIX)
    sock.bind(str(tmp_path / 'zerotab/fake-1.sock'))
    sock.listen()
    requests = []

    def serve():
        connection, _ = sock.accept()
        with connection, connection.makefile('rwb') as stream:
            for line in stream:
                requests.append(json.loads(line))
                if requests[-1]['call'] == 'tabs.quit':
                    return
                stream.write(b'{"result": [{"id": 3, "url": "u"}]}\n')
                stream.flush()

    threading.Thread(target=serve, daemon=True).start()
    yield requests
    sock.close()


def test_arguments_and_results(server):
    b = zerotab.connect('fake')
    assert b.tabs.query()[0].url == 'u'
    b.tabs.move([3], index=-1)
    b.history.search(maxResults=5)
    assert [r['args'] for r in server] == [[{}], [[3], {'index': -1}], [{'text': '', 'maxResults': 5}]]


def test_closed_connection(server):
    b = zerotab.connect()
    for _ in range(3):
        with pytest.raises(zerotab.Error, match='connect again'):
            b.tabs.quit()


def test_no_browser(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_RUNTIME_DIR', str(tmp_path))
    with pytest.raises(zerotab.Error, match='no browser'):
        zerotab.connect()
