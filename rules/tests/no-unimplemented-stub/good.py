def export_items(items):
    if not items:
        raise ValueError("Items cannot be empty")
    return list(items)
