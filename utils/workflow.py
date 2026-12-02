"""Stages shared by the demo walkthrough and live analysis."""

STAGES = (
    ("graphic_eq", "Prepare audio", "FFmpeg · Extract audio, normalize to 16 kHz, and split into chunks."),
    ("subtitles", "Transcribe", "Whisper or Sarvam · Convert speech into text."),
    ("summarize", "Generate notes", "Mistral · Write a summary and extract actions, decisions, and open questions."),
    ("database_search", "Index transcript", "Embeddings + Chroma · Index transcript chunks for retrieval."),
)
