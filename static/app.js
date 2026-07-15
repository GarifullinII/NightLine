const fieldLabels = {
  request_summary: "Суть",
  deal_type: "Тип сделки",
  property_location: "Объект",
  urgency: "Срочность",
  client_name: "Клиент",
  phone: "Телефон",
  preferred_contact_time: "Время связи",
};

const state = {
  sessionId: null,
  recognition: null,
  recording: false,
  sending: false,
};

const messages = document.querySelector("#messages");
const fields = document.querySelector("#fields");
const composer = document.querySelector("#composer");
const input = document.querySelector("#messageInput");
const micBtn = document.querySelector("#micBtn");
const micIcon = document.querySelector("#micIcon");
const speechNote = document.querySelector("#speechNote");
const resultJson = document.querySelector("#resultJson");
const sessionLabel = document.querySelector("#sessionLabel");
const newSessionBtn = document.querySelector("#newSessionBtn");
const llmStatus = document.querySelector("#llmStatus");
const submitBtn = composer.querySelector("button[type='submit']");

function appendMessage(role, content) {
  const node = document.createElement("div");
  node.className = `message ${role}`;
  const roleNode = document.createElement("span");
  roleNode.className = "role";
  roleNode.textContent = role === "assistant" ? "Бот" : "Клиент";
  const textNode = document.createElement("div");
  textNode.textContent = content;
  node.append(roleNode, textNode);
  messages.appendChild(node);
  messages.scrollTop = messages.scrollHeight;
}

function renderFields(nextState) {
  fields.innerHTML = "";
  const values = nextState.fields || {};

  const priorityRow = document.createElement("div");
  const priorityDt = document.createElement("dt");
  const priorityDd = document.createElement("dd");
  priorityDt.textContent = "Приоритет";
  priorityDd.textContent = nextState.priority_label || "Обычный";
  priorityRow.append(priorityDt, priorityDd);
  fields.appendChild(priorityRow);

  Object.entries(fieldLabels).forEach(([key, label]) => {
    const row = document.createElement("div");
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = label;
    dd.textContent = values[key] || "нужно уточнить";
    if (!values[key]) dd.className = "missing";
    row.append(dt, dd);
    fields.appendChild(row);
  });

  if (Array.isArray(values.client_questions) && values.client_questions.length > 0) {
    const row = document.createElement("div");
    const dt = document.createElement("dt");
    const dd = document.createElement("dd");
    dt.textContent = "Доп. вопросы";
    dd.textContent = values.client_questions.join("; ");
    row.append(dt, dd);
    fields.appendChild(row);
  }

  if (nextState.llm_error) {
    llmStatus.textContent = `LLM: ошибка (${nextState.llm_error})`;
  } else {
    llmStatus.textContent = nextState.llm_enabled
      ? `LLM: ${nextState.llm_provider}`
      : "LLM: локальная логика";
  }
}

function setSending(isSending) {
  state.sending = isSending;
  input.disabled = isSending;
  if (submitBtn) submitBtn.disabled = isSending;
  if (state.recognition) micBtn.disabled = isSending;
  newSessionBtn.disabled = isSending;
}

async function startSession() {
  if (state.sending) return;
  const response = await fetch("/api/session", { method: "POST" });
  const data = await response.json();
  state.sessionId = data.session_id;
  messages.innerHTML = "";
  resultJson.textContent = "{}";
  sessionLabel.textContent = `Сессия ${state.sessionId.slice(0, 8)}`;
  appendMessage("assistant", data.assistant_reply);
  renderFields(data.state);
}

async function sendMessage(text, inputMode = "text") {
  const value = text.trim();
  if (!value || !state.sessionId || state.sending) return;

  appendMessage("user", value);
  input.value = "";
  setSending(true);

  try {
    const response = await fetch("/api/message", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        session_id: state.sessionId,
        text: value,
        input_mode: inputMode,
      }),
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    if (data.session_id && data.session_id !== state.sessionId) {
      state.sessionId = data.session_id;
      sessionLabel.textContent = `Сессия ${state.sessionId.slice(0, 8)}`;
    }
    appendMessage("assistant", data.assistant_reply);
    renderFields(data.state);

    if (data.request_record) {
      resultJson.textContent = JSON.stringify(data.request_record, null, 2);
    }
  } catch (error) {
    appendMessage("assistant", "Не удалось отправить сообщение. Проверьте сервер и попробуйте еще раз.");
  } finally {
    setSending(false);
  }
}

function setupSpeechRecognition() {
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRecognition) {
    speechNote.textContent = "Голосовой ввод недоступен в этом браузере. Используйте текстовое поле.";
    micBtn.disabled = true;
    return;
  }

  const recognition = new SpeechRecognition();
  recognition.lang = "ru-RU";
  recognition.interimResults = true;
  recognition.continuous = false;

  recognition.onstart = () => {
    state.recording = true;
    micBtn.classList.add("recording");
    micIcon.textContent = "■";
    speechNote.textContent = "Слушаю...";
  };

  recognition.onresult = (event) => {
    let transcript = "";
    for (let index = event.resultIndex; index < event.results.length; index += 1) {
      transcript += event.results[index][0].transcript;
    }
    input.value = transcript.trim();
    if (event.results[event.results.length - 1].isFinal) {
      sendMessage(input.value, "voice");
    }
  };

  recognition.onerror = (event) => {
    speechNote.textContent = `Ошибка голосового ввода: ${event.error}`;
  };

  recognition.onend = () => {
    state.recording = false;
    micBtn.classList.remove("recording");
    micIcon.textContent = "●";
    if (!speechNote.textContent.startsWith("Ошибка")) {
      speechNote.textContent = "";
    }
  };

  state.recognition = recognition;
}

composer.addEventListener("submit", (event) => {
  event.preventDefault();
  sendMessage(input.value, "text");
});

micBtn.addEventListener("click", () => {
  if (state.sending) return;
  if (!state.recognition) return;
  if (state.recording) {
    state.recognition.stop();
    return;
  }
  state.recognition.start();
});

newSessionBtn.addEventListener("click", startSession);

setupSpeechRecognition();
startSession();
