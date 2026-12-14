/* KathaVault UI. Talks to the async Library client in db.js (backed by Python + SQLite). */
const PAGE_META = {
  dashboard: ["Dashboard", "A live overview of your collection and current loans."],
  books: ["Books", "Add titles, search the catalogue and manage what you own."],
  issue: ["Issue / Return", "Lend a book to a borrower and take it back when it returns."],
  copies: ["Copies & Condition", "Track every physical copy and keep its condition up to date."],
  history: ["Loan history", "Every loan ever made, active and returned."],
};
const PAGE_FILES = {
  dashboard: "index.html",
  books: "books.html",
  issue: "issue.html",
  copies: "copies.html",
  history: "history.html",
};
const PAGE_ORDER = ["dashboard", "books", "issue", "copies", "history"];
const C = Library.CONFIG;

const state = {
  page: document.body.dataset.page || "dashboard",
  theme: "dark",
  books: [],
  issues: [],
  copies: [],
  selectedBookSerial: null,
  selectedIssueId: null,
  selectedCopy: null,
  bookColSort: null,
  statusTimer: null,
  hintRequestSeq: 0,
};

const $ = (id) => document.getElementById(id);

function setStatus(message, level = "info") {
  const el = $("statusBar");
  if (!el) return;
  el.textContent = message;
  el.className = "status-bar" + (level === "success" ? " success" : level === "error" ? " error" : "");
  clearTimeout(state.statusTimer);
  state.statusTimer = setTimeout(() => {
    el.textContent = "Ready";
    el.className = "status-bar";
  }, 6000);
}

// Run an action (sync or async), show any error in the status bar.
async function attempt(fn) {
  try {
    return await fn();
  } catch (err) {
    setStatus(err.message || String(err), "error");
  }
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
        if (cell.center) td.classList.add("center");
        if (cell.className) td.classList.add(cell.className);
      } else {
        td.textContent = String(cell);
      }
      tr.appendChild(td);
    });
    if (onSelect) tr.addEventListener("click", () => onSelect(row));
    tbody.appendChild(tr);
  }
}

function applyTheme(name) {
  state.theme = name === "light" ? "light" : "dark";
  document.documentElement.setAttribute("data-theme", state.theme);
  const toggle = $("themeToggle");
  if (toggle) toggle.textContent = state.theme === "dark" ? "☀ Light mode" : "☾ Dark mode";
}

function navigateToPage(key) {
  const target = PAGE_FILES[key];
  if (!target || key === state.page) return;
  window.location.href = target;
}

