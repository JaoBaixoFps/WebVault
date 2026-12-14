import re
import time
import urllib.parse
from pathlib import Path
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright


class CaptureEngine:
    def __init__(self, base_output_dir=None, on_log=None, on_stats=None):
        if base_output_dir is None:
            base_output_dir = Path.home() / "Downloads" / "WebVault_Capturas"
        self.base_output_dir = Path(base_output_dir)
        self.on_log = on_log or (lambda msg, kind="info": None)
        self.on_stats = on_stats or (lambda stats: None)
        self.stop_requested = False

        self.stats = {
            "files": 0,
            "bytes": 0,
            "wasm": 0,
            "scripts": 0,
            "assets": 0,
            "status": "Pronto",
            "output_path": ""
        }

    def stop(self):
        self.stop_requested = True
        self.on_log("Parada solicitada pelo usuário...", "warn")

    def _safe_filepath(self, site_folder: Path, url: str, content_type: str = "") -> Path:
        parsed = urllib.parse.urlparse(url)
        netloc = re.sub(r'[^a-zA-Z0-9._-]', '_', parsed.netloc)
        path = urllib.parse.unquote(parsed.path)

        if not path or path.endswith("/"):
            path = path + "index.html"

        clean_parts = [
            re.sub(r'[<>:"|?*]', '_', p)
            for p in path.lstrip("/").split("/")
            if p and p != ".."
        ]
        if not clean_parts:
            clean_parts = ["index.html"]

        rel_path = Path(netloc) / Path(*clean_parts)

        if not rel_path.suffix:
            if "html" in content_type:
                rel_path = rel_path.with_suffix(".html")
            elif "javascript" in content_type:
                rel_path = rel_path.with_suffix(".js")
            elif "css" in content_type:
                rel_path = rel_path.with_suffix(".css")
            elif "wasm" in content_type:
                rel_path = rel_path.with_suffix(".wasm")

        return site_folder / rel_path

    def _register_file(self, filepath: Path, size: int):
        ext = filepath.suffix.lower()
        self.stats["files"] += 1
        self.stats["bytes"] += size
        if ext == ".wasm":
            self.stats["wasm"] += 1
        elif ext in (".js", ".mjs"):
            self.stats["scripts"] += 1
        else:
            self.stats["assets"] += 1
        self.on_stats(self.stats.copy())

    def capture(self, target_url: str, wait_seconds: int = 20, deep_crawl: bool = True):
        self.stop_requested = False
        if not target_url.startswith(("http://", "https://")):
            target_url = "https://" + target_url

        parsed_root = urllib.parse.urlparse(target_url)
        folder_name = re.sub(r'[^a-zA-Z0-9._-]', '_', parsed_root.netloc) + "_" + time.strftime("%Y%m%d_%H%M%S")
        site_folder = self.base_output_dir / folder_name
        site_folder.mkdir(parents=True, exist_ok=True)

        self.stats = {
            "files": 0,
            "bytes": 0,
            "wasm": 0,
            "scripts": 0,
            "assets": 0,
            "status": "Analisando...",
            "output_path": str(site_folder)
        }
        self.on_stats(self.stats.copy())
        self.on_log(f"Iniciando captura profunda em: {target_url}", "accent")
        self.on_log(f"Destino: {site_folder}", "info")

        saved_urls = set()
        discovered_links = set()

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(ignore_https_errors=True)
            page = context.new_page()

            def handle_response(response):
                if self.stop_requested:
                    return
                try:
                    url = response.url
                    if url.startswith(("data:", "blob:")) or url in saved_urls:
                        return
                    if response.status >= 400:
                        return

                    body = response.body()
                    if not body:
                        return

                    ctype = response.headers.get("content-type", "").lower()
                    filepath = self._safe_filepath(site_folder, url, ctype)
                    filepath.parent.mkdir(parents=True, exist_ok=True)

                    with open(filepath, "wb") as f:
                        f.write(body)

                    saved_urls.add(url)
                    self._register_file(filepath, len(body))

                    short_name = filepath.name
                    if filepath.suffix.lower() == ".wasm":
                        self.on_log(f"[WASM] {short_name} ({len(body)//1024} KB)", "accent")
                    else:
                        self.on_log(f"Salvo: {short_name} ({len(body)//1024} KB)", "info")

                    if "text/html" in ctype and deep_crawl:
                        soup = BeautifulSoup(body, "html.parser")
                        for tag in soup.find_all(["a", "iframe", "script", "link"]):
                            attr = tag.get("href") or tag.get("src")
                            if attr:
                                full = urllib.parse.urljoin(url, attr)
                                if urllib.parse.urlparse(full).netloc == parsed_root.netloc:
                                    discovered_links.add(full.split("#")[0])
                except Exception:
                    pass

            page.on("response", handle_response)

            try:
                self.stats["status"] = "Carregando página..."
                self.on_stats(self.stats.copy())
                page.goto(target_url, wait_until="domcontentloaded", timeout=60000)

                self.stats["status"] = f"Capturando assets ({wait_seconds}s)..."
                self.on_stats(self.stats.copy())
                self.on_log(f"Aguardando {wait_seconds}s para emulador/scripts carregarem tudo...", "info")

                for sec in range(wait_seconds):
                    if self.stop_requested:
                        break
                    page.wait_for_timeout(1000)
                    if sec in (4, 10):
                        try:
                            page.mouse.click(500, 350)
                        except Exception:
                            pass

                if deep_crawl and discovered_links and not self.stop_requested:
                    extra = [u for u in discovered_links if u not in saved_urls][:15]
                    if extra:
                        self.stats["status"] = f"Varrendo {len(extra)} subpáginas..."
                        self.on_stats(self.stats.copy())
                        self.on_log(f"Encontradas {len(extra)} rotas internas. Puxando...", "accent")
                        for link in extra:
                            if self.stop_requested:
                                break
                            try:
                                page.goto(link, wait_until="networkidle", timeout=20000)
                                page.wait_for_timeout(1500)
                            except Exception:
                                pass

            finally:
                browser.close()

        self.stats["status"] = "Concluído" if not self.stop_requested else "Interrompido"
        self.on_stats(self.stats.copy())
        self.on_log(f"Finalizado! {self.stats['files']} arquivos capturados.", "accent")
        return {
            "folder": str(site_folder),
            "root_domain": re.sub(r'[^a-zA-Z0-9._-]', '_', parsed_root.netloc),
            "stats": self.stats
        }
