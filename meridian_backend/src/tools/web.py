import logging
import os

import httpx

from src.tools.web_scraper import _is_public_http_url, sanitize_web_content_injection  # noqa: F401


def _get_tavily_key() -> str:
    """Reads the Tavily API key from SQLite profile (set in Settings UI) or environment."""
    key = os.environ.get("TAVILY_API_KEY", "")
    if not key:
        try:
            import json as _json
            import pathlib
            import sqlite3
            db_candidates = [
                pathlib.Path(__file__).parent.parent.parent.parent / "meridian_memory" / "metadata.db",
                pathlib.Path.cwd() / "meridian_memory" / "metadata.db",
            ]
            for db_path in db_candidates:
                if db_path.exists():
                    conn = sqlite3.connect(str(db_path))
                    row = conn.execute("SELECT value FROM user_profile WHERE key='tavily_key'").fetchone()
                    conn.close()
                    if row and row[0]:
                        raw = row[0].strip()
                        try:
                            key = _json.loads(raw)
                        except Exception:
                            key = raw
                    break
        except Exception:
            logging.getLogger(__name__).debug("Suppressed error", exc_info=True)
    return key or ""


def search_web(query: str, use_spatial_bias: bool = True) -> str:
    if use_spatial_bias:
        try:
            from src.tools.geo_location import bias_query_spatially
            query = bias_query_spatially(query)
        except Exception:
            logging.getLogger(__name__).debug("Suppressed error", exc_info=True)

    # 1. Primary: Tavily (reliable, API key already configured in user profile)
    tavily_key = _get_tavily_key()
    if tavily_key:
        try:
            payload = {"api_key": tavily_key, "query": query, "max_results": 5}
            res = httpx.post("https://api.tavily.com/search", json=payload, timeout=12.0)
            if res.status_code == 200:
                results = res.json().get("results", [])
                lines = []
                for r in results:
                    lines.append(f"Title: {r.get('title', '')}\nURL: {r.get('url', '')}\nContent: {r.get('content', '')[:300]}\n")
                if lines:
                    return "\n".join(lines)
        except Exception as e:
            print("[Search] Tavily failed:", e)

    # 2. Fallback: DDGS library
    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS  # type: ignore
        results = list(DDGS().text(query, max_results=5))
        if results:
            lines = []
            for r in results:
                lines.append(f"Title: {r.get('title', '')}\nURL: {r.get('href', '')}\nSnippet: {r.get('body', '')}\n")
            return "\n".join(lines)
    except Exception as e:
        print("[Search] DDGS library fallback failed:", e)

    # 3. Direct zero-dependency HTML search fallback via DuckDuckGo HTML endpoint
    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
        res = httpx.post("https://html.duckduckgo.com/html/", data={"q": query}, headers=headers, timeout=10.0)
        if res.status_code == 200:
            import re
            titles = re.findall(r'<a class="result__a"[^>]*>(.*?)</a>', res.text, re.DOTALL)
            snippets = re.findall(r'<a class="result__snippet"[^>]*>(.*?)</a>', res.text, re.DOTALL)
            urls = re.findall(r'<a class="result__url"[^>]*>(.*?)</a>', res.text, re.DOTALL)
            lines = []
            for i in range(min(len(titles), 5)):
                t = re.sub(r'<[^>]+>', '', titles[i]).strip()
                s = re.sub(r'<[^>]+>', '', snippets[i]).strip() if i < len(snippets) else ''
                u = re.sub(r'<[^>]+>', '', urls[i]).strip() if i < len(urls) else ''
                lines.append(f"Title: {t}\nURL: {u}\nSnippet: {s}\n")
            if lines:
                return "\n".join(lines)
    except Exception as e:
        print("[Search] Direct HTML search fallback failed:", e)

    return "Web search returned no results. Configure a Tavily API key in Settings > Integrations for reliable web search."




def fetch_page(url: str) -> str:
    if not _is_public_http_url(url):
        return "Error: Blocked by SSRF guard (non-public or non-http target)."
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }
    # BUG-76 fix: stream response and enforce a max 5MB body size limit to prevent OOM
    with httpx.Client(follow_redirects=True) as client:
        with client.stream("GET", url, headers=headers, timeout=15.0) as res:
            ctype = res.headers.get("content-type", "").lower()
            if ctype and not any(t in ctype for t in ("text", "json", "html", "xml", "javascript")):
                return f"Error: URL returned non-text content ({ctype}); use download_file instead."
            chunks = []
            total = 0
            for chunk in res.iter_text(chunk_size=8192):
                total += len(chunk)
                if total > 5 * 1024 * 1024:  # 5MB limit
                    chunks.append("\n\n[Warning: Content truncated at 5MB limit]")
                    break
                chunks.append(chunk)
            return "".join(chunks)

def parse_page(html: str) -> str:
    try:
        from selectolax.parser import HTMLParser
        parser = HTMLParser(html)
        # Strip script and style elements
        for element in parser.css('script, style, head, nav, footer'):
            element.decompose()
        if parser.body:
            text = parser.body.text(separator='\n')
        else:
            text = parser.text(separator='\n')
        # Cleanup double newlines

        return "\n".join([line.strip() for line in text.split('\n') if line.strip()])
    except ImportError:
        # Simple regex parser fallback if selectolax failed to install
        import re
        text = re.sub(r'<script.*?</script>', '', html, flags=re.DOTALL)
        text = re.sub(r'<style.*?</style>', '', text, flags=re.DOTALL)
        text = re.sub(r'<.*?>', ' ', text)
        return "\n".join([line.strip() for line in text.split('\n') if line.strip()])

