import re
from typing import Dict, List

import tiktoken

_ENC = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    if not text:
        return 0
    return len(_ENC.encode(text))


def chunk_text(text: str, max_tokens: int = 380, overlap_tokens: int = 40) -> List[Dict]:
    cleaned = re.sub(r"\s+", " ", (text or "")).strip()
    if not cleaned:
        return []

    sentences = re.split(r"(?<=[.!?])\s+", cleaned)
    chunks: List[Dict] = []
    current_tokens: List[int] = []

    for sentence in sentences:
        sent_tokens = _ENC.encode(sentence)
        if len(sent_tokens) > max_tokens:
            if current_tokens:
                chunk_str = _ENC.decode(current_tokens).strip()
                chunks.append(
                    {"chunk_index": len(chunks), "text": chunk_str, "token_count": len(current_tokens)}
                )
                current_tokens = current_tokens[-overlap_tokens:] if overlap_tokens > 0 else []

            step = max(1, max_tokens - overlap_tokens)
            for start in range(0, len(sent_tokens), step):
                part = sent_tokens[start : start + max_tokens]
                chunk_str = _ENC.decode(part).strip()
                if chunk_str:
                    chunks.append({"chunk_index": len(chunks), "text": chunk_str, "token_count": len(part)})
            continue

        if len(current_tokens) + len(sent_tokens) > max_tokens and current_tokens:
            chunk_str = _ENC.decode(current_tokens).strip()
            chunks.append({"chunk_index": len(chunks), "text": chunk_str, "token_count": len(current_tokens)})
            current_tokens = current_tokens[-overlap_tokens:] if overlap_tokens > 0 else []

        current_tokens.extend(sent_tokens)

    if current_tokens:
        chunk_str = _ENC.decode(current_tokens).strip()
        if chunk_str:
            chunks.append({"chunk_index": len(chunks), "text": chunk_str, "token_count": len(current_tokens)})

    return chunks
