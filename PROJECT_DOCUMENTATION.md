# AI Meeting Assistant — Detailed Project Documentation

## 1) Project Overview

AI Meeting Assistant is a Python-based application that converts meeting recordings into structured meeting intelligence.  
It accepts either a YouTube link or a local media file, then performs:

- Audio extraction and chunking
- Speech-to-text transcription
- Meeting title generation
- Meeting summary generation
- Extraction of action items, key decisions, and open questions
- RAG-based question answering over the transcript

The project provides two interfaces:

- **Web UI** using Streamlit (`app.py`)
- **CLI workflow** for terminal usage (`main.py`)

---

## 2) Core Capabilities

1. **Input handling**
   - Supports YouTube URLs (downloads audio)
   - Supports local files (audio/video conversion to WAV)

2. **Language modes**
   - `english`: Local Whisper transcription
   - `hinglish`: Sarvam API transcription + translation

3. **Meeting analysis**
   - Professional title generation
   - Concise bullet-style summary
   - Action item extraction (task, owner, deadline)
   - Key decision extraction
   - Open question extraction

4. **Transcript chat (RAG)**
   - Builds embeddings from transcript chunks
   - Stores vectors in local Chroma DB
   - Retrieves relevant context for each question
   - Answers only from transcript context

---

## 3) High-Level Architecture

### Entry Points

- `app.py` → Streamlit user interface and end-to-end pipeline orchestration
- `main.py` → CLI pipeline orchestration and terminal chat loop

### Processing Layers

- `utils/audio_processor.py` → Input normalization (download/convert/chunk)
- `core/transcriber.py` → STT engine routing and transcript generation
- `core/summarizer.py` → Title + summary generation
- `core/extractor.py` → Action items, decisions, unresolved questions
- `core/vector_store.py` → Embedding and vector database operations
- `core/rag_engine.py` → Retrieval-augmented Q&A chain

### Data Artifacts

- Downloaded/converted/chunked WAV files on local disk
- Persistent local vector database in `vector_db/` directory

---

## 4) End-to-End Workflow

### Step 1: Input Acquisition

`process_input(source)` in `utils/audio_processor.py`:

- If source starts with `http://` or `https://`:
  - Uses `yt-dlp` to download best available audio
  - Converts extracted stream to WAV
- Else:
  - Treats source as local path
  - Converts file to mono 16kHz WAV via `pydub`

### Step 2: Audio Chunking

- Splits WAV into 10-minute chunks (`chunk_audio`)
- Returns chunk file paths list

### Step 3: Transcription

`transcribe_all(chunks, language)` in `core/transcriber.py`:

- Chooses engine by language:
  - **English**: Whisper local model
  - **Hinglish**: Sarvam STT-translate API
- For Sarvam:
  - Each chunk is re-sliced into 25-second pieces to satisfy API constraints
  - All piece transcripts are concatenated

### Step 4: Summarization + Structuring

- `generate_title(transcript)` creates short professional meeting title
- `summarize(transcript)` uses map-reduce style summarization:
  - Splits large transcript into text chunks
  - Summarizes each chunk
  - Combines partial summaries into final summary
- `extract_*` functions generate:
  - Action items
  - Key decisions
  - Open questions

### Step 5: Build RAG Chain

`build_rag_chain(transcript)` in `core/rag_engine.py`:

- Splits transcript into smaller chunks
- Embeds chunks with `all-MiniLM-L6-v2`
- Stores vectors in Chroma
- Creates retriever (`k=4`) + Mistral answer chain

### Step 6: Ask Questions

`ask_question(rag_chain, question)`:

- Retrieves most relevant transcript chunks
- Injects them as context in prompt
- Produces concise answer grounded in transcript
- If context is missing, chain is instructed to state that clearly

---

## 5) Streamlit Application Flow (`app.py`)

1. Loads environment variables (`load_dotenv`)
2. Configures page + custom UI theme (CSS)
3. Collects user input:
   - Source path/URL
   - Language
4. On **Analyse**:
   - Runs pipeline stages sequentially
   - Tracks stage states (`active`, `done`, `pending`) for sidebar status display
5. Displays:
   - Session title
   - Summary
   - Full transcript (expandable)
   - Action items / decisions / open questions cards
6. Enables chat:
   - Maintains chat history in `st.session_state`
   - Invokes RAG chain on each question

---

## 6) CLI Application Flow (`main.py`)

