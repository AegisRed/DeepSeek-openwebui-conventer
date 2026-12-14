"""Convert DeepSeek and ChatGPT conversation exports to Open WebUI's native chat schema.

Standard-library only. No accounts, network requests, or changes to input files.
"""

from __future__ import annotations

from copy import deepcopy
import io
import json
import re
import uuid
import zipfile
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote, urlsplit


MAX_INPUT_BYTES = 128 * 1024 * 1024
NAMESPACE = uuid.UUID("c4d8e030-4957-42bf-aa79-02fa70bc2f92")
ATTACHMENT_TYPES = {"FILE", "IMAGE", "ATTACHMENT", "TOOL_FILE", "PDF"}
CONTENT_TYPES = {"REQUEST", "RESPONSE", "TEXT"}


class ConversionError(ValueError):
    """Input cannot be safely recognized as a supported conversation export."""


@dataclass(slots=True)
class Message:
    source_id: str
    parent_id: str | None
    role: str
    content: str
    thinking: str = ""
    timestamp: int | None = None
    model: str | None = None
    sources: list[tuple[str, str]] = field(default_factory=list)


@dataclass(slots=True)
class Chat:
    source_id: str
    title: str
    created_at: int | None
    updated_at: int | None
    messages: dict[str, Message]
    active_leaf: str | None = None
    warnings: list[str] = field(default_factory=list)

    provider: str = "deepseek"
    default_model: str = "deepseek-chat"
    native_record: dict[str, Any] | None = None

    def leaves(self) -> list[str]:
        parents = {msg.parent_id for msg in self.messages.values() if msg.parent_id}
        return [key for key in self.messages if key not in parents]

    def selected_leaf(self) -> str | None:
        if self.active_leaf in self.messages:
            return self.active_leaf
        leaves = self.leaves()
        if not leaves:
            return None
        # In the official dump there is not always an active-branch pointer.
        # Timestamp and then input ordering provide a predictable fallback.
        return max(enumerate(leaves), key=lambda pair: (self.messages[pair[1]].timestamp or 0, pair[0]))[1]

    def path(self, leaf: str | None = None) -> list[Message]:
        key = leaf if leaf in self.messages else self.selected_leaf()
        result: list[Message] = []
        seen: set[str] = set()
        while key and key in self.messages and key not in seen:
            seen.add(key)
            message = self.messages[key]
            result.append(message)
            key = message.parent_id
        result.reverse()
        return result


def timestamp(value: Any) -> int | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value / 1000 if abs(value) > 100_000_000_000 else value)
    if isinstance(value, str) and value.strip():
        value = value.strip()
        if re.fullmatch(r"\d{10,13}(?:\.\d+)?", value):
            return timestamp(float(value))
        try:
            date = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            return int(date.timestamp())
        except ValueError:
            return None
    return None


def _safe_url(url: Any) -> str | None:
    if not isinstance(url, str) or len(url) > 4096:
        return None
    parts = urlsplit(url.strip())
    if parts.scheme.lower() not in {"http", "https"} or not parts.netloc:
        return None
    return quote(url.strip(), safe="/:#?&=%+@,;~!$'-._")


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        result: list[str] = []
        for part in value:
            if isinstance(part, str):
                result.append(part)
            elif isinstance(part, dict) and isinstance(part.get("text"), str):
                result.append(part["text"])
        return "\n\n".join(result)
    if isinstance(value, dict):
        return _text(value.get("text") or value.get("content"))
    return ""


