"""Phase 7: text layer. Turn the unstructured advisory prose into a structured signal.

Uses a pretrained zero-shot classifier (see config.text) to tag each advisory's
emphasized risk factors (crime, terrorism, kidnapping, civil unrest, health, natural
hazard). Prompt engineering and prompt tuning of the hypothesis template live here:
iterate the candidate-label phrasing and check tagging stability. The tags are then
compared against the numeric risk profile, since a mismatch (text stresses terrorism
while the data is dominated by road deaths) is a core finding.

This zero-shot classifier is the only neural component in the project.
"""
from __future__ import annotations

# TODO (Phase 7)


def tag_risk_factors(texts, labels=None, template="This travel advisory is about {}."):
    """Zero-shot multi-label risk-factor tags per advisory. `template` is the tunable prompt."""
    raise NotImplementedError