1. Prompts user for source and language
2. Runs same pipeline through `run_pipeline()`
3. Prints structured outputs in terminal
4. Starts interactive chat loop:
   - User asks questions
   - RAG chain answers
   - Exit via `exit`, `quit`, or `q`

---

## 7) Module Reference

## `utils/audio_processor.py`

- `download_youtube_audio(url) -> str`
- `convert_to_wav(input_path) -> str`
- `chunk_audio(wav_path, chunk_minutes=10) -> list[str]`
- `process_input(source) -> list[str]`

Responsibilities:
- Input source handling
- WAV standardization
- Chunk generation

## `core/transcriber.py`

- `load_model()`
- `transcribe_chunk_whisper(chunk_path) -> str`
- `_send_to_sarvam(piece_path) -> str`
- `transcribe_chunk_sarvam(chunk_path) -> str`
- `transcribe_chunk(chunk_path, language="english") -> str`
- `transcribe_all(chunks, language="english") -> str`

Responsibilities:
- STT engine selection
- Whisper model lifecycle
- Sarvam API-based transcription path

## `core/summarizer.py`

- `get_llm()`
- `split_transcript(transcript) -> list[str]`
- `summarize(transcript) -> str`
- `generate_title(transcript) -> str`

Responsibilities:
- Mistral-backed summarization and title generation

## `core/extractor.py`

- `get_llm()`
- `build_chain(system_prompt)`
- `extract_action_items(transcript) -> str`
- `extract_key_decisions(transcript) -> str`
- `extract_questions(transcript) -> str`

Responsibilities:
- Prompt-driven structured information extraction

## `core/vector_store.py`

- `get_embeddings()`
- `build_vector_store(transcript) -> Chroma`
- `load_vector_store() -> Chroma`
- `get_retriever(vector_store, k=4)`

Responsibilities:
- Embedding model setup
- Vector index creation/loading
- Retriever creation

## `core/rag_engine.py`

- `get_llm()`
- `format_docs(docs) -> str`
- `build_rag_chain(transcript)`
- `load_rag_chain()`
- `ask_question(rag_chain, question) -> str`

Responsibilities:
- RAG prompt + retrieval pipeline assembly
- Transcript-grounded answer generation

---

## 8) Dependencies and External Services

Key dependencies are listed in `Requirements.txt`:

- **Media handling**: `yt-dlp`, `pydub`, `ffmpeg-python`
- **Transcription**: `openai-whisper`, `torch`, `torchaudio`
- **LLM orchestration**: `langchain`, `langchain-core`, `langchain-mistralai`
- **Vector DB / Embeddings**: `chromadb`, `sentence-transformers`, `langchain-huggingface`
- **UI**: `streamlit`
- **Utilities**: `python-dotenv`, `requests`

External services:

- **Mistral API** for generation tasks
- **Sarvam API** for Hinglish transcription path

---

## 9) Environment Configuration

Create a `.env` file with required keys:

- `MISTRAL_API_KEY` (required for summary/title/extraction/chat)
- `SARVAM_API_KEY` (required for Hinglish mode)

Optional:

- `WHISPER_MODEL` (default: `small`)
- `SARVAM_STT_MODEL` (default: `saaras:v2.5`)

---

## 10) Running the Project

Install dependencies:

```bash
pip install -r Requirements.txt
```

Run Streamlit app:

```bash
streamlit run app.py
```

Run CLI app:

```bash
python main.py
```

---

## 11) Testing and Validation

- Repository includes `test.py` as a manual pipeline script/demo runner.
- No formal automated test suite is currently configured.
- Functional verification is done by executing Streamlit or CLI pipeline on sample inputs.

---

## 12) Known Behavior Notes

- Audio chunk files are generated locally during processing.
- Vector store persists on disk (`vector_db`), allowing later loading.
- RAG answers are intentionally constrained to transcript context.
- Sarvam path handles API max-duration constraints by sub-chunking to 25 seconds.

---

## 13) Typical User Journey

1. User provides a meeting source (YouTube URL/local media file)
2. App transcribes speech to text
3. App generates title and summary
4. App extracts tasks, decisions, and unresolved points
5. User asks follow-up questions in chat
6. App answers using retrieval from the same meeting transcript

---

## 14) Future Improvement Opportunities

- Add automated unit/integration tests
- Add speaker diarization and speaker-attributed summaries
- Improve robust cleanup of temporary audio chunks
- Add multi-meeting indexing and search
- Add downloadable report exports from Streamlit UI
