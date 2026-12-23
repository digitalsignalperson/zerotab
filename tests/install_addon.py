# Install a temporary add-on in Firefox through WebDriver BiDi (one WebSocket, standard library only).
import base64, json, os, socket, struct, sys
port = sys.argv[1]; s = socket.create_connection(("127.0.0.1", int(port)))
s.sendall(f"GET /session HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\n".encode() + b"Upgrade: websocket\r\nConnection: Upgrade\r\n"
          b"Sec-WebSocket-Version: 13\r\nSec-WebSocket-Key: " + base64.b64encode(os.urandom(16)) + b"\r\n\r\n")
if b" 101 " not in s.recv(4096).split(b"\r\n")[0]: sys.exit("no WebSocket")
def call(i, method, **params):
    p = json.dumps({"id": i, "method": method, "params": params}).encode(); m = os.urandom(4)
    size = bytes([0x80 | len(p)]) if len(p) < 126 else bytes([0x80 | 126]) + struct.pack(">H", len(p))
    s.sendall(b"\x81" + size + m + bytes(c ^ m[k % 4] for k, c in enumerate(p)))
    while True:
        h = s.recv(2); n = h[1] & 127
        n = struct.unpack(">H", s.recv(2))[0] if n == 126 else n
        msg = b""
        while len(msg) < n: msg += s.recv(n - len(msg))
        if json.loads(msg).get("id") == i: return json.loads(msg)
call(1, "session.new", capabilities={})
print(call(2, "webExtension.install", extensionData={"type": "path", "path": os.path.abspath(sys.argv[2])}))
