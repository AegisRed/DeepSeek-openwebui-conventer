"""Synthetic fixtures based on documented DeepSeek export shapes."""

from __future__ import annotations

import io
import json
import threading
import unittest
import urllib.error
import urllib.request
import zipfile

from app import ConverterServer
from converter import ConversionError, convert_chat, export_chats, load_export_bytes, parse_export, timestamp


def native_export() -> list[dict]:
    return [{
        "id": "deepseek-demo-1",
        "title": "Testing a branching export",
        "inserted_at": "2026-09-01T13:00:00+03:00",
        "updated_at": "2026-09-01T13:03:00+03:00",
        "mapping": {
            "root": {"id": "root", "parent": None, "children": [1], "message": None},
            "1": {"id": "1", "parent": "root", "children": [2, 4], "message": {
                "inserted_at": "2026-09-01T13:00:00+03:00", "fragments": [{"type": "REQUEST", "content": "How are you?"}]}},
            "2": {"id": "2", "parent": "1", "children": [3], "message": {
                "model": "deepseek-reasoner", "inserted_at": "2026-09-01T13:01:00+03:00",
                "fragments": [
                    {"type": "THINK", "content": "Let me think..."},
                    {"type": "RESPONSE", "content": "Great!"},
                    {"type": "SEARCH", "results": [{"url": "https://example.org/a?q=1", "title": "Example"}]}
                ]}},
            "3": {"id": "3", "parent": "2", "children": [], "message": {
                "fragments": [{"type": "REQUEST", "content": "And tomorrow?"}]}},
            "4": {"id": "4", "parent": "1", "children": [], "message": {
                "inserted_at": "2026-09-01T13:03:00+03:00", "model": "deepseek-chat",
                "fragments": [{"type": "RESPONSE", "content": "Another answer"}]}}
        }
    }]


