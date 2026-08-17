const authSection = document.getElementById("auth-section");
const loginBtn = document.getElementById("login-btn");
const form = document.getElementById("collect-form");
const submitBtn = document.getElementById("submit-btn");
const spreadsheetSelect = document.getElementById("spreadsheet-select");
const spreadsheetIdInput = document.getElementById("spreadsheet-id");
const statusEl = document.getElementById("status");
const resultEl = document.getElementById("result");

function showStatus(text) {
  statusEl.hidden = false;
  statusEl.textContent = text;
}

function hideStatus() {
  statusEl.hidden = true;
}

function showResult(html, isError) {
  resultEl.hidden = false;
  resultEl.classList.toggle("error", Boolean(isError));
  resultEl.innerHTML = html;
}

async function init() {
  const statusResp = await fetch("/api/auth/status");
  const status = await statusResp.json();

  if (!status.authenticated) {
    authSection.hidden = false;
    form.querySelectorAll("input, select, button").forEach((el) => (el.disabled = true));
    loginBtn.disabled = false;
    return;
  }

  await loadSpreadsheets();
}

loginBtn.addEventListener("click", () => {
  window.location.href = "/api/auth/login";
});

async function loadSpreadsheets() {
  try {
    const resp = await fetch("/api/spreadsheets");
    if (!resp.ok) return;
    const data = await resp.json();
    for (const sheet of data.spreadsheets) {
      const opt = document.createElement("option");
      opt.value = sheet.id;
      opt.textContent = sheet.name;
      spreadsheetSelect.appendChild(opt);
    }
  } catch (err) {
    console.warn("スプレッドシート一覧の取得に失敗しました", err);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideStatus();
  resultEl.hidden = true;

  const spreadsheetId = spreadsheetIdInput.value.trim() || spreadsheetSelect.value;
  if (!spreadsheetId) {
    showResult("出力先のスプレッドシートを選択するか、スプレッドシートIDを入力してください。", true);
    return;
  }

  const payload = {
    area: document.getElementById("area").value.trim(),
    business_type: document.getElementById("business_type").value.trim(),
    count: parseInt(document.getElementById("count").value, 10) || 20,
    spreadsheet_id: spreadsheetId,
  };

  submitBtn.disabled = true;
  showStatus("収集中です。しばらくお待ちください…");

  try {
    const resp = await fetch("/api/collect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();

    if (!resp.ok) {
      throw new Error(data.detail || "収集に失敗しました。");
    }

    hideStatus();
    showResult(
      `${data.message}<br/><a href="${data.spreadsheet_url}" target="_blank" rel="noopener">スプレッドシートを開く</a>`,
      false
    );
  } catch (err) {
    hideStatus();
    showResult(err.message, true);
  } finally {
    submitBtn.disabled = false;
  }
});

init();
