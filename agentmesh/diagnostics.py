"""Structured operational logs without request bodies or credentials."""
import json
import logging
from datetime import datetime, timezone


def log_event(kind, **fields):
    logging.getLogger("agentmesh.operations").info(json.dumps(
        {"timestamp": datetime.now(timezone.utc).isoformat(), "event": kind, **fields},
        sort_keys=True))
