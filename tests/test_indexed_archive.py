"""Regression coverage for the official split v3 archive."""

import io
import json
import unittest
import zipfile
from unittest.mock import patch

from converter import (
    ConversionError, catalog_summaries, export_chats, load_chat_catalog, load_export_bytes,
)
import test_converter


def make_archive(prefix="", broken=False, version=3):
    stream = io.BytesIO()
    stamp = "2026-12-09T08:00:00Z"
    rows = []
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        def write(name, value):
            archive.writestr(prefix + name, json.dumps(value, ensure_ascii=False))
        write("manifest.json", {"export_format_version": version})
        archive.writestr(prefix + "user.json", "not read")
        for i in range(3):
            sid = f"session-{i}"
            title = f"Чат {i}"
            rows.append({"id": sid, "title": title, "message_count": 4,
                         "inserted_at": stamp, "updated_at": stamp,
                         "export_path": f"chat_sessions/{sid}.json"})
            messages = [
                {"id": 1, "parent_id": None, "role": "USER", "fragments": [{"type": "REQUEST", "content": title}]},
                {"id": 2, "parent_id": 1, "role": "ASSISTANT", "fragments": [
                    {"type": "THINK", "content": "reason"}, {"type": "RESPONSE", "content": "original"}]},
                {"id": 3, "parent_id": 1, "role": "ASSISTANT", "fragments": [{"type": "RESPONSE", "content": "alternate"}]},
                {"id": 4, "parent_id": None, "role": "USER", "fragments": [{"type": "REQUEST", "content": "edited root"}]},
            ]
            if broken and i == 2:
                archive.writestr(prefix + f"chat_sessions/{sid}.json", "broken")
            else:
                write(f"chat_sessions/{sid}.json", {"id": sid, "title": title,
                      "current_message_id": 2, "inserted_at": stamp, "updated_at": stamp, "messages": messages})
        archive.writestr(prefix + "chat_sessions/session-0_files/photo.png", b"not read")
        write("chat_session_index.json", rows)
    return stream.getvalue()


class IndexedArchiveTests(unittest.TestCase):
    def test_selective_read_and_convert(self):
        payload = make_archive("deepseek_data-2026-12-09/", broken=True)
        with patch.object(zipfile.ZipFile, "open", autospec=True, side_effect=zipfile.ZipFile.open) as opened:
            catalog = load_chat_catalog(payload)
            summaries = catalog_summaries(catalog)
            self.assertEqual([row["title"] for row in summaries], ["Чат 0", "Чат 1", "Чат 2"])
            self.assertIsNone(summaries[0]["branch_count"])
            self.assertTrue(summaries[0]["warnings"])
            self.assertEqual(len(opened.call_args_list), 2)
            result = export_chats(catalog, [1])
            self.assertEqual(len(opened.call_args_list), 3)
            self.assertEqual(opened.call_args_list[-1].args[1].filename,
                             "deepseek_data-2026-12-09/chat_sessions/session-1.json")
            self.assertEqual(len(result), 1)
            self.assertEqual(result[0]["chat"]["title"], "Чат 1")
            history = result[0]["chat"]["history"]
            self.assertEqual(len(history["messages"]), 4)
            self.assertIn("original", history["messages"][history["currentId"]]["content"])
            self.assertEqual(sum(m["parentId"] is None for m in history["messages"].values()), 2)
            with self.assertRaises(ConversionError):
                export_chats(catalog, [2])
            with self.assertRaises(ConversionError):
                export_chats(catalog, [])
        self.assertEqual(len(load_export_bytes(make_archive())), 3)

    def test_unsupported_version(self):
        with self.assertRaises(ConversionError):
            load_chat_catalog(make_archive(version=99))


class IndexedHttpTests(test_converter.HttpTests):
    def test_v3_load_preview_and_one_chat(self):
        with self.request("/api/load", make_archive(broken=True)) as response:
            loaded = json.loads(response.read())
        self.assertEqual(len(loaded["chats"]), 3)
        self.assertIsNone(loaded["chats"][1]["branch_count"])
        with self.request("/api/preview?index=1") as response:
            preview = json.loads(response.read())
        self.assertEqual(preview["chat"]["branch_count"], 3)
        self.assertEqual(preview["chat"]["leaf"], "2")
        self.assertEqual(preview["messages"][-1]["content"], "original")
        with self.request("/api/export", json.dumps({"indices": [1], "branches": {"1": "3"}}).encode()) as response:
            result = json.loads(response.read())
        self.assertEqual(len(result), 1)
        history = result[0]["chat"]["history"]
        self.assertEqual(history["messages"][history["currentId"]]["content"], "alternate")
