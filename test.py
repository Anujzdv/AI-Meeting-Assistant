"""Offline regression coverage. Run with python -m unittest -v test."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from langchain_core.embeddings import DeterministicFakeEmbedding
from langchain_core.runnables import RunnableLambda
from pydub import AudioSegment
from streamlit.testing.v1 import AppTest

from core import extractor, rag_engine, summarizer, transcriber, vector_store
from core.pipeline import run_pipeline
from utils.audio_processor import chunk_audio, download_youtube_audio, process_input, youtube_video_url


class MeetingTests(unittest.TestCase):
    def test_sample_accepts_typed_input_and_can_clear_history(self):
        app = AppTest.from_file("app.py").run()
        with patch("time.sleep"):
            next(button for button in app.button if button.label == "Open sample meeting").click().run()
        app.chat_input[0].set_value("When is the pilot?").run()
        self.assertFalse(app.exception)
        self.assertEqual(len(app.chat_message), 2)
        self.assertIn("Thursday", app.chat_message[1].markdown[0].value)
        app.chat_input[0].set_value("What was the budget?").run()
        self.assertIn("couldn’t find", app.chat_message[-1].markdown[0].value)
        next(button for button in app.button if button.label == "Clear chat").click().run()
        self.assertEqual(len(app.chat_message), 0)
        next(button for button in app.button if button.label == "Back to start").click().run()
        self.assertFalse(app.chat_input)

    def test_real_meeting_chat_forwards_typed_questions(self):
        app = AppTest.from_file("app.py")
        app.session_state["result"] = {
            "title": "Planning",
            "summary": "Discussed pilot.",
            "transcript": "Pilot starts Thursday.",
            "action_items": "",
            "key_decisions": "",
            "open_questions": "",
            "rag_chain": RunnableLambda(lambda question: f"Transcript answer to {question}"),
        }
        app.run()
        app.chat_input[0].set_value("When does it start?").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.chat_message[-1].markdown[0].value,
                         "Transcript answer to When does it start?")

    def test_youtube_urls_allow_only_one_video(self):
        expected = "https://www.youtube.com/watch?v=abcdefghijk"
        self.assertEqual(youtube_video_url("https://youtu.be/abcdefghijk?t=20"), expected)
        self.assertEqual(youtube_video_url(expected + "&list=playlist"), expected)
        for invalid in ("https://example.com/watch?v=abcdefghijk",
                        "https://www.youtube.com/playlist?list=playlist", "/etc/passwd"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                youtube_video_url(invalid)

    def test_youtube_download_uses_an_isolated_wav_path(self):
        with TemporaryDirectory() as directory, patch("yt_dlp.YoutubeDL") as downloader:
            root = Path(directory)
            path = download_youtube_audio("https://youtu.be/abcdefghijk", root)
            self.assertEqual(path, root / "recording.wav")
            options = downloader.call_args.args[0]
            self.assertTrue(options["noplaylist"])
            self.assertEqual(options["postprocessors"][0]["preferredcodec"], "wav")
            downloader.return_value.__enter__.return_value.download.assert_called_once_with(
                ["https://www.youtube.com/watch?v=abcdefghijk"]
            )

    def test_audio_conversion_and_chunking(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "input.wav"
            AudioSegment.silent(61_000).export(source, format="wav").close()
            chunks = process_input(str(source), root)
            self.assertEqual(len(chunks), 1)
            with open(chunks[0], "rb") as recording:
                audio = AudioSegment.from_wav(recording)
            self.assertEqual((audio.channels, audio.frame_rate), (1, 16000))
            self.assertEqual(len(chunk_audio(root / "normalized.wav", chunk_minutes=1)), 2)

    def test_sarvam_slices_audio_and_removes_pieces(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "input.wav"
            AudioSegment.silent(51_000).export(path, format="wav").close()
            response = Mock()
            response.json.return_value = {"transcript": "Hello"}
            with patch.object(transcriber, "get_secret", return_value="test-key"), patch.object(
                transcriber.requests, "post", return_value=response,
            ) as post:
                self.assertEqual(transcriber.transcribe_all([str(path)], "hinglish"), "Hello Hello Hello")
            self.assertEqual(post.call_count, 3)
            self.assertEqual(post.call_args.kwargs["data"]["mode"], "translate")
            self.assertEqual(list(Path(directory).iterdir()), [path])

    def test_whisper_routing(self):
        model = Mock()
        model.transcribe.return_value = {"text": " Hello "}
        with patch.object(transcriber, "load_model", return_value=model):
            self.assertEqual(transcriber.transcribe_all(["audio.wav"], "english"), "Hello")
        model.transcribe.assert_called_once_with("audio.wav", task="transcribe")

    def test_notes_extraction_and_retrieval(self):
        llm = RunnableLambda(lambda prompt: prompt.to_string())
        with patch.object(summarizer, "get_llm", return_value=llm), patch.object(
            extractor, "get_llm", return_value=llm,
        ), patch.object(rag_engine, "get_llm", return_value=llm), patch.object(
            vector_store, "get_embeddings", return_value=DeterministicFakeEmbedding(size=8),
        ):
            for feature in (summarizer.summarize, summarizer.generate_title,
                            extractor.extract_action_items, extractor.extract_key_decisions,
                            extractor.extract_questions):
                with self.subTest(feature=feature.__name__):
                    self.assertIn("Thursday pilot", feature("Thursday pilot"))
            first = rag_engine.build_rag_chain("Thursday pilot")
            second = rag_engine.build_rag_chain("Monday budget discussion")
            response = rag_engine.ask_question(first, "When is the pilot?")
            self.assertIn("Thursday pilot", response)
            self.assertIn("When is the pilot?", response)
            self.assertNotIn("Monday budget discussion", response)
            self.assertIn("Monday budget discussion", rag_engine.ask_question(second, "What happened?"))

    def test_full_pipeline_with_recording_and_mock_providers(self):
        llm = RunnableLambda(lambda prompt: "Provider response")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "input.wav"
            AudioSegment.silent(1000).export(path, format="wav").close()
            with patch.dict(os.environ, {"MISTRAL_API_KEY": "test-key"}), patch.object(
                summarizer, "get_llm", return_value=llm,
            ), patch.object(extractor, "get_llm", return_value=llm), patch.object(
                rag_engine, "get_llm", return_value=llm,
            ), patch.object(vector_store, "get_embeddings", return_value=DeterministicFakeEmbedding(size=8)), patch.object(
                transcriber, "transcribe_chunk_whisper", return_value="Thursday pilot",
            ) as speech:
                result = run_pipeline(str(path))
            self.assertEqual(result["transcript"], "Thursday pilot")
            for field in ("title", "summary", "action_items", "key_decisions", "open_questions"):
                self.assertEqual(result[field], "Provider response")
            self.assertFalse(Path(speech.call_args.args[0]).exists())
            self.assertEqual(rag_engine.ask_question(result["rag_chain"], "When is it?"), "Provider response")

    def test_missing_keys_and_empty_chat_fail_cleanly(self):
        with patch("core.pipeline.get_secret", return_value=""):
            with self.assertRaisesRegex(ValueError, "MISTRAL_API_KEY"):
                run_pipeline("meeting.wav")
        with patch("core.pipeline.get_secret", side_effect=lambda name: name == "MISTRAL_API_KEY"):
            with self.assertRaisesRegex(ValueError, "SARVAM_API_KEY"):
                run_pipeline("meeting.wav", "hinglish")
        with self.assertRaisesRegex(ValueError, "Enter a question"):
            rag_engine.ask_question(Mock(), " ")


if __name__ == "__main__":
    unittest.main()
