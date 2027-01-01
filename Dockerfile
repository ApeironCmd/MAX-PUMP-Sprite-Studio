FROM python:3.15-slim-bookworm
ENV QT_QPA_PLATFORM=offscreen \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_PYTHON_DOWNLOADS=never \
    UV_NO_CACHE=1
WORKDIR /workspace
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 libegl1 libglib2.0-0 libdbus-1-3 libxkbcommon0 libfontconfig1 \
    libx11-6 libx11-xcb1 libxcb-cursor0 libxcb-xkb1 fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip install --no-cache-dir uv==0.14.0
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-install-project
COPY README.md LICENSE NOTICE ./
COPY docs/LICENSE*.txt ./docs/
COPY src/ ./src/
COPY tests/ ./tests/
RUN uv sync --locked && useradd --create-home studio
USER studio
CMD [".venv/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider"]
