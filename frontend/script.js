const chatForm = document.getElementById("chatForm");
const messageInput = document.getElementById("messageInput");
const chatMessages = document.getElementById("chatMessages");
const suggestionButtons = document.querySelectorAll("[data-command]");
const welcomeTime = document.getElementById("welcomeTime");
const containersList = document.getElementById("containersList");
const containersMeta = document.getElementById("containersMeta");
const summaryTotal = document.getElementById("summaryTotal");
const summaryRunning = document.getElementById("summaryRunning");
const summaryStopped = document.getElementById("summaryStopped");
const refreshContainersButton = document.getElementById("refreshContainers");

const CONTAINER_REFRESH_MS = 5000;
const REFRESH_COMMANDS = new Set([
  "/deploy",
  "/list",
  "/restart",
  "/cleanup",
  "/status",
]);

welcomeTime.textContent = formatTime();

suggestionButtons.forEach((button) => {
  button.addEventListener("click", () => {
    messageInput.value = button.dataset.command;
    messageInput.focus();
  });
});

refreshContainersButton.addEventListener("click", () => {
  fetchContainers(true);
});

containersList.addEventListener("click", async (event) => {
  const button = event.target.closest(".stop-container");
  if (!button) {
    return;
  }

  const { id, name } = button.dataset;
  button.disabled = true;
  button.textContent = "Stopping...";

  try {
    const response = await fetch(`/api/containers/${id}/stop`, {
      method: "POST",
    });
    const payload = await response.json();

    if (!response.ok) {
      appendMessage("bot", payload.message || "Unable to stop the container.");
    } else {
      appendBotResponse({
        message: payload.text || payload.message,
        data: payload,
      });
    }
  } catch (error) {
    appendMessage("bot", `Unable to stop container ${name}.`);
  } finally {
    await fetchContainers(true);
  }
});

chatForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const message = messageInput.value.trim();
  if (!message) {
    return;
  }

  appendMessage("user", message);
  messageInput.value = "";

  const loadingMessage = appendLoadingMessage();

  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ message }),
    });

    const payload = await response.json();
    loadingMessage.remove();

    if (!response.ok) {
      appendMessage("bot", payload.error || payload.message || "Something went wrong.");
      return;
    }

    appendBotResponse(payload);

    if (REFRESH_COMMANDS.has(payload.command)) {
      await fetchContainers(true);
    }
  } catch (error) {
    loadingMessage.remove();
    appendMessage("bot", "Unable to contact the backend. Please check if the server is running.");
  }
});

async function fetchContainers(showRefreshingState = false) {
  if (showRefreshingState) {
    containersMeta.textContent = "Refreshing container inventory...";
  }

  try {
    const response = await fetch("/api/containers");
    const payload = await response.json();

    if (!response.ok) {
      renderContainers([]);
      updateSummary({ total: 0, running: 0, stopped: 0 });
      containersMeta.textContent =
        payload.message || "Docker is unavailable. Start Docker and refresh.";
      return;
    }

    renderContainers(payload.containers || []);
    updateSummary(payload.summary || { total: 0, running: 0, stopped: 0 });
    containersMeta.textContent = `${payload.message} Last checked at ${formatTime()}`;
  } catch (error) {
    renderContainers([]);
    updateSummary({ total: 0, running: 0, stopped: 0 });
    containersMeta.textContent =
      "Unable to load containers. Make sure the backend and Docker are running.";
  }
}

function updateSummary(summary) {
  summaryTotal.textContent = summary.total ?? 0;
  summaryRunning.textContent = summary.running ?? 0;
  summaryStopped.textContent = summary.stopped ?? 0;
}

