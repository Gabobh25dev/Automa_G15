"""
Carga los prompts de texto de cada agente y los expone como constantes.
"""
import os

_DIR = os.path.dirname(__file__)


def _load(name: str) -> str:
    path = os.path.join(_DIR, f"{name}.txt")
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return ""


PROMPT_GUARD       = _load("guard")
PROMPT_IDENTIFIER  = _load("identifier")
PROMPT_KNOWLEDGE   = _load("knowledge")
PROMPT_NEXUS       = _load("nexus")
PROMPT_PAYMENT     = _load("payment")
PROMPT_QUERY       = _load("query")
PROMPT_WRITER      = _load("writer")
PROMPT_LLM_STUDENT = _load("llm_estudiante")
