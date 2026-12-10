"""Serve two local origins. No application API or SKILL.md HTTP endpoint."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading

ROOT = Path(__file__).resolve().parent

class OnlyDemo(SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path.split('?', 1)[0] not in {
            '/demo/', '/demo/index.html', '/demo/script.js', '/demo/style.css', '/demo/tab-skills.js'
        }:
            return self.send_error(404)
        return super().do_GET()

def create_servers():
    agent = ThreadingHTTPServer(('127.0.0.1', 8080),
                               partial(SimpleHTTPRequestHandler, directory=ROOT / 'agent'))
    try:
        site = ThreadingHTTPServer(('127.0.0.1', 8081), partial(OnlyDemo, directory=ROOT))
    except BaseException:
        agent.server_close()
        raise
    return [agent, site]

if __name__ == '__main__':
    servers = create_servers()
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    print('Agent http://127.0.0.1:8080 | zaMaker http://127.0.0.1:8081/demo/', flush=True)
    try:
        threading.Event().wait()
    except KeyboardInterrupt:
        for server in servers:
            server.shutdown()
            server.server_close()
