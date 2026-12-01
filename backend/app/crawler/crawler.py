from datetime import datetime, timezone
import re
from time import monotonic
from typing import Dict, Iterable, List, Optional, Tuple
from urllib.parse import urldefrag, urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from app.config import REQUEST_TIMEOUT, USER_AGENT
from app.solr_client import add_documents


BLOCKED_EXTENSIONS = {
    ".jpg", ".jpeg", ".png", ".gif", ".svg", ".webp", ".pdf", ".zip",
    ".rar", ".tar", ".gz", ".mp3", ".mp4", ".avi", ".mov", ".doc",
    ".docx", ".xls", ".xlsx", ".ppt", ".pptx",
}
ROBOTS_CACHE_TTL = 300
MAX_REDIRECTS = 10
_robots_cache: Dict[str, Tuple[RobotFileParser, Optional[str], float]] = {}


def decode_html_bytes(content: bytes, declared_charset: Optional[str] = None) -> str:
    if not content:
        return ""

    meta_match = re.search(
        rb"<meta[^>]+charset\s*=\s*[\"']?\s*([a-zA-Z0-9._-]+)",
        content[:8192],
        re.IGNORECASE,
    )
    charsets = []
    if meta_match:
        charsets.append(meta_match.group(1).decode("ascii", errors="ignore"))
    if declared_charset:
        charsets.append(declared_charset)
    charsets.extend(["utf-8", "cp1252", "latin-1"])

    for charset in dict.fromkeys(charsets):
        try:
            return content.decode(charset)
        except (LookupError, UnicodeDecodeError):
            continue
    return content.decode("utf-8", errors="replace")


def _robots_policy(url: str) -> Tuple[RobotFileParser, Optional[str]]:
    parts = urlsplit(url)
    origin = urlunsplit((parts.scheme, parts.netloc, "", "", ""))
    cached = _robots_cache.get(origin)
    now = monotonic()
    if cached and cached[2] > now:
        return cached[0], cached[1]

    parser = RobotFileParser()
    parser.set_url(f"{origin}/robots.txt")
    error = None
    try:
        response = requests.get(
            parser.url,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
        if response.status_code == 404:
            parser.parse([])
        elif 200 <= response.status_code < 300:
            parser.parse(response.text.splitlines())
        else:
            error = (
                f"No se pudo consultar robots.txt (HTTP {response.status_code}); "
                "rastreo bloqueado por seguridad"
            )
            parser.parse(["User-agent: *", "Disallow: /"])
    except requests.RequestException as exc:
        error = f"No se pudo consultar robots.txt ({exc}); rastreo bloqueado por seguridad"
        parser.parse(["User-agent: *", "Disallow: /"])

    _robots_cache[origin] = (parser, error, now + ROBOTS_CACHE_TTL)
    return parser, error


def _is_allowed_by_robots(url: str) -> Tuple[bool, Optional[str]]:
    parser, error = _robots_policy(url)
    if not parser.can_fetch(USER_AGENT, url):
        return (
            False,
            error or "URL bloqueada por las reglas de robots.txt para este User-Agent",
        )
    return True, None


def normalize_url(url: str, base_url: str = "") -> str:
    if not url:
        return ""

    absolute = urljoin(base_url, url.strip())
    absolute, _ = urldefrag(absolute)
    try:
        parts = urlsplit(absolute)
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return ""

    scheme = parts.scheme.lower()
    hostname = parts.hostname.lower() if parts.hostname else ""
    if not hostname:
        return ""

    try:
        port_number = parts.port
    except ValueError:
        return ""
    port = f":{port_number}" if port_number and not (
        (scheme == "http" and parts.port == 80)
        or (scheme == "https" and parts.port == 443)
    ) else ""
    path = "" if parts.path == "/" else parts.path
    return urlunsplit((scheme, hostname + port, path, parts.query, ""))


def crawl_url(url: str) -> Dict:
    normalized = normalize_url(url)
    if not normalized:
        return {"html": "", "url": url, "status_code": 0, "error": "URL inválida"}

    try:
        current_url = normalized
        requested_urls = {current_url}
        response = None
        for redirect_count in range(MAX_REDIRECTS + 1):
            allowed, robots_error = _is_allowed_by_robots(current_url)
            if not allowed:
                return {
                    "html": "",
                    "url": current_url,
                    "status_code": 403,
                    "error": robots_error,
                }

            response = requests.get(
                current_url,
                headers={"User-Agent": USER_AGENT},
                timeout=REQUEST_TIMEOUT,
                allow_redirects=False,
            )
            if response.status_code not in (301, 302, 303, 307, 308):
                break

            response_headers = getattr(response, "headers", {})
            location = response_headers.get("Location")
            redirect_url = normalize_url(location or "", current_url)
            if not redirect_url:
                return {
                    "html": "",
                    "url": current_url,
                    "status_code": response.status_code,
                    "error": "Redireccion HTTP sin destino valido",
                }
            if redirect_url in requested_urls:
                return {
                    "html": "",
                    "url": current_url,
                    "status_code": response.status_code,
                    "error": "Ciclo de redirecciones HTTP detectado",
                }
            if redirect_count == MAX_REDIRECTS:
                return {
                    "html": "",
                    "url": current_url,
                    "status_code": response.status_code,
                    "error": f"Se excedio el limite de {MAX_REDIRECTS} redirecciones",
                }
            requested_urls.add(redirect_url)
            current_url = redirect_url

        if response is None:
            return {
                "html": "",
                "url": normalized,
                "status_code": 0,
                "error": "No se recibio respuesta HTTP",
            }

        response_url = current_url
        headers = getattr(response, "headers", {})
        content_type = headers.get("Content-Type", "").lower()
        is_html = (
            not content_type
            or "text/html" in content_type
            or "application/xhtml+xml" in content_type
        )
        page_html = (
            decode_html_bytes(
                getattr(response, "content", response.text.encode("utf-8")),
                getattr(response, "encoding", None),
            )
            if response.status_code == 200 and is_html
            else ""
        )
        error = None
        if response.status_code == 200 and not is_html:
            error = f"Contenido ignorado: tipo no HTML ({content_type})"
        return {
            "html": page_html,
            "url": normalize_url(response_url) or normalized,
            "status_code": response.status_code,
            **({"error": error} if error else {}),
        }
    except requests.RequestException as exc:
        return {
            "html": "",
            "url": normalized,
            "status_code": 0,
            "error": str(exc),
        }


def clean_html_content(html: str) -> str:
    if not html:
        return ""

    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "template", "svg", "head"]):
        tag.decompose()
    for tag in soup.select("nav, header, footer, aside, form"):
        tag.decompose()

    container = soup.find("body") or soup
    text = container.get_text(" ", strip=True)
    text = " ".join(text.split())
    return re.sub(r"\s+([,.!?;:)])", r"\1", text)


