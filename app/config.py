"""Application configuration."""

import os

APP_TITLE = "Hackathon Backend"
APP_VERSION = "0.1.0"

# Model path — override via env var: export MODEL_PATH=/path/to/model.gguf
MODEL_PATH = os.environ.get(
    "MODEL_PATH", "models/Meta-Llama-3-8B-Instruct-Q4_K_M.gguf"
)