function renderContainers(containers) {
  containersList.innerHTML = "";

  if (!containers.length) {
    containersList.innerHTML = `
      <article class="empty-state">
        <p>No active containers.</p>
        <span>Run /deploy to launch your first ChatOps container.</span>
      </article>
    `;
    return;
  }

  containers.forEach((container) => {
    const article = document.createElement("article");
    article.className = "container-card";

    const statusClass = container.status === "running" ? "running" : "stopped";
    const stopButton =
      container.status === "running"
        ? `<button class="stop-container" type="button" data-id="${container.id}" data-name="${container.name}">Stop</button>`
        : `<button class="stop-container muted" type="button" disabled>Stopped</button>`;

    article.innerHTML = `
      <div class="container-card-top">
        <div>
          <h3>${container.name}</h3>
          <p>${container.image}</p>
        </div>
        <span class="status-badge ${statusClass}">
          <span class="status-dot"></span>
          ${container.status}
        </span>
      </div>
      <dl class="container-meta-grid">
        <div>
          <dt>Port</dt>
          <dd>${container.port ? `http://localhost:${container.port}` : "Not exposed"}</dd>
        </div>
        <div>
          <dt>Container ID</dt>
          <dd>${container.short_id}</dd>
        </div>
      </dl>
      <div class="container-actions">
        ${stopButton}
      </div>
    `;

    containersList.appendChild(article);
  });
}

function appendMessage(role, text) {
  const article = document.createElement("article");
  article.className = `message ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  const paragraph = document.createElement("p");
  paragraph.textContent = text;

  const timestamp = document.createElement("span");
  timestamp.className = "timestamp";
  timestamp.textContent = formatTime();

  bubble.append(paragraph, timestamp);
  article.appendChild(bubble);
  chatMessages.appendChild(article);
  scrollToBottom();

  return article;
}

function appendBotResponse(payload) {
  const article = document.createElement("article");
  article.className = "message bot";

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  const paragraph = document.createElement("p");
  paragraph.textContent = payload.message;
  bubble.appendChild(paragraph);

  const data = payload.data || {};

  if (data.details) {
    const details = document.createElement("p");
    details.textContent = data.details;
    details.className = "detail-copy";
    bubble.appendChild(details);
  }

  if (data.stats) {
    const stats = document.createElement("ul");
    stats.className = "meta-list";
    stats.innerHTML = `
      <li>Total containers: ${data.stats.total_containers}</li>
      <li>Running containers: ${data.stats.running_containers}</li>
      <li>Docker version: ${data.stats.docker_version}</li>
    `;
    bubble.appendChild(stats);
  }

  if (data.service) {
    const service = document.createElement("p");
    service.textContent = `Container: ${data.service}`;
    service.className = "detail-copy";
    bubble.appendChild(service);
  }

  if (data.container) {
    const deployment = document.createElement("ul");
    deployment.className = "meta-list";
    deployment.innerHTML = `
      <li>Name: ${data.container.name}</li>
      <li>Status: ${data.container.status}</li>
      <li>Port: ${data.container.port ? `http://localhost:${data.container.port}` : "Not exposed"}</li>
    `;
    bubble.appendChild(deployment);
  }

  if (data.containers) {
    const containers = document.createElement("ul");
    containers.className = "meta-list";

    data.containers.forEach((container) => {
      const item = document.createElement("li");
      item.textContent = `${container.name} | ${container.status} | ${
        container.port ? `http://localhost:${container.port}` : "Not exposed"
      }`;
      containers.appendChild(item);
    });

    bubble.appendChild(containers);
  }

  if (data.logs) {
    const logs = document.createElement("ul");
    logs.className = "meta-list";

    data.logs.forEach((entry) => {
      const item = document.createElement("li");
      item.textContent = entry;
      logs.appendChild(item);
    });

    bubble.appendChild(logs);
  }

  if (data.removed && data.removed.length) {
    const removed = document.createElement("ul");
    removed.className = "meta-list";

    data.removed.forEach((name) => {
      const item = document.createElement("li");
      item.textContent = name;
      removed.appendChild(item);
    });

    bubble.appendChild(removed);
  }

  const timestamp = document.createElement("span");
  timestamp.className = "timestamp";
  timestamp.textContent = data.timestamp || formatTime();
  bubble.appendChild(timestamp);

  article.appendChild(bubble);
  chatMessages.appendChild(article);
  scrollToBottom();
}

function appendLoadingMessage() {
  const article = document.createElement("article");
  article.className = "message bot";

  const bubble = document.createElement("div");
  bubble.className = "bubble";

  const loading = document.createElement("div");
  loading.className = "typing-indicator";
  loading.innerHTML = "<span></span><span></span><span></span>";

  const label = document.createElement("p");
  label.textContent = "Bot is processing the Docker command...";
  label.className = "detail-copy";

  bubble.append(label, loading);
  article.appendChild(bubble);
  chatMessages.appendChild(article);
  scrollToBottom();

  return article;
}

function scrollToBottom() {
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function formatTime() {
  return new Date().toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
  });
}

fetchContainers();
setInterval(() => {
  fetchContainers();
}, CONTAINER_REFRESH_MS);
