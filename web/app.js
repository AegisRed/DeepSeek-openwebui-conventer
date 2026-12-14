"use strict";

const $ = (id) => document.getElementById(id);
const translations = {
  en: {
    local: "100% local", eyebrow: "THE CONVERSATION MIGRATOR",
    headline: "Your conversations.<br><span>Your next workspace.</span>",
    subhead: "Move the chats that matter from DeepSeek, ChatGPT or Open WebUI to Open WebUI. Browse, preview, choose branches and export — without sending your data anywhere.",
    sourceTitle: "Load a conversation export", sourceHint: "DeepSeek, ChatGPT, GPT Exporter or Open WebUI JSON/NDJSON; original ZIP archives are also supported.",
    dropTitle: "Drop your export here", dropSubtitle: "or click to browse · JSON / NDJSON 128 MiB · ZIP 512 MiB", chooseFile: "Choose file",
    waiting: "Waiting for an archive", privacy: "Processed on localhost. Never uploaded to a cloud.",
    chooseTitle: "Choose your conversations", chooseHint: "No chats are selected by default. Tick only what you want to export; click a title to preview.",
    nativeHint: "Open WebUI selection only: original records are preserved; nothing is selected by default.", nativeBranchHint: "Preview only; the original active branch is preserved.", selectOnly: "Select only this chat",
    conversations: "Conversations", search: "Search conversations...", selectVisible: "Select visible", clear: "Clear",
    sort: "Sort", recent: "Recent", oldest: "Oldest", titleSort: "Title", previewLabel: "CONVERSATION PREVIEW",
    pickPreview: "Select a chat to preview", branch: "Active branch", branchHint: "All branches are preserved. This chooses the one Open WebUI opens first.",
    emptyPreview: "A little curiosity? Choose a conversation on the left.", exportTitle: "Ready for Open WebUI",
    exportHint: "One compatible JSON file with every selected conversation.", reasoning: "Preserve reasoning",
    reasoningHint: "Include DeepSeek THINK blocks", sources: "Keep web references", sourcesHint: "Include URLs from search results",
    modelLabel: "Model override (optional)", modelPlaceholder: "e.g. deepseek-r1", exportButton: "Export selected chats",
    footer: "A tiny bridge between two worlds. Your data stays yours.", chats: "Chats", messages: "Messages", branches: "Branches",
    selected: "Selected", ready: "archive ready", selectedShort: "selected", msgs: "messages", branchShort: "branches",
    noMatches: "No conversations match your search.", emptyConversation: "No text messages in this chat.",
    loading: "Reading and validating the archive…", exporting: "Preparing your JSON…", loaded: "Loaded", 
    fileTooLarge: "ZIP files must be 512 MiB or smaller; JSON files 128 MiB.", loadFailed: "Couldn't load this export.",
    exportFailed: "Couldn't export these chats.", exportSuccess: "Import JSON downloaded. You're ready!",
    chooseAtLeastOne: "Choose at least one conversation.", branchNumber: "Branch", active: "active",
    user: "You", assistant: "Assistant", thinking: "DeepSeek reasoning", hiddenMessages: "earlier messages hidden in preview",
    warning: "Note", selectedReady: "conversations will be exported", none: "No chats selected",
    chooseAnother: "Choose another conversation export", exportName: "openwebui-import.json"
  },
  ru: {
    local: "100% локально", eyebrow: "ПЕРЕНОС ПЕРЕПИСОК",
    headline: "Твои диалоги.<br><span>Новая площадка.</span>",
    subhead: "Перенеси нужные чаты из DeepSeek, ChatGPT или Open WebUI в Open WebUI. Поиск, предпросмотр, выбор веток и экспорт — без передачи переписок куда-либо.",
    sourceTitle: "Загрузи экспорт переписок", sourceHint: "DeepSeek, ChatGPT, GPT Exporter или Open WebUI JSON/NDJSON; также поддерживаются исходные ZIP-архивы.",
    dropTitle: "Перетащи экспорт сюда", dropSubtitle: "или выбери файл · JSON / NDJSON 128 МиБ · ZIP 512 МиБ", chooseFile: "Выбрать файл",
    waiting: "Ожидание файла", privacy: "Обработка на localhost. Никаких облачных загрузок.",
    chooseTitle: "Выбери переписки", chooseHint: "Изначально ничего не выбрано. Отметь нужные чаты, а для предпросмотра нажми на название.",
    nativeHint: "Выбор чатов Open WebUI: исходные записи сохраняются без изменений; по умолчанию ничего не выбрано.", nativeBranchHint: "Только предпросмотр; исходная активная ветка сохраняется.", selectOnly: "Выбрать только этот чат",
    conversations: "Диалоги", search: "Поиск по названию...", selectVisible: "Выбрать видимые", clear: "Снять выбор",
    sort: "Порядок", recent: "Новые", oldest: "Старые", titleSort: "Название", previewLabel: "ПРЕДПРОСМОТР ДИАЛОГА",
    pickPreview: "Выбери чат для просмотра", branch: "Активная ветка", branchHint: "Все ветки сохраняются. Здесь выбирается та, что откроется первой в Open WebUI.",
    emptyPreview: "Любопытно? Выбери переписку слева.", exportTitle: "Готово к Open WebUI",
    exportHint: "Один совместимый JSON-файл со всеми выбранными диалогами.", reasoning: "Сохранить размышления",
    reasoningHint: "Включить блоки THINK от DeepSeek", sources: "Сохранить источники", sourcesHint: "Включить ссылки из поиска",
    modelLabel: "Заменить модель (необязательно)", modelPlaceholder: "например, deepseek-r1", exportButton: "Экспортировать выбранное",
    footer: "Мостик между двумя мирами. Твои данные остаются твоими.", chats: "Чатов", messages: "Сообщений", branches: "Веток",
    selected: "Выбрано", ready: "архив загружен", selectedShort: "выбрано", msgs: "сообщений", branchShort: "веток",
    noMatches: "Ничего не найдено.", emptyConversation: "Нет текстовых сообщений.",
    loading: "Читаю и проверяю архив…", exporting: "Готовлю JSON…", loaded: "Загружен",
    fileTooLarge: "Максимальный размер ZIP — 512 МиБ, JSON — 128 МиБ.", loadFailed: "Не получилось открыть экспорт.",
    exportFailed: "Не получилось экспортировать чаты.", exportSuccess: "JSON скачан. Можно импортировать!",
    chooseAtLeastOne: "Отметь хотя бы один чат.", branchNumber: "Ветка", active: "активна",
    user: "Ты", assistant: "Ассистент", thinking: "Размышления DeepSeek", hiddenMessages: "ранних сообщений скрыто в предпросмотре",
    warning: "Важно", selectedReady: "диалогов попадут в экспорт", none: "Нет выбранных чатов",
    chooseAnother: "Выбрать другой экспорт переписок", exportName: "openwebui-import.json"
  }
};