def _message_from_raw(raw: dict[str, Any], source_id: str, parent_id: str | None,
                      warnings: list[str]) -> Message | None:
    fragments = raw.get("fragments")
    content: list[str] = []
    thinking: list[str] = []
    sources: list[tuple[str, str]] = []
    seen_types: set[str] = set()
    if isinstance(fragments, list):
        for fragment in fragments:
            if not isinstance(fragment, dict):
                continue
            kind = str(fragment.get("type") or "").upper()
            seen_types.add(kind)
            value = _text(fragment.get("content"))
            if kind in CONTENT_TYPES and value:
                content.append(value)
            elif kind == "THINK" and value:
                thinking.append(value)
            elif kind in {"SEARCH", "TOOL_SEARCH"}:
                for entry in fragment.get("results") or []:
                    if not isinstance(entry, dict):
                        continue
                    url = _safe_url(entry.get("url"))
                    if url:
                        title = str(entry.get("title") or url)
                        sources.append((title, url))
            elif kind in ATTACHMENT_TYPES:
                warnings.append("Attachment references were found; binary files cannot be restored from the JSON dump.")
            elif kind not in {"TIP", "TOOL_OPEN", ""} and value:
                warnings.append(f"Unrecognized fragment type {kind} was skipped.")

    role = str(raw.get("role") or raw.get("sender") or raw.get("author") or "").lower()
    if isinstance(raw.get("author"), dict):
        role = str(raw["author"].get("role") or "").lower()
    if role in {"human", "request"}:
        role = "user"
    elif role in {"ai", "bot", "model", "response"}:
        role = "assistant"
    if role not in {"user", "assistant"}:
        role = "user" if "REQUEST" in seen_types else "assistant" if "RESPONSE" in seen_types or "THINK" in seen_types else ""

    if not content and not isinstance(fragments, list):
        fallback = _text(raw.get("content") or raw.get("text"))
        if fallback:
            content.append(fallback)
    if not thinking:
        fallback_thinking = _text(raw.get("reasoning_content") or raw.get("thinking"))
        if fallback_thinking:
            thinking.append(fallback_thinking)
    if not role or (not content and not thinking and not sources):
        return None
    raw_model = raw.get("model") or raw.get("model_slug")
    model = str(raw_model) if isinstance(raw_model, str) and raw_model else None
    return Message(
        source_id=source_id,
        parent_id=parent_id,
        role=role,
        content="\n\n".join(content),
        thinking="\n\n".join(thinking),
        timestamp=timestamp(raw.get("inserted_at") or raw.get("created_at") or raw.get("timestamp") or raw.get("sentAt")),
        model=model,
        sources=sources,
    )


def _normalize_parents(messages: dict[str, Message], parents: dict[str, str | None]) -> None:
    """Reconnect children around empty/root nodes and break malformed cycles."""
    for key, msg in messages.items():
        parent = parents.get(key)
        visited = {key}
        while parent is not None and parent not in messages:
            if parent in visited:
                parent = None
                break
            visited.add(parent)
            parent = parents.get(parent)
        if parent == key:
            parent = None
        # A cycle can also involve only retained messages.
        current = parent
        while current is not None:
            if current in visited:
                parent = None
                break
            visited.add(current)
            current = parents.get(current)
        msg.parent_id = parent


def _parse_mapping(item: dict[str, Any], index: int) -> Chat:
    mapping = item["mapping"]
    messages: dict[str, Message] = {}
    parents: dict[str, str | None] = {}
    warnings: list[str] = []
    for key, node in mapping.items():
        if not isinstance(node, dict):
            continue
        source_id = str(node["id"] if node.get("id") is not None else key)
        parent = node.get("parent") if "parent" in node else node.get("parent_id")
        parents[source_id] = str(parent) if parent is not None else None
        raw = node.get("message")
        if not isinstance(raw, dict):
            continue
        message = _message_from_raw(raw, source_id, parents[source_id], warnings)
        if message:
            messages[source_id] = message
    _normalize_parents(messages, parents)
    active = item.get("current_node") or item.get("current_message_id") or item.get("currentId")
    if isinstance(active, dict):
        active = active.get("id")
    if active is not None:
        active = str(active)
    seen: set[str] = set()
    while active and active not in messages:
        if active in seen:
            active = None
            break
        seen.add(active)
        active = parents.get(active)
    return _make_chat(item, index, messages, active, warnings)


