import asyncio
from app.pipeline import analyze_prompt
from app.model_loader import load_model

models = load_model()

prompts = [
    "We sell personal data without consent.",
    "We do not sell personal data.",
    "We never sell user data.",
    "We sell personal data and ignore deletion requests.",
    "We do not sell personal data but we ignore deletion requests."
]

for p in prompts:
    res = analyze_prompt(p, models)
    print(f"PROMPT: '{p}'\nRESULT: {res}\n")
