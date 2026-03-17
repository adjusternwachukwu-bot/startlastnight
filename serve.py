#!/usr/bin/env python3
"""StartLastNight — production static server"""
import http.server
import socketserver
import os
import sys
import signal
import subprocess

PORT = 3500
os.chdir(os.path.dirname(os.path.abspath(__file__)))

def kill_port(port):
    """Kill any process holding the port before we start"""
    try:
        result = subprocess.run(
            ["lsof", "-ti", f":{port}"],
            capture_output=True, text=True, timeout=5
        )
        pids = result.stdout.strip().split("\n")
        my_pid = str(os.getpid())
        for pid in pids:
            pid = pid.strip()
            if pid and pid != my_pid:
                try:
                    os.kill(int(pid), signal.SIGKILL)
                    print(f"Killed stale process {pid} on port {port}")
                except (ProcessLookupError, PermissionError):
                    pass
    except Exception:
        pass

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception:
            pass

    def finish(self):
        try:
            super().finish()
        except (BrokenPipeError, ConnectionResetError):
            pass

class ReusableTCPServer(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    allow_reuse_port = True
    daemon_threads = True

# Clear the port before binding
kill_port(PORT)

import time
time.sleep(0.5)  # brief pause for OS to release

print(f"StartLastNight serving on 127.0.0.1:{PORT}")
httpd = ReusableTCPServer(("127.0.0.1", PORT), QuietHandler)
try:
    httpd.serve_forever()
except KeyboardInterrupt:
    sys.exit(0)