def extract_page_data(html: str, url: str) -> Dict:
    soup = BeautifulSoup(html or "", "html.parser")
    title_tag = soup.find("title")
    title = " ".join(title_tag.get_text(" ", strip=True).split()) if title_tag else ""

    description = ""
    description_tag = soup.find("meta", attrs={"name": "description"})
    if not description_tag:
        description_tag = soup.find("meta", attrs={"property": "og:description"})
    if description_tag:
        description = " ".join(description_tag.get("content", "").split())

    language = ""
    html_tag = soup.find("html")
    if html_tag:
        language = html_tag.get("lang", "") or ""
    if not language:
        meta_language = soup.find("meta", attrs={"http-equiv": "Content-Language"})
        if meta_language:
            language = meta_language.get("content", "")
    language = language.split("-")[0].lower() if language else ""

    category = ""
    category_tag = soup.find("meta", attrs={"name": "category"})
    if not category_tag:
        category_tag = soup.find("meta", attrs={"property": "article:section"})
    if category_tag:
        category = category_tag.get("content", "").strip()

    normalized = normalize_url(url)
    parts = urlsplit(normalized)
    return {
        "id": normalized,
        "url": normalized,
        "title": title,
        "content": clean_html_content(html),
        "description": description,
        "domain": parts.hostname or "",
        "category": category,
        "language": language,
        "crawled_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }


def extract_links(html: str, base_url: str) -> List[str]:
    if not html:
        return []

    soup = BeautifulSoup(html, "html.parser")
    links: List[str] = []
    seen = set()
    for anchor in soup.find_all("a", href=True):
        href = anchor["href"].strip()
        normalized = normalize_url(href, base_url)
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        path = urlsplit(normalized).path.lower()
        if any(path.endswith(extension) for extension in BLOCKED_EXTENSIONS):
            continue
        links.append(normalized)
    return links


def crawl_website(start_url: str, max_pages: int, max_depth: int) -> List[Dict]:
    start_url = normalize_url(start_url)
    if not start_url:
        return []

    max_pages = max(0, int(max_pages))
    max_depth = max(0, int(max_depth))
    if max_pages == 0:
        return []

    start_parts = urlsplit(start_url)
    origin_host = start_parts.hostname
    origin_port = start_parts.port

    queue = [(start_url, 0)]
    queued = {start_url}
    visited = set()
    documents: List[Dict] = []
    document_ids = set()

    while queue and len(visited) < max_pages:
        current_url, depth = queue.pop(0)
        if current_url in visited or depth > max_depth:
            continue
        visited.add(current_url)

        result = crawl_url(current_url)
        if result.get("status_code") != 200:
            continue

        html = result.get("html", "")
        document = extract_page_data(html, result.get("url", current_url))
        if (
            (document["content"] or document["title"])
            and document["id"] not in document_ids
        ):
            documents.append(document)
            document_ids.add(document["id"])

        if depth >= max_depth:
            continue

        for link in extract_links(html, result.get("url", current_url)):
            if link in queued:
                continue
            link_parts = urlsplit(link)
            if link_parts.hostname != origin_host or link_parts.port != origin_port:
                continue
            queued.add(link)
            queue.append((link, depth + 1))

    return documents


def _crawl_website_with_stats(
    start_url: str,
    max_pages: int,
    max_depth: int,
) -> Dict:
    start_url = normalize_url(start_url)
    if not start_url:
        return {
            "documents": [],
            "visited": 0,
            "errors": [f"URL inválida: {start_url}"],
        }

    max_pages = max(0, int(max_pages))
    max_depth = max(0, int(max_depth))
    if max_pages == 0:
        return {"documents": [], "visited": 0, "errors": []}

    start_parts = urlsplit(start_url)
    origin_host = start_parts.hostname
    origin_port = start_parts.port

    queue = [(start_url, 0)]
    queued = {start_url}
    visited = set()
    documents: List[Dict] = []
    errors: List[str] = []

    while queue and len(visited) < max_pages:
        current_url, depth = queue.pop(0)
        if current_url in visited or depth > max_depth:
            continue

        visited.add(current_url)
        result = crawl_url(current_url)
        status_code = result.get("status_code", 0)
        if status_code != 200 or result.get("error"):
            detail = result.get("error") or f"HTTP {status_code}"
            errors.append(f"{current_url}: {detail}")
            continue

        html = result.get("html", "")
        document = extract_page_data(html, result.get("url", current_url))
        if document["content"] or document["title"]:
            documents.append(document)

        if depth >= max_depth:
            continue

        for link in extract_links(html, result.get("url", current_url)):
            if link in queued:
                continue
            link_parts = urlsplit(link)
            if link_parts.hostname != origin_host or link_parts.port != origin_port:
                continue
            queued.add(link)
            queue.append((link, depth + 1))

    return {
        "documents": documents,
        "visited": len(visited),
        "errors": errors,
    }


def run_crawler(
    start_urls: Iterable[str],
    max_pages: int,
    max_depth: int,
) -> Dict:
    total_pages = max(0, int(max_pages))
    documents: List[Dict] = []
    visited_count = 0
    errors: List[str] = []
    seen_start_urls = set()
    seen_document_ids = set()

    for start_url in start_urls:
        remaining = total_pages - visited_count
        if remaining <= 0:
            break

        normalized = normalize_url(start_url)
        if not normalized:
            errors.append(f"URL inválida: {start_url}")
            continue
        if normalized in seen_start_urls:
            continue
        seen_start_urls.add(normalized)

        crawl_result = _crawl_website_with_stats(
            normalized,
            remaining,
            max_depth,
        )
        visited_count += crawl_result["visited"]
        for document in crawl_result["documents"]:
            document_id = document.get("id") or normalize_url(
                document.get("url", "")
            )
            if document_id and document_id in seen_document_ids:
                continue
            if document_id:
                seen_document_ids.add(document_id)
            documents.append(document)
        errors.extend(crawl_result["errors"])

    indexed = 0
    if documents:
        try:
            if add_documents(documents):
                indexed = len(documents)
            else:
                errors.append("Solr no confirmó la indexación de los documentos")
        except requests.RequestException as exc:
            errors.append(f"Error al indexar en Solr: {exc}")
        except Exception as exc:
            errors.append(f"Error al indexar: {exc}")

    return {
        "visited": visited_count,
        "indexadas": indexed,
        "indexed": indexed,
        "errores": errors,
        "errors": errors,
    }
