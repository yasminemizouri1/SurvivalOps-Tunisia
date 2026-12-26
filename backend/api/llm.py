"""Génération de la réponse, token par token, sans bloquer la boucle d'événements."""
import asyncio
from collections.abc import AsyncIterator

from openai import AsyncOpenAI

from backend.api.config import settings


def build_prompt(question: str, passages: list[dict]) -> str:
    blocks = "\n\n".join(f"({p['doc_id']}, p. {p['page']}) {p['text']}" for p in passages)
    return (
        "Tu es un assistant de gestion de crise. Réponds en français, uniquement à partir des "
        "passages ci-dessous. Si la réponse n'y est pas, dis-le. Cite la source au format "
        f"(document, page).\n\nPassages :\n{blocks}\n\nQuestion : {question}"
    )


async def stream_answer(question: str, passages: list[dict]) -> AsyncIterator[str]:
    if settings.llm_mode == "mock":
        source = f"({passages[0]['doc_id']}, p. {passages[0]['page']})" if passages else "(aucune)"
        fake = f"[Réponse factice, sans LLM] Le passage le plus pertinent est {source}."
        for word in fake.split():
            await asyncio.sleep(0.05)
            yield word + " "
        return

    async with AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url,
                           timeout=60, max_retries=1) as client:
        stream = await client.chat.completions.create(
            model=settings.llm_model, stream=True,
            messages=[{"role": "user", "content": build_prompt(question, passages)}])
        async with stream:  # ferme la connexion même si le client abandonne
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
