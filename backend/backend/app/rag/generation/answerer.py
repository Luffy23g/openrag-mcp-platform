from app.core.config import get_settings
from app.services.ollama_service import get_client

NOT_FOUND = "I could not find the answer in the uploaded documents."

SYSTEM_PROMPT = (
    "You answer questions using ONLY the numbered context passages provided by the user. "
    "If the passages do not contain the answer, reply exactly: "
    f"{NOT_FOUND} "
    "Do not use outside knowledge and do not guess. "
    "Keep the answer short and cite the passages you used like [1] or [2]."
)


def build_messages(question: str, hits: list[dict]) -> list[dict]:
    blocks = [
        f"[{i}] (source: {h['filename']}, chunk {h['chunk_index']})\n{h['text']}"
        for i, h in enumerate(hits, start=1)
    ]
    user = "Context passages:\n\n" + "\n\n".join(blocks) + f"\n\nQuestion: {question}"
    return [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]


def select_relevant(hits: list[dict]) -> list[dict]:
    """Keep only chunks close enough to the question (smaller distance = closer)."""
    limit = get_settings().max_distance
    return [h for h in hits if h["distance"] <= limit]


async def generate_answer(question: str, hits: list[dict], model: str | None = None) -> str:
    settings = get_settings()
    response = await get_client().chat(
        model=model or settings.default_model,
        messages=build_messages(question, hits),
        options={"temperature": 0},
    )
    return response.message.content