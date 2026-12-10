
import re


def route_command(username, message, task_actions=None):
    """Return a reply if the message is a dashboard command, otherwise None."""
    if not task_actions:
        return None

    text = message.strip()

    try:
        # Add task
        match = re.match(
            r"^(?:add|new)\s+(?:a\s+)?task\s*[:\-]?\s*(.+)$",
            text,
            re.I
        )
        if match:
            return task_actions["add"](username, match.group(1).strip())

        # Complete task
        match = re.match(
            r"^(?:done\s*[:\-]|(?:complete|finish)(?:ed)?\s+task\s*[:\-]?)\s*(.+)$",
            text,
            re.I
        )
        if match:
            return task_actions["complete"](username, match.group(1).strip())

        # Show tasks
        if re.match(
            r"^(?:show|list|what are|what's|whats)?\s*(?:me\s+)?(?:my\s+)?"
            r"(?:today'?s?\s+(?:goals|tasks)|(?:goals|tasks)\s+for\s+today)\s*\??$",
            text,
            re.I
        ):
            return task_actions["show"](username)

    except Exception:
        return "I tried to do that on your dashboard, but something went wrong."

    return None
