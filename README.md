# IBR COT AI

Arabic, responsive video editor with a static GitHub Pages frontend and an optional AI scene-planning API.

## Browser editor

The page works without a backend: videos are selected from the device, previewed locally, and exported as WebM in Chrome using the Canvas and MediaRecorder APIs. The optional trim range, title overlay, and supplied transcript are included in the exported file. The editor does not upload the source video. Large videos need sufficient device memory and storage; keep the page open while exporting.

## GitHub Pages

The workflow in `.github/workflows/pages.yml` publishes `index.html` when changes are pushed to `main`. Enable **Settings → Pages → Build and deployment → GitHub Actions** in the repository. The public page URL is:

`https://ib12345678.github.io/ibr-cot-ai/`

## AI scene planning (optional)

GitHub Pages cannot run a Python API or protect an AI provider key. To enable real AI scene planning:

1. Deploy this repository's `render.yaml` as a Render Blueprint.
2. Set the `OPENAI_API_KEY` secret in Render. Render generates `APP_API_TOKEN`; keep this token private. The service uses OpenAI's Chat Completions API (`gpt-4o-mini` by default; set `OPENAI_MODEL` to change it).
3. Confirm `ALLOWED_ORIGINS` includes `https://ib12345678.github.io`.
4. Enter the deployed service URL and the generated access token in the website's AI section.

The AI service sends only the entered transcript to OpenAI, never the video. The token is held only in the current page and is not saved in browser storage. Calls are rejected if the backend is not configured, and the UI reports the actual error instead of creating pretend AI results. The API provider account, API key, and usage billing are the site owner's responsibility. The optional authenticated `/upload` API is separate from the browser editor and saves to temporary server storage; editing and exporting remain local.