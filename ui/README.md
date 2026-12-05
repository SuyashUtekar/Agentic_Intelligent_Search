# Intelligent Search UI

This UI runs with the loopback FastAPI backend and exercises Knowledge Processing Agent planning against live services. It uploads selected PDFs to the local backend, renders the selected pages as images, loads chunking strategy data from the configured Knowledge API, calls the configured LiteLLM model, and displays the agent's validated proposal. The runnable UI page is packaged at `intelligent_search/web/index.html` so the app ZIP can omit the top-level `ui/` folder and still serve the page.

## Run locally with uv

From the repository root, run `make setup`. This creates `.venv`, installs the dependencies with `uv`, and creates `.env` from `.env.example` if needed. Edit `.env` with the organization configuration before starting the app.

Set `LITELLM_API_BASE`, `LITELLM_MODEL`, `KNOWLEDGE_API_ORIGIN`, and `KNOWLEDGE_API_TOKEN` in `.env`. `LITELLM_API_BASE` points to your organization's OpenAI-compatible LiteLLM API (commonly ending in `/v1`); set `LITELLM_CHAT_COMPLETIONS_PATH` if its route differs from `/chat/completions`. No LiteLLM Python package is installed or needed. Configure `KNOWLEDGE_EXTRACTION_OPTIONS` and `KNOWLEDGE_EMBEDDING_MODELS` as JSON arrays using values from your organization. Start the UI with `make run` (default port 4040). To use another port, run `make run PORT=8000`.

Open <http://127.0.0.1:8000>. The local service accepts a combined PDF upload up to 25 MB and renders at most 12 selected pages total into the multimodal LiteLLM request. The files are held in process memory for the request and are not saved to disk.

This UI tests planning and validation only. It does not submit a Knowledge creation request, access job status, or run the downstream processors. The local adapter is not an enterprise authorization boundary; keep the server on loopback. The UI calls the real configured catalogue endpoints and does not fabricate catalogue/model responses.
