FROM python:3.11-slim

# git: needed at runtime only when GIT_SYNC=true (git_sync.py shells out to git)
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    && rm -rf /var/lib/apt/lists/*

RUN useradd --create-home --shell /bin/bash bot
WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --no-cache-dir .

RUN mkdir -p /home/bot/.cache && chown -R bot:bot /home/bot /app
USER bot

# Populated by NOTES_DIR (bind-mounted vault folder) and the faster-whisper
# model cache (named volume, so the ~480MB model isn't re-downloaded on restart).
VOLUME ["/notes", "/home/bot/.cache"]

CMD ["python", "-m", "brain_bot"]
