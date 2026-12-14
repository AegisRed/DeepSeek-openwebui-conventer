# DeepSeek / ChatGPT → Open WebUI Converter

**Move selected DeepSeek and ChatGPT conversations to Open WebUI with a friendly, private interface.**

This is a tiny local Python app. It reads your DeepSeek or ChatGPT `conversations.json` (or the original ZIP archive), lets you search and preview your chats, and downloads a JSON file in [Open WebUI's native import format](https://docs.openwebui.com/features/chat-conversations/data-controls/import-export/).

**No API keys. No dependencies. No cloud uploads.** Python 3.10+ is enough.

## Quick start

```bash
git clone https://github.com/AegisRed/DeepSeek-openwebui-conventer.git
cd DeepSeek-openwebui-conventer
python app.py
```

The app opens automatically in your browser. If it doesn't, use the `http://127.0.0.1:PORT/` address printed in the terminal. On Windows you can use `py app.py` instead.

1. In DeepSeek, go to **Settings → Data → Export**, download the archive, and keep the `conversations.json` inside it (or just select the ZIP itself).
2. Drag the JSON/ZIP into the converter.
3. Search chats, tick or untick the conversations you want, and preview them. For branching chats, select which branch should open by default.
4. Click **Export selected chats** to download `openwebui-import.json`.
5. In Open WebUI, open **Settings → Data Controls → Import Chats** and choose the downloaded JSON.

> Open WebUI adds the imported chats; it doesn't replace existing ones. Importing the same file twice will create duplicates. Make a backup before a large migration.

## Select chats from an Open WebUI backup

Load the JSON file from Open WebUI's Export Chats action (an array of chat records, or a single record). Newline-delimited native exports (NDJSON/JSONL) are also supported. No chats are automatically selected. Search, preview, tick one or more chats or use **Select only this chat**, then export the resulting JSON array and import it into Open WebUI.

Native records are copied without transformation: IDs, message trees, active branches, metadata, tags, embedded fields and timestamps remain as exported. Branch selection is preview-only for native chats; reasoning/source/model conversion options do not affect them. External file references are preserved but their underlying files are not included. The destination Open WebUI can assign new chat IDs and may ignore or remap some metadata. Importing the same selected chat twice can still duplicate it; this tool does not compare against the destination database.

CLI: `python app.py --input openwebui-export.json --output selected.json --indices 3` (0-based).

## ChatGPT imports

- Official ChatGPT JSON (single conversation or array) and ZIP archives with conversations.json or numbered conversations-*.json files.
- GPT Exporter single-chat JSON: the raw conversation.mapping tree is used, not the flattened normalized messages.
- Visible user/assistant text, message timestamps, model identifiers and the current branch are preserved. Hidden/system/tool messages and reasoning summaries are omitted; links embedded in text remain unchanged. Binary attachments and ChatGPT-specific rich UI are not restored.
- The same selection, preview, branch picker and model override work with both providers.

## What is preserved?

| Feature | Handling |
| --- | --- |
| Conversation titles | Preserved |
| User/assistant messages, Markdown and code | Preserved |
| Message times and chat dates | Preserved when available |
| DeepSeek model identifiers | Preserved, or optionally overridden |
| Edited prompts and regenerated responses | **All branches** are preserved as Open WebUI message trees |
| Active branch | Choose the end message in the UI; otherwise latest branch is used as a fallback |
| DeepSeek `THINK` fragments | Optional expandable reasoning block in the message |
| Search result URLs | Optional Markdown source links |
| Binary file/image attachments | **Not imported** (often missing from DeepSeek's JSON export) |
| Other unsupported fragment types | Skipped with an in-app warning when text would otherwise be lost |

The converter handles DeepSeek's official `mapping → message → fragments` export shape and the alternate `chat_messages`/flat `messages` JSON shape used by some exporters. ChatGPT mapping exports are recognized separately. Unsupported files are rejected when no supported conversations are found.

**Note on branches:** An export may not identify which reply you were looking at last. The tool defaults to the latest leaf and lets you choose any other leaf. Both branches still appear in the imported conversation tree.

## Command-line mode

You can convert without the interface:

```bash
python app.py --input conversations.json --output openwebui-import.json

# Only the first and fourth conversations (0-based indices)
python app.py --input deepseek-export.zip --output selected.json --indices 0,3

# Omit thinking/search references, or choose an Open WebUI model name
python app.py --input conversations.json --output chats.json --no-thinking --no-sources --model deepseek-r1
```

For the GUI, use `python app.py --no-browser` to prevent the automatic browser launch, or `--port 8085` to choose a port.

## Privacy and technical notes

- The server listens on **127.0.0.1 only** and holds your imported data in memory for this session. It does not make outgoing network requests.
- The interface has no third-party scripts, fonts, trackers, or CDNs.
- Input is capped at **128 MiB** (including a size check when reading a ZIP archive); large archives need more memory to convert.
- ZIPs are read in memory, never extracted onto the disk. Your original archive is never edited.
- Closing the Python process clears the in-memory chat data. The only saved file is the JSON you explicitly download.
- The exported `model` identifier is historical metadata. If that model is not available on your Open WebUI instance, select a working model there before continuing the conversation.

## Development

```bash
python -m unittest discover -s tests -v
```

Files: `converter.py` contains the conversion and tree logic; `app.py` serves the local UI and JSON endpoints; `web/` has the vanilla HTML/CSS/JavaScript frontend. No package installation or build step is needed.

Want another DeepSeek export variant supported? Please open an issue with a **small synthetic or redacted** JSON sample. Don't publish your private conversations in an issue.

## License

[MIT](LICENSE). Unofficial community tool, not affiliated with DeepSeek or Open WebUI.
