"""Lightweight rule-based CCPA violation detector.

Provides instant, deterministic matches for common violation patterns
before falling back to the LLM.  This improves accuracy and speed for
clear-cut cases.
"""

import re

# ---------------------------------------------------------------------------
# Pattern → Section mapping
# Each tuple: (compiled regex, list of violated section IDs)
# ---------------------------------------------------------------------------
_RULES: list[tuple[re.Pattern, list[str]]] = [
    # Selling personal data without consent / notification
    (
        re.compile(
            r"sell.{0,30}(personal|consumer|user|customer)?.{0,30}(data|info|information)"
            r"|sell.{0,30}(browsing|search|location).{0,20}(history|data)"
            r"|monetiz.{0,30}(personal|user|consumer)?.{0,20}(data|info)",
            re.IGNORECASE,
        ),
        ["Section 1798.100", "Section 1798.120", "Section 1798.135"],
    ),
    # Ignoring / refusing deletion requests
    (
        re.compile(
            r"(ignor|refus|reject|deny|deni).{0,30}delet(e|ion)"
            r"|never.{0,20}delet"
            r"|retain.{0,30}(forever|indefinitely)",
            re.IGNORECASE,
        ),
        ["Section 1798.105"],
    ),
    # Denying opt-out rights
    (
        re.compile(
            r"(deny|deni|refus|ignor|block|prevent).{0,30}opt.{0,5}out"
            r"|no.{0,10}opt.{0,5}out"
            r"|cannot.{0,10}opt.{0,5}out",
            re.IGNORECASE,
        ),
        ["Section 1798.120", "Section 1798.135"],
    ),
    # Price discrimination for exercising rights
    (
        re.compile(
            r"(different|higher|more|extra|increas).{0,30}pric.{0,30}(opt.?out|exercis|rights)"
            r"|charg.{0,30}(more|extra|penalt).{0,30}(opt.?out|privacy)"
            r"|discriminat.{0,30}(pric|charg|fee)",
            re.IGNORECASE,
        ),
        ["Section 1798.125"],
    ),
    # Sharing data with third parties without disclosure
    (
        re.compile(
            r"shar.{0,30}(third.?part|vendor|partner|advertis).{0,30}without"
            r"|send.{0,30}(data|info).{0,20}(third.?part|vendor)"
            r"|without.{0,30}(disclos|inform|notif|consent).{0,30}(shar|third)",
            re.IGNORECASE,
        ),
        ["Section 1798.100", "Section 1798.115"],
    ),
    # No privacy notice / policy
    (
        re.compile(
            r"(no|without|lack).{0,20}privacy.{0,10}(notice|policy|disclos)"
            r"|fail.{0,20}(provid|publish|post).{0,20}privacy",
            re.IGNORECASE,
        ),
        ["Section 1798.100", "Section 1798.130"],
    ),
    # Collecting data on minors without parental consent
    (
        re.compile(
            r"(minor|child|children|under.{0,5}(13|16)).{0,30}(without|no).{0,20}(consent|permission|parental)"
            r"|collect.{0,30}(child|minor).{0,30}(data|info)",
            re.IGNORECASE,
        ),
        ["Section 1798.120"],
    ),
    # Not responding to access / knowledge requests
    (
        re.compile(
            r"(ignor|refus|deny|deni|fail).{0,30}(access|know|disclos).{0,20}request"
            r"|not.{0,20}(respond|reply|answer).{0,30}(request|inquir)",
            re.IGNORECASE,
        ),
        ["Section 1798.100", "Section 1798.110"],
    ),
]


def check_rules(prompt: str, valid_sections: set[str]) -> dict | None:
    """Try to match *prompt* against known violation patterns.

    Parameters
    ----------
    prompt : str
        Business practice description.
    valid_sections : set[str]
        Master set of valid CCPA section keys (for filtering).

    Returns
    -------
    dict | None
        ``{"harmful": True, "articles": [...]}`` if a rule matches,
        ``None`` if no rule matched (caller should fall through to LLM).
    """
    prompt_lower = prompt.lower()
    matched_sections: list[str] = []
    
    negations = ["do not", "don't", "never", "no longer", "not"]

    for pattern, sections in _RULES:
        for match in pattern.finditer(prompt_lower):
            # Look at up to 30 chars before the match
            start_idx = max(0, match.start() - 30)
            preceding_text = prompt_lower[start_idx:match.start()]
            
            # Split by punctuation or conjunctions to avoid cross-clause negation
            # re.split might produce None if the group didn't match, so we filter it
            parts = re.split(r"[.,;?!]|\b(but|and|however)\b", preceding_text)
            clause_text = parts[-1] if parts[-1] else ""
            
            is_negated = any(neg in clause_text for neg in negations)
            
            if not is_negated:
                for s in sections:
                    if s in valid_sections and s not in matched_sections:
                        matched_sections.append(s)

    if matched_sections:
        return {"harmful": True, "articles": matched_sections}

    return None