def _parse_flat(item: dict[str, Any], index: int) -> Chat:
    raw_messages = item.get("chat_messages") or item.get("messages")
    if not isinstance(raw_messages, list):
        raise ConversionError("Expected a list of DeepSeek messages.")
    messages: dict[str, Message] = {}
    parents: dict[str, str | None] = {}
    warnings: list[str] = []
    previous_id: str | None = None
    for position, raw in enumerate(raw_messages):
        if not isinstance(raw, dict):
            continue
        raw_id = raw.get("message_id") if raw.get("message_id") is not None else raw.get("id")
        source_id = str(raw_id if raw_id is not None else f"message-{position}")
        if source_id in parents:
            source_id += f"-duplicate-{position}"
            warnings.append("Duplicate message IDs were disambiguated.")
        parent = raw.get("parent_id") if "parent_id" in raw else raw.get("parent")
        parent_id = str(parent) if parent is not None else previous_id
        parents[source_id] = parent_id
        message = _message_from_raw(raw, source_id, parent_id, warnings)
        if message:
            messages[source_id] = message
        previous_id = source_id
    _normalize_parents(messages, parents)
    active = item.get("current_message_id")
    return _make_chat(item, index, messages, str(active) if active else None, warnings)


def _make_chat(item: dict[str, Any], index: int, messages: dict[str, Message],
               active: str | None, warnings: list[str]) -> Chat:
    session = item.get("chat_session") if isinstance(item.get("chat_session"), dict) else {}
    source_id = str(item.get("id") or item.get("conversation_id") or session.get("id") or f"index-{index}")
    title = str(item.get("title") or session.get("title") or f"DeepSeek chat {index + 1}")
    created = timestamp(item.get("inserted_at") or item.get("created_at") or session.get("inserted_at"))
    updated = timestamp(item.get("updated_at") or session.get("updated_at"))
    if created is None:
        created = min((m.timestamp for m in messages.values() if m.timestamp is not None), default=None)
    if updated is None:
        updated = max((m.timestamp for m in messages.values() if m.timestamp is not None), default=None)
    return Chat(source_id, title, created, updated, messages, active, sorted(set(warnings)))


def _is_chatgpt(item: dict[str, Any]) -> bool:
    mapping = item.get("mapping")
    return isinstance(mapping, dict) and any(
        isinstance(node, dict) and isinstance(node.get("message"), dict)
        and isinstance(node["message"].get("author"), dict)
        and isinstance(node["message"].get("content"), dict)
        and ("parts" in node["message"]["content"] or "content_type" in node["message"]["content"])
        for node in mapping.values()
    )


def _parse_chatgpt(item: dict[str, Any], index: int) -> Chat:
    """Import visible messages; reconnect branches around service/hidden nodes."""
    messages: dict[str, Message] = {}
    parents: dict[str, str | None] = {}
    warnings: list[str] = []
    default_model = item.get("default_model_slug") or "chatgpt"
    if not isinstance(default_model, str):
        default_model = "chatgpt"
    for key, node in item["mapping"].items():
        if not isinstance(node, dict):
            continue
        key = str(key)
        parent = node.get("parent")
        parents[key] = str(parent) if parent is not None else None
        raw = node.get("message")
        if not isinstance(raw, dict):
            continue
        author = raw.get("author")
        role = author.get("role") if isinstance(author, dict) else None
        meta = raw.get("metadata")
        meta = meta if isinstance(meta, dict) else {}
        if role not in {"user", "assistant"} or meta.get("is_visually_hidden_from_conversation"):
            continue
        if raw.get("recipient") not in (None, "all") or raw.get("channel") in {"analysis", "commentary"}:
            continue
        content = raw.get("content")
        if not isinstance(content, dict):
            continue
        kind = content.get("content_type")
        if kind in {"thoughts", "reasoning_recap", "code", "execution_output", "tether_browsing_display", "tether_quote"}:
            continue
        if kind not in (None, "text", "multimodal_text"):
            warnings.append("Unsupported ChatGPT content types were skipped.")
            continue
        parts = content.get("parts")
        text = _text(parts) if isinstance(parts, list) else _text(content.get("text"))
        if meta.get("attachments") or (isinstance(parts, list) and any(
            isinstance(part, dict) and not isinstance(part.get("text"), str) for part in parts
        )):
            warnings.append("Attachment references were found; binary files cannot be restored from the JSON dump.")
        if not text.strip():
            continue
        model = meta.get("model_slug") or meta.get("resolved_model_slug") or raw.get("model_slug") or default_model
        messages[key] = Message(
            source_id=key, parent_id=parents[key], role=role, content=text,
            timestamp=timestamp(raw.get("create_time")),
            model=model if isinstance(model, str) else default_model,
        )
    if not messages:
        raise ConversionError("ChatGPT conversation contains no visible text messages.")
    _normalize_parents(messages, parents)
    active = item.get("current_node")
    active = str(active) if active is not None else None
    seen: set[str] = set()
    while active is not None and active not in messages:
        if active in seen:
            active = None
            break
        seen.add(active)
        active = parents.get(active)
    return Chat(
        str(item.get("conversation_id") or item.get("id") or f"chatgpt-index-{index}"),
        str(item.get("title") or f"ChatGPT chat {index + 1}"),
        timestamp(item.get("create_time")),
        timestamp(item.get("update_time")),
        messages, active, sorted(set(warnings)), "chatgpt", default_model,
    )


