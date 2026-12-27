"""Section-boundary-preserving chunker for retrieval and local embeddings."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class TextChunk:
    chunk_index: int
    text: str
    token_count_est: int


def estimate_tokens(text: str) -> int:
    # Conservative approximation: ~4 chars per token for English legal text
    return max(1, len(text) // 4)


def chunk_section(
    header_prefix: str,
    body: str,
    max_chars: int = 1600,
    overlap_chars: int = 180,
) -> list[TextChunk]:
    """Never crosses section boundaries. Long sections split on paragraph/line breaks with overlap."""
    clean_body = body.strip()
    if not clean_body:
        return []

    full = f"{header_prefix}\n{clean_body}".strip() if header_prefix else clean_body
    if len(full) <= max_chars:
        return [TextChunk(chunk_index=0, text=full, token_count_est=estimate_tokens(full))]

    paragraphs = [p.strip() for p in clean_body.split("\n") if p.strip()]
    chunks: list[TextChunk] = []
    buf: list[str] = []
    buf_len = len(header_prefix) + 1 if header_prefix else 0
    idx = 0

    for para in paragraphs:
        if buf and buf_len + len(para) + 1 > max_chars:
            chunk_text = f"{header_prefix}\n" + "\n".join(buf) if header_prefix else "\n".join(buf)
            chunks.append(TextChunk(chunk_index=idx, text=chunk_text.strip(), token_count_est=estimate_tokens(chunk_text)))
            idx += 1
            # Carry small trailing overlap from previous lines
            carry: list[str] = []
            carry_len = 0
            for prev in reversed(buf):
                if carry_len + len(prev) > overlap_chars and carry:
                    break
                carry.insert(0, prev)
                carry_len += len(prev)
            buf = carry
            buf_len = (len(header_prefix) + 1 if header_prefix else 0) + carry_len

        # If a single paragraph is oversized, hard-split cleanly on whitespace
        if len(para) > max_chars:
            words = para.split()
            piece: list[str] = []
            plen = 0
            for w in words:
                if piece and plen + len(w) + 1 > max_chars - 200:
                    ct = (f"{header_prefix}\n" if header_prefix else "") + " ".join(piece)
                    chunks.append(TextChunk(chunk_index=idx, text=ct.strip(), token_count_est=estimate_tokens(ct)))
                    idx += 1
                    piece = piece[-15:]
                    plen = sum(len(x) + 1 for x in piece)
                piece.append(w)
                plen += len(w) + 1
            if piece:
                buf.append(" ".join(piece))
                buf_len += plen
        else:
            buf.append(para)
            buf_len += len(para) + 1

    if buf:
        chunk_text = f"{header_prefix}\n" + "\n".join(buf) if header_prefix else "\n".join(buf)
        chunks.append(TextChunk(chunk_index=idx, text=chunk_text.strip(), token_count_est=estimate_tokens(chunk_text)))

    return chunks
