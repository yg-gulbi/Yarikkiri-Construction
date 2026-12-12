"""평탄화 단위시험 화면 서버 (파트1 전용, 팀 HMI 와 따로). 팀 HMI 와 같은 방식: http.server + SSE + JS.

ros2 run paving_flatten web_server --ros-args -p port:=8091   → 브라우저 http://localhost:8091
  GET  /            화면 (share/paving_flatten/web)
  GET  /events      SSE: /flatten/<종류> 를 {"topic", "data"} 로 그대로 전달
  GET  /api/snapshot 마지막 status·map·plan·truth·stroke
  POST /api/cmd     본문 JSON → /flatten/cmd
"""
import json
import os
import queue
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

import rclpy
from rclpy.node import Node
from std_msgs.msg import String

TOPICS = ('sample', 'stroke', 'map', 'plan', 'event', 'status', 'truth')
KEEP = ('status', 'map', 'plan', 'truth', 'stroke')


def web_dir():
    try:
        from ament_index_python.packages import get_package_share_directory
        d = os.path.join(get_package_share_directory('paving_flatten'), 'web')
        if os.path.isdir(d):
            return d
    except Exception:  # noqa: BLE001
        pass
    return os.path.join(os.path.dirname(__file__), '..', 'web')


class Bridge(Node):
    def __init__(self):
        super().__init__('flatten_web')
        self.port = int(self.declare_parameter('port', 8091).value)
        self.cmd_pub = self.create_publisher(String, '/flatten/cmd', 10)
        self.sse_clients = []
        self.lock = threading.Lock()
        self.last = {}
        for t in TOPICS:
            self.create_subscription(String, f'/flatten/{t}', lambda m, t=t: self.on_msg(t, m), 50)

    def on_msg(self, topic, msg):
        try:
            data = json.loads(msg.data)
        except ValueError:
            return
        if topic in KEEP:
            self.last[topic] = data
        line = json.dumps({'topic': topic, 'data': data}, ensure_ascii=False)
        with self.lock:
            for q in self.sse_clients:
                if q.qsize() < 2000:
                    q.put(line)


def make_handler(bridge, root):
    class H(SimpleHTTPRequestHandler):
        def __init__(self, *a, **kw):
            super().__init__(*a, directory=root, **kw)

        def log_message(self, *a):
            pass

        def _json(self, obj, code=200):
            b = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == '/api/snapshot':
                return self._json(bridge.last)
            if self.path == '/events':
                q = queue.Queue()
                with bridge.lock:
                    bridge.sse_clients.append(q)
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.send_header('Cache-Control', 'no-cache')
                self.end_headers()
                try:
                    while True:
                        try:
                            line = q.get(timeout=15)
                            self.wfile.write(f'data: {line}\n\n'.encode())
                        except queue.Empty:
                            self.wfile.write(b': ping\n\n')
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError):
                    pass
                finally:
                    with bridge.lock:
                        bridge.sse_clients.remove(q)
                return None
            return super().do_GET()

        def do_POST(self):
            if self.path != '/api/cmd':
                return self._json({'error': 'not found'}, 404)
            n = int(self.headers.get('Content-Length', 0))
            try:
                cmd = json.loads(self.rfile.read(n) or b'{}')
            except ValueError:
                return self._json({'error': 'bad json'}, 400)
            bridge.cmd_pub.publish(String(data=json.dumps(cmd, ensure_ascii=False)))
            bridge.get_logger().info(f'cmd {cmd}')
            return self._json({'ok': True})

    return H


def main(args=None):
    rclpy.init(args=args)
    bridge = Bridge()
    srv = ThreadingHTTPServer(('0.0.0.0', bridge.port), make_handler(bridge, web_dir()))
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    bridge.get_logger().info(f'http://localhost:{bridge.port}')
    try:
        rclpy.spin(bridge)
    except KeyboardInterrupt:
        pass
    finally:
        srv.shutdown()
        bridge.destroy_node()
        rclpy.try_shutdown()


if __name__ == '__main__':
    main()
