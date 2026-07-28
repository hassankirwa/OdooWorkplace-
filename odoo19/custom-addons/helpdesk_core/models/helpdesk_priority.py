"""Impact / urgency → vendor priority mapping.

Vendor priority values: 0=Low (P4), 1=Medium (P3), 2=High (P2), 3=Urgent (P1).
"""

IMPACT_SELECTION = [
    ("one_user", "One user"),
    ("several_users", "Several users"),
    ("one_branch", "One branch"),
    ("several_branches", "Several branches"),
    ("entire_business", "Entire business"),
    ("safety_security", "Safety or security risk"),
]

URGENCY_SELECTION = [
    ("normal", "Normal"),
    ("high", "High"),
    ("immediate", "Immediate"),
]

# (impact, urgency) -> vendor priority code
_PRIORITY_MATRIX = {
    ("one_user", "normal"): "0",
    ("one_user", "high"): "1",
    ("one_user", "immediate"): "2",
    ("several_users", "normal"): "1",
    ("several_users", "high"): "1",
    ("several_users", "immediate"): "2",
    ("one_branch", "normal"): "2",
    ("one_branch", "high"): "2",
    ("one_branch", "immediate"): "3",
    ("several_branches", "normal"): "2",
    ("several_branches", "high"): "3",
    ("several_branches", "immediate"): "3",
    ("entire_business", "normal"): "3",
    ("entire_business", "high"): "3",
    ("entire_business", "immediate"): "3",
    ("safety_security", "normal"): "3",
    ("safety_security", "high"): "3",
    ("safety_security", "immediate"): "3",
}

PRIORITY_LABELS = {
    "0": "P4 Low",
    "1": "P3 Medium",
    "2": "P2 High",
    "3": "P1 Critical",
}


def compute_priority(impact, urgency):
    """Return vendor priority selection value from impact and urgency."""
    if not impact or not urgency:
        return "1"
    return _PRIORITY_MATRIX.get((impact, urgency), "1")
