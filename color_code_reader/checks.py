"""Check IDs, severities, and the finding record."""
from dataclasses import dataclass
from typing import Optional

# id -> (severity, short reason used in the spoken failure sentence)
CHECKS = {
    "ENC001": ("error", "the text is too long"),
    "DEC001": ("error", "the file is not a readable image"),
    "DEC002": ("error", "the start marker was not found"),
    "DEC003": ("error", "the patch layout is not valid"),
    "DEC004": ("error", "the white reference is too dark"),
    "DEC005": ("error", "the length does not fit the strip"),
    "DEC006": ("error", "the checksum does not match"),
    "DEC007": ("error", "the text is not valid UTF-8"),
    "DEC010": ("warning", "a patch has low confidence"),
    "DEC011": ("warning", "the light is strongly uneven"),
}

# Order used to pick the one reason for the spoken sentence.
SPEAK_ORDER = ["DEC001", "DEC002", "DEC003", "DEC005", "DEC004", "DEC006", "DEC007"]


@dataclass
class Finding:
    id: str
    severity: str
    message: str
    patch: Optional[int] = None

    def as_dict(self):
        return {"id": self.id, "severity": self.severity,
                "message": self.message, "patch": self.patch}

    def line(self):
        return f"{self.id} {self.severity}: {self.message}"


def make(check_id, message, patch=None):
    return Finding(check_id, CHECKS[check_id][0], message, patch)


class CheckError(Exception):
    """Raised when one check stops the work. Holds the finding."""

    def __init__(self, finding):
        super().__init__(finding.message)
        self.finding = finding


def speak_sentence(findings):
    """One plain sentence for the first error finding by SPEAK_ORDER."""
    errors = {f.id for f in findings if f.severity == "error"}
    for check_id in SPEAK_ORDER:
        if check_id in errors:
            return f"Could not read the code: {CHECKS[check_id][1]}."
    return "Could not read the code."
