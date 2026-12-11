"""Whether CI may merge a pull request by itself once its gates passed (decision 2, #10)."""

ITEM_PREFIX = "item/"


def merge_refusal(mode: str, branch: str) -> str | None:
    """Why CI leaves this pull request alone, or None when it merges it.

    Only item branches merge by themselves: an epic into develop and develop into main are the
    approver's to merge, whatever the mode.
    """
    if mode != "auto":
        return "Merge mode approval: the approver merges."
    if not branch.startswith(ITEM_PREFIX):
        named = branch or "This branch"
        return f"{named} is not an item branch: only item branches merge by themselves."
    return None