const state = { lang: "en", chats: [], selected: new Set(), branches: {}, active: null, previewRequest: 0, busy: false };
const t = (key) => translations[state.lang][key] || key;

function node(tag, className = "", value = "") {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (value !== "") element.textContent = String(value);
  return element;
}

function localize() {
  document.documentElement.lang = state.lang;
  document.querySelectorAll("[data-i18n]").forEach((element) => {
    const key = element.dataset.i18n;
    if (key === "headline") element.innerHTML = t(key); // Only static, trusted translation markup.
    else element.textContent = t(key);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((element) => {
    element.placeholder = t(element.dataset.i18nPlaceholder);
  });
  $("languageToggle").textContent = state.lang === "en" ? "RU" : "EN";
  if (state.chats.length) renderAll();
}

function toast(message, error = false) {
  const element = $("toast");
  element.textContent = message;
  element.className = `toast show${error ? " error" : ""}`;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => element.classList.remove("show"), 4400);
}

function formatDate(value) {
  if (!value) return "—";
  try { return new Intl.DateTimeFormat(state.lang === "ru" ? "ru-RU" : "en-US", { year: "numeric", month: "short", day: "numeric" }).format(new Date(value * 1000)); }
  catch { return "—"; }
}

function setBusy(busy) {
  state.busy = busy;
  $("exportButton").disabled = busy || state.selected.size === 0;
  $("browseButton").disabled = busy;
  $("fileInput").disabled = busy;
}

async function loadFile(file) {
  if (!file || state.busy) return;
  if (file.size > 512 * 1024 * 1024 || (/\.(json|ndjson|jsonl)$/i.test(file.name) && file.size > 128 * 1024 * 1024)) return toast(t("fileTooLarge"), true);
  setBusy(true);
  const status = $("fileStatus");
  status.className = "file-status";
  status.lastElementChild.textContent = t("loading");
  try {
    const response = await fetch("/api/load", { method: "POST", headers: { "Content-Type": "application/octet-stream" }, body: file });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || t("loadFailed"));
    state.chats = data.chats;
    state.selected = new Set();
    state.branches = {};
    state.chats.forEach((chat) => { if (chat.leaf !== null) state.branches[chat.index] = chat.leaf; });
    state.active = null;
    state.previewRequest++;
    $("searchInput").value = "";
    $("fileInput").value = "";
    $("workspace").classList.remove("hidden");
    status.className = "file-status loaded";
    status.lastElementChild.textContent = `${t("loaded")}: ${file.name} (${(file.size / (1024 * 1024)).toFixed(1)} MiB)`;
    renderAll();
    $("workspace").scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    status.className = "file-status error";
    status.lastElementChild.textContent = t("loadFailed");
    toast(`${t("loadFailed")} ${error.message}`, true);
  } finally { setBusy(false); }
}

