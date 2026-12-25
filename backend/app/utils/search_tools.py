import asyncio
import hashlib
import io
import ipaddress
import re
import socket
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx
import structlog
from pypdf import PdfReader

from backend.app.config import settings
from backend.app.utils.cache import AsyncIntervalLimiter, cache_client
from backend.app.utils.prompt_guard import contains_injection_attempt, sanitize_untrusted_text
from backend.app.utils.reliability import (
    arxiv_breaker,
    crossref_breaker,
    openalex_breaker,
    pubmed_breaker,
    semantic_scholar_breaker,
    tavily_breaker,
)

logger = structlog.get_logger(__name__)

_arxiv_limiter = AsyncIntervalLimiter(3.15)
_pubmed_limiter = AsyncIntervalLimiter(0.15 if settings.NCBI_API_KEY else 0.45)
_crossref_limiter = AsyncIntervalLimiter(0.8)
_s2_limiter = AsyncIntervalLimiter(1.2)
_openalex_limiter = AsyncIntervalLimiter(0.25)

MAX_PDF_BYTES = 10 * 1024 * 1024
MAX_FULLTEXT_CHARS = 35000


def _cache_key(source: str, query: str, max_results: int) -> str:
    digest = hashlib.sha256(f"{source}:{query.strip().lower()}:{max_results}".encode()).hexdigest()[:24]
    return f"search:{source}:{digest}"


def _is_safe_public_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.hostname:
            return False
        host = parsed.hostname.lower()
        if host in ("localhost", "127.0.0.1", "0.0.0.0", "::1"):
            return False
        ip = ipaddress.ip_address(socket.gethostbyname(host))
        return not (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast)
    except Exception:
        return False


def _reconstruct_openalex_abstract(inverted_index: Optional[Dict[str, List[int]]]) -> str:
    if not inverted_index or not isinstance(inverted_index, dict):
        return ""
    positions: List[Tuple[int, str]] = []
    for word, idxs in inverted_index.items():
        if isinstance(idxs, list):
            for pos in idxs:
                positions.append((pos, word))
    positions.sort(key=lambda item: item[0])
    return " ".join(word for _, word in positions)


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def _extract_arxiv_id(url: str) -> Optional[str]:
    match = re.search(r"arxiv\.org/(?:abs|pdf)/([0-9]+\.[0-9]+(?:v\d+)?|[a-z\-]+/[0-9]+)", url or "", re.I)
    if match:
        return re.sub(r"v\d+$", "", match.group(1).lower())
    return None


