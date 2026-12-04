"""One-click local launcher. The server lives as long as this process."""
import os
import secrets
import socket
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import quote

import uvicorn
from fastapi import FastAPI
from . import config
from .agent_studio import router, roots


def main():
    if not roots():
        # Authorize only this repository by default, not the user's home or drive.
        os.environ["AGENT_STUDIO_ROOTS"] = str(config.ROOT)
    token = secrets.token_urlsafe(32)
    os.environ["AGENT_STUDIO_TOKEN"] = token
    app = FastAPI(title="Agent Studio Local", docs_url=None, redoc_url=None, openapi_url=None)
    app.include_router(router)
    # Bind before opening the browser to avoid port races and old servers.
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", proxy_headers=False))
        url = f"http://127.0.0.1:{port}/studio"
        def open_when_ready():
            for _ in range(300):
                if server.started:
                    print("Agent Studio: " + url, flush=True)
                    print("Si no se abre el navegador, usa la URL y este token temporal: " + token, flush=True)
                    webbrowser.open(url + "#token=" + quote(token, safe=""))
                    return
                if server.should_exit:
                    return
                time.sleep(0.1)
        threading.Thread(target=open_when_ready, daemon=True).start()
        print("Iniciando Agent Studio. Cierra esta ventana o pulsa Ctrl+C para detenerlo.", flush=True)
        server.run(sockets=[sock])
        return 0 if server.started else 1
    finally:
        sock.close()


if __name__ == "__main__":
    raise SystemExit(main())
