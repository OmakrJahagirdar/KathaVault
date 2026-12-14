/* KathaVault data layer.
 *
 * Connects the browser UI to the Python + SQLite backend (server.py -> services.py).
 */
const Library = (() => {
  const CONFIG = {
    APP_NAME: "KathaVault",
    APP_VERSION: "2.0.0",
    CONDITIONS: ["Good", "Fair", "Damaged", "Lost"],
    ISSUABLE_CONDITIONS: ["Good", "Fair"],
    DEFAULT_CONDITION: "Good",
    BOOK_TYPES: ["Fiction", "Non-Fiction", "Autobiography", "Biography", "History", "Science", "Poetry", "Other"],
    DEFAULT_BOOK_TYPE: "Other",
    DEFAULT_LOAN_DAYS: 14,
    MIN_LOAN_DAYS: 1,
    MAX_LOAN_DAYS: 90,
    MAX_COPIES_PER_ACTION: 500,
    DUE_SOON_DAYS: 7,
    MAX_SERIAL_LENGTH: 50,
    MAX_TITLE_LENGTH: 200,
    MAX_AUTHOR_LENGTH: 120,
    MAX_BORROWER_LENGTH: 100,
    SORT_OPTIONS: {
      "Title (A-Z)": "title_asc",
      "Title (Z-A)": "title_desc",
      "Serial No. (Asc)": "serial_asc",
      "Serial No. (Desc)": "serial_desc",
    },
    DEFAULT_SORT: "Title (A-Z)",
    THEME_NAMES: ["dark", "light"],
    DEFAULT_THEME: "dark",
  };

  class LibraryError extends Error {}
  class ValidationError extends LibraryError {}
  class NotFoundError extends LibraryError {}
  class BusinessRuleError extends LibraryError {}

  const ERROR_TYPES = {
    LibraryError,
    ValidationError,
    NotFoundError,
    BusinessRuleError,
  };

  const THEME_KEY = "kathavault:theme";
  const API_BASE =
    window.location.protocol === "file:" ? "http://127.0.0.1:8000/api" : "/api";

  // ------------------------------------------------------------------
  // Dates (local time, ISO yyyy-mm-dd)
  // ------------------------------------------------------------------
  const pad = (n) => String(n).padStart(2, "0");
  const toISO = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
  const today = () => toISO(new Date());
  const addDays = (iso, days) => {
    const [y, m, d] = iso.split("-").map(Number);
    return toISO(new Date(y, m - 1, d + days));
  };
  const todayDisplay = () =>
    new Date().toLocaleDateString("en-GB", { weekday: "long", day: "2-digit", month: "long", year: "numeric" });

  function computeDueDate(days) {
    const text = String(days == null ? "" : days).trim();
    if (!/^[+-]?\d+$/.test(text)) {
      throw new ValidationError(`Days must be a whole number between ${CONFIG.MIN_LOAN_DAYS} and ${CONFIG.MAX_LOAN_DAYS}.`);
    }
    const val = parseInt(text, 10);
    if (val < CONFIG.MIN_LOAN_DAYS || val > CONFIG.MAX_LOAN_DAYS) {
      throw new ValidationError(`Days must be a whole number between ${CONFIG.MIN_LOAN_DAYS} and ${CONFIG.MAX_LOAN_DAYS}.`);
    }
    return addDays(today(), val);
  }

  // ------------------------------------------------------------------
  // HTTP client helpers
  // ------------------------------------------------------------------
  async function request(path, options = {}, expectText = false) {
    let res;
    try {
      res = await fetch(`${API_BASE}${path}`, {
        headers: options.body ? { "Content-Type": "application/json" } : undefined,
        ...options,
      });
    } catch (_err) {
      throw new LibraryError(
        "Cannot reach the Python server. Run 'python python/server.py' and open http://127.0.0.1:8000/."
      );
    }

    if (!res.ok) {
      let msg = `Request failed (${res.status})`;
      let ErrorCtor = LibraryError;
      try {
        const errBody = await res.json();
        if (errBody && errBody.error) msg = errBody.error;
        if (errBody && errBody.type && ERROR_TYPES[errBody.type]) {
          ErrorCtor = ERROR_TYPES[errBody.type];
        }
      } catch (_e) { /* ignore non-JSON error body */ }
      throw new ErrorCtor(msg);
    }

    return expectText ? res.text() : res.json();
  }

  // ------------------------------------------------------------------
  // Public API (matches the original Library interface, async)
  // ------------------------------------------------------------------
  const api = {
    CONFIG,
    LibraryError, ValidationError, NotFoundError, BusinessRuleError,
    today, todayDisplay, addDays, computeDueDate,

    // ---- Books ----
    addBook(serialNo, title, author, bookType, copies, condition) {
      return request("/books", {
        method: "POST",
        body: JSON.stringify({
          serial_no: serialNo,
          title,
          author,
          book_type: bookType,
          copies,
          condition,
        }),
      });
    },

    deleteBook(serialNo) {
      const qs = new URLSearchParams({ serial_no: serialNo || "" });
      return request(`/books?${qs.toString()}`, { method: "DELETE" });
    },

    searchBooks(text = "", sortBy = CONFIG.DEFAULT_SORT) {
      const qs = new URLSearchParams({
        q: text || "",
        sort: sortBy || CONFIG.DEFAULT_SORT,
      });
      return request(`/books?${qs.toString()}`);
    },

    async getAvailability(serialNo) {
      const serial = (serialNo || "").trim();
      if (!serial) return null;
      const qs = new URLSearchParams({ serial_no: serial });
      const data = await request(`/books/availability?${qs.toString()}`);
      return data.availability;
    },

    // ---- Copies ----
    listCopies() {
      return request("/copies");
    },

    updateCondition(copyId, condition) {
      return request(`/copies/${encodeURIComponent(copyId)}/condition`, {
        method: "PATCH",
        body: JSON.stringify({ condition }),
      });
    },

    async addCopies(serialNo, count, condition) {
      const data = await request("/copies", {
        method: "POST",
        body: JSON.stringify({ serial_no: serialNo, count, condition }),
      });
      return data.added;
    },

    // ---- Issues ----
    issueBook(serialNo, borrower, days) {
      return request("/issues", {
        method: "POST",
        body: JSON.stringify({ serial_no: serialNo, borrower, days }),
      });
    },

    returnBook(issueId, condition) {
      return request("/issues/return", {
        method: "POST",
        body: JSON.stringify({ issue_id: issueId, condition }),
      });
    },

    listActiveIssues() {
      return request("/issues");
    },

    listOverdue() {
      return request("/issues/overdue");
    },

    listDueSoon(withinDays = CONFIG.DUE_SOON_DAYS) {
      const qs = new URLSearchParams({ days: String(withinDays) });
      return request(`/issues/due-soon?${qs.toString()}`);
    },

    listHistory(text = "", status = "all") {
      const qs = new URLSearchParams({
        q: text || "",
        status: status || "all",
      });
      return request(`/issues/history?${qs.toString()}`);
    },

    // ---- Dashboard ----
    getStats() {
      return request("/stats");
    },

    // ---- Theme ----
    async getTheme() {
      try {
        const data = await request("/theme");
        const theme = CONFIG.THEME_NAMES.includes(data.theme) ? data.theme : CONFIG.DEFAULT_THEME;
        try { localStorage.setItem(THEME_KEY, theme); } catch (_e) { /* ignore */ }
        return theme;
      } catch (_e) {
        try {
          const saved = localStorage.getItem(THEME_KEY);
          return CONFIG.THEME_NAMES.includes(saved) ? saved : CONFIG.DEFAULT_THEME;
        } catch (_err) {
          return CONFIG.DEFAULT_THEME;
        }
      }
    },

    async setTheme(name) {
      if (!CONFIG.THEME_NAMES.includes(name)) {
        throw new ValidationError(`Theme must be one of: ${CONFIG.THEME_NAMES.join(", ")}.`);
      }
      try { localStorage.setItem(THEME_KEY, name); } catch (_e) { /* ignore */ }
      await request("/theme", {
        method: "PUT",
        body: JSON.stringify({ theme: name }),
      });
    },

    // ---- CSV export ----
    booksCsv() {
      return request("/export/books.csv", {}, true);
    },

    historyCsv() {
      return request("/export/history.csv", {}, true);
    },
  };

  return api;
})();