function getVisibleChats() {
  const query = $("searchInput").value.trim().toLocaleLowerCase();
  const sort = $("sortSelect").value;
  const filtered = state.chats.filter((chat) => chat.title.toLocaleLowerCase().includes(query) || (chat.source_id || "").toLocaleLowerCase().includes(query));
  filtered.sort((a, b) => {
    if (sort === "title") return a.title.localeCompare(b.title, state.lang);
    const delta = (a.updated_at || a.created_at || 0) - (b.updated_at || b.created_at || 0);
    return sort === "recent" ? -delta : delta;
  });
  return filtered;
}

function renderStats() {
  const totalMessages = state.chats.reduce((sum, chat) => sum + (chat.message_count ?? 0), 0);
  const totalBranches = state.chats.reduce((sum, chat) => sum + Math.max(0, (chat.branch_count ?? 1) - 1), 0);
  const pairs = [[state.chats.length, t("chats")], [totalMessages, t("messages")], [state.chats.some((chat) => chat.branch_count === null) ? "—" : totalBranches, t("branches")], [state.selected.size, t("selected")]];
  $("stats").replaceChildren(...pairs.map(([value, label]) => {
    const item = node("div", "stat");
    item.append(node("div", "value", typeof value === "number" ? value.toLocaleString() : value), node("div", "label", label));
    return item;
  }));
  const nativeOnly = state.chats.length > 0 && state.chats.every((chat) => chat.provider === "openwebui");
  $("conversionSettings").classList.toggle("hidden", nativeOnly);
  $("nativeHint").classList.toggle("hidden", !state.chats.some((chat) => chat.provider === "openwebui"));
  $("selectOnly").disabled = state.active === null || (state.chats[state.active]?.message_count === 0 && state.chats[state.active]?.provider !== "openwebui");
  $("summaryPill").textContent = `${state.chats.length} ${t("ready")}`;
  $("selectedCount").textContent = `${state.selected.size} ${t("selectedShort")}`;
  $("exportSummary").textContent = state.selected.size ? `${state.selected.size} ${t("selectedReady")}` : t("none");
  $("exportButton").disabled = state.busy || state.selected.size === 0;
}

