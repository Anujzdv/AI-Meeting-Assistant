"""A fictional meeting for previewing the workspace without credentials."""

SAMPLE_MEETING = {
    "title": "Release readiness",
    "summary": "The team agreed to roll out the dashboard to a pilot group on Thursday. "
    "A broader release depends on monitoring and pilot feedback.",
    "action_items": "- **Maya:** Confirm the pilot list by Wednesday.\n"
    "- **Jon:** Finish monitoring alerts before Thursday’s rollout.",
    "key_decisions": "- Start with a pilot group on Thursday.",
    "open_questions": "- When should the wider rollout start?",
    "transcript": "Maya: Let’s release to the pilot group on Thursday. I’ll confirm "
    "the pilot list by Wednesday.\n\nJon: I’ll finish the monitoring alerts "
    "before the rollout. We can set the wider release date after reviewing the pilot feedback.",
}

SAMPLE_ANSWERS = {
    "What did we decide?": "The team agreed to release the dashboard to a pilot group on Thursday. "
    "The wider release date is still open.",
    "Who owns the next steps?": SAMPLE_MEETING["action_items"],
}


def answer_sample_question(question: str) -> str:
    """Answer common questions using facts in the fictional transcript."""
    normalized = question.casefold()
    if any(word in normalized for word in ("owner", "owns", "action", "next step", "maya", "jon")):
        return SAMPLE_MEETING["action_items"]
    if "wider" in normalized or "broader" in normalized:
        return "The team will set the wider release date after reviewing pilot feedback."
    if any(word in normalized for word in ("decid", "decision", "pilot", "thursday", "rollout", "release")):
        return SAMPLE_ANSWERS["What did we decide?"]
    return "I couldn’t find an answer in the sample transcript. Try asking about the pilot or who owns the next steps."
