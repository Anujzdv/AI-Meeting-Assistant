import logging
import tempfile
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from utils.sample_meeting import SAMPLE_ANSWERS, SAMPLE_MEETING, answer_sample_question
from utils.workflow import STAGES

load_dotenv()
logger = logging.getLogger(__name__)

st.set_page_config(page_title="Meeting Assistant", layout="wide")
css = Path(__file__).with_name("assets").joinpath("workspace.css").read_text()
st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
st.markdown(
    '<div class="workspace-brand"><span class="brand-mark" aria-hidden="true">≋</span>'
    'Meeting Assistant</div>',
    unsafe_allow_html=True,
)

st.session_state.setdefault("result", None)
st.session_state.setdefault("chat_history", [])
st.session_state.setdefault("sample", False)
result = st.session_state.result


def panel_heading(title, caption):
    st.markdown(
        f'<h2 class="panel-title">{title}</h2><p class="panel-caption">{caption}</p>',
        unsafe_allow_html=True,
    )


def render_workflow(slot, active, *, demo=False, failed=False):
    rows = []
    for index, (icon, title, detail) in enumerate(STAGES):
        if index < active:
            state = "Simulated" if demo else "Done"
        elif index == active:
            state = "Stopped" if failed else "Previewing" if demo else "Running"
        else:
            state = "Queued"
        intensity = "current" if index == active else "complete" if index < active else ""
        rows.append(
            f'<li class="workflow-row {intensity}">'
            f'<span class="workflow-icon" aria-hidden="true" data-icon="{icon}"></span>'
            f'<div><strong>{title}</strong><small>{detail}</small></div>'
            f'<span class="workflow-state">{state}</span></li>'
        )
    slot.markdown(f'<ol class="workflow-list">{"".join(rows)}</ol>', unsafe_allow_html=True)


def play_demo(slot):
    events = (
        ("release-review.wav", "Mono PCM · 16 kHz"),
        ("Normalized audio", SAMPLE_MEETING["transcript"].splitlines()[0]),
        ("Meeting transcript", SAMPLE_MEETING["key_decisions"].lstrip("- ")),
        ("Transcript chunks", "Vector index ready for transcript search"),
    )
    with slot.container():
        st.caption("SIMULATED EXECUTION")
        steps = st.empty()
        progress = st.progress(0)
        artifact = st.empty()
        for index, (source, output) in enumerate(events):
            render_workflow(steps, index, demo=True)
            artifact.code(f"INPUT   {source}"+chr(10)+f"TASK    {STAGES[index][1]}",
                          language=None)
            time.sleep(.48)
            artifact.code(f"INPUT   {source}"+chr(10)+f"OUTPUT  {output}", language=None)
            progress.progress((index + 1) / len(events))
            time.sleep(.65)
        render_workflow(steps, len(events), demo=True)


def provider_error_message(error, fallback):
    response = getattr(error, "response", None)
    if getattr(response, "status_code", None) == 402:
        return "An AI provider returned Payment Required. Check the billing or credits for your API account."
    return fallback


def recording_controls():
    method = st.radio(
        "Recording source", ["Upload file", "YouTube link"],
        horizontal=True, label_visibility="collapsed",
    )
    uploaded_file = None
    source = ""
    if method == "Upload file":
        uploaded_file = st.file_uploader(
            "Meeting recording", label_visibility="collapsed",
            type=["mp3", "wav", "m4a", "mp4", "mov", "webm", "ogg", "flac"],
        )
    else:
        source = st.text_input("YouTube URL", placeholder="https://www.youtube.com/watch?v=…").strip()
    language = st.selectbox("Spoken language", ["English", "Hinglish"]).lower()
    run = st.button("Analyse meeting", type="primary", disabled=not (source or uploaded_file))
    return run, source, uploaded_file, language


if result is None:
    st.markdown(
        '<div class="workspace-hero"><h1>Meeting intelligence<span class="hero-dot">.</span></h1>'
        '<p>Get the decisions, next steps, and answers from your meeting recording.</p></div>',
        unsafe_allow_html=True,
    )
    with st.container(key="launch_grid"):
        with st.container(key="intake"):
            panel_heading("Add a recording", "Upload audio or video, or use a YouTube link.")
            run_btn, source, uploaded_file, language = recording_controls()
        with st.container(key="preview"):
            st.badge("Interactive demo", icon=":material/science:", color="violet")
            panel_heading("Explore a sample meeting", "Follow a simulated run, then ask about a fictional release meeting.")
            st.markdown("**Release readiness**")
            st.caption("Explore the pilot decision, owners, and deadlines.")
            launch = st.button("Open sample meeting", icon=":material/play_arrow:", type="primary")
    with st.container(key="pipeline_card"):
        panel_heading("Execution trace", "Follow each stage of the demo pipeline.")
        trace = st.empty()
        if not launch:
            render_workflow(trace, -1, demo=True)
        else:
            play_demo(trace)
            st.session_state.result = SAMPLE_MEETING
            st.session_state.sample = True
            st.session_state.chat_history = []
            st.rerun()
