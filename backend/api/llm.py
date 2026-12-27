"""Génération de la réponse, token par token, sans bloquer la boucle d'événements."""

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from openai import AsyncOpenAI

from backend.api.config import settings

# rythme des faux tokens, pour voir le streaming sans LLM
MOCK_DELAY_S = 0.05


def build_prompt(question: str, passages: list[dict[str, Any]]) -> str:
    blocks = "\n\n".join(
        f"[{n}] ({p['doc_id']}, p. {p['page']}) {p['text']}"
        for n, p in enumerate(passages, start=1)
    )
    return (
        "Tu es un assistant de gestion de crise. Réponds en français, uniquement à partir des "
        "passages ci-dessous. Si la réponse n'y est pas, dis-le. Après chaque affirmation, cite "
        f"le numéro du passage entre crochets, par exemple [1] ou [2]. "
        f"Écris en texte simple, sans Markdown.\n\nPassages :\n{blocks}\n\nQuestion : {question}"
    )


async def stream_answer(question: str, passages: list[dict[str, Any]]) -> AsyncIterator[str]:
    if settings.llm_mode == "mock":
        cited = " ".join(
            f"Voir la source {p['doc_id']}, page {p['page']} [{n}]."
            for n, p in enumerate(passages[:3], start=1)
        )
        fake = f"Réponse factice, sans LLM. {cited}"
        for word in fake.split():
            await asyncio.sleep(MOCK_DELAY_S)
            yield word + " "
        return

    async with AsyncOpenAI(
        api_key=settings.llm_api_key, base_url=settings.llm_base_url, timeout=60, max_retries=1
    ) as client:
        stream = await client.chat.completions.create(
            model=settings.llm_model,
            stream=True,
            messages=[{"role": "user", "content": build_prompt(question, passages)}],
        )
        async with stream:  # ferme la connexion même si le client abandonne
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
