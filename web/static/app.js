const PAGE_META = {
  dashboard: ["Dashboard", "A live overview of your collection and current loans."],
  books: ["Books", "Add titles, search the catalogue and manage what you own."],
  issue: ["Issue / Return", "Lend a book to a borrower and take it back when it returns."],
  copies: ["Copies & Condition", "Track every physical copy and keep its condition up to date."],
};

const state = {
  page: "dashboard",
  theme: "dark",
  books: [],
  issues: [],
  copies: [],
  selectedBookSerial: null,
  selectedIssueId: null,
  selectedCopy: null,
  bookColSort: null,
  statusTimer: null,
};

function setStatus(message, level = "info") {
  const el = document.getElementById("statusBar");
  el.textContent = message;
  el.className = "status-bar" + (level === "success" ? " success" : level === "error" ? " error" : "");
  clearTimeout(state.statusTimer);
  state.statusTimer = setTimeout(() => {
    el.textContent = "Ready";
    el.className = "status-bar";
  }, 6000);
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.detail || `Request failed (${res.status})`);
  }
  return data;
}

function populateSelect(el, items, defaultVal) {
  el.replaceChildren();
  for (const item of items) {
    const opt = document.createElement("option");
    opt.value = item;
    opt.textContent = item;
    if (item === defaultVal) opt.selected = true;
    el.appendChild(opt);
  }
}

function renderRows(tbody, rows, emptyText, colSpan, onSelect, selectedKey, rowMetaFn) {
  tbody.replaceChildren();
  if (!rows.length) {
    const tr = document.createElement("tr");
    const td = document.createElement("td");
    td.colSpan = colSpan;
    td.className = "empty-row";
    td.textContent = emptyText;
    tr.appendChild(td);
    tbody.appendChild(tr);
    return;
  }
  for (const row of rows) {
    const meta = rowMetaFn(row);
    const tr = document.createElement("tr");
    if (meta.className) tr.className = meta.className;
    if (selectedKey !== null && meta.key === selectedKey) tr.classList.add("selected");
    meta.cells.forEach((cell) => {
      const td = document.createElement("td");
      if (typeof cell === "object" && cell !== null) {
        td.textContent = cell.text;
        if (cell.center) td.className = "center";
      } else {
        td.textContent = String(cell);
      }
      tr.appendChild(td);
    });
    if (onSelect) {
      tr.addEventListener("click", () => onSelect(row));
    }
    tbody.appendChild(tr);
  }
}

function applyTheme(name) {
  state.theme = name === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", state.theme);
  document.getElementById("themeToggle").textContent =
    state.theme === "dark" ? "☀ Light mode" : "☾ Dark mode";
}

function showPage(key) {
  if (!PAGE_META[key]) return;
  state.page = key;
  document.querySelectorAll(".nav button").forEach((b) => {
    b.classList.toggle("active", b.dataset.page === key);
  });
  document.querySelectorAll(".page").forEach((p) => {
    p.classList.toggle("active", p.id === `page-${key}`);
  });
  const [title, subtitle] = PAGE_META[key];
  document.getElementById("pageTitle").textContent = title;
  document.getElementById("pageSubtitle").textContent = subtitle;
}

async function refreshDashboard() {
  const data = await api("/api/dashboard");
  document.getElementById("dateLabel").textContent = data.today_display;
  document.getElementById("statBooks").textContent = data.stats.total_books;
  document.getElementById("statCopies").textContent = data.stats.total_copies;
  document.getElementById("statIssued").textContent = data.stats.issued_copies;
  document.getElementById("statAvailable").textContent = data.stats.available_copies;
  const overdueEl = document.getElementById("statOverdue");
  overdueEl.textContent = data.stats.overdue_issues;
  overdueEl.classList.toggle("alert", data.stats.overdue_issues > 0);

  renderRows(
    document.getElementById("overdueBody"),
    data.overdue,
    "Nothing is overdue.",
    4,
    null,
    null,
    (i) => ({
      key: i.issue_id,
      className: "row-late",
      cells: [i.title, i.borrower, i.due_date, `${i.days_overdue} d`],
    })
  );
  renderRows(
    document.getElementById("dueSoonBody"),
    data.due_soon,
    "No loans are due soon.",
    4,
    null,
    null,
    (i) => ({
      key: i.issue_id,
      className: i.days_remaining <= 1 ? "row-warn" : "",
      cells: [
        i.title,
        i.borrower,
        i.due_date,
        i.days_remaining === 0 ? "Today" : `${i.days_remaining} d`,
      ],
    })
  );
}

