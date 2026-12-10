import re


def route_command(username, message, task_actions=None):
    """Return a reply if the message is a dashboard command, otherwise None."""
    if not task_actions:
        return None

    text = message.strip()

    try:
        # Complete a study-plan day
        match = re.match(
            r"^(?:mark|complete|finish)\s+(?:study\s+)?day\s+(\d+)(?:\s+as\s+completed)?[.!]?$",
            text,
            re.I
        )
        if match:
            return task_actions["complete_study_day"](
                username, int(match.group(1))
            )

        # Complete a study-plan topic
        # (the (?!task\b) check keeps "mark task X as completed" out of this rule)
        match = re.match(
            r"^(?:mark|complete|finish)\s+(?:topic\s+)?(?!task\b)(.+?)\s+as\s+completed[.!]?$",
            text,
            re.I
        )
        if match:
            return task_actions["complete_study_topic"](
                username, match.group(1).strip()
            )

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

        # Delete task
        match = re.match(
            r"^(?:delete|remove)\s+(?:a\s+)?task\s*[:\-]?\s*(.+)$",
            text,
            re.I
        )
        if match:
            return task_actions["delete"](username, match.group(1).strip())

        # Show XP and level progress
        if re.match(
            r"^(?:(?:show|check)\s+)?(?:my\s+)?(?:xp|experience points|level|progress)\??$"
            r"|^(?:how much\s+xp\s+do\s+i\s+have|what(?:'s| is)\s+my\s+(?:current\s+)?(?:xp|level|progress))\??$",
            text,
            re.I
        ):
            return task_actions["progress"](username)

        # Show productivity summary
        if re.match(
            r"^(?:show|check|summarize)\s+(?:my\s+)?productivity(?:\s+summary)?\??$"
            r"|^how productive am i\??$",
            text,
            re.I
        ):
            return task_actions["productivity"](username)
        
        # Show study-plan progress
        if re.match(
            r"^(?:show|check|view)\s+(?:my\s+)?study\s+progress\??$",
            text,
            re.I
        ):
            return task_actions["study_progress"](username)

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