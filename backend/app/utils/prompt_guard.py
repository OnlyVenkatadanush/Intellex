import html
import re

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\ufeff]")
INJECTION_PATTERNS = [
    re.compile(r"(?i)\bignore\s+(?:all\s+|any\s+)?(?:previous|above|prior)\s+instructions?\b"),
    re.compile(r"(?i)\bdisregard\s+(?:all\s+|the\s+)?(?:system|previous)\s+(?:prompt|instructions?)\b"),
    re.compile(r"(?i)\byou\s+are\s+now\s+(?:a|an|in)\s+(?:developer|jailbreak|unrestricted|admin)\b"),
    re.compile(r"(?i)\boverride\s+(?:system|safety|developer)\s+(?:prompt|instructions?|rules?)\b"),
    re.compile(r"(?i)<\s*/?\s*(?:untrusted_source|system|assistant|user)\b[^>]*>"),
    re.compile(r"<\|(?:im_start|im_end|system|endoftext)\|>"),
]


def contains_injection_attempt(text: str) -> bool:
    if not text:
        return False
    return any(pattern.search(text) for pattern in INJECTION_PATTERNS)


def sanitize_untrusted_text(text: str, max_chars: int = 25000) -> str:
    if not text:
        return ""
    cleaned = CONTROL_CHARS_RE.sub("", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    for pattern in INJECTION_PATTERNS:
        cleaned = pattern.sub("[filtered-directive]", cleaned)
    return cleaned[:max_chars]


def wrap_untrusted_source(source_id: str, scope: str, title: str, content: str) -> str:
    safe_id = html.escape(source_id, quote=True)
    safe_scope = html.escape(scope, quote=True)
    safe_title = html.escape(sanitize_untrusted_text(title, max_chars=300), quote=True)
    safe_body = sanitize_untrusted_text(content)
    return (
        f'<untrusted_source id="{safe_id}" scope="{safe_scope}" title="{safe_title}">\n'
        f"{safe_body}\n"
        f"</untrusted_source>"
    )
