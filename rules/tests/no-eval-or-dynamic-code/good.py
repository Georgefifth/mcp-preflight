import json

def safe_parse(payload: str):
    return json.loads(payload)
