def parse_int(raw: str):
    try:
        return int(raw)
    except ValueError:
        pass
    return 0