class ParseTests(unittest.TestCase):
    def setUp(self):
        self.chat = parse_export(native_export())[0]

    def test_native_mapping_and_branches(self):
        self.assertEqual(len(self.chat.messages), 4)
        self.assertEqual(set(self.chat.leaves()), {"3", "4"})
        self.assertEqual([message.source_id for message in self.chat.path("3")], ["1", "2", "3"])
        self.assertEqual(self.chat.selected_leaf(), "4")

    def test_openwebui_schema_and_branch_integrity(self):
        exported = convert_chat(self.chat, leaf="3")
        self.assertEqual(exported["chat"]["title"], self.chat.title)
        history = exported["chat"]["history"]
        messages = history["messages"]
        self.assertEqual(len(messages), 4)
        self.assertIn(history["currentId"], messages)
        self.assertEqual(messages[history["currentId"]]["content"], "And tomorrow?")
        roots = [message for message in messages.values() if message["parentId"] is None]
        self.assertEqual(len(roots), 1)
        self.assertEqual(len(roots[0]["childrenIds"]), 2)
        for key, message in messages.items():
            self.assertEqual(key, message["id"])
            for child in message["childrenIds"]:
                self.assertEqual(messages[child]["parentId"], key)

    def test_reasoning_sources_and_overrides(self):
        result = convert_chat(self.chat, include_thinking=True, include_sources=True)
        contents = [item["content"] for item in result["chat"]["history"]["messages"].values()]
        self.assertTrue(any("<details>" in content and "Let me think" in content for content in contents))
        self.assertTrue(any("https://example.org/a?q=1" in content for content in contents))
        clean = convert_chat(self.chat, include_thinking=False, include_sources=False, model_override="local-test")
        self.assertFalse(any("Let me think" in item["content"] or "example.org" in item["content"]
                             for item in clean["chat"]["history"]["messages"].values()))
        self.assertEqual(clean["chat"]["models"], ["local-test"])
        self.assertEqual(self.chat.messages["2"].parent_id, "1")  # Conversion must not mutate source.

    def test_timestamp(self):
        self.assertEqual(timestamp("2026-09-01T10:00:00Z"), 1788256800)
        self.assertEqual(timestamp(1788256800000), 1788256800)
        self.assertIsNone(timestamp("bad"))

    def test_flat_export_and_reparenting(self):
        flat = [{"title": "Simple", "chat_messages": [
            {"message_id": 1, "parent_id": None, "role": "USER", "fragments": [{"type": "REQUEST", "content": "One"}]},
            {"message_id": 2, "parent_id": 1, "role": "assistant", "fragments": [{"type": "TIP", "content": "warning"}]},
            {"message_id": 3, "parent_id": 2, "fragments": [{"type": "RESPONSE", "content": "Two"}]}
        ]}]
        chat = parse_export(flat)[0]
        self.assertEqual(len(chat.messages), 2)
        self.assertEqual(chat.messages["3"].parent_id, "1")
        self.assertEqual([msg.content for msg in chat.path()], ["One", "Two"])

    def test_zip_input(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("export/conversations.json", json.dumps(native_export()))
            archive.writestr("export/account.json", "{}")
        chats = load_export_bytes(stream.getvalue(), "export.zip")
        self.assertEqual(len(chats), 1)
        self.assertEqual(chats[0].title, "Testing a branching export")

    def test_malformed_and_foreign_export(self):
        with self.assertRaises(ConversionError):
            load_export_bytes(b"{garbage")
        with self.assertRaises(ConversionError):
            parse_export([{"unrelated": "data"}])
        with self.assertRaises(ConversionError):
            export_chats([self.chat], [0, 0])
        with self.assertRaises(ConversionError):
            convert_chat(self.chat, leaf="not-a-real-branch")

    def test_attachment_warning(self):
        item = {"chat_messages": [{"message_id": "1", "role": "user", "fragments": [
            {"type": "REQUEST", "content": "Here is my report"}, {"type": "FILE", "name": "report.pdf"}]}]}
        chat = parse_export(item)[0]
        self.assertTrue(any("Attachment" in warning for warning in chat.warnings))


def chatgpt_export():
    def node(key, parent, role, text, **extra):
        return {"id": key, "parent": parent, "message": {
            "author": {"role": role}, "content": {"content_type": "text", "parts": [text]},
            "create_time": 1797240000.5, "recipient": "all", **extra}}
    return {
        "conversation_id": "synthetic-gpt", "title": "Synthetic ChatGPT",
        "create_time": 1797240000.2, "update_time": 1797240300.9,
        "default_model_slug": "gpt-demo", "current_node": "a",
        "mapping": {
            "root": {"id": "root", "parent": None, "message": None},
            "u": node("u", "root", "user", "Hello"),
            "hidden": node("hidden", "u", "assistant", "Hidden", metadata={"is_visually_hidden_from_conversation": True}),
            "tool": node("tool", "hidden", "tool", "Service"),
            "a": node("a", "tool", "assistant", "Visible A", metadata={"model_slug": "gpt-custom"}),
            "b": node("b", "u", "assistant", "Visible B"),
        }}


class ChatGPTTests(unittest.TestCase):
    def test_raw_and_wrapped_tree(self):
        raw = chatgpt_export()
        for data in (raw, [raw], {"exporter": "GPT Exporter", "conversation": raw,
                                 "normalized": {"messages": []}}):
            chat = parse_export(data)[0]
            self.assertEqual(chat.provider, "chatgpt")
            self.assertEqual(chat.created_at, 1797240000)
            self.assertEqual(chat.updated_at, 1797240300)
            self.assertEqual(set(chat.messages), {"u", "a", "b"})
            self.assertEqual(set(chat.leaves()), {"a", "b"})
            self.assertEqual(chat.selected_leaf(), "a")
            self.assertEqual(chat.messages["a"].parent_id, "u")
            result = convert_chat(chat)["chat"]
            self.assertEqual(set(result["models"]), {"gpt-custom", "gpt-demo"})
            history = result["history"]
            self.assertEqual(history["messages"][history["currentId"]]["content"], "Visible A")
            self.assertEqual(len(history["messages"]), 3)
            self.assertEqual(convert_chat(chat, model_override="local")["chat"]["models"], ["local"])

    def test_split_zip(self):
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            for i in range(2):
                chat = chatgpt_export()
                chat["conversation_id"] += str(i)
                archive.writestr(f"export/conversations-{i:03}.json", json.dumps([chat]))
        self.assertEqual(len(load_export_bytes(stream.getvalue())), 2)

    def test_skipped_active_node_and_attachments(self):
        raw = chatgpt_export()
        raw["current_node"] = "tool"
        raw["mapping"]["u"]["message"]["content"]["parts"].append({"content_type": "image_asset_pointer"})
        chat = parse_export(raw)[0]
        self.assertEqual(chat.selected_leaf(), "u")
        self.assertTrue(any("Attachment" in warning for warning in chat.warnings))


def openwebui_record(key="native-1"):
    return {
        "id": key, "user_id": "synthetic-user", "title": f"Native {key}",
        "created_at": 1797240000, "updated_at": 1797240300,
        "meta": {"tags": ["test"], "unknown": {"keep": True}},
        "pinned": True, "archived": False, "folder_id": "folder",
        "chat": {"title": f"Native {key}", "models": ["local"],
                 "history": {"currentId": "a", "messages": {
                     "u": {"id": "u", "parentId": None, "childrenIds": ["a", "b"], "role": "user", "content": "Question"},
                     "a": {"id": "a", "parentId": "u", "childrenIds": [], "role": "assistant", "content": "Answer A", "model": "local", "sources": [{"x": 1}]},
                     "b": {"id": "b", "parentId": "u", "childrenIds": [], "role": "assistant", "content": "Answer B", "model": "local"},
                 }}, "messages": [{"id": "u", "content": "Question"}, {"id": "a", "content": "Answer A"}],
                 "files": [{"id": "external-file"}]},
        "extra": {"opaque": [1, 2]},
    }


class NativeOpenWebUITests(unittest.TestCase):
    def test_select_one_without_changes(self):
        records = [openwebui_record("first"), openwebui_record("second"), openwebui_record("third")]
        chats = load_export_bytes(json.dumps(records).encode())
        self.assertEqual(len(chats), 3)
        self.assertEqual(chats[1].provider, "openwebui")
        self.assertEqual(chats[1].selected_leaf(), "a")
        self.assertEqual([m.content for m in chats[1].path("b")], ["Question", "Answer B"])
        result = export_chats(chats, [1], branches={"1": "b"}, include_thinking=False,
                              include_sources=False, model_override="ignored")
        self.assertEqual(result, [records[1]])
        result[0]["chat"]["history"]["messages"]["a"]["content"] = "changed"
        self.assertEqual(export_chats(chats, [1]), [records[1]])

    def test_native_variants(self):
        first, second = openwebui_record(), openwebui_record("native-2")
        for data in (first, {"chats": [first]}, [first]):
            self.assertEqual(export_chats(parse_export(data), [0]), [first])
        ndjson = "\n".join(json.dumps(record) for record in (first, second))
        self.assertEqual(export_chats(load_export_bytes(ndjson.encode()), [1]), [second])
        with self.assertRaises(ConversionError):
            load_export_bytes((ndjson + "\n{}").encode())

    def test_empty_native_chat_is_preserved(self):
        record = openwebui_record()
        record["chat"]["history"] = {"currentId": None, "messages": {}}
        record["chat"]["messages"] = []
        chat = parse_export(record)[0]
        self.assertEqual(chat.messages, {})
        self.assertEqual(export_chats([chat], [0]), [record])


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ConverterServer(("127.0.0.1", 0))
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def request(self, path, data=None, origin=None):
        headers = {"Content-Type": "application/json"}
        if origin is not None:
            headers["Origin"] = origin
        return urllib.request.urlopen(urllib.request.Request(self.base + path, data=data, headers=headers), timeout=4)

    def test_load_preview_export(self):
        raw = json.dumps(native_export()).encode()
        with self.request("/api/load", raw) as response:
            loaded = json.loads(response.read())
        self.assertEqual(loaded["chats"][0]["branch_count"], 2)
        with self.request("/api/preview?index=0&leaf=3") as response:
            preview = json.loads(response.read())
        self.assertEqual([msg["content"] for msg in preview["messages"]], ["How are you?", "Great!", "And tomorrow?"])
        payload = {"indices": [0], "branches": {"0": "3"}, "include_thinking": False}
        with self.request("/api/export", json.dumps(payload).encode()) as response:
            self.assertIn("attachment", response.headers["Content-Disposition"])
            exported = json.loads(response.read())
        self.assertEqual(len(exported), 1)
        self.assertEqual(len(exported[0]["chat"]["history"]["messages"]), 4)

    def test_native_selection_http(self):
        first, second = openwebui_record(), openwebui_record("native-2")
        with self.request("/api/load", json.dumps([first, second]).encode()) as response:
            loaded = json.loads(response.read())
        self.assertEqual([chat["provider"] for chat in loaded["chats"]], ["openwebui", "openwebui"])
        with self.request("/api/preview?index=1&leaf=b") as response:
            self.assertEqual(json.loads(response.read())["messages"][-1]["content"], "Answer B")
        with self.request("/api/export", json.dumps({"indices": [1]}).encode()) as response:
            self.assertEqual(json.loads(response.read()), [second])

    def test_origin_protection_and_assets(self):
        with self.request("/index.html") as response:
            self.assertIn(b"Chat Migration Studio", response.read())
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.request("/api/load", b"[]", origin="https://attacker.test")
        self.assertEqual(error.exception.code, 403)


if __name__ == "__main__":
    unittest.main()
