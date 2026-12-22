"""Structured study notes from a YouTube link."""

PLUGIN = {
    "name": "video_study",
    "description": (
        "STUDY NOTES from a YouTube video, in a window: timed key points, mind map, flashcards. Use this "
        "(not watch_video) when the user wants a YouTube video or lecture summarised, revised or turned into "
        "notes. action=summarise (url, empty = they paste it); ask (question about that video); "
        "cards (keep the flashcards); save."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "summarise | ask | cards | save"},
        "url": {"type": "STRING"}, "question": {"type": "STRING"}}, "required": ["action"]},
    "tier": "core",
    "brief": "Summarise a YouTube video into visual revision notes.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    p = parameters or {}
    action = str(p.get("action") or "summarise").lower()
    if player is None or not callable(getattr(player, "video_study", None)):
        return "Video notes need the main window."
    if action == "ask":
        player.video_study("ask", str(p.get("question") or ""))
        return "Looking at the video again. Say one short sentence; the answer will follow."
    if action in ("cards", "save"):
        player.video_study(action, "")
        return "Done."
    url = str(p.get("url") or "")
    player.video_study("start", url)
    if not url:
        return "The video notes window is open. Ask them to paste the YouTube link into it."
    return "Watching it in the background. Say one short sentence; you'll be told when the notes are ready."
