from pathlib import Path
from tempfile import TemporaryDirectory

from utils.config import get_secret


def run_pipeline(source: str, language: str = "english", on_progress=None) -> dict:
    language = language.lower()
    if language not in {"english", "hinglish"}:
        raise ValueError("Select English or Hinglish.")
    if not get_secret("MISTRAL_API_KEY"):
        raise ValueError("Set MISTRAL_API_KEY in the app environment or Streamlit Secrets.")
    if language == "hinglish" and not get_secret("SARVAM_API_KEY"):
        raise ValueError("Set SARVAM_API_KEY to analyse Hinglish recordings.")

    from core.extractor import extract_action_items, extract_key_decisions, extract_questions
    from core.rag_engine import build_rag_chain
    from core.summarizer import generate_title, summarize
    from core.transcriber import transcribe_all
    from utils.audio_processor import process_input

    if on_progress:
        on_progress(0)

    with TemporaryDirectory(prefix="meeting-audio-") as work_dir:
        chunks = process_input(source, Path(work_dir))
        if on_progress:
            on_progress(1)
        transcript = transcribe_all(chunks, language)
    if not transcript.strip():
        raise ValueError("No speech was detected in this recording.")

    if on_progress:
        on_progress(2)
    result = {
        "title": generate_title(transcript),
        "transcript": transcript,
        "summary": summarize(transcript),
        "action_items": extract_action_items(transcript),
        "key_decisions": extract_key_decisions(transcript),
        "open_questions": extract_questions(transcript),
    }
    if on_progress:
        on_progress(3)
    result["rag_chain"] = build_rag_chain(transcript)
    return result
