"""Extracción de texto de documentos aportados (PDF, HTML, texto) y descarga segura de URLs.

Todo lo que entra por aquí es CONTENIDO NO CONFIABLE: se extrae solo texto (sin ejecutar scripts, macros ni
enlaces) y se guarda como dato. La descarga de URLs se protege contra SSRF: solo http/https en los puertos 80/443,
sin direcciones privadas, locales, de enlace local, multicast o reservadas (comprobado en cada redirección),
con límites de tamaño y tiempo.
"""
from __future__ import annotations

import io
import ipaddress
import re
import socket
from urllib.parse import urljoin, urlparse

MAX_DOWNLOAD_BYTES = 8 * 1024 * 1024
TIMEOUT_S = 15
MAX_REDIRECTS = 4
USER_AGENT = "Mozilla/5.0 (compatible; asistente-sp500/1.0; lectura de documentos)"
TEXT_EXT = (".txt", ".md", ".csv", ".json")


class IngestError(ValueError):
    pass


# ---------------------------------------------------------------------------------------------- extracción
def extract_pdf(data: bytes) -> tuple[str, dict]:
    from pypdf import PdfReader
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        raise IngestError(f"PDF no legible: {type(exc).__name__}") from None
    if reader.is_encrypted:
        try:
            reader.decrypt("")
        except Exception:  # noqa: BLE001
            raise IngestError("PDF protegido con contraseña") from None
    pages = []
    for p in reader.pages[:500]:
        try:
            pages.append(p.extract_text() or "")
        except Exception:  # noqa: BLE001
            pages.append("")
    meta = {}
    try:
        info = reader.metadata or {}
        meta = {"title": str(info.get("/Title") or "").strip() or None,
                "author": str(info.get("/Author") or "").strip() or None}
    except Exception:  # noqa: BLE001
        pass
    text = "\n\n".join(pages).strip()
    if not text:
        raise IngestError("El PDF no contiene texto extraíble (¿es una imagen escaneada?)")
    meta["pages"] = len(reader.pages)
    return text, meta


def extract_html(html: str) -> tuple[str, dict]:
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "iframe", "svg", "form", "nav", "footer", "header", "aside"]):
        tag.decompose()
    title = soup.title.get_text(strip=True) if soup.title else None
    meta = {"title": title}
    for name, key in (("author", "author"), ("article:published_time", "published_at"), ("date", "published_at")):
        el = soup.find("meta", attrs={"name": name}) or soup.find("meta", attrs={"property": name})
        if el and el.get("content") and key not in meta:
            meta[key] = el["content"].strip()[:100]
    main = soup.find("article") or soup.find("main") or soup.body or soup
    text = main.get_text("\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text, meta


def extract_text(filename: str, data: bytes) -> tuple[str, dict]:
    name = (filename or "").lower()
    if name.endswith(".pdf") or data[:5] == b"%PDF-":
        return extract_pdf(data)
    if name.endswith((".html", ".htm")):
        return extract_html(data.decode("utf-8", errors="replace"))
    if name.endswith(TEXT_EXT) or not name:
        for enc in ("utf-8", "latin-1"):
            try:
                return data.decode(enc), {}
            except UnicodeDecodeError:
                continue
    raise IngestError("Formato no admitido: usa PDF, HTML, TXT, MD, CSV o JSON")


# ---------------------------------------------------------------------------------------------- URLs
def _ip_allowed(ip: str) -> bool:
    a = ipaddress.ip_address(ip)
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    return not (a.is_private or a.is_loopback or a.is_link_local or a.is_multicast or a.is_reserved
                or a.is_unspecified or (a.version == 4 and a in ipaddress.ip_network("100.64.0.0/10")))


def check_url(url: str) -> str:
    """Valida una URL pública. Devuelve la URL normalizada o lanza IngestError."""
    u = urlparse((url or "").strip())
    if u.scheme not in ("http", "https"):
        raise IngestError("Solo se admiten URLs http o https")
    if not u.hostname:
        raise IngestError("URL sin dominio")
    if u.username or u.password:
        raise IngestError("URL con credenciales no admitida")
    port = u.port or (443 if u.scheme == "https" else 80)
    if port not in (80, 443):
        raise IngestError("Solo se admiten los puertos 80 y 443")
    host = u.hostname.lower()
    if host in ("localhost",) or host.endswith((".local", ".internal", ".localhost")):
        raise IngestError("Dirección no pública")
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        raise IngestError("No se pudo resolver el dominio") from None
    ips = {i[4][0] for i in infos}
    if not ips or not all(_ip_allowed(ip) for ip in ips):
        raise IngestError("La URL apunta a una dirección no pública")
    return u.geturl()


def fetch_url(url: str) -> dict:
    """Descarga una página o PDF público y devuelve su texto y metadatos."""
    import requests
    current = check_url(url)
    sess = requests.Session()
    sess.trust_env = False  # no usar proxies del entorno
    for _ in range(MAX_REDIRECTS + 1):
        resp = sess.get(current, headers={"User-Agent": USER_AGENT, "Accept": "text/html,application/pdf,text/plain"},
                        timeout=TIMEOUT_S, allow_redirects=False, stream=True)
        if resp.status_code in (301, 302, 303, 307, 308):
            loc = resp.headers.get("Location")
            resp.close()
            if not loc:
                raise IngestError("Redirección sin destino")
            current = check_url(urljoin(current, loc))
            continue
        break
    else:
        raise IngestError("Demasiadas redirecciones")
    if resp.status_code != 200:
        resp.close()
        raise IngestError(f"La página respondió con el código {resp.status_code}")
    ctype = (resp.headers.get("Content-Type") or "").lower()
    if not any(t in ctype for t in ("text/html", "application/pdf", "text/plain", "application/xhtml")):
        resp.close()
        raise IngestError(f"Tipo de contenido no admitido: {ctype or 'desconocido'}")
    buf = io.BytesIO()
    for part in resp.iter_content(64 * 1024):
        buf.write(part)
        if buf.tell() > MAX_DOWNLOAD_BYTES:
            resp.close()
            raise IngestError("El documento supera el tamaño máximo (8 MB)")
    resp.close()
    data = buf.getvalue()
    if "pdf" in ctype or data[:5] == b"%PDF-":
        text, meta = extract_pdf(data)
    elif "html" in ctype:
        enc = resp.encoding or "utf-8"
        text, meta = extract_html(data.decode(enc, errors="replace"))
    else:
        text, meta = data.decode(resp.encoding or "utf-8", errors="replace"), {}
    return {"url": current, "text": text, **{k: v for k, v in meta.items() if v}}