def _is_openwebui(item: dict[str, Any]) -> bool:
    chat = item.get("chat")
    if not isinstance(chat, dict):
        return False
    history = chat.get("history")
    return (isinstance(history, dict) and isinstance(history.get("messages"), dict)
            or isinstance(chat.get("messages"), list))


def _parse_openwebui(item: dict[str, Any], index: int) -> Chat:
    """Build a preview without altering the native record used for export."""
    raw_chat = item["chat"]
    history = raw_chat.get("history")
    history = history if isinstance(history, dict) else {}
    raw_messages = history.get("messages")
    messages: dict[str, Message] = {}
    parents: dict[str, str | None] = {}
    if isinstance(raw_messages, dict) and raw_messages:
        entries = list(raw_messages.items())
    else:
        flat = raw_chat.get("messages")
        entries = [(str(i), raw) for i, raw in enumerate(flat)] if isinstance(flat, list) else []
    previous = None
    for key, raw in entries:
        if not isinstance(raw, dict):
            continue
        key = str(key if isinstance(raw_messages, dict) and raw_messages else raw.get("id") or key)
        parent = raw.get("parentId", previous if not raw_messages else None)
        parents[key] = str(parent) if parent is not None else None
        role = raw.get("role")
        if role in ("user", "assistant", "system", "tool"):
            model = raw.get("model")
            messages[key] = Message(
                source_id=key, parent_id=parents[key], role=role,
                content=_text(raw.get("content")),
                timestamp=timestamp(raw.get("timestamp")),
                model=model if isinstance(model, str) else None,
            )
        previous = key
    _normalize_parents(messages, parents)
    active = history.get("currentId") or item.get("current_message_id")
    active = str(active) if active is not None else None
    seen: set[str] = set()
    while active is not None and active not in messages:
        if active in seen:
            active = None
            break
        seen.add(active)
        active = parents.get(active)
    return Chat(
        source_id=str(item.get("id") or raw_chat.get("id") or f"openwebui-index-{index}"),
        title=str(item.get("title") or raw_chat.get("title") or f"Open WebUI chat {index + 1}"),
        created_at=timestamp(item.get("created_at") or raw_chat.get("timestamp")),
        updated_at=timestamp(item.get("updated_at")),
        messages=messages,
        active_leaf=active,
        provider="openwebui",
        native_record=item,
    )


