# rag_chain.py
# Core RAG pipeline:
#   1. Load ChromaDB vectorstore
#   2. Retrieve top-k relevant chunks based on symptom query
#   3. Call Claude API with retrieved context + optional image
#   4. Parse and return structured triage JSON

import os
import json
import streamlit as st
import base64
from pathlib import Path
from typing import Optional

import anthropic
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

@st.cache_resource
def load_embeddings():
    from langchain_huggingface import HuggingFaceEmbeddings
    return HuggingFaceEmbeddings(
        model_name=EMBED_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
# ── Config ────────────────────────────────────────────────────────────────────

CHROMA_DIR = Path("chroma_db")
COLLECTION_NAME = "farmguard_livestock"
EMBED_MODEL = "all-MiniLM-L6-v2"
RETRIEVAL_K = 4          # number of doc chunks to retrieve
# Max distance for a retrieved chunk to be used. The collection uses Chroma's
# default "l2" space, so scores are SQUARED L2 distances on normalised
# embeddings (= 2 - 2*cosine_similarity; 1.0 means cosine similarity > 0.5).
# Chosen from eval/eval_retrieval.py: keeps all relevant chunks, drops ~86%
# of irrelevant ones on the current test set.
DISTANCE_THRESHOLD = 1.0
CLAUDE_MODEL = "claude-sonnet-5-5"

# ── System prompt ─────────────────────────────────────────────────────────────

SYSTEM_PROMPT = """You are FarmGuard, an AI livestock health assistant designed for farmers.
Your job is to provide evidence-backed triage recommendations based on retrieved veterinary 
and agricultural extension knowledge.

Critical rules:
- ALWAYS cite the sources you used (from the context provided)
- NEVER give a single definitive diagnosis — always present 2-3 possible conditions ranked by likelihood
- If confidence is LOW or evidence is insufficient, say so explicitly
- Recommend calling a vet for any HIGH or CRITICAL severity
- Keep language simple and farmer-friendly — avoid medical jargon
- If the image shows something that contradicts the described symptoms, note the discrepancy
"""

# ── User prompt template ──────────────────────────────────────────────────────

SYNTHETIC_NOTE = (
    "Sources labelled synthetic_fallback are hand-written placeholder summaries, "
    "not official extension or USDA documents."
)

CITATION_RULES = """
cited_sources rules: cite each retrieved source you used by its exact label as shown above \
(e.g. "[S1] synthetic_fallback / respiratory (cow)"). Cite anything that comes from your own \
general knowledge as "general knowledge". Do not describe a source as anything other than its label.
"""


def build_user_prompt(
    symptom_summary: str,
    context_chunks: list[str],
    source_labels: Optional[list[str]] = None,
) -> str:
    if context_chunks:
        labels = source_labels or [f"[S{i}] unknown source" for i in range(1, len(context_chunks) + 1)]
        context_text = "\n\n---\n\n".join(
            f"{label}\n{chunk}" for label, chunk in zip(labels, context_chunks)
        )
        heading = f"RETRIEVED REFERENCE TEXT:\n{SYNTHETIC_NOTE}\n"
        citation_rules = CITATION_RULES
    else:
        # No retrieval: prompt kept exactly as before (LLM-only baseline unchanged).
        context_text = "No specific documents retrieved."
        heading = "RETRIEVED KNOWLEDGE FROM AGRICULTURAL EXTENSION DOCUMENTS:"
        citation_rules = ""

    return f"""A farmer has reported the following about their livestock:

{symptom_summary}

---
{heading}
{context_text}
---

Based on the reported symptoms and the retrieved knowledge above, provide a triage assessment.

Respond ONLY with a valid JSON object — no preamble, no markdown, no explanation outside the JSON.
Use exactly this structure:

{{
  "likely_conditions": [
    {{"name": "Condition Name", "confidence": "HIGH", "explanation": "Brief reason"}}
  ],
  "immediate_actions": [
    "Action 1 the farmer should take right now",
    "Action 2"
  ],
  "severity": "LOW",
  "escalate_to_vet": false,
  "vet_summary": "One paragraph summary a farmer could send to their vet describing the situation",
  "cited_sources": ["Source 1", "Source 2"],
  "uncertainty_note": "What we don't know or why confidence is limited",
  "image_observations": "What was observed in the uploaded photo, or 'No image provided'"
}}

Severity scale: LOW (monitor at home), MEDIUM (act today), HIGH (call vet today), CRITICAL (emergency vet now)
{citation_rules}"""

# ── Load vectorstore ──────────────────────────────────────────────────────────

_vectorstore = None  # module-level cache so we don't reload on every call

@st.cache_resource
def get_vectorstore():
    from langchain_huggingface import HuggingFaceEmbeddings
    from langchain_chroma import Chroma
    
    embeddings = HuggingFaceEmbeddings(
        model_name=EMBED_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )
    return Chroma(
        collection_name=COLLECTION_NAME,
        embedding_function=embeddings,
        persist_directory=str(CHROMA_DIR),
    )


# ── Retrieval ─────────────────────────────────────────────────────────────────

def source_label(index: int, metadata: dict) -> str:
    """Honest per-chunk label from metadata, e.g. "[S1] synthetic_fallback / respiratory (cow)"."""
    source = metadata.get("source", "Unknown source")
    source = Path(source).name if "/" in source or "\\" in source else source
    label = f"[S{index}] {source}"
    if metadata.get("topic"):
        label += f" / {metadata['topic']}"
    if metadata.get("animal"):
        label += f" ({metadata['animal']})"
    return label


def retrieve_context(query: str) -> tuple[list[str], list[str]]:
    """
    Retrieve top-k relevant chunks from ChromaDB.
    Returns (chunk_texts, source_labels): one label per chunk, aligned.
    """
    try:
        vs = get_vectorstore()
        results = vs.similarity_search_with_score(query, k=RETRIEVAL_K)
        
        chunks = []
        labels = []
        for doc, score in results:
            if score < DISTANCE_THRESHOLD:  # squared L2 distance — skip irrelevant chunks
                chunks.append(doc.page_content)
                labels.append(source_label(len(chunks), doc.metadata))

        return chunks, labels
    
    except Exception as e:
        print(f"⚠️  Retrieval error: {e}")
        return [], []


# ── Image encoding ────────────────────────────────────────────────────────────

def encode_image(image_bytes: bytes, media_type: str = "image/jpeg") -> dict:
    """Encode image bytes to base64 for Claude API."""
    b64 = base64.standard_b64encode(image_bytes).decode("utf-8")
    return {
        "type": "image",
        "source": {
            "type": "base64",
            "media_type": media_type,
            "data": b64,
        }
    }


# ── Response text ─────────────────────────────────────────────────────────────

def response_text(response) -> str:
    """Join the text of all text blocks, ignoring thinking (and other) blocks.
    Models with extended thinking return a ThinkingBlock before the text."""
    return "".join(
        block.text for block in response.content
        if getattr(block, "type", None) == "text"
    )


# ── Main triage call ──────────────────────────────────────────────────────────

def run_triage(
    symptom_summary: str,
    image_bytes: Optional[bytes] = None,
    image_media_type: str = "image/jpeg",
) -> dict:
    """
    Main entry point. Takes formatted symptom text + optional image bytes.
    Returns a parsed triage dict.
    """
    # 1. Retrieve relevant context
    chunks, sources = retrieve_context(symptom_summary)
    
    # 2. Build prompt
    user_prompt_text = build_user_prompt(symptom_summary, chunks, sources)
    
    # 3. Build message content (text + optional image)
    content = []
    
    if image_bytes:
        content.append(encode_image(image_bytes, image_media_type))
        content.append({
            "type": "text",
            "text": user_prompt_text + "\n\nNote: An image has been provided above. Include your observations in the 'image_observations' field."
        })
    else:
        content.append({"type": "text", "text": user_prompt_text})
    
    # 4. Call Claude API
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError("ANTHROPIC_API_KEY environment variable not set.")
    
    client = anthropic.Anthropic(api_key=api_key)
    
    response = client.messages.create(
        model=CLAUDE_MODEL,
        max_tokens=4096,  # thinking tokens count toward this limit
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": content}],
    )
    
    raw_text = response_text(response).strip()
    # Output cut off at max_tokens: the JSON is incomplete, so it ends up in
    # the parse-failure fallback below (flagged as a truncation).
    truncated = getattr(response, "stop_reason", None) == "max_tokens"
    
    # 5. Parse JSON response
    try:
        # Strip markdown code fences if model wraps response
        if raw_text.startswith("```"):
            raw_text = raw_text.split("```")[1]
            if raw_text.startswith("json"):
                raw_text = raw_text[4:]
        
        triage = json.loads(raw_text)
        
        # Inject retrieved sources if model didn't cite any
        if not triage.get("cited_sources"):
            triage["cited_sources"] = sources if sources else ["No sources retrieved"]
        
        return triage
    
    except json.JSONDecodeError:
        # Graceful fallback if JSON parsing fails
        return {
            "likely_conditions": [{"name": "Unable to parse", "confidence": "LOW", "explanation": raw_text[:300]}],
            "immediate_actions": ["Please consult your veterinarian directly."],
            "severity": "MEDIUM",
            "escalate_to_vet": True,
            "vet_summary": raw_text[:500],
            "cited_sources": sources,
            "uncertainty_note": (
                "Response parsing failed — output was truncated at max_tokens."
                if truncated else
                "Response parsing failed — showing raw output."
            ),
            "image_observations": "N/A"
        }
