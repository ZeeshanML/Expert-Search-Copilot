import json
import logging

from langchain.chat_models import init_chat_model
from langchain_core.messages import HumanMessage, SystemMessage

from app.config import settings

logger = logging.getLogger(__name__)

_llm = init_chat_model(
    f"groq:{settings.groq_model}",
    temperature=0.2,
)


async def _chat(system: str, user: str, max_tokens: int = 512) -> str:
    """Single async LLM call. LangSmith traces every invocation automatically."""
    response = await _llm.bind(max_tokens=max_tokens).ainvoke(
        [SystemMessage(content=system), HumanMessage(content=user)]
    )
    return response.content.strip()


async def rewrite_query(conversation_context: str, current_query: str) -> str:
    system = (
        "You are a query rewriting assistant for an expert search engine. "
        "Given a conversation history and a follow-up message, produce ONE concise, "
        "standalone search query (no more than 25 words) that fully captures the user's intent. "
        "Output only the rewritten query — no explanation, no quotes, no punctuation at the end."
    )
    user = (
        f"Conversation history:\n{conversation_context}\n\n"
        f"Follow-up query: {current_query}\n\n"
        "Rewritten standalone query:"
    )
    result = await _chat(system, user, max_tokens=80)
    logger.info("Query rewritten: %r → %r", current_query, result)
    return result


async def extract_filters(query: str) -> dict:
    system = (
        "You are a metadata extraction assistant for an expert search engine. "
        "Given a search query, extract ONLY explicit metadata filters that appear in the query. "
        "Return a JSON object with these optional fields:\n"
        "  - location: a specific city or country name (only if explicitly mentioned)\n"
        "  - industry: one of [Pharmaceuticals, Healthcare, FinTech, Technology, Sustainability, "
        "Biotech, Telecommunications, SaaS, Cybersecurity, Public Sector, Logistics, Finance, "
        "Transportation, Automotive, Retail, Banking, Construction, Insurance, Agriculture, "
        "Marketing, Legal, Energy, Education, Hospitality, Accounting, Manufacturing, Medical Devices]\n"
        "Return {} if no strong, explicit filter is present. "
        "Do NOT infer — only extract what is clearly stated. Output valid JSON only."
    )
    raw = await _chat(system, f"Query: {query}", max_tokens=100)
    try:
        raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        filters = json.loads(raw)
        return {k: v for k, v in filters.items() if k in ("location", "industry") and isinstance(v, str) and v}
    except (json.JSONDecodeError, AttributeError):
        logger.warning("Filter extraction failed to parse JSON: %r", raw)
        return {}


async def generate_match_reasons(query: str, experts: list[dict]) -> list[str]:
    if not experts:
        return []

    experts_text = "\n\n".join(
        f"Expert {i + 1}: {e['name']}, {e['title']} at {e['company']} ({e['location']}). "
        f"Industry: {e['industry']}. Skills: {', '.join(e['skills'])}. Bio: {e.get('bio', '')}"
        for i, e in enumerate(experts)
    )
    system = (
        "You are a helpful assistant that explains why experts match a search query. "
        "For each expert listed, write exactly ONE sentence (max 30 words) explaining why "
        "they are a good match for the query. "
        f"There are {len(experts)} experts. "
        'Return a JSON array of strings, one per expert, in the same order. Example: ["reason1", "reason2"]'
    )
    raw = await _chat(system, f"Search query: {query}\n\nExperts:\n{experts_text}", max_tokens=600)
    try:
        raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        reasons = json.loads(raw)
        if isinstance(reasons, list) and len(reasons) == len(experts):
            return [str(r) for r in reasons]
    except (json.JSONDecodeError, AttributeError):
        logger.warning("Match reason parse failed: %r", raw)

    return [
        f"{e['name']} has relevant experience in {e['industry']} with skills in {', '.join(e['skills'][:2])}."
        for e in experts
    ]


async def summarize_conversation(conversation_text: str) -> str:
    system = (
        "You are a conversation summarizer for an expert search engine. "
        "Summarize the key search intent and results from the conversation below in 2-3 sentences. "
        "Focus on what topics, locations, industries, and skills were searched for. Be concise."
    )
    return await _chat(system, f"Conversation to summarize:\n{conversation_text}", max_tokens=150)