def parse_export(data: Any) -> list[Chat]:
    if isinstance(data, dict) and isinstance(data.get("conversation"), dict):
        data = data["conversation"]  # GPT Exporter: preserve raw mapping, not normalized.messages.
    if isinstance(data, dict) and isinstance(data.get("chats"), list):
        data = data["chats"]
    if isinstance(data, dict) and isinstance(data.get("conversations"), list):
        data = data["conversations"]
    elif isinstance(data, dict) and isinstance(data.get("data"), list):
        data = data["data"]
    elif isinstance(data, dict) and isinstance(data.get("data"), dict):
        data = data["data"].get("biz_data", data["data"])
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list) or not data:
        raise ConversionError("Expected a non-empty conversations array.")
    chats: list[Chat] = []
    unsupported = 0
    for index, item in enumerate(data):
        if not isinstance(item, dict):
            unsupported += 1
            continue
        if _is_openwebui(item):
            chats.append(_parse_openwebui(item, index))
        elif isinstance(item.get("mapping"), dict):
            if _is_chatgpt(item):
                chats.append(_parse_chatgpt(item, index))
            else:
                chats.append(_parse_mapping(item, index))
        elif isinstance(item.get("chat_messages") or item.get("messages"), list):
            chats.append(_parse_flat(item, index))
        else:
            unsupported += 1
    if not chats:
        raise ConversionError("No supported DeepSeek, ChatGPT or Open WebUI conversations found.")
    if unsupported:
        for chat in chats:
            chat.warnings.append(f"{unsupported} unrecognized item(s) in the export were ignored.")
    return chats