function toggleSelected(index) {
  if (state.selected.has(index)) state.selected.delete(index);
  else state.selected.add(index);
  renderStats();
  renderList();
}

function chooseActive(index) {
  state.active = index;
  renderStats();
  renderList();
  renderPreview();
}

function renderList() {
  const fragment = document.createDocumentFragment();
  for (const chat of getVisibleChats()) {
    const row = node("div", `chat-row${state.active === chat.index ? " active" : ""}${state.selected.has(chat.index) ? " selected" : ""}`);
    row.tabIndex = 0;
    row.setAttribute("role", "button");
    row.setAttribute("aria-label", chat.title);
    row.addEventListener("click", () => chooseActive(chat.index));
    row.addEventListener("keydown", (event) => { if (event.target === row && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); chooseActive(chat.index); } });
    const tick = node("button", "tick", "✓");
    tick.type = "button";
    tick.disabled = chat.message_count === 0 && chat.provider !== "openwebui";
    tick.setAttribute("role", "checkbox");
    tick.setAttribute("aria-checked", String(state.selected.has(chat.index)));
    tick.setAttribute("aria-label", `${t("selected")}: ${chat.title}`);
    tick.addEventListener("click", (event) => { event.stopPropagation(); toggleSelected(chat.index); });
    const main = node("div", "chat-row-main");
    const meta = node("div", "chat-meta");
    meta.append(node("span", "", formatDate(chat.updated_at || chat.created_at)), node("span", "", `${chat.message_count ?? "—"} ${t("msgs")}`));
    if (chat.branch_count > 1) meta.append(node("span", "branch-tag", `${chat.branch_count} ${t("branchShort")}`));
    main.append(node("div", "chat-name", chat.title), meta);
    row.append(tick, main, node("span", "chat-chevron", "›"));
    fragment.append(row);
  }
  if (!fragment.childNodes.length) fragment.append(node("div", "list-empty", t("noMatches")));
  $("chatList").replaceChildren(fragment);
}

function renderPreviewHeader(chat) {
  $("previewTitle").textContent = chat.title;
  $("previewCount").textContent = `${chat.message_count ?? "—"} ${t("msgs")}`;
  const branchControls = $("branchControls");
  branchControls.classList.toggle("hidden", chat.branch_count <= 1);
  $("branchHint").textContent = t(chat.provider === "openwebui" ? "nativeBranchHint" : "branchHint");
  const branchSelect = $("branchSelect");
  branchSelect.replaceChildren();
  chat.leaves.forEach((leaf, i) => {
    const name = `${t("branchNumber")} ${i + 1} · ${formatDate(leaf.timestamp)} · ${leaf.excerpt.slice(0, 65)}`;
    const option = new Option(name, leaf.id);
    branchSelect.add(option);
  });
  if (state.branches[chat.index]) branchSelect.value = state.branches[chat.index];
  $("warningBox").classList.toggle("hidden", !chat.warnings.length);
  $("warningBox").textContent = chat.warnings.length ? `${t("warning")}: ${chat.warnings.join(" ")}` : "";
}

