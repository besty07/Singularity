"""N8 Realtime gateway (prototype): in-process rooms. Messages are {type, ts, data} (PRD 12.4)."""
from __future__ import annotations

import asyncio
import json
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Iterable

from fastapi import WebSocket, WebSocketDisconnect


@dataclass
class Conn:
    ws: WebSocket
    rooms: set[str]
    loop: asyncio.AbstractEventLoop
    queue: "asyncio.Queue[str]" = field(default_factory=asyncio.Queue)


class Hub:
    def __init__(self) -> None:
        self.conns: dict[int, Conn] = {}
        self.events: deque[dict[str, Any]] = deque(maxlen=300)   # admin live event log

    def publish(self, rooms: Iterable[str], type_: str, data: dict[str, Any]) -> None:
        """Thread-safe: callable from sync endpoints and from the event loop."""
        rooms = set(rooms)
        msg = {"type": type_, "ts": time.time(), "data": data}
        self.events.append({"type": type_, "ts": msg["ts"], "rooms": sorted(rooms), "summary": _summary(data)})
        text = json.dumps(msg, default=str)
        for c in list(self.conns.values()):
            if "admin" in c.rooms or (c.rooms & rooms):
                try:
                    c.loop.call_soon_threadsafe(c.queue.put_nowait, text)
                except RuntimeError:  # loop closed
                    pass

    def broadcast(self, type_: str, data: dict[str, Any]) -> None:
        msg = {"type": type_, "ts": time.time(), "data": data}
        self.events.append({"type": type_, "ts": msg["ts"], "rooms": ["*"], "summary": _summary(data)})
        text = json.dumps(msg, default=str)
        for c in list(self.conns.values()):
            try:
                c.loop.call_soon_threadsafe(c.queue.put_nowait, text)
            except RuntimeError:
                pass


def _summary(data: dict[str, Any]) -> str:
    keys = ("case_code", "code", "hospital_id", "status", "name", "trigger", "scenario")
    parts = [f"{k}={data[k]}" for k in keys if k in data and data[k] is not None]
    return " ".join(parts)[:120]


hub = Hub()


def rooms_for(role: str, ident: str) -> set[str]:
    if role == "crew" and ident:
        return {f"case:{ident}"}
    if role == "hospital" and ident:
        return {f"hospital:{ident}"}
    if role == "dispatcher":
        return {"dispatch"}
    if role == "admin":
        return {"admin"}
    return set()


async def ws_endpoint(ws: WebSocket, role: str = "", id: str = "") -> None:  # noqa: A002
    await ws.accept()
    conn = Conn(ws, rooms_for(role, id), asyncio.get_running_loop())
    key = id_of(ws)
    hub.conns[key] = conn
    await ws.send_text(json.dumps({"type": "hello", "ts": time.time(), "data": {"rooms": sorted(conn.rooms)}}))

    async def sender() -> None:
        while True:
            await ws.send_text(await conn.queue.get())

    task = asyncio.create_task(sender())
    try:
        while True:
            await ws.receive_text()      # clients may send pings; content ignored
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        task.cancel()
        hub.conns.pop(key, None)


def id_of(ws: WebSocket) -> int:
    return id(ws)
