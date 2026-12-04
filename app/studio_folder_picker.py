"""Native folder selection in a separate process, never accepting paths from HTTP clients."""
import os
import subprocess
import sys
from pathlib import Path

_DIALOG = """
import sys
import tkinter as tk
from tkinter import filedialog
root = tk.Tk()
root.withdraw()
root.attributes('-topmost', True)
try:
    folder = filedialog.askdirectory(parent=root, title='Selecciona la carpeta de descarga', mustexist=True)
    sys.stdout.buffer.write(folder.encode('utf-8'))
finally:
    root.destroy()
"""

def choose_download_folder():
    env = os.environ.copy()
    # The dialog needs the local desktop, not provider or Git credentials.
    for key in list(env):
        if any(word in key.upper() for word in ("TOKEN", "PASSWORD", "API_KEY", "SECRET", "CREDENTIAL")):
            env.pop(key)
    try:
        result = subprocess.run([sys.executable, "-I", "-c", _DIALOG],
                                stdin=subprocess.DEVNULL, capture_output=True,
                                timeout=300, check=True, env=env)
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError("No se pudo abrir el selector de carpetas local") from exc
    value = result.stdout.decode("utf-8")
    if not value:
        return None
    path = Path(value).resolve(strict=True)
    if not path.is_dir():
        raise ValueError("La carpeta seleccionada no existe")
    return path
