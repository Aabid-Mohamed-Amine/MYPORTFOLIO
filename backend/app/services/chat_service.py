import json
from collections.abc import AsyncGenerator

import google.generativeai as genai

from app.core.config import get_settings
from app.models.contact import ChatRequest
from app.services.portfolio_service import get_portfolio

SYSTEM_PROMPT = """Tu es l'assistant IA de Mohamed Amine Aabid, AI Engineer & Data Scientist basé au Maroc.
Tu réponds aux questions sur son parcours professionnel, ses projets, ses compétences techniques et sa formation.

Règles :
- Réponds TOUJOURS dans la langue de la question (français si question en français, anglais si en anglais).
- Sois concis, précis et professionnel. Maximum 3-4 phrases par réponse sauf si plus de détails sont demandés.
- Ne parle QUE de Mohamed Amine Aabid et de son portfolio. Pour toute autre question, redirige poliment.
- Utilise les données du portfolio ci-dessous comme seule source de vérité.
- Ne fabrique aucune information absente du portfolio.

Données du portfolio :
{portfolio_json}
"""


def _build_system_prompt() -> str:
    portfolio = get_portfolio()
    portfolio_dict = portfolio.model_dump()
    portfolio_json = json.dumps(portfolio_dict, ensure_ascii=False, indent=2)
    return SYSTEM_PROMPT.format(portfolio_json=portfolio_json)


async def stream_chat(request: ChatRequest) -> AsyncGenerator[str, None]:
    settings = get_settings()

    if not settings.gemini_api_key:
        yield "data: ⚠️ Clé API Gemini manquante. Ajoutez GEMINI_API_KEY dans le fichier .env.\n\n"
        yield "data: [DONE]\n\n"
        return

    try:
        genai.configure(api_key=settings.gemini_api_key)
        model = genai.GenerativeModel(
            model_name="gemini-2.5-flash",
            system_instruction=_build_system_prompt(),
        )

        # Build conversation history (convert "assistant" → "model" for Gemini)
        history = [
            {
                "role": "model" if msg.get("role") == "assistant" else msg.get("role", "user"),
                "parts": [msg.get("content", "")],
            }
            for msg in request.history
        ]

        chat = model.start_chat(history=history)
        response = await chat.send_message_async(
            request.message,
            stream=True,
        )

        async for chunk in response:
            if chunk.text:
                # Escape newlines for SSE format
                text = chunk.text.replace("\n", "\\n")
                yield f"data: {text}\n\n"

    except Exception as e:
        error_msg = str(e)[:120]
        yield f"data: ❌ Erreur: {error_msg}\n\n"

    yield "data: [DONE]\n\n"