def download_file(url: str, dest: str) -> str:
    if not _is_public_http_url(url):
        return "Error: Blocked by SSRF guard (non-public or non-http target)."
    os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }
    with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=30.0) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_bytes(chunk_size=8192):
                f.write(chunk)
    return f"Successfully downloaded file from {url} to {dest}"

def autonomous_research(topic: str, max_depth: int = 3) -> str:
    """Perform a fully autonomous search and reading crawl using DuckDuckGo to compile a research report."""
    import concurrent.futures
    import re

    from database import get_ollama_client, ingest_into_knowledge_base
    
    print(f"[Research Agent] Searching web for topic: '{topic}'...")
    search_results = search_web(topic)
    if search_results.startswith("Web search failed"):
        return search_results
        
    # Extract URLs using regex
    urls = re.findall(r"URL:\s*(https?://[^\s]+)", search_results)
    if not urls:
        return "Could not find any research URLs from search results."
        
    # Deduplicate and limit
    unique_urls = []
    for u in urls:
        if u not in unique_urls:
            unique_urls.append(u)
    unique_urls = unique_urls[:max_depth]
    
    client = get_ollama_client()
    from database import get_brain_model
    model = get_brain_model()
    
    report_lines = [
        f"# Consolidated Research Report: {topic}",
        f"Sources crawled: {len(unique_urls)}\n"
    ]
    
    def crawl_and_summarize(idx: int, url: str):
        print(f"[Research Agent] Crawling source {idx}/{len(unique_urls)}: {url}")
        try:
            html = fetch_page(url)
            text = parse_page(html)
            
            # Ask Ollama to summarize the page for the topic
            prompt = (
                f"You are a research analyst. Extract and summarize the key facts, numbers, and info "
                f"specifically relevant to the topic '{topic}' from this webpage text. "
                "List them as 3-5 clear bullet points.\n\n"
                f"Source URL: {url}\n"
                f"Content:\n{text[:4000]}"
            )
            res = client.generate(model=model, prompt=prompt)
            summary = (res.response if hasattr(res, "response") else res.get("response", "")).strip()
            
            # Ingest summary into LanceDB RAG cache for subsequent agent lookups
            ingest_into_knowledge_base(url, summary, {"topic": topic, "type": "research_cache"})
            
            return idx, url, summary
        except Exception as e:
            return idx, url, f"*Crawl failed: {e}*"

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(unique_urls)) as executor:
        futures = [executor.submit(crawl_and_summarize, i, url) for i, url in enumerate(unique_urls, 1)]
        for future in concurrent.futures.as_completed(futures):
            results.append(future.result())
            
    # Sort results back to original crawled order
    results.sort(key=lambda x: x[0])
    
    for idx, url, summary in results:
        report_lines.append(f"### Source {idx}: {url}")
        report_lines.append(summary + "\n")
            
    return "\n".join(report_lines)


def search_news(query: str) -> str:
    """Perform a real-time news search using DuckDuckGo (or fallback to Tavily)."""
    # 1. Primary: Use the standard DDGS news search wrapper
    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS  # type: ignore
        with DDGS() as ddgs:
            results = ddgs.news(query, max_results=5)
            if results:
                lines = []
                for r in results:
                    title = r.get("title", "")
                    link = r.get("url") or r.get("link") or r.get("href", "")
                    body = r.get("body") or r.get("snippet", "")
                    date = r.get("date", "")
                    source = r.get("source", "")
                    lines.append(f"Title: {title}\nSource: {source} ({date})\nURL: {link}\nSnippet: {body}\n")
                return "\n".join(lines)
    except Exception as e:
        print("DuckDuckGo news search failed, attempting Tavily fallback:", e)

    # 2. Tavily Fallback if DDG returns empty or fails
    tavily_key = os.environ.get("TAVILY_API_KEY")
    if tavily_key:
        try:
            print("[Search] DuckDuckGo news search failed/returned no output. Falling back to Tavily...")
            headers = {"Content-Type": "application/json"}
            payload = {"api_key": tavily_key, "query": query, "topic": "news"}
            res = httpx.post("https://api.tavily.com/search", json=payload, headers=headers, timeout=10.0)
            if res.status_code == 200:
                results = res.json().get("results", [])
                lines = []
                for r in results:
                    lines.append(f"Title: {r.get('title')}\nURL: {r.get('url')}\nContent: {r.get('content')}\n")
                if lines:
                    return "\n".join(lines)
        except Exception as e:
            return f"News search failed (DuckDuckGo empty/failed, Tavily fallback failed): {e}"
            
    return "News search returned no results (DuckDuckGo yielded nothing and Tavily is unconfigured or failed)."


def ingest_url(url: str) -> str:
    """Fetches a webpage, cleans its HTML content, and indexes it into the Turbovec knowledge base."""
    import time

    from database import ingest_into_knowledge_base
    try:
        html = fetch_page(url)
        if not html or html.strip().startswith("Error"):
            return f"Failed to fetch page: {html}"
        text = parse_page(html)
        if not text.strip():
            return "Parsed page contains no readable text content."

        # SEC-24: strip indirect prompt-injection signatures before persisting.
        text, injection_detected = sanitize_web_content_injection(text)

        ingest_into_knowledge_base(url, text, {"url": url, "timestamp": time.time()})
        note = " (injection signatures stripped)" if injection_detected else ""
        return f"Successfully ingested and indexed content from {url} into RAG knowledge base.{note}"
    except Exception as e:
        return f"Error ingesting URL {url}: {e}"



