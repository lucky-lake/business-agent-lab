"""Settings for the writing analyzer. Edit values here, not in server.py."""

# OpenRouter model used to produce feedback.
MODEL = "nvidia/nemotron-3.5-super-vl:free"

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

# Where the local server listens.
HOST = "127.0.0.1"
PORT = 8000

# Limits.
MAX_REQUEST_CHARS = 8000   # longest draft the analyzer accepts
MAX_MARKS = 8              # most text marks kept per round
MAX_MISSING = 2            # most "missing detail" notes kept per round
MAX_NOTE_CHARS = 2000      # longest note the writer can send for a drafted revision
MAX_LABEL_CHARS = 60       # longest blank label in a drafted revision
MAX_MESSAGE_CHARS = 400    # longest question/suggestion kept
MODEL_TIMEOUT_SECONDS = 150
DB_TIMEOUT_SECONDS = 10     # longest wait on the database before giving up on a save
