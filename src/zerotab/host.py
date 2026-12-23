#!/usr/bin/env -S python3 -I
"""The native messaging host: the browser starts it for the extension.

It listens on $XDG_RUNTIME_DIR/zerotab/BROWSER-PID.sock (folder 0700, socket 0600) and passes
each request line {"call": ..., "args": [...]} to the extension and its reply back.
`zt install` copies this file, and the system Python runs it: standard library only.
"""

import json
import os
import pathlib
import queue
import re
import socket
import struct
import sys
import threading

TIMEOUT = 60


def read_exact(stream, size):
    data = stream.read(size)
    return data if len(data) == size else None


def browser_name():
    try:
        exe = os.path.basename(os.readlink(f'/proc/{os.getppid()}/exe'))
    except OSError:
        return 'browser'
    for name in ('vivaldi', 'chromium', 'chrome', 'firefox'):
        if name in exe:
            return name
    return re.sub(r'\W', '', exe) or 'browser'


def runtime_dir():
    base = os.environ.get('XDG_RUNTIME_DIR')
    if not base:
        sys.exit('zerotab: XDG_RUNTIME_DIR is not set')
    path = pathlib.Path(base) / 'zerotab'
    path.mkdir(mode=0o700, exist_ok=True)
    return path


def main():
    os.umask(0o077)
    path = runtime_dir() / f'{browser_name()}-{os.getpid()}.sock'
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(path))
    path.chmod(0o600)  # it was never wider than 0700
    server.listen()
    waiting, lock, counter = {}, threading.Lock(), [0]

    def ask(request):
        reply = queue.Queue(1)
        with lock:
            counter[0] += 1
            number = counter[0]
            message = {'id': number, 'call': request['call'], 'args': request.get('args', [])}
            payload = json.dumps(message).encode()
            if len(payload) > 1024 * 1024:
                return {'error': 'the request is over the 1 MiB limit of the browser'}
            waiting[number] = reply
            sys.stdout.buffer.write(struct.pack('=I', len(payload)) + payload)
            sys.stdout.buffer.flush()
        try:
            return reply.get(timeout=TIMEOUT)
        except queue.Empty:
            return {'error': f'no reply from the browser in {TIMEOUT} s'}
        finally:
            waiting.pop(number, None)

    def serve(connection):
        with connection, connection.makefile('rwb') as stream:
            for line in stream:
                try:
                    answer = ask(json.loads(line))
                except (ValueError, KeyError, TypeError) as err:
                    answer = {'error': f'bad request: {err}'}
                stream.write(json.dumps(answer).encode() + b'\n')
                stream.flush()

    def accept():
        while True:
            connection, _ = server.accept()
            threading.Thread(target=serve, args=(connection,), daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()
    try:
        while header := read_exact(sys.stdin.buffer, 4):
            payload = read_exact(sys.stdin.buffer, struct.unpack('=I', header)[0])
            if payload is None:
                break
            message = json.loads(payload)
            if reply := waiting.get(message.pop('id')):
                reply.put(message)
    finally:
        path.unlink(missing_ok=True)
        os._exit(0)  # other threads may still block in a read


if __name__ == '__main__':
    main()
