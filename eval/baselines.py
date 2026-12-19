# eval/baselines.py
# Baselines for comparison with the dense (embedding) retriever.
#
#   BM25Retriever  — lexical retrieval (rank_bm25) over the SAME chunks the
#                    dense retriever searches.
#   LLM-only       — no-retrieval generation baseline; implemented in
#                    eval_triage.py via the --no-retrieval flag, which calls
#                    run_triage() with retrieval switched off.

from rank_bm25 import BM25Okapi

from common import tokenize

# Very small stopword list so common words don't dominate on a tiny corpus.
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "for", "from", "has",
    "have", "her", "his", "if", "in", "is", "it", "its", "my", "of", "on", "or",
    "she", "so", "that", "the", "their", "they", "this", "to", "was", "with",
    "animal", "type", "reported", "signs",
}


def _tok(text: str) -> list[str]:
    return [t for t in tokenize(text) if t not in STOPWORDS]


class BM25Retriever:
    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self.bm25 = BM25Okapi([_tok(c["text"]) for c in chunks])

    def rank(self, query: str) -> list[tuple[int, float]]:
        """Return (chunk_index, score) for all chunks, best first."""
        scores = self.bm25.get_scores(_tok(query))
        return sorted(enumerate(scores), key=lambda x: -x[1])
