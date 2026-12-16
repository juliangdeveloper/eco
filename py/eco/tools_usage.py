import json
from uuid import uuid4
from datetime import datetime, timezone
from .runtime import bridge as ecoBridge, scope
from .registry import schema

COST_FIELDS = ("cost", "cost_usd", "total_cost")
TICKS_SUFFIX = "_usd_ticks"
USD_TICKS = 10 ** 10
TOKEN_FIELDS = ("prompt_tokens", "completion_tokens", "total_tokens", "input_tokens", "output_tokens")
DEFAULT_LIMIT = 20
MAX_LIMIT = 100


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def find_cost(data):
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    sources = (usage, data)
    for source in sources:
        for key in COST_FIELDS:
            if number(source.get(key)):
                return source[key]
    for source in sources:
        for key, value in source.items():
            if isinstance(key, str) and key.endswith(TICKS_SUFFIX) and number(value):
                return value / USD_TICKS
    return None


async def record(config, data):
    try:
        now = datetime.now(timezone.utc)
        current = scope()
        item = {
            "id": "uso:" + uuid4().hex,
            "at": now.isoformat(),
            "ts": int(now.timestamp() * 1000),
            "session": current.get("session", ""),
            "subagente": current.get("job", ""),
            "provider": config.get("provider") or "openrouter",
            "model": data.get("model") or config.get("model") or "",
        }
        if data.get("id"):
            item["response_id"] = data["id"]
        if isinstance(data.get("usage"), dict):
            item["usage"] = data["usage"]
        cost = find_cost(data)
        if cost is not None:
            item["cost"] = cost
        await ecoBridge.saveUsage(json.dumps(item, ensure_ascii=False))
    except Exception:
        pass


def moment(value, end=False):
    text = str(value).strip()
    parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    date_only = len(text) == 10
    if parsed.tzinfo is None:
        from js import Date
        if date_only:
            year, month, day = (int(part) for part in text.split("-"))
            if end:
                return Date.new(year, month - 1, day + 1).getTime() - 1
            return Date.new(year, month - 1, day).getTime()
        return Date.parse(text)
    return parsed.timestamp() * 1000


async def consultar_uso(args):
    rows = json.loads(await ecoBridge.usageRecords())
    session = args.get("session")
    if session is None:
        session = scope().get("session", "")
    try:
        start = moment(args["desde"]) if args.get("desde") else None
        end = moment(args["hasta"], end=True) if args.get("hasta") else None
    except Exception:
        return {"error": "Invalid date; use ISO format, for example 2026-12-16T09:00:00-05:00"}
    limit = args.get("limite", DEFAULT_LIMIT)
    if type(limit) is not int or limit < 0:
        return {"error": "limite must be an integer from 0 to " + str(MAX_LIMIT)}
    limit = min(limit, MAX_LIMIT)
    selected = []
    for row in rows:
        if session != "*" and row.get("session", "") != session:
            continue
        if args.get("subagente") and row.get("subagente", "") != args["subagente"]:
            continue
        if start is not None and row.get("ts", 0) < start:
            continue
        if end is not None and row.get("ts", 0) > end:
            continue
        selected.append(row)
    selected.sort(key=lambda row: row.get("ts", 0))
    tokens = {}
    groups = {}
    cost = 0
    without_cost = 0
    for row in selected:
        key = (row.get("provider", ""), row.get("model", ""))
        group = groups.setdefault(key, {"provider": key[0], "model": key[1], "llamadas": 0, "costo_usd": 0, "sin_costo": 0, "tokens": {}})
        group["llamadas"] += 1
        if number(row.get("cost")):
            cost += row["cost"]
            group["costo_usd"] += row["cost"]
        else:
            without_cost += 1
            group["sin_costo"] += 1
        usage = row.get("usage") if isinstance(row.get("usage"), dict) else {}
        for name in TOKEN_FIELDS:
            if number(usage.get(name)):
                tokens[name] = tokens.get(name, 0) + usage[name]
                group["tokens"][name] = group["tokens"].get(name, 0) + usage[name]
    return {
        "session": session,
        "llamadas": len(selected),
        "costo_usd": cost,
        "sin_costo": without_cost,
        "tokens": tokens,
        "por_modelo": list(groups.values()),
        "registros": selected[-limit:] if limit else [],
    }


def register(registry):
    properties = {
        "session": {"type": "string", "description": "Session id. Omitted: the current session. \"*\": all sessions"},
        "desde": {"type": "string", "description": "Start, ISO date or date-time; without zone it is local time"},
        "hasta": {"type": "string", "description": "End, ISO date or date-time; without zone it is local time. A date alone includes that whole local day"},
        "subagente": {"type": "string", "description": "Only calls of this subagent id"},
        "limite": {"type": "integer", "minimum": 0, "maximum": MAX_LIMIT, "description": "Last records to return, 20 by default; 0 returns only totals"},
    }
    registry.add("consultar_uso", schema("Reads the saved usage of model calls: calls, tokens and cost in USD when the provider reported it, grouped by provider and model, plus the last records. Filter by session, subagent or time range. Calls without a reported cost are counted in sin_costo and are not estimated.", properties), consultar_uso)