function renderBooksTable() {
  let rows = [...state.books];
  if (state.bookColSort) {
    const { col, desc } = state.bookColSort;
    rows.sort((a, b) => {
      const av = a[col];
      const bv = b[col];
      let cmp = 0;
      if (typeof av === "number" && typeof bv === "number") {
        cmp = av - bv;
      } else {
        cmp = String(av).localeCompare(String(bv), undefined, { numeric: true, sensitivity: "base" });
      }
      return desc ? -cmp : cmp;
    });
  }
  renderRows(
    document.getElementById("booksBody"),
    rows,
    "No books yet. Add your first title above.",
    7,
    (b) => {
      state.selectedBookSerial = b.serial_no;
      renderBooksTable();
    },
    state.selectedBookSerial,
    (b) => ({
      key: b.serial_no,
      className: b.total_copies > 0 && b.available_copies === 0 ? "row-warn" : "",
      cells: [
        b.serial_no,
        b.title,
        b.author,
        b.book_type,
        { text: b.total_copies, center: true },
        { text: b.issued_copies, center: true },
        { text: b.available_copies, center: true },
      ],
    })
  );
  document.getElementById("booksCount").textContent =
    `${rows.length} title${rows.length === 1 ? "" : "s"}`;
}

async function refreshBooks() {
  const q = document.getElementById("bookSearch").value;
  const sortBy = document.getElementById("bookSort").value;
  state.books = await api(`/api/books?q=${encodeURIComponent(q)}&sort_by=${encodeURIComponent(sortBy)}`);
  if (!state.books.some((b) => b.serial_no === state.selectedBookSerial)) {
    state.selectedBookSerial = null;
  }
  renderBooksTable();
}

function renderIssuesTable() {
  const needle = document.getElementById("issueFilter").value.trim().toLowerCase();
  const filtered = state.issues.filter((i) =>
    !needle ||
    [i.issue_id, i.copy_id, i.serial_no, i.title, i.borrower, i.due_date, i.status_text]
      .some((v) => String(v).toLowerCase().includes(needle))
  );
  renderRows(
    document.getElementById("issuesBody"),
    filtered,
    "No books are out on loan.",
    9,
    (i) => {
      state.selectedIssueId = i.issue_id;
      renderIssuesTable();
    },
    state.selectedIssueId,
    (i) => ({
      key: i.issue_id,
      className: i.days_overdue > 0 ? "row-late" : (i.days_remaining === 0 ? "row-warn" : ""),
      cells: [
        i.issue_id,
        i.copy_id,
        i.serial_no,
        i.title,
        i.borrower,
        i.issue_date,
        { text: i.days, center: true },
        i.due_date,
        i.status_text,
      ],
    })
  );
  document.getElementById("issuesCount").textContent =
    filtered.length === state.issues.length
      ? `${state.issues.length} on loan`
      : `${filtered.length} of ${state.issues.length} shown`;
}

async function refreshIssues() {
  state.issues = await api("/api/issues");
  if (!state.issues.some((i) => i.issue_id === state.selectedIssueId)) {
    state.selectedIssueId = null;
  }
  renderIssuesTable();
  await updateIssueHint();
}

function renderCopiesTable() {
  const needle = document.getElementById("copyFilter").value.trim().toLowerCase();
  const filtered = state.copies.filter((c) =>
    !needle ||
    [c.copy_id, c.serial_no, c.title, c.condition, c.issued ? "Issued" : "In library"]
      .some((v) => String(v).toLowerCase().includes(needle))
  );
  renderRows(
    document.getElementById("copiesBody"),
    filtered,
    "No copies yet. Add a book to create copies.",
    5,
    (c) => {
      state.selectedCopy = c;
      document.getElementById("selectedCopyLabel").textContent =
        `Copy #${c.copy_id} - ${c.title} (currently ${c.condition})`;
      document.getElementById("updateCopyCond").value = c.condition;
      renderCopiesTable();
    },
    state.selectedCopy ? state.selectedCopy.copy_id : null,
    (c) => ({
      key: c.copy_id,
      className: c.condition === "Lost" ? "row-late" : (c.condition === "Damaged" ? "row-warn" : ""),
      cells: [c.copy_id, c.serial_no, c.title, c.condition, c.issued ? "Issued" : "In library"],
    })
  );
  document.getElementById("copiesCount").textContent =
    filtered.length === state.copies.length
      ? `${state.copies.length} cop${state.copies.length === 1 ? "y" : "ies"}`
      : `${filtered.length} of ${state.copies.length} shown`;
}

