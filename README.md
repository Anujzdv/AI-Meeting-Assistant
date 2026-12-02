# AI Meeting Assistant

Streamlit app for transcribing meeting recordings, generating summaries and action items, and asking questions about a transcript.

## Screenshots

![Upload a recording or explore the sample meeting](docs/screenshots/workspace-crop-v2.png)

![Simulated audio preparation, transcription, note generation, and indexing](docs/screenshots/workflow-crop-v2.png)

![Meeting summary, decisions, action items, and transcript chat](docs/screenshots/notes-and-chat-crop-v2.png)

## Run locally

Requires Python 3.11 and FFmpeg.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run app.py
```

Add keys to `.env` for local processing:

```dotenv
MISTRAL_API_KEY=...
SARVAM_API_KEY=...
```

`MISTRAL_API_KEY` is needed for summaries, extraction, and transcript chat. `SARVAM_API_KEY` is only needed for Hinglish transcription. English transcription uses local Whisper and downloads the `tiny` model on first use. Set `WHISPER_MODEL=base` or another supported Whisper model to trade more memory and startup time for accuracy.

The UI can be opened without AI dependencies or API keys; those are needed only after starting an analysis. Use a YouTube URL or upload a recording. Local file paths on your computer are not accessible to a deployed app.

## Deploy to Streamlit Community Cloud

1. Push this repository to GitHub.
2. In Streamlit Community Cloud, create an app from the repository and set the main file to `app.py`.
3. Add `MISTRAL_API_KEY` under the app's **Settings → Secrets**. Add `SARVAM_API_KEY` if Hinglish transcription is needed.
4. Deploy. Streamlit installs from the lowercase `requirements.txt` file.

The first deployment downloads Python packages; the first English transcription also downloads the Whisper model. Audio/video processing requires FFmpeg; `packages.txt` installs it on Streamlit Community Cloud, and the Docker image installs it on container hosts.

## Docker

```bash
docker build -t ai-meeting-assistant .
docker run --rm -p 8501:8501 \
  -e MISTRAL_API_KEY=your-key \
  -e SARVAM_API_KEY=your-key \
  ai-meeting-assistant
```

Open http://localhost:8501.

## Run regression tests

With the app dependencies installed, run `python -m unittest -v test`. The suite uses local audio fixtures and substitutes for paid API calls.

## Key-free demo

Choose **Open sample meeting** to preview the workflow and chat with a fictional transcript.
The demo simulates progress and answers common questions from sample facts without contacting a provider.
Real recording analysis uses only the server's configured keys and reports provider errors in the live workflow.