async function renderPreview() {
  const chat = state.chats[state.active];
  const generation = ++state.previewRequest;
  if (!chat) {
    $("previewTitle").textContent = t("pickPreview");
    $("previewCount").textContent = "";
    $("branchControls").classList.add("hidden");
    $("warningBox").classList.add("hidden");
    $("previewMessages").replaceChildren(node("div", "empty-preview", t("emptyPreview")));
    return;
  }
  renderPreviewHeader(chat);
  $("previewMessages").replaceChildren(node("div", "empty-preview", "…"));
  try {
    const leaf = state.branches[chat.index] || "";
    const response = await fetch(`/api/preview?index=${chat.index}&leaf=${encodeURIComponent(leaf)}`);
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    if (generation !== state.previewRequest) return;
    state.chats[chat.index] = data.chat;
    if (!state.branches[chat.index] && data.chat.leaf !== null) state.branches[chat.index] = data.chat.leaf;
    if (data.chat.message_count === 0 && data.chat.provider !== "openwebui") state.selected.delete(chat.index);
    renderStats();
    renderList();
    renderPreviewHeader(data.chat);
    const fragment = document.createDocumentFragment();
    if (data.truncated) fragment.append(node("div", "list-empty", `${data.total - data.messages.length} ${t("hiddenMessages")}`));
    for (const message of data.messages) {
      const card = node("article", `message-card ${message.role}`);
      const label = node("div", "message-label");
      label.append(node("span", "speaker-dot"), node("span", "", t(message.role)));
      const body = node("div", "message-body", message.content || t("emptyConversation"));
      card.append(label);
      if (message.thinking) {
        const details = node("details", "thinking-preview");
        details.append(node("summary", "", t("thinking")), node("pre", "", message.thinking));
        card.append(details);
      }
      card.append(body);
      fragment.append(card);
    }
    if (!data.messages.length) fragment.append(node("div", "empty-preview", t("emptyConversation")));
    $("previewMessages").replaceChildren(fragment);
    $("previewMessages").scrollTop = 0;
  } catch (error) {
    if (generation === state.previewRequest) $("previewMessages").replaceChildren(node("div", "list-empty", error.message));
  }
}

function renderAll() { renderStats(); renderList(); renderPreview(); }

async function downloadExport() {
  if (state.busy) return;
  if (!state.selected.size) return toast(t("chooseAtLeastOne"), true);
  setBusy(true);
  try {
    const response = await fetch("/api/export", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ indices: [...state.selected].sort((a, b) => a - b),
        branches: state.branches, include_thinking: $("includeThinking").checked,
        include_sources: $("includeSources").checked, model_override: $("modelOverride").value.trim() })
    });
    if (!response.ok) {
      const data = await response.json();
      throw new Error(data.error || t("exportFailed"));
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = t("exportName");
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
    toast(t("exportSuccess"));
  } catch (error) { toast(`${t("exportFailed")} ${error.message}`, true); }
  finally { setBusy(false); }
}

$("languageToggle").addEventListener("click", () => { state.lang = state.lang === "en" ? "ru" : "en"; localize(); });
$("browseButton").addEventListener("click", (event) => { event.stopPropagation(); $("fileInput").click(); });
$("dropzone").addEventListener("click", () => $("fileInput").click());
$("dropzone").addEventListener("keydown", (event) => { if (event.target === $("dropzone") && ["Enter", " "].includes(event.key)) { event.preventDefault(); $("fileInput").click(); } });
$("fileInput").addEventListener("change", (event) => loadFile(event.target.files?.[0]));
["dragenter", "dragover"].forEach((name) => $("dropzone").addEventListener(name, (event) => { event.preventDefault(); $("dropzone").classList.add("dragover"); }));
["dragleave", "drop"].forEach((name) => $("dropzone").addEventListener(name, (event) => { event.preventDefault(); $("dropzone").classList.remove("dragover"); }));
$("dropzone").addEventListener("drop", (event) => loadFile(event.dataTransfer.files?.[0]));
$("searchInput").addEventListener("input", renderList);
$("sortSelect").addEventListener("change", renderList);
$("selectVisible").addEventListener("click", () => { getVisibleChats().filter((chat) => chat.message_count !== 0 || chat.provider === "openwebui").forEach((chat) => state.selected.add(chat.index)); renderStats(); renderList(); });
$("selectOnly").addEventListener("click", () => { if (state.active !== null && (state.chats[state.active].message_count !== 0 || state.chats[state.active].provider === "openwebui")) { state.selected = new Set([state.active]); renderStats(); renderList(); } });
$("clearSelection").addEventListener("click", () => { state.selected.clear(); renderStats(); renderList(); });
$("branchSelect").addEventListener("change", () => { state.branches[state.active] = $("branchSelect").value; renderPreview(); });
$("exportButton").addEventListener("click", downloadExport);
localize();
