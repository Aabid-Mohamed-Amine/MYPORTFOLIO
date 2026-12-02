import json
from collections.abc import AsyncGenerator

from google import genai
from google.genai import types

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
- N'utilise JAMAIS de markdown : pas de gras (**), pas d'italique, pas de listes numérotées, pas de titres (#). Réponds en texte brut uniquement.

Données du portfolio :
{portfolio_json}
"""


def _build_system_prompt() -> str:
    portfolio = get_portfolio()
    portfolio_json = json.dumps(portfolio.model_dump(), ensure_ascii=False, indent=2)
    return SYSTEM_PROMPT.format(portfolio_json=portfolio_json)


async def stream_chat(request: ChatRequest) -> AsyncGenerator[str, None]:
    settings = get_settings()

    if not settings.gemini_api_key:
        yield "data: ⚠️ Clé API Gemini manquante. Ajoutez GEMINI_API_KEY dans le fichier .env.\n\n"
        yield "data: [DONE]\n\n"
        return

    try:
        client = genai.Client(api_key=settings.gemini_api_key)

        # Build conversation history for multi-turn
        history: list[types.Content] = [
            types.Content(
                role="model" if msg.get("role") == "assistant" else "user",
                parts=[types.Part(text=msg.get("content", ""))],
            )
            for msg in request.history
        ]

        config = types.GenerateContentConfig(
            system_instruction=_build_system_prompt(),
            max_output_tokens=512,
            temperature=0.7,
        )

        async for chunk in await client.aio.models.generate_content_stream(
            model="gemini-2.5-flash",
            contents=history + [types.Content(role="user", parts=[types.Part(text=request.message)])],
            config=config,
        ):
            if chunk.text:
                text = chunk.text.replace("\n", "\\n")
                yield f"data: {text}\n\n"

    except Exception as e:
        error_msg = str(e)[:150]
        yield f"data: ❌ Erreur: {error_msg}\n\n"

    yield "data: [DONE]\n\n"
