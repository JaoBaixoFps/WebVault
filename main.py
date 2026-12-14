import os
import sys
import json
import threading
import webbrowser
from pathlib import Path
import webview

from core.engine import CaptureEngine
from core.server import OfflineServer


def resource_path(relative_path: str) -> str:
    base = getattr(sys, "_MEIPASS", os.path.abspath("."))
    return os.path.join(base, relative_path)


class Api:
    def __init__(self):
        self.window = None
        self.server = OfflineServer()
        self.engine = CaptureEngine(
            on_log=self._push_log,
            on_stats=self._push_stats
        )

    def _push_log(self, msg: str, kind: str = "info"):
        if self.window:
            self.window.evaluate_js(f"addLog({json.dumps(msg)}, {json.dumps(kind)})")

    def _push_stats(self, stats: dict):
        if self.window:
            self.window.evaluate_js(f"updateStats({json.dumps(stats)})")

    def start_capture(self, url: str, wait_seconds: int, deep_crawl: bool):
        def worker():
            res = self.engine.capture(url, wait_seconds=wait_seconds, deep_crawl=deep_crawl)
            if self.window:
                self.window.evaluate_js(f"onCaptureFinished({json.dumps(res)})")

        threading.Thread(target=worker, daemon=True).start()
        return True

    def stop_capture(self):
        self.engine.stop()

    def open_offline(self, folder_path: str):
        p = Path(folder_path)
        subs = [d for d in p.iterdir() if d.is_dir()]
        serve_dir = str(subs[0]) if len(subs) == 1 else str(p)
        local_url = self.server.start(serve_dir)
        webbrowser.open(local_url)
        self._push_log(f"Servidor offline ativo em {local_url}", "accent")

    def open_base_folder(self):
        self.engine.base_output_dir.mkdir(parents=True, exist_ok=True)
        os.startfile(str(self.engine.base_output_dir))

    def list_captures(self):
        base = self.engine.base_output_dir
        if not base.exists():
            return []
        items = []
        for folder in sorted(base.iterdir(), key=os.path.getmtime, reverse=True):
            if folder.is_dir():
                count = sum(1 for _ in folder.rglob("*") if _.is_file())
                items.append({
                    "name": folder.name,
                    "path": str(folder),
                    "files": count
                })
        return items


if __name__ == "__main__":
    api = Api()
    html_file = resource_path(os.path.join("ui", "index.html"))
    window = webview.create_window(
        "WebVault",
        url=html_file,
        js_api=api,
        width=1180,
        height=740,
        background_color="#000000"
    )
    api.window = window
    webview.start()