else:
    st.title(result["title"])
    sample = st.session_state.sample
    if sample:
        st.badge("Demo · no API calls", icon=":material/science:", color="violet")
        st.caption("Fictional transcript. Chat replies come from the sample facts.")
    with st.expander("Analysis workflow", icon=":material/account_tree:"):
        trace = st.empty()
        if sample and st.button("Replay execution", icon=":material/replay:"):
            play_demo(trace)
        else:
            render_workflow(trace, len(STAGES), demo=sample)
        st.caption("RAG chat retrieves relevant transcript chunks and uses them to answer your question."
                   if not sample else "In a live run, RAG retrieves relevant transcript chunks before generating an answer.")
    with st.expander("Add another recording"):
        run_btn, source, uploaded_file, language = recording_controls()
    if st.button("Back to start", icon=":material/arrow_back:"):
        st.session_state.result = None
        st.session_state.sample = False
        st.session_state.chat_history = []
        st.rerun()

if run_btn:
    progress = st.status("Analysing recording", expanded=True)
    with progress:
        live_steps = st.empty()
    active_stage = -1

    def show_live_stage(stage):
        global active_stage
        active_stage = stage
        render_workflow(live_steps, stage)
    try:
        from core.pipeline import run_pipeline
        from utils.audio_processor import youtube_video_url

        with tempfile.TemporaryDirectory(prefix="meeting-upload-") as scratch:
            if uploaded_file is not None:
                suffix = Path(uploaded_file.name).suffix
                path = Path(scratch) / f"upload{suffix}"
                path.write_bytes(uploaded_file.getbuffer())
                source = str(path)
            else:
                source = youtube_video_url(source)
            updated_result = run_pipeline(source, language, show_live_stage)
        st.session_state.result = updated_result
        st.session_state.sample = False
        st.session_state.chat_history = []
        st.rerun()
    except ValueError as error:
        if active_stage >= 0:
            render_workflow(live_steps, active_stage, failed=True)
        progress.update(label="Analysis could not finish", state="error")
        st.error(str(error))
    except Exception as error:
        logger.error("Meeting analysis failed (%s)", type(error).__name__)
        if active_stage >= 0:
            render_workflow(live_steps, active_stage, failed=True)
        progress.update(label="Analysis could not finish", state="error")
        st.error(provider_error_message(error, "Check the recording and app configuration, then try again."))

if result:
    with st.container(key="meeting_grid"):
        with st.container(key="notes"):
            panel_heading("Meeting notes", "Review the summary and follow-ups.")
            summary, transcript = st.tabs(["Summary", "Transcript"])
            with summary:
                st.markdown(result["summary"])
                for label, key in [
                    ("Action items", "action_items"),
                    ("Decisions", "key_decisions"),
                    ("Open questions", "open_questions"),
                ]:
                    with st.expander(label, expanded=key == "action_items"):
                        st.markdown(result[key])
            with transcript:
                st.text(result["transcript"])

        with st.container(key="chat"):
            panel_heading("Ask this meeting", "Find an answer in the transcript.")
            if not st.session_state.sample:
                st.badge("Transcript retrieval", icon=":material/search:", color="blue")
            history = st.session_state.chat_history
            sample = st.session_state.sample
            suggested = None
            if not history or sample:
                for prompt in SAMPLE_ANSWERS:
                    if st.button(prompt, icon=":material/arrow_outward:"):
                        suggested = prompt
            if history and st.button("Clear chat"):
                history.clear()
                st.rerun()

            messages = st.container(height=285, border=False)
            with messages:
                if not history and not suggested:
                    st.caption("Choose a question to get started." if sample
                               else "Ask about a decision, deadline, or follow-up.")
                for message in history:
                    with st.chat_message(message["role"]):
                        st.markdown(message["content"])

            question = st.chat_input("Ask about this meeting") or suggested
            if question and question.strip():
                question = question.strip()
                with messages, st.chat_message("user"):
                    st.markdown(question)
                with messages, st.chat_message("assistant"):
                    try:
                        if sample:
                            answer = answer_sample_question(question)
                        else:
                            from core.rag_engine import ask_question

                            with st.spinner("Looking through the transcript…"):
                                answer = ask_question(result["rag_chain"], question)
                        st.markdown(answer)
                        history.extend([
                            {"role": "user", "content": question},
                            {"role": "assistant", "content": answer},
                        ])
                    except Exception as error:
                        logger.error("Transcript chat failed (%s)", type(error).__name__)
                        st.error(provider_error_message(error, "Couldn’t answer that question. Try sending it again."))
