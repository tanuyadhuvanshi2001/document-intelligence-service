"""
Generates a summary + category for a document.

We try a "real" AI call first (Anthropic's Claude API, if a key is
configured). If that fails - times out, errors, no key set, whatever -
we fall back to a simple rule based approach so the API never just
breaks because a third party AI provider is having a bad day. That was
an explicit requirement in the assessment doc.
"""
import json
import time

import anthropic

from app.config import get_settings
from app.exceptions import AIServiceError
from app.logging_config import get_logger

settings = get_settings()
logger = get_logger(__name__)

# Kept as one list so the AI prompt and the rule-based fallback always
# agree on the same taxonomy - a document shouldn't get a category from
# AI that the fallback would never produce, or vice versa.
CATEGORY_OPTIONS = [
    "Lab Report",
    "Prescription",
    "Diagnosis Note",
    "Radiology",
    "Discharge Summary",
    "General",
]

# very small keyword list for the rule based fallback categorizer.
# obviously a real system would use a trained classifier - this is
# just so the app degrades gracefully instead of returning nothing.
CATEGORY_KEYWORDS = {
    "Lab Report": ["lab", "test result", "blood", "specimen", "hemoglobin", "glucose"],
    "Prescription": ["prescribed", "prescription", "dosage", "mg", "tablet"],
    "Diagnosis Note": ["diagnosed", "diagnosis", "condition", "symptom"],
    "Radiology": ["x-ray", "mri", "ct scan", "scan", "radiology"],
    "Discharge Summary": ["discharge", "admitted", "hospital stay"],
}


def _rule_based_category(text: str) -> str:
    text_lower = text.lower()
    for category, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            return category
    return "General"


def _rule_based_summary(text: str, max_sentences: int = 2) -> str:
    # crude but functional: take the first couple of sentences.
    sentences = [s.strip() for s in text.replace("\n", " ").split(".") if s.strip()]
    summary = ". ".join(sentences[:max_sentences])
    return (summary + ".") if summary else text[:200]


_AI_PROMPT_TEMPLATE = """You are analyzing a clinical/healthcare document for a document \
management system. Read the document text below and respond with ONLY a JSON object \
(no markdown fences, no commentary) in exactly this shape:

{{"summary": "<a concise 1-3 sentence summary of the document>", "category": "<one of: {categories}>"}}

Pick the single best-fitting category from that exact list. If nothing fits well, use "General".

Document text:
---
{text}
---
"""


def _call_ai_provider(text: str) -> dict:
    """
    Calls Anthropic's Claude API to generate a summary + category.
    Kept separate from generate_summary_and_category() so swapping
    providers later is a one-function change.

    Raises AIServiceError on any failure (missing key, timeout, network
    error, rate limit, bad response shape) so the caller can fall back.
    """
    if not settings.AI_PROVIDER_API_KEY:
        raise AIServiceError("No AI API key configured")

    # Timeout is passed explicitly to the client so it's an enforced
    # network-level limit, not just a config value sitting unused.
    # api_key is passed explicitly too (rather than relying on the SDK's
    # implicit environment lookup) so we never accidentally talk to the
    # AI provider using some unrelated env var the user happens to have set.
    client = anthropic.Anthropic(
        api_key=settings.AI_PROVIDER_API_KEY,
        timeout=settings.AI_TIMEOUT_SECONDS,
    )

    prompt = _AI_PROMPT_TEMPLATE.format(
        categories=", ".join(CATEGORY_OPTIONS),
        text=text[:6000],  # keep prompts bounded regardless of document size
    )

    try:
        response = client.messages.create(
            model=settings.AI_MODEL_NAME,
            max_tokens=300,
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.APITimeoutError as e:
        raise AIServiceError(f"AI provider timed out: {e}") from e
    except anthropic.RateLimitError as e:
        raise AIServiceError(f"AI provider rate limited: {e}") from e
    except anthropic.APIConnectionError as e:
        raise AIServiceError(f"AI provider connection error: {e}") from e
    except anthropic.APIStatusError as e:
        raise AIServiceError(f"AI provider returned an error status: {e}") from e

    raw_text = "".join(
        block.text for block in response.content if getattr(block, "type", None) == "text"
    ).strip()

    try:
        parsed = json.loads(raw_text)
        summary = str(parsed["summary"]).strip()
        category = str(parsed["category"]).strip()
    except (json.JSONDecodeError, KeyError, TypeError) as e:
        raise AIServiceError(f"AI provider returned an unparseable response: {e}") from e

    if not summary or category not in CATEGORY_OPTIONS:
        raise AIServiceError(f"AI provider returned an invalid category: {category!r}")

    return {"summary": summary, "category": category}


def generate_summary_and_category(text: str) -> dict:
    """
    Returns {"summary": str, "category": str, "source": "ai" | "fallback"}
    Retries the AI call a couple times (with backoff) before giving up
    and using the rule based fallback, so a transient provider hiccup
    doesn't immediately downgrade the result quality.
    """
    start = time.time()
    last_error = None
    for attempt in range(1, settings.AI_MAX_RETRIES + 1):
        try:
            result = _call_ai_provider(text)
            elapsed_ms = round((time.time() - start) * 1000, 2)
            logger.info(f"AI processing succeeded on attempt {attempt} ({elapsed_ms}ms)")
            return {**result, "source": "ai"}
        except AIServiceError as e:
            last_error = e
            logger.warning(f"AI call attempt {attempt} failed: {e}")
            if attempt < settings.AI_MAX_RETRIES:
                time.sleep(0.2 * attempt)  # tiny backoff before retrying

    elapsed_ms = round((time.time() - start) * 1000, 2)
    logger.info(
        f"Falling back to rule-based processing after AI failure "
        f"({elapsed_ms}ms across {settings.AI_MAX_RETRIES} attempt(s)): {last_error}"
    )
    return {
        "summary": _rule_based_summary(text),
        "category": _rule_based_category(text),
        "source": "fallback",
    }
