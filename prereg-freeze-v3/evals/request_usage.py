"""Keep numeric token counters from isolated client request records."""
import json


def counts(raw, client):
    if client == "claude":
        cached = raw.get("cache_read_input_tokens", 0)
        written = raw.get("cache_creation_input_tokens", 0)
        total = raw["input_tokens"] + cached + written
    else:
        total = raw["input_tokens"]
        cached = raw.get("cached_input_tokens", 0)
        written = raw.get("cache_write_input_tokens", 0)
    return {"input_tokens": total, "cached_input_tokens": cached,
            "cache_write_input_tokens": written}


def codex_first_request(home):
    sessions = list((home / "sessions").rglob("rollout-*.jsonl"))
    if len(sessions) != 1:
        return []
    requests, previous = [], None
    with sessions[0].open() as lines:
        for line in lines:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            payload = event.get("payload") or {}
            if event.get("type") != "event_msg" or payload.get("type") != "token_count":
                continue
            info = payload.get("info") or {}
            total, last = info.get("total_token_usage"), info.get("last_token_usage")
            if not total or not last or not last.get("input_tokens") or total == previous:
                continue
            requests.append(counts(last, "codex"))
            previous = total
    # The JSONL turn total is reconciled separately. Repeated rate-limit
    # notifications can include the previous token_count event.
    return requests


def claude_first_request(jsonl):
    requests = {}
    for line in jsonl.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get("type") == "assistant":
            message = event.get("message") or {}
            usage = message.get("usage") or {}
            if message.get("id") and "input_tokens" in usage:
                requests[message["id"]] = counts(usage, "claude")
    return list(requests.values())


def fresh_after_first(usage, requests):
    if not requests or "input_tokens" not in usage:
        return None
    total = counts(usage, "codex")
    if any(sum(request[key] for request in requests) != value for key, value in total.items()):
        return None
    return sum(request["input_tokens"] - request["cached_input_tokens"] for request in requests[1:])
