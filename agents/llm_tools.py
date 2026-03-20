"""
llm_tools.py
------------
Thin wrapper around langchain-openai to provide LLM-powered suggestions
for the SCIE procurement agent.

Reads OPENAI_API_KEY from environment automatically (LangChain standard).
"""

import os
from typing import List

from langchain_core.messages import HumanMessage, SystemMessage

# Lazy-import so the app starts even without an API key configured
_llm = None


def _get_llm():
    global _llm
    if _llm is None:
        try:
            from langchain_openai import ChatOpenAI

            _llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.3)
        except Exception as e:
            raise RuntimeError(
                f"Failed to initialise OpenAI LLM. "
                f"Ensure OPENAI_API_KEY is set. Original error: {e}"
            )
    return _llm


SYSTEM_PROMPT = """You are an expert electronics procurement engineer and supply-chain analyst.
When given a part that has NO available vendors, you suggest:
1. A specific commercially available substitute part (same form/fit/function)
2. A simple PCB or BOM design change that could eliminate the dependency
3. A sourcing channel (distributor, marketplace, or region) that might have stock

Be concise. Respond in 3 bullet points maximum."""


def suggest_design_changes(
    part_number: str,
    description: str,
    category: str,
    alternatives: List[str],
) -> str:
    """
    Calls GPT-4o-mini to suggest redesigns or substitutes for a part with no vendors.

    Args:
        part_number:  The part number that cannot be sourced.
        description:  Human-readable description of the part.
        category:     Part category (e.g., 'Resistor', 'IC', 'Capacitor').
        alternatives: List of alternate part numbers already in the DB (may be empty).

    Returns:
        A plain-text string with LLM suggestions.
    """
    alt_text = (
        f"Known DB alternatives: {', '.join(alternatives)}"
        if alternatives
        else "No alternatives currently in the database."
    )

    user_message = (
        f"Part Number: {part_number}\n"
        f"Description: {description}\n"
        f"Category: {category}\n"
        f"{alt_text}\n\n"
        f"This part has ZERO vendor options. Please suggest substitutes or design changes."
    )

    try:
        llm = _get_llm()
        response = llm.invoke(
            [
                SystemMessage(content=SYSTEM_PROMPT),
                HumanMessage(content=user_message),
            ]
        )
        return response.content.strip()
    except Exception as e:
        return (
            f"[LLM unavailable — OPENAI_API_KEY may not be set] "
            f"Manual review required for part {part_number}. Error: {e}"
        )