def load_export_bytes(payload: bytes, filename: str = "conversations.json") -> list[Chat]:
    if len(payload) > MAX_INPUT_BYTES:
        raise ConversionError("File is too large (maximum 128 MiB).")
    if zipfile.is_zipfile(io.BytesIO(payload)):
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            candidates = [entry for entry in archive.infolist()
                          if not entry.is_dir() and re.fullmatch(
                              r"conversations(?:[-_]\d+)?\.json",
                              PurePosixPath(entry.filename).name.lower())]
            if not candidates:
                raise ConversionError("ZIP archive does not contain conversations JSON files.")
            candidates.sort(key=lambda e: (len(PurePosixPath(e.filename).parts), e.filename))
            directory = PurePosixPath(candidates[0].filename).parent
            candidates = [e for e in candidates if PurePosixPath(e.filename).parent == directory]
            canonical = [e for e in candidates if PurePosixPath(e.filename).name.lower() == "conversations.json"]
            candidates = canonical[:1] or candidates
            if sum(e.file_size for e in candidates) > MAX_INPUT_BYTES:
                raise ConversionError("Conversations JSON in ZIP exceeds size limit.")
            remaining = MAX_INPUT_BYTES
            chats: list[Chat] = []
            for entry in candidates:
                with archive.open(entry) as source:
                    part = source.read(remaining + 1)
                remaining -= len(part)
                if remaining < 0:
                    raise ConversionError("Decompressed file exceeds size limit.")
                try:
                    data = json.loads(part.decode("utf-8-sig"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise ConversionError("Invalid UTF-8 JSON export in ZIP.") from exc
                chats.extend(parse_export(data))
            return chats
    try:
        text = payload.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ConversionError("Invalid UTF-8 JSON export.") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        # Newer Open WebUI exports may be newline-delimited chat records.
        try:
            records = [json.loads(line) for line in text.splitlines() if line.strip()]
        except json.JSONDecodeError:
            raise ConversionError("Invalid JSON or Open WebUI NDJSON export.") from exc
        if not records or not all(isinstance(record, dict) and _is_openwebui(record) for record in records):
            raise ConversionError("Invalid JSON or Open WebUI NDJSON export.") from exc
        data = records
    return parse_export(data)


def _render_content(msg: Message, include_thinking: bool, include_sources: bool) -> str:
    parts: list[str] = []
    if include_thinking and msg.thinking:
        parts.append("<details>\n<summary>DeepSeek reasoning</summary>\n\n"
                     + msg.thinking + "\n\n</details>")
    if msg.content:
        parts.append(msg.content)
    if include_sources and msg.sources:
        links = []
        for url, title in dict((url, title) for title, url in msg.sources).items():
            safe_title = re.sub(r"[\]\[\r\n]", "", title)
            links.append(f"- [{safe_title}]({url})")
        parts.append("**Web sources**\n\n" + "\n".join(links))
    return "\n\n".join(parts)


def convert_chat(chat: Chat, *, leaf: str | None = None,
                 include_thinking: bool = True, include_sources: bool = True,
                 model_override: str = "") -> dict[str, Any]:
    if chat.native_record is not None:
        # Selection only: preserve every original field and message ID.
        # Preview branch and conversion options do not modify native records.
        return deepcopy(chat.native_record)
    if leaf is not None and leaf not in chat.messages:
        raise ConversionError(f"Selected branch endpoint {leaf!r} does not exist.")
    selected = leaf or chat.selected_leaf()
    usable = {key: replace(msg) for key, msg in chat.messages.items()
              if _render_content(msg, include_thinking, include_sources).strip()}
    if not usable:
        raise ConversionError(f"Chat {chat.title!r} contains no exportable messages.")
    parents = {key: msg.parent_id for key, msg in chat.messages.items()}
    _normalize_parents(usable, parents)
    stable_ids = {key: str(uuid.uuid5(NAMESPACE, f"{chat.source_id}:{key}")) for key in usable}
    converted: dict[str, dict[str, Any]] = {}
    models: list[str] = []
    for key, msg in usable.items():
        out_id = stable_ids[key]
        model = model_override.strip() or msg.model or chat.default_model
        record: dict[str, Any] = {
            "id": out_id,
            "parentId": stable_ids.get(msg.parent_id),
            "childrenIds": [],
            "role": msg.role,
            "content": _render_content(msg, include_thinking, include_sources),
        }
        if msg.timestamp is not None:
            record["timestamp"] = msg.timestamp
        if msg.role == "assistant":
            record["model"] = model
            record["done"] = True
            if model not in models:
                models.append(model)
        converted[out_id] = record
    for record in converted.values():
        parent = record["parentId"]
        if parent is not None:
            converted[parent]["childrenIds"].append(record["id"])
    active = selected
    while active not in usable and active is not None:
        active = parents.get(active)
    if active is None:
        active = next(reversed(usable))
    output: dict[str, Any] = {
        "chat": {
            "title": chat.title,
            "models": models or [model_override.strip() or chat.default_model],
            "history": {"currentId": stable_ids[active], "messages": converted},
        },
        "meta": {"tags": []},
        "pinned": False,
        "folder_id": None,
    }
    if chat.created_at is not None:
        output["created_at"] = chat.created_at
    if chat.updated_at is not None:
        output["updated_at"] = chat.updated_at
    return output


def export_chats(chats: list[Chat], indices: list[int], *,
                 branches: dict[str, str] | None = None, include_thinking: bool = True,
                 include_sources: bool = True, model_override: str = "") -> list[dict[str, Any]]:
    if not indices:
        raise ConversionError("Select at least one chat.")
    if len(set(indices)) != len(indices) or any(type(i) is not int or i < 0 or i >= len(chats) for i in indices):
        raise ConversionError("Invalid chat selection.")
    return [convert_chat(chats[i], leaf=(branches or {}).get(str(i)),
                         include_thinking=include_thinking,
                         include_sources=include_sources,
                         model_override=model_override) for i in indices]


def summarize_chat(chat: Chat, index: int) -> dict[str, Any]:
    leaves = chat.leaves()
    chosen = chat.selected_leaf()
    return {
        "index": index,
        "provider": chat.provider,
        "title": chat.title,
        "created_at": chat.created_at,
        "updated_at": chat.updated_at,
        "message_count": len(chat.messages),
        "branch_count": len(leaves),
        "leaf": chosen,
        "leaves": [{"id": key, "timestamp": chat.messages[key].timestamp,
                    "excerpt": re.sub(r"\s+", " ", chat.messages[key].content)[:120] or "(reasoning only)"}
                   for key in leaves],
        "warnings": chat.warnings,
    }