async function refreshCopies() {
  state.copies = await api("/api/copies");
  if (state.selectedCopy) {
    state.selectedCopy = state.copies.find((c) => c.copy_id === state.selectedCopy.copy_id) || null;
  }
  if (!state.selectedCopy) {
    document.getElementById("selectedCopyLabel").textContent = "Select a copy in the table to manage it.";
  }
  renderCopiesTable();
}

async function refreshAll() {
  try {
    await Promise.all([refreshDashboard(), refreshBooks(), refreshIssues(), refreshCopies()]);
  } catch (err) {
    setStatus(err.message, "error");
  }
}

let hintTimer = null;
async function updateIssueHint() {
  const serial = document.getElementById("issueSerial").value.trim();
  const days = document.getElementById("issueDays").value.trim();
  const hint = document.getElementById("issueHint");
  if (!serial) {
    hint.textContent = "Enter a serial no. to see availability.";
    hint.className = "hint";
    return;
  }
  try {
    const s = await api(`/api/books/${encodeURIComponent(serial)}?days=${encodeURIComponent(days || "14")}`);
    hint.textContent = `${s.title} - ${s.available_copies} of ${s.total_copies} cop${s.total_copies === 1 ? "y" : "ies"} available - due ${s.preview_due_date}`;
    hint.className = "hint " + (s.available_copies ? "ok" : "warn");
  } catch (_err) {
    hint.textContent = "No book with that serial no.";
    hint.className = "hint bad";
  }
}

async function init() {
  try {
    const meta = await api("/api/meta");
    document.getElementById("dateLabel").textContent = meta.today_display;
    document.getElementById("versionNote").textContent = `v${meta.app_version} · Ctrl+1–4`;
    document.getElementById("dueSoonTitle").textContent = `Due in the next ${meta.due_soon_days} days`;
    populateSelect(document.getElementById("bookType"), meta.book_types, meta.book_types[0]);
    populateSelect(document.getElementById("bookCondition"), meta.conditions, meta.default_condition);
    populateSelect(document.getElementById("bookSort"), meta.sort_options, meta.default_sort);
    populateSelect(document.getElementById("returnCond"), meta.conditions, meta.default_condition);
    populateSelect(document.getElementById("updateCopyCond"), meta.conditions, meta.default_condition);
    populateSelect(document.getElementById("addCopiesCond"), meta.conditions, meta.default_condition);
    document.getElementById("issueDays").value = meta.default_loan_days;
    applyTheme(meta.theme);
    await refreshAll();
  } catch (err) {
    setStatus(err.message, "error");
  }
}

// Navigation
document.querySelectorAll(".nav button").forEach((btn) => {
  btn.addEventListener("click", () => showPage(btn.dataset.page));
});
document.addEventListener("keydown", (e) => {
  if (e.ctrlKey && ["1", "2", "3", "4"].includes(e.key)) {
    e.preventDefault();
    showPage(["dashboard", "books", "issue", "copies"][Number(e.key) - 1]);
  }
});

// Theme toggle
document.getElementById("themeToggle").addEventListener("click", async () => {
  const next = state.theme === "dark" ? "light" : "dark";
  applyTheme(next);
  try {
    await api("/api/settings/theme", { method: "PUT", body: JSON.stringify({ theme: next }) });
  } catch (err) {
    setStatus(`Theme changed, but could not be saved: ${err.message}`, "error");
  }
});

// Books events
document.getElementById("addBookForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const copies = document.getElementById("bookCopies").value;
    const book = await api("/api/books", {
      method: "POST",
      body: JSON.stringify({
        serial_no: document.getElementById("bookSerial").value,
        title: document.getElementById("bookTitle").value,
        author: document.getElementById("bookAuthor").value,
        book_type: document.getElementById("bookType").value,
        copies,
        condition: document.getElementById("bookCondition").value,
      }),
    });
    document.getElementById("bookSerial").value = "";
    document.getElementById("bookTitle").value = "";
    document.getElementById("bookAuthor").value = "";
    document.getElementById("bookCopies").value = "1";
    setStatus(`Added '${book.title}' (${book.book_type}) with ${copies} cop${copies === "1" ? "y" : "ies"}.`, "success");
    await refreshAll();
  } catch (err) {
    setStatus(err.message, "error");
  }
});