function downloadCsv(filename, text) {
  const clean = text.startsWith("\ufeff") ? text : "\ufeff" + text;
  const blob = new Blob([clean], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// ---------------------------------------------------------------- Dashboard
async function refreshDashboard() {
  const [stats, overdue, dueSoon] = await Promise.all([
    Library.getStats(),
    Library.listOverdue(),
    Library.listDueSoon(),
  ]);
  $("statBooks").textContent = stats.total_books;
  $("statCopies").textContent = stats.total_copies;
  $("statIssued").textContent = stats.issued_copies;
  $("statAvailable").textContent = stats.available_copies;
  $("statOverdue").textContent = stats.overdue_issues;
  $("statOverdue").classList.toggle("alert", stats.overdue_issues > 0);

  renderRows($("overdueBody"), overdue, "Nothing is overdue.", 4, null, null, (i) => ({
    key: i.issue_id,
    className: "row-late",
    cells: [i.title, i.borrower, i.due_date, `${i.days_overdue} d`],
  }));
  renderRows($("dueSoonBody"), dueSoon, "No loans are due soon.", 4, null, null, (i) => ({
    key: i.issue_id,
    className: i.days_remaining <= 1 ? "row-warn" : "",
    cells: [i.title, i.borrower, i.due_date, i.days_remaining === 0 ? "Today" : `${i.days_remaining} d`],
  }));
}

async function initDashboard() {
  $("dueSoonTitle").textContent = `Due in the next ${C.DUE_SOON_DAYS} days`;
  await refreshDashboard();
}

// -------------------------------------------------------------------- Books
function renderBooksTable() {
  const rows = [...state.books];
  if (state.bookColSort) {
    const { col, desc } = state.bookColSort;
    rows.sort((a, b) => {
      const av = a[col], bv = b[col];
      const cmp = typeof av === "number" && typeof bv === "number"
        ? av - bv
        : String(av).localeCompare(String(bv), undefined, { numeric: true, sensitivity: "base" });
      return desc ? -cmp : cmp;
    });
  }
  renderRows($("booksBody"), rows, "No books yet. Add your first title above.", 7,
    (b) => { state.selectedBookSerial = b.serial_no; renderBooksTable(); },
    state.selectedBookSerial,
    (b) => ({
      key: b.serial_no,
      className: b.total_copies > 0 && b.available_copies === 0 ? "row-warn" : "",
      cells: [
        b.serial_no, b.title, b.author, b.book_type,
        { text: b.total_copies, center: true },
        { text: b.issued_copies, center: true },
        { text: b.available_copies, center: true },
      ],
    }));
  $("booksCount").textContent = `${rows.length} title${rows.length === 1 ? "" : "s"}`;
}

async function refreshBooks() {
  state.books = await Library.searchBooks($("bookSearch").value, $("bookSort").value);
  if (!state.books.some((b) => b.serial_no === state.selectedBookSerial)) state.selectedBookSerial = null;
  renderBooksTable();
}

async function initBooks() {
  populateSelect($("bookType"), C.BOOK_TYPES, C.BOOK_TYPES[0]);
  populateSelect($("bookCondition"), C.CONDITIONS, C.DEFAULT_CONDITION);
  populateSelect($("bookSort"), Object.keys(C.SORT_OPTIONS), C.DEFAULT_SORT);

  $("addBookForm").addEventListener("submit", (e) => {
    e.preventDefault();
    attempt(async () => {
      const copies = $("bookCopies").value;
      const book = await Library.addBook(
        $("bookSerial").value, $("bookTitle").value, $("bookAuthor").value,
        $("bookType").value, copies, $("bookCondition").value);
      $("bookSerial").value = "";
      $("bookTitle").value = "";
      $("bookAuthor").value = "";
      $("bookCopies").value = "1";
      setStatus(`Added '${book.title}' (${book.book_type}) with ${copies} cop${copies === "1" ? "y" : "ies"}.`, "success");
      await refreshBooks();
    });
  });
  $("bookSearch").addEventListener("input", () => attempt(refreshBooks));
  $("clearBookSearch").addEventListener("click", () => { $("bookSearch").value = ""; attempt(refreshBooks); });
  $("bookSort").addEventListener("change", () => { state.bookColSort = null; attempt(refreshBooks); });
  document.querySelectorAll("th[data-book-col]").forEach((th) =>
    th.addEventListener("click", () => {
      const col = th.dataset.bookCol;
      const desc = state.bookColSort && state.bookColSort.col === col ? !state.bookColSort.desc : false;
      state.bookColSort = { col, desc };
      renderBooksTable();
    }));
  $("deleteBookBtn").addEventListener("click", () => {
    if (!state.selectedBookSerial) return setStatus("Click a book in the table first.", "error");
    const book = state.books.find((b) => b.serial_no === state.selectedBookSerial);
    const label = book ? `'${book.title}' (Serial No. ${book.serial_no})` : state.selectedBookSerial;
    if (!confirm(`Delete ${label} and all its copy/issue history?`)) return;
    attempt(async () => {
      const deleted = await Library.deleteBook(state.selectedBookSerial);
      state.selectedBookSerial = null;
      setStatus(`Deleted '${deleted.title}'.`, "success");
      await refreshBooks();
    });
  });

  await refreshBooks();
}

// ------------------------------------------------------------------- Issues
function renderIssuesTable() {
  const needle = $("issueFilter").value.trim().toLowerCase();
  const filtered = state.issues.filter((i) =>
    !needle ||
    [i.issue_id, i.copy_id, i.serial_no, i.title, i.borrower, i.due_date, i.status_text]
      .some((v) => String(v).toLowerCase().includes(needle)));
  renderRows($("issuesBody"), filtered, "No books are out on loan.", 9,
    (i) => { state.selectedIssueId = i.issue_id; renderIssuesTable(); },
    state.selectedIssueId,
    (i) => ({
      key: i.issue_id,
      className: i.days_overdue > 0 ? "row-late" : (i.days_remaining === 0 ? "row-warn" : ""),
      cells: [i.issue_id, i.copy_id, i.serial_no, i.title, i.borrower, i.issue_date,
        { text: i.days, center: true }, i.due_date, i.status_text],
    }));
  $("issuesCount").textContent = filtered.length === state.issues.length
    ? `${state.issues.length} on loan`
    : `${filtered.length} of ${state.issues.length} shown`;
}

async function updateIssueHint() {
  const serial = $("issueSerial").value.trim();
  const days = $("issueDays").value.trim();
  const hint = $("issueHint");
  const reqId = ++state.hintRequestSeq;

  if (!serial) {
    hint.textContent = "Enter a serial no. to see availability.";
    hint.className = "hint";
    return;
  }

  let s;
  try {
    s = await Library.getAvailability(serial);
  } catch (err) {
    if (reqId !== state.hintRequestSeq) return;
    hint.textContent = err.message || "Could not check availability.";
    hint.className = "hint bad";
    return;
  }
  if (reqId !== state.hintRequestSeq) return;

  if (!s) {
    hint.textContent = "No book with that serial no.";
    hint.className = "hint bad";
    return;
  }
  let due;
  try { due = Library.computeDueDate(days || C.DEFAULT_LOAN_DAYS); }
  catch (_e) { due = Library.addDays(Library.today(), C.DEFAULT_LOAN_DAYS); }
  hint.textContent = `${s.title} - ${s.available_copies} of ${s.total_copies} cop${s.total_copies === 1 ? "y" : "ies"} available - due ${due}`;
  hint.className = "hint " + (s.available_copies ? "ok" : "warn");
}

async function refreshIssues() {
  state.issues = await Library.listActiveIssues();
  if (!state.issues.some((i) => i.issue_id === state.selectedIssueId)) state.selectedIssueId = null;
  renderIssuesTable();
  await updateIssueHint();
}

async function initIssue() {
  populateSelect($("returnCond"), C.CONDITIONS, C.DEFAULT_CONDITION);
  $("issueDays").value = C.DEFAULT_LOAN_DAYS;

  ["issueSerial", "issueDays"].forEach((id) => $(id).addEventListener("input", () => updateIssueHint()));
  $("issueForm").addEventListener("submit", (e) => {
    e.preventDefault();
    attempt(async () => {
      const receipt = await Library.issueBook($("issueSerial").value, $("issueBorrower").value, $("issueDays").value);
      $("issueSerial").value = "";
      $("issueBorrower").value = "";
      setStatus(`Issued to ${receipt.borrower}. Due date: ${receipt.due_date}.`, "success");
      await refreshIssues();
    });
  });
  $("issueFilter").addEventListener("input", renderIssuesTable);
  $("returnBtn").addEventListener("click", () => {
    if (!state.selectedIssueId) return setStatus("Click a loan row in the table first.", "error");
    attempt(async () => {
      await Library.returnBook(state.selectedIssueId, $("returnCond").value);
      state.selectedIssueId = null;
      setStatus("Book returned and condition updated.", "success");
      await refreshIssues();
    });
  });

  await refreshIssues();
}

// ------------------------------------------------------------------- Copies
function renderCopiesTable() {
  const needle = $("copyFilter").value.trim().toLowerCase();
  const filtered = state.copies.filter((c) =>
    !needle ||
    [c.copy_id, c.serial_no, c.title, c.condition, c.issued ? "Issued" : "In library"]
      .some((v) => String(v).toLowerCase().includes(needle)));
  renderRows($("copiesBody"), filtered, "No copies yet. Add a book to create copies.", 5,
    (c) => {
      state.selectedCopy = c;
      $("selectedCopyLabel").textContent = `Copy #${c.copy_id} - ${c.title} (currently ${c.condition})`;
      $("updateCopyCond").value = c.condition;
      renderCopiesTable();
    },
    state.selectedCopy ? state.selectedCopy.copy_id : null,
    (c) => ({
      key: c.copy_id,
      className: c.condition === "Lost" ? "row-late" : (c.condition === "Damaged" ? "row-warn" : ""),
      cells: [c.copy_id, c.serial_no, c.title, c.condition, c.issued ? "Issued" : "In library"],
    }));
  $("copiesCount").textContent = filtered.length === state.copies.length
    ? `${state.copies.length} cop${state.copies.length === 1 ? "y" : "ies"}`
    : `${filtered.length} of ${state.copies.length} shown`;
}

async function refreshCopies() {
  state.copies = await Library.listCopies();
  if (state.selectedCopy) {
    state.selectedCopy = state.copies.find((c) => c.copy_id === state.selectedCopy.copy_id) || null;
  }
  if (!state.selectedCopy) $("selectedCopyLabel").textContent = "Select a copy in the table to manage it.";
  renderCopiesTable();
}

async function initCopies() {
  populateSelect($("updateCopyCond"), C.CONDITIONS, C.DEFAULT_CONDITION);
  populateSelect($("addCopiesCond"), C.CONDITIONS, C.DEFAULT_CONDITION);

  $("copyFilter").addEventListener("input", renderCopiesTable);
  $("updateCopyBtn").addEventListener("click", () => {
    if (!state.selectedCopy) return setStatus("Click a copy in the table first.", "error");
    attempt(async () => {
      const cond = $("updateCopyCond").value;
      await Library.updateCondition(state.selectedCopy.copy_id, cond);
      setStatus(`Copy #${state.selectedCopy.copy_id} marked ${cond}.`, "success");
      await refreshCopies();
    });
  });
  $("addCopiesBtn").addEventListener("click", () => {
    if (!state.selectedCopy) return setStatus("Click a copy in the table first.", "error");
    attempt(async () => {
      const added = await Library.addCopies(state.selectedCopy.serial_no, $("addCopiesCount").value, $("addCopiesCond").value);
      setStatus(`Added ${added} cop${added === 1 ? "y" : "ies"} of '${state.selectedCopy.title}'.`, "success");
      await refreshCopies();
    });
  });

  await refreshCopies();
}

// ------------------------------------------------------------------ History
async function refreshHistory() {
  const rows = await Library.listHistory($("historyQ").value, $("historyStatus").value);
  renderRows($("historyBody"), rows, "No loans found.", 7, null, null, (i) => ({
    key: i.issue_id,
    cells: [
      i.issue_id,
      `${i.title} (${i.serial_no})`,
      i.borrower,
      i.issue_date,
      i.due_date,
      i.return_date || "-",
      { text: i.status_text, className: i.days_overdue > 0 ? "late" : "ok" },
    ],
  }));
}

async function initHistory() {
  let historyTimer = null;
  $("historyQ").addEventListener("input", () => {
    clearTimeout(historyTimer);
    historyTimer = setTimeout(() => attempt(refreshHistory), 200);
  });
  $("historyStatus").addEventListener("change", () => attempt(refreshHistory));
  $("exportHistory").addEventListener("click", () => attempt(async () => downloadCsv("history.csv", await Library.historyCsv())));
  $("exportBooks").addEventListener("click", () => attempt(async () => downloadCsv("books.csv", await Library.booksCsv())));

  await refreshHistory();
}

// --------------------------------------------------------------------- Init
const PAGE_INITS = {
  dashboard: initDashboard,
  books: initBooks,
  issue: initIssue,
  copies: initCopies,
  history: initHistory,
};

async function initShell() {
  const meta = PAGE_META[state.page] || PAGE_META.dashboard;
  if ($("pageTitle")) $("pageTitle").textContent = meta[0];
  if ($("pageSubtitle")) $("pageSubtitle").textContent = meta[1];
  if ($("dateLabel")) $("dateLabel").textContent = Library.todayDisplay();
  if ($("versionNote")) $("versionNote").textContent = `v${C.APP_VERSION} · Ctrl+1–5`;

  document.querySelectorAll(".nav [data-page]").forEach((link) =>
    link.classList.toggle("active", link.dataset.page === state.page));

  applyTheme(await Library.getTheme());

  const themeToggle = $("themeToggle");
  if (themeToggle) {
    themeToggle.addEventListener("click", () => {
      const next = state.theme === "dark" ? "light" : "dark";
      applyTheme(next);
      attempt(() => Library.setTheme(next));
    });
  }

  document.addEventListener("keydown", (e) => {
    if (e.ctrlKey && ["1", "2", "3", "4", "5"].includes(e.key)) {
      e.preventDefault();
      navigateToPage(PAGE_ORDER[Number(e.key) - 1]);
    }
  });
}

async function init() {
  await initShell();
  const pageInit = PAGE_INITS[state.page];
  if (pageInit) await attempt(pageInit);
}

init();
