"""Conservative requirement signals; never promote heuristics to evidence records."""
import re

RULES = {
    "network": r"\b(?:https?://|curl\b|wget\b|network access|internet access)",
    "credentials": r"\b(?:api[ _-]?key|access token|oauth|credentials|authentication)\b",
    "account": r"\b(?:sign[ -]?up|create an account|workspace account|log[ -]?in)\b",
    "cost": r"\b(?:paid|billing|subscription|metered|credits|pricing)\b",
    "mcp": r"\b(?:MCP|Model Context Protocol)\b",
    "runtime": r"\b(?:python[23]?|node(?:\.js)?|npm|bash|powershell|docker|git)\b",
    "data_transfer": r"\b(?:upload|telemetry|send data|external service|transmit)\b",
    "write_permission": r"\b(?:delete|overwrite|git commit|git push|write access|sudo)\b",
}
PATTERNS = {name: re.compile(pattern, re.I) for name, pattern in RULES.items()}


def requirement_signals(text, *, source_path, source_blob):
    """Return locations only; necessity and meaning require contextual review."""
    signals = []
    for line_number, line in enumerate(text.splitlines(), 1):
        for capability, pattern in PATTERNS.items():
            if pattern.search(line):
                signals.append({"capability_hint": capability,
                                "source_path": source_path,
                                "source_blob": source_blob,
                                "line": line_number,
                                "necessity": "unknown"})
    return {"status": "human_review_required", "signals": signals,
            "absence_of_signals_proves_no_requirements": False}