document.getElementById("bookSearch").addEventListener("input", () => {
  refreshBooks().catch((err) => setStatus(err.message, "error"));
});
document.getElementById("clearBookSearch").addEventListener("click", () => {
  document.getElementById("bookSearch").value = "";
  refreshBooks().catch((err) => setStatus(err.message, "error"));
});
document.getElementById("bookSort").addEventListener("change", () => {
  state.bookColSort = null;
  refreshBooks().catch((err) => setStatus(err.message, "error"));
});
document.querySelectorAll("th[data-book-col]").forEach((th) => {
  th.addEventListener("click", () => {
    const col = th.dataset.bookCol;
    const desc = state.bookColSort && state.bookColSort.col === col ? !state.bookColSort.desc : false;
    state.bookColSort = { col, desc };
    renderBooksTable();
  });
});

document.getElementById("deleteBookBtn").addEventListener("click", async () => {
  if (!state.selectedBookSerial) {
    setStatus("Click a book in the table first.", "error");
    return;
  }
  const book = state.books.find((b) => b.serial_no === state.selectedBookSerial);
  const label = book ? `'${book.title}' (Serial No. ${book.serial_no})` : state.selectedBookSerial;
  if (!confirm(`Delete ${label} and all its copy/issue history?`)) return;
  try {
    const deleted = await api(`/api/books/${encodeURIComponent(state.selectedBookSerial)}`, { method: "DELETE" });
    state.selectedBookSerial = null;
    setStatus(`Deleted '${deleted.title}'.`, "success");
    await refreshAll();
  } catch (err) {
    setStatus(err.message, "error");
  }
});

// Issue / Return events
["issueSerial", "issueDays"].forEach((id) => {
  document.getElementById(id).addEventListener("input", () => {
    clearTimeout(hintTimer);
    hintTimer = setTimeout(updateIssueHint, 120);
  });
});

document.getElementById("issueForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const receipt = await api("/api/issues", {
      method: "POST",
      body: JSON.stringify({
        serial_no: document.getElementById("issueSerial").value,
        borrower: document.getElementById("issueBorrower").value,
        days: document.getElementById("issueDays").value,
      }),
    });
    document.getElementById("issueSerial").value = "";
    document.getElementById("issueBorrower").value = "";
    setStatus(`Issued to ${receipt.borrower}. Due date: ${receipt.due_date}.`, "success");
    await refreshAll();
  } catch (err) {
    setStatus(err.message, "error");
  }
});

document.getElementById("issueFilter").addEventListener("input", renderIssuesTable);
document.getElementById("returnBtn").addEventListener("click", async () => {
  if (!state.selectedIssueId) {
    setStatus("Click a loan row in the table first.", "error");
    return;
  }
  try {
    await api(`/api/issues/${state.selectedIssueId}/return`, {
      method: "POST",
      body: JSON.stringify({ condition: document.getElementById("returnCond").value }),
    });
    state.selectedIssueId = null;
    setStatus("Book returned and condition updated.", "success");
    await refreshAll();
  } catch (err) {
    setStatus(err.message, "error");
  }
});

// Copies events
document.getElementById("copyFilter").addEventListener("input", renderCopiesTable);
document.getElementById("updateCopyBtn").addEventListener("click", async () => {
  if (!state.selectedCopy) {
    setStatus("Click a copy in the table first.", "error");
    return;
  }
  const cond = document.getElementById("updateCopyCond").value;
  try {
    await api(`/api/copies/${state.selectedCopy.copy_id}/condition`, {
      method: "PATCH",
      body: JSON.stringify({ condition: cond }),
    });
    setStatus(`Copy #${state.selectedCopy.copy_id} marked ${cond}.`, "success");
    await refreshAll();
  } catch (err) {
    setStatus(err.message, "error");
  }
});

document.getElementById("addCopiesBtn").addEventListener("click", async () => {
  if (!state.selectedCopy) {
    setStatus("Click a copy in the table first.", "error");
    return;
  }
  const count = document.getElementById("addCopiesCount").value;
  const condition = document.getElementById("addCopiesCond").value;
  try {
    const res = await api(`/api/books/${encodeURIComponent(state.selectedCopy.serial_no)}/copies`, {
      method: "POST",
      body: JSON.stringify({ count, condition }),
    });
    setStatus(`Added ${res.added} cop${res.added === 1 ? "y" : "ies"} of '${state.selectedCopy.title}'.`, "success");
    await refreshAll();
  } catch (err) {
    setStatus(err.message, "error");
  }
});

init();