class SearchTools:
    @staticmethod
    async def web_search(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        ckey = _cache_key("web", query, max_results)
        cached = await cache_client.get_json(ckey)
        if cached is not None:
            return cached

        results: List[Dict[str, Any]] = []
        if settings.TAVILY_API_KEY:
            try:
                async def _call_tavily():
                    async with httpx.AsyncClient() as client:
                        res = await client.post(
                            "https://api.tavily.com/search",
                            json={
                                "api_key": settings.TAVILY_API_KEY,
                                "query": query,
                                "max_results": max_results,
                                "search_depth": "advanced",
                            },
                            timeout=10.0,
                        )
                        if res.status_code != 200:
                            raise ValueError(f"Tavily HTTP {res.status_code}")
                        data = res.json()
                        return [
                            {
                                "title": sanitize_untrusted_text(item.get("title", "Web Result"), 300),
                                "url": item.get("url", ""),
                                "content": sanitize_untrusted_text(item.get("content", ""), 4000),
                                "abstract_text": sanitize_untrusted_text(item.get("content", ""), 4000),
                                "source": "Tavily Web Search",
                                "source_provider": "web",
                                "venue": urlparse(item.get("url", "")).netloc or "Web",
                                "year": "",
                                "authors": [],
                            }
                            for item in data.get("results", [])
                        ]

                results = await tavily_breaker.call(_call_tavily)
            except Exception as exc:
                logger.warning("tavily_search_failed", error=str(exc))

        if not results:
            results = await SearchTools._fallback_search(query, max_results)

        await cache_client.set_json(ckey, results, ttl_seconds=21600)
        return results

    @staticmethod
    async def _fallback_search(query: str, max_results: int) -> List[Dict[str, Any]]:
        results: List[Dict[str, Any]] = []
        try:
            async with httpx.AsyncClient() as client:
                res = await client.get(
                    "https://en.wikipedia.org/w/api.php",
                    params={
                        "action": "query",
                        "list": "search",
                        "srsearch": query,
                        "format": "json",
                        "srlimit": max_results,
                    },
                    timeout=6.0,
                )
                if res.status_code == 200:
                    for item in res.json().get("query", {}).get("search", []):
                        snippet = re.sub(r"<[^>]+>", "", item.get("snippet", "")).strip()
                        results.append(
                            {
                                "title": sanitize_untrusted_text(item.get("title", ""), 300),
                                "url": f"https://en.wikipedia.org/?curid={item.get('pageid')}",
                                "content": sanitize_untrusted_text(snippet, 2000),
                                "abstract_text": sanitize_untrusted_text(snippet, 2000),
                                "source": "Wikipedia Encyclopedia",
                                "source_provider": "web",
                                "venue": "Wikipedia",
                                "year": "",
                                "authors": [],
                            }
                        )
        except Exception as exc:
            logger.debug("wikipedia_search_skipped", error=str(exc))

        try:
            async with httpx.AsyncClient() as client:
                res = await client.get(
                    "https://api.duckduckgo.com/",
                    params={"q": query, "format": "json", "no_html": "1", "skip_disambig": "1"},
                    timeout=5.0,
                )
                if res.status_code == 200:
                    data = res.json()
                    abstract = data.get("AbstractText", "")
                    heading = data.get("Heading", "")
                    if abstract and heading:
                        results.append(
                            {
                                "title": sanitize_untrusted_text(f"{heading} (Overview)", 300),
                                "url": data.get("AbstractURL") or f"https://duckduckgo.com/?q={query}",
                                "content": sanitize_untrusted_text(abstract, 2000),
                                "abstract_text": sanitize_untrusted_text(abstract, 2000),
                                "source": "DuckDuckGo Instant Answer",
                                "source_provider": "web",
                                "venue": "DuckDuckGo",
                                "year": "",
                                "authors": [],
                            }
                        )
        except Exception as exc:
            logger.debug("ddg_search_skipped", error=str(exc))

        return results[:max_results]

    @staticmethod
    def _compact_query(query: str, max_terms: int = 4) -> str:
        stop = {"with", "without", "using", "from", "into", "over", "under", "for", "and", "the", "that", "this", "via"}
        terms = [w for w in re.findall(r"[A-Za-z0-9]+", query) if len(w) > 2 and w.lower() not in stop]
        return " ".join(terms[:max_terms]) or query[:80]

    @staticmethod
    async def fetch_arxiv_papers(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        compact = SearchTools._compact_query(query, max_terms=3)
        terms = compact.split()
        arxiv_query = " AND ".join(f"all:{t}" for t in terms) if terms else f"all:{query[:60]}"
        ckey = _cache_key("arxiv", arxiv_query, max_results)
        cached = await cache_client.get_json(ckey)
        if cached is not None:
            return cached

        async def _call_arxiv():
            await _arxiv_limiter.acquire()
            async with httpx.AsyncClient() as client:
                res = await client.get(
                    "https://export.arxiv.org/api/query",
                    params={
                        "search_query": arxiv_query,
                        "max_results": max_results,
                        "sortBy": "relevance",
                        "sortOrder": "descending",
                    },
                    timeout=25.0,
                )
                if res.status_code == 429:
                    await asyncio.sleep(3.5)
                    res = await client.get(
                        "https://export.arxiv.org/api/query",
                        params={
                            "search_query": arxiv_query,
                            "max_results": max_results,
                            "sortBy": "relevance",
                            "sortOrder": "descending",
                        },
                        timeout=25.0,
                    )
                if res.status_code != 200:
                    raise ValueError(f"arXiv HTTP {res.status_code}")

                root = ET.fromstring(res.text)
                ns = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
                papers = []
                for entry in root.findall("atom:entry", ns):
                    title_el = entry.find("atom:title", ns)
                    summary_el = entry.find("atom:summary", ns)
                    id_el = entry.find("atom:id", ns)
                    pub_el = entry.find("atom:published", ns)
                    doi_el = entry.find("arxiv:doi", ns)

                    title_text = sanitize_untrusted_text(title_el.text if title_el is not None else "Untitled Preprint", 300)
                    summary_text = sanitize_untrusted_text(summary_el.text if summary_el is not None else "", 8000)
                    url_text = (id_el.text or "").strip() if id_el is not None else ""
                    arxiv_id = _extract_arxiv_id(url_text)
                    pdf_url = f"https://arxiv.org/pdf/{arxiv_id}.pdf" if arxiv_id else None
                    pub_year = pub_el.text[:4] if pub_el is not None and pub_el.text else ""
                    authors = [
                        a.find("atom:name", ns).text.strip()
                        for a in entry.findall("atom:author", ns)
                        if a.find("atom:name", ns) is not None and a.find("atom:name", ns).text
                    ]
                    papers.append(
                        {
                            "title": title_text,
                            "url": url_text,
                            "pdf_url": pdf_url,
                            "arxiv_id": arxiv_id,
                            "doi": doi_el.text.strip() if doi_el is not None and doi_el.text else None,
                            "content": summary_text,
                            "abstract_text": summary_text,
                            "source": "arXiv Academic API",
                            "source_provider": "arxiv",
                            "journal": "arXiv",
                            "venue": "arXiv",
                            "year": pub_year,
                            "authors": authors,
                        }
                    )
                return papers

        try:
            papers = await arxiv_breaker.call(_call_arxiv)
            await cache_client.set_json(ckey, papers, ttl_seconds=86400)
            return papers
        except Exception as exc:
            logger.warning("arxiv_retrieval_failed", error=str(exc))
            return []

    @staticmethod
    async def fetch_pubmed_papers(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        ckey = _cache_key("pubmed", query, max_results)
        cached = await cache_client.get_json(ckey)
        if cached is not None:
            return cached

        async def _call_pubmed():
            await _pubmed_limiter.acquire()
            base_params = {"tool": "intellex", "email": settings.POLITE_EMAIL}
            if settings.NCBI_API_KEY:
                base_params["api_key"] = settings.NCBI_API_KEY

            async with httpx.AsyncClient() as client:
                s_res = await client.get(
                    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
                    params={**base_params, "db": "pubmed", "term": query, "retmode": "json", "retmax": max_results},
                    timeout=8.0,
                )
                if s_res.status_code != 200:
                    raise ValueError(f"PubMed esearch HTTP {s_res.status_code}")

                id_list = s_res.json().get("esearchresult", {}).get("idlist", [])
                if not id_list:
                    return []

                await _pubmed_limiter.acquire()
                f_res = await client.get(
                    "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                    params={**base_params, "db": "pubmed", "id": ",".join(id_list), "retmode": "xml"},
                    timeout=10.0,
                )
                if f_res.status_code != 200:
                    raise ValueError(f"PubMed efetch HTTP {f_res.status_code}")

                root = ET.fromstring(f_res.text)
                papers = []
                for article in root.findall(".//PubmedArticle"):
                    title = sanitize_untrusted_text(article.findtext(".//ArticleTitle") or "Untitled Study", 300)
                    abstract_parts = [el.text for el in article.findall(".//AbstractText") if el.text]
                    abstract = sanitize_untrusted_text(" ".join(abstract_parts), 8000)
                    pmid = (article.findtext(".//PMID") or "").strip()
                    journal = sanitize_untrusted_text(article.findtext(".//Journal/Title") or "PubMed", 200)
                    raw_year = (
                        article.findtext(".//JournalIssue/PubDate/Year")
                        or article.findtext(".//ArticleDate/Year")
                        or ""
                    )
                    ym = re.search(r"\b(19\d\d|20[0-2]\d)\b", raw_year)
                    clean_year = ym.group(1) if ym else ""

                    authors = []
                    for author in article.findall(".//AuthorList/Author"):
                        last = author.findtext("LastName") or ""
                        fore = author.findtext("ForeName") or author.findtext("Initials") or ""
                        if last:
                            authors.append(f"{fore} {last}".strip() if fore else last)

                    doi = None
                    pmc_id = None
                    for aid in article.findall(".//ArticleIdList/ArticleId"):
                        if aid.attrib.get("IdType") == "doi" and aid.text:
                            doi = aid.text.strip()
                        elif aid.attrib.get("IdType") == "pmc" and aid.text:
                            pmc_id = aid.text.strip()

                    papers.append(
                        {
                            "title": title,
                            "url": f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/" if pmid else "",
                            "pmid": pmid or None,
                            "pmc_id": pmc_id,
                            "doi": doi,
                            "content": abstract,
                            "abstract_text": abstract,
                            "source": "PubMed Medicine API",
                            "source_provider": "pubmed",
                            "journal": journal,
                            "venue": journal,
                            "year": clean_year,
                            "authors": authors,
                        }
                    )
                return papers

        try:
            papers = await pubmed_breaker.call(_call_pubmed)
            await cache_client.set_json(ckey, papers, ttl_seconds=86400)
            return papers
        except Exception as exc:
            logger.warning("pubmed_retrieval_failed", error=str(exc))
            return []

    @staticmethod
    async def fetch_crossref_papers(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        ckey = _cache_key("crossref", query, max_results)
        cached = await cache_client.get_json(ckey)
        if cached is not None:
            return cached

        async def _call_crossref():
            await _crossref_limiter.acquire()
            async with httpx.AsyncClient() as client:
                res = await client.get(
                    "https://api.crossref.org/works",
                    params={
                        "query": query,
                        "rows": max_results * 2,
                        "filter": "type:journal-article",
                        "mailto": settings.POLITE_EMAIL,
                        "select": "DOI,title,abstract,author,published,published-print,published-online,created,container-title,type,link",
                    },
                    headers={"User-Agent": f"IntellexValidator/2.0 (mailto:{settings.POLITE_EMAIL})"},
                    timeout=10.0,
                )
                if res.status_code != 200:
                    raise ValueError(f"Crossref HTTP {res.status_code}")

                items = res.json().get("message", {}).get("items", [])
                papers = []
                seen = set()
                for item in items:
                    if item.get("type") == "component":
                        continue
                    doi = (item.get("DOI") or "").strip()
                    if not doi or re.search(r"\.(s\d+|supp\d*)$", doi, re.IGNORECASE):
                        continue
                    if doi.lower() in seen:
                        continue
                    seen.add(doi.lower())

                    titles = item.get("title") or []
                    title = sanitize_untrusted_text(titles[0] if titles else "Untitled Work", 300)
                    journals = item.get("container-title") or []
                    journal = sanitize_untrusted_text(journals[0] if journals else "Peer-Reviewed Journal", 200)

                    year = ""
                    for df in ("published-print", "published-online", "published", "created"):
                        parts = item.get(df, {}).get("date-parts", [])
                        if parts and parts[0] and parts[0][0]:
                            year = str(parts[0][0])
                            break

                    authors = []
                    for a in item.get("author", []):
                        given = (a.get("given") or "").strip()
                        family = (a.get("family") or "").strip()
                        if family:
                            authors.append(f"{given} {family}".strip() if given else family)
                        elif a.get("name"):
                            authors.append(a["name"].strip())

                    raw_abstract = item.get("abstract") or ""
                    clean_abstract = sanitize_untrusted_text(re.sub(r"<[^>]+>", "", raw_abstract), 8000)

                    pdf_url = None
                    for lnk in item.get("link", []):
                        if lnk.get("content-type") == "application/pdf" and lnk.get("URL"):
                            pdf_url = lnk["URL"]
                            break

                    papers.append(
                        {
                            "title": title,
                            "url": f"https://doi.org/{doi}",
                            "pdf_url": pdf_url,
                            "doi": doi,
                            "content": clean_abstract,
                            "abstract_text": clean_abstract,
                            "source": "Crossref Peer-Reviewed Index",
                            "source_provider": "crossref",
                            "journal": journal,
                            "venue": journal,
                            "year": year,
                            "authors": authors,
                        }
                    )
                    if len(papers) >= max_results:
                        break
                return papers

        try:
            papers = await crossref_breaker.call(_call_crossref)
            await cache_client.set_json(ckey, papers, ttl_seconds=86400)
            return papers
        except Exception as exc:
            logger.warning("crossref_retrieval_failed", error=str(exc))
            return []

    @staticmethod
    async def fetch_semantic_scholar_papers(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        ckey = _cache_key("semantic_scholar", query, max_results)
        cached = await cache_client.get_json(ckey)
        if cached is not None:
            return cached

        async def _call_s2():
            await _s2_limiter.acquire()
            headers = {"User-Agent": f"IntellexValidator/2.0 (mailto:{settings.POLITE_EMAIL})"}
            if settings.SEMANTIC_SCHOLAR_API_KEY:
                headers["x-api-key"] = settings.SEMANTIC_SCHOLAR_API_KEY

            async with httpx.AsyncClient() as client:
                res = await client.get(
                    "https://api.semanticscholar.org/graph/v1/paper/search",
                    params={
                        "query": query,
                        "limit": max_results,
                        "fields": "paperId,externalIds,title,abstract,year,authors,venue,url,openAccessPdf",
                    },
                    headers=headers,
                    timeout=10.0,
                )
                if res.status_code == 429:
                    await asyncio.sleep(2.0)
                    raise ValueError("Semantic Scholar rate limited (429)")
                if res.status_code != 200:
                    raise ValueError(f"Semantic Scholar HTTP {res.status_code}")

                papers = []
                for item in res.json().get("data", []):
                    ext = item.get("externalIds") or {}
                    oa_pdf = (item.get("openAccessPdf") or {}).get("url")
                    abstract = sanitize_untrusted_text(item.get("abstract") or "", 8000)
                    papers.append(
                        {
                            "title": sanitize_untrusted_text(item.get("title") or "Untitled Paper", 300),
                            "url": item.get("url") or (f"https://doi.org/{ext['DOI']}" if ext.get("DOI") else ""),
                            "pdf_url": oa_pdf,
                            "s2_id": item.get("paperId"),
                            "doi": ext.get("DOI"),
                            "arxiv_id": ext.get("ArXiv"),
                            "pmid": ext.get("PubMed"),
                            "content": abstract,
                            "abstract_text": abstract,
                            "source": "Semantic Scholar API",
                            "source_provider": "semantic_scholar",
                            "journal": sanitize_untrusted_text(item.get("venue") or "Semantic Scholar", 200),
                            "venue": sanitize_untrusted_text(item.get("venue") or "Semantic Scholar", 200),
                            "year": str(item.get("year") or ""),
                            "authors": [a.get("name", "") for a in (item.get("authors") or []) if a.get("name")],
                        }
                    )
                return papers

        try:
            papers = await semantic_scholar_breaker.call(_call_s2)
            await cache_client.set_json(ckey, papers, ttl_seconds=86400)
            return papers
        except Exception as exc:
            logger.warning("semantic_scholar_retrieval_failed", error=str(exc))
            return []

    @staticmethod
    async def fetch_openalex_papers(query: str, max_results: int = 5) -> List[Dict[str, Any]]:
        ckey = _cache_key("openalex", query, max_results)
        cached = await cache_client.get_json(ckey)
        if cached is not None:
            return cached

        async def _call_openalex():
            await _openalex_limiter.acquire()
            params: Dict[str, Any] = {
                "search": query,
                "per-page": max_results,
                "mailto": settings.POLITE_EMAIL,
                "select": "id,doi,ids,title,publication_year,primary_location,best_oa_location,authorships,abstract_inverted_index",
            }
            if settings.OPENALEX_API_KEY:
                params["api_key"] = settings.OPENALEX_API_KEY

            async with httpx.AsyncClient() as client:
                res = await client.get(
                    "https://api.openalex.org/works",
                    params=params,
                    headers={"User-Agent": f"IntellexValidator/2.0 (mailto:{settings.POLITE_EMAIL})"},
                    timeout=10.0,
                )
                if res.status_code != 200:
                    raise ValueError(f"OpenAlex HTTP {res.status_code}")

                papers = []
                for item in res.json().get("results", []):
                    raw_doi = item.get("doi") or ""
                    clean_doi = raw_doi.replace("https://doi.org/", "").strip() if raw_doi else None
                    ids = item.get("ids") or {}
                    oa_id = (item.get("id") or "").replace("https://openalex.org/", "").strip() or None
                    pmid_raw = ids.get("pmid") or ""
                    pmid = pmid_raw.rstrip("/").split("/")[-1] if pmid_raw else None

                    best_oa = item.get("best_oa_location") or {}
                    primary_loc = item.get("primary_location") or {}
                    source_obj = primary_loc.get("source") or {}
                    venue = sanitize_untrusted_text(source_obj.get("display_name") or "OpenAlex", 200)
                    abstract = sanitize_untrusted_text(
                        _reconstruct_openalex_abstract(item.get("abstract_inverted_index")), 8000
                    )
                    authors = [
                        (au.get("author") or {}).get("display_name", "")
                        for au in (item.get("authorships") or [])
                        if (au.get("author") or {}).get("display_name")
                    ]
                    papers.append(
                        {
                            "title": sanitize_untrusted_text(item.get("title") or "Untitled Work", 300),
                            "url": raw_doi or item.get("id") or "",
                            "pdf_url": best_oa.get("pdf_url"),
                            "openalex_id": oa_id,
                            "doi": clean_doi,
                            "pmid": pmid,
                            "content": abstract,
                            "abstract_text": abstract,
                            "source": "OpenAlex API",
                            "source_provider": "openalex",
                            "journal": venue,
                            "venue": venue,
                            "year": str(item.get("publication_year") or ""),
                            "authors": authors,
                        }
                    )
                return papers

        try:
            papers = await openalex_breaker.call(_call_openalex)
            await cache_client.set_json(ckey, papers, ttl_seconds=86400)
            return papers
        except Exception as exc:
            logger.warning("openalex_retrieval_failed", error=str(exc))
            return []

    @staticmethod
    async def parallel_search(
        queries: List[str], max_per_source: int = 5
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Dict[str, Any]]]:
        fetchers = {
            "arxiv": SearchTools.fetch_arxiv_papers,
            "pubmed": SearchTools.fetch_pubmed_papers,
            "crossref": SearchTools.fetch_crossref_papers,
            "semantic_scholar": SearchTools.fetch_semantic_scholar_papers,
            "openalex": SearchTools.fetch_openalex_papers,
            "web": SearchTools.web_search,
        }

        tasks = []
        task_meta = []
        for q in queries:
            for source_name, fn in fetchers.items():
                tasks.append(asyncio.wait_for(fn(q, max_results=max_per_source), timeout=35.0))
                task_meta.append(source_name)

        outcomes = await asyncio.gather(*tasks, return_exceptions=True)

        all_works: List[Dict[str, Any]] = []
        source_health: Dict[str, Dict[str, Any]] = {
            name: {"status": "ok", "count": 0, "errors": []} for name in fetchers
        }

        for source_name, outcome in zip(task_meta, outcomes):
            if isinstance(outcome, Exception):
                source_health[source_name]["errors"].append(str(outcome))
            elif isinstance(outcome, list):
                source_health[source_name]["count"] += len(outcome)
                all_works.extend(outcome)

        for source_name, info in source_health.items():
            if info["errors"] and info["count"] == 0:
                info["status"] = "failed"
            elif info["errors"]:
                info["status"] = "degraded"

        return all_works, source_health

    @staticmethod
    def deduplicate_works(works: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        merged_by_key: Dict[str, Dict[str, Any]] = {}
        alias_to_key: Dict[str, str] = {}

        for raw in works:
            item = dict(raw)
            title = (item.get("title") or "").strip()
            url = (item.get("url") or "").strip()
            doi = (item.get("doi") or "").strip().lower()
            arxiv_id = (item.get("arxiv_id") or _extract_arxiv_id(url) or "").strip().lower()
            pmid = str(item.get("pmid") or "").strip()
            oa_id = (item.get("openalex_id") or "").strip().lower()
            norm_url = url.rstrip("/").lower()
            norm_title = _normalize_title(title)

            if re.search(r"\.(s\d+|supp\d*)$", norm_url) or (doi and re.search(r"\.(s\d+|supp\d*)$", doi)):
                continue

            aliases = []
            if doi:
                aliases.append(f"doi:{doi}")
            if arxiv_id:
                aliases.append(f"arxiv:{arxiv_id}")
            if pmid:
                aliases.append(f"pmid:{pmid}")
            if oa_id:
                aliases.append(f"openalex:{oa_id}")
            if norm_url:
                aliases.append(f"url:{norm_url}")
            if norm_title and len(norm_title) > 12:
                aliases.append(f"title:{norm_title}")

            if not aliases:
                continue

            canonical_key = next((alias_to_key[a] for a in aliases if a in alias_to_key), aliases[0])
            for a in aliases:
                alias_to_key[a] = canonical_key

            if canonical_key not in merged_by_key:
                item["canonical_id"] = canonical_key
                item["abstract_text"] = item.get("abstract_text") or item.get("content") or ""
                item["has_full_text"] = bool(item.get("full_text"))
                merged_by_key[canonical_key] = item
            else:
                existing = merged_by_key[canonical_key]
                new_abs = item.get("abstract_text") or item.get("content") or ""
                if len(new_abs) > len(existing.get("abstract_text") or ""):
                    existing["abstract_text"] = new_abs
                    existing["content"] = new_abs
                if not existing.get("pdf_url") and item.get("pdf_url"):
                    existing["pdf_url"] = item["pdf_url"]
                if not existing.get("doi") and item.get("doi"):
                    existing["doi"] = item["doi"]
                if not existing.get("pmc_id") and item.get("pmc_id"):
                    existing["pmc_id"] = item["pmc_id"]
                if not existing.get("authors") and item.get("authors"):
                    existing["authors"] = item["authors"]
                if not existing.get("year") and item.get("year"):
                    existing["year"] = item["year"]

        return list(merged_by_key.values())

    @staticmethod
    async def fetch_full_text_for_work(work: Dict[str, Any]) -> Optional[str]:
        pmc_id = work.get("pmc_id")
        if pmc_id:
            try:
                await _pubmed_limiter.acquire()
                params = {"db": "pmc", "id": pmc_id, "retmode": "xml", "tool": "intellex", "email": settings.POLITE_EMAIL}
                if settings.NCBI_API_KEY:
                    params["api_key"] = settings.NCBI_API_KEY
                async with httpx.AsyncClient() as client:
                    res = await client.get(
                        "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi",
                        params=params,
                        timeout=12.0,
                    )
                    if res.status_code == 200 and "<body" in res.text:
                        root = ET.fromstring(res.text)
                        paragraphs = [
                            "".join(p.itertext()).strip()
                            for p in root.findall(".//body//p")
                        ]
                        body_text = sanitize_untrusted_text("\n".join(p for p in paragraphs if p), MAX_FULLTEXT_CHARS)
                        if len(body_text) >= 400:
                            return body_text
            except Exception as exc:
                logger.debug("pmc_fulltext_failed", pmc_id=pmc_id, error=str(exc))

        pdf_url = work.get("pdf_url")
        if pdf_url and _is_safe_public_url(pdf_url):
            try:
                async with httpx.AsyncClient(follow_redirects=True) as client:
                    res = await client.get(
                        pdf_url,
                        headers={"User-Agent": f"IntellexValidator/2.0 (mailto:{settings.POLITE_EMAIL})"},
                        timeout=15.0,
                    )
                    if res.status_code == 200 and len(res.content) <= MAX_PDF_BYTES and res.content[:4] == b"%PDF":
                        reader = PdfReader(io.BytesIO(res.content))
                        text_parts = [page.extract_text() or "" for page in reader.pages[:25]]
                        extracted = sanitize_untrusted_text("\n".join(text_parts), MAX_FULLTEXT_CHARS)
                        if len(extracted) >= 400:
                            if contains_injection_attempt(extracted):
                                logger.warning("injection_pattern_filtered", source=pdf_url)
                            return extracted
            except Exception as exc:
                logger.debug("pdf_fulltext_failed", pdf_url=pdf_url, error=str(exc))
        return None

    @staticmethod
    async def enrich_full_text(works: List[Dict[str, Any]], max_fetch: int = 12) -> List[Dict[str, Any]]:
        sem = asyncio.Semaphore(4)

        async def _enrich(work: Dict[str, Any]) -> Dict[str, Any]:
            if work.get("full_text"):
                work["has_full_text"] = True
                return work
            if not work.get("pmc_id") and not work.get("pdf_url"):
                work["has_full_text"] = False
                return work
            async with sem:
                text = await SearchTools.fetch_full_text_for_work(work)
                if text:
                    work["full_text"] = text
                    work["has_full_text"] = True
                else:
                    work["has_full_text"] = False
                return work

        candidates = works[:max_fetch]
        rest = works[max_fetch:]
        enriched = await asyncio.gather(*[_enrich(dict(w)) for w in candidates])
        for item in rest:
            item.setdefault("has_full_text", bool(item.get("full_text")))
        return list(enriched) + rest
