import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertCircle,
  BarChart3,
  BookOpen,
  Check,
  ChevronDown,
  ChevronRight,
  CreditCard,
  Download,
  FileText,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  Pencil,
  Plus,
  Search,
  Settings2,
  ShieldCheck,
  Trash2,
  Users,
  Wallet,
  X,
  Copy,
} from "lucide-react";
import { api } from "../../shared/api/client";
import "./offline-payment.css";

const nav = [
  {
    title: "OVERVIEW",
    items: [["dashboard", "Dashboard", LayoutDashboard]],
  },
  {
    title: "FEE MANAGEMENT",
    items: [
      ["fee-structures", "Fee Structure", Wallet],
      ['fee-heads', 'Fee Heads', FileText],
      ["ledger", "Students & Ledger", Users],
      ["offline-payment", "Student Offline Payment", Wallet],
      ["collection-report", "Collection Report", BarChart3],
    ],
  },
];

function CalendarIcon(props) {
  return <Activity {...props} />;
}
const configs = {
  "fee-heads": {
    title: "Fee Heads",
    singular: "Fee Head",
    fields: [
      ["institution_id", "Institution", "reference", true],
      ["name", "Fee head name", "text", true],
      [
        "fee_type",
        "Fee type",
        "select",
        true,
        ["Regular", "One-time", "Other"],
      ],
      ["category_id", "Category", "fee-category-reference"],
      ["is_active", "Active", "boolean"],
    ],
    cols: ["institution_id", "name", "fee_type", "category_id", "is_active"],
  },
  "fee-categories": {
    title: "Fee Categories",
    singular: "Fee Category",
    fields: [
      ["institution_id", "Institution", "reference", true],
      ["name", "Category name", "text", true],
      ["description", "Description", "text"],
      ["is_active", "Active", "boolean"],
    ],
    cols: ["institution_id", "name", "description", "is_active"],
  },
  scholarships: {
    title: "Scholarship Schemes",
    singular: "Scholarship",
    fields: [
      ["institution_id", "Institution", "reference", true],
      ["name", "Scheme name", "text", true],
      ["category", "Category", "text", true],
      ["amount", "Amount (₹)", "number", true],
      ["is_active", "Active", "boolean"],
    ],
    cols: ["institution_id", "name", "category", "amount", "is_active"],
  },
  installments: {
    title: "Fee Installments",
    singular: "Installment",
    fields: [
      ["fee_structure_id", "Fee structure", "reference", true],
      ["label", "Installment label", "text", true],
      ["amount", "Amount (₹)", "number", true],
      ["due_date", "Due date", "date"],
    ],
    cols: [
      "institution_name",
      "fee_structure_id",
      "label",
      "amount",
      "due_date",
    ],
  },
  "payment-gateways": {
    title: "Payment Gateway Configuration",
    singular: "Gateway",
    fields: [
      ["institution_id", "Institution", "reference", true],
      ["gateway_name", "Gateway name", "text", true],
      ["merchant_id", "Merchant ID", "text"],
      [
        "payment_mode",
        "Payment mode",
        "select",
        true,
        ["Online", "UPI", "Card", "Net Banking"],
      ],
      ["is_sandbox", "Sandbox mode", "boolean"],
      ["is_active", "Active", "boolean"],
    ],
    cols: [
      "institution_id",
      "gateway_name",
      "merchant_id",
      "payment_mode",
      "is_sandbox",
      "is_active",
    ],
  },
  "receipt-series": {
    title: "Receipt Series",
    singular: "Receipt Series",
    fields: [
      ["institution_id", "Institution", "reference", true],
      ["prefix", "Receipt prefix", "text", true],
      ["next_number", "Next receipt number", "number", true],
      ["is_active", "Active", "boolean"],
    ],
    cols: ["institution_id", "prefix", "next_number", "is_active"],
  },
  "chart-of-accounts": {
    title: "Chart of Accounts",
    singular: "Account",
    fields: [
      ["institution_id", "Institution", "reference", true],
      ["code", "Account code", "text", true],
      ["name", "Account name", "text", true],
      [
        "account_type",
        "Account type",
        "select",
        true,
        ["Asset", "Liability", "Income", "Expense", "Equity"],
      ],
      ["is_active", "Active", "boolean"],
    ],
    cols: ["institution_id", "code", "name", "account_type", "is_active"],
  },
};
const money = (n) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(Number(n || 0));
const localToday = () => {
  const today = new Date();
  return `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
};
const pretty = (s) =>
  String(s || "")
    .replaceAll("_", " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());

export default function FinancePortal({ user, onLogout }) {
  const [active, setActive] = useState("dashboard"),
    [menuOpen, setMenuOpen] = useState(false),
    [toast, setToast] = useState(""),
    [refreshKey, setRefreshKey] = useState(0);
  const refresh = useCallback(() => setRefreshKey((v) => v + 1), []);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 3000);
    return () => clearTimeout(t);
  }, [toast]);
  const label =
    nav.flatMap((g) => g.items).find((i) => i[0] === active)?.[1] ||
    "Dashboard";
  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? "open" : ""}`}>
        <div className="brand">
          <div className="brand-mark">
            KMCT <span>ERP</span>
          </div>
          <div className="brand-sub">All Institutions</div>
          <button className="mobile-close" onClick={() => setMenuOpen(false)}>
            <X size={18} />
          </button>
        </div>
        <div className="institution-chip">
          <span className="institution-dot" />
          <span>
            <b>All Institutions</b>
            <small>Central team · All institutions</small>
          </span>
          <ChevronDown size={14} />
        </div>
        <nav className="nav-list">
          {nav.map((group) => (
            <div className="nav-group" key={group.title}>
              <div className="nav-heading">{group.title}</div>
              {group.items.map(([id, name, Icon]) => (
                <button
                  key={id}
                  className={`nav-item ${active === id ? "active" : ""}`}
                  onClick={() => {
                    setActive(id);
                    setMenuOpen(false);
                  }}
                >
                  <Icon size={17} />
                  <span>{name}</span>
                  {active === id && <span className="active-indicator" />}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="secure-note">
            <ShieldCheck size={15} />
            <span>Secure finance session</span>
          </div>
          <div className="profile-row">
            <div className="avatar">{(user?.full_name || "F")[0]}</div>
            <div className="profile-copy">
              <b>{user?.full_name || "Finance Admin"}</b>
              <small>FINANCE ADMIN</small>
            </div>
            <button
              className="icon-btn logout-btn"
              onClick={onLogout}
              title="Sign out"
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>
      {menuOpen && (
        <button
          className="sidebar-backdrop"
          onClick={() => setMenuOpen(false)}
          aria-label="Close menu"
        />
      )}
      <main className="main-area">
        <header className="topbar">
          <div className="topbar-left">
            <button
              className="mobile-menu icon-btn"
              onClick={() => setMenuOpen(true)}
            >
              <Menu size={20} />
            </button>
            <div className="breadcrumb">
              KMCT ERP <ChevronRight size={14} />
              <b>{label}</b>
            </div>
          </div>
          <div className="topbar-right">
            <span className="topbar-institution">
              {user?.full_name || "Finance Admin"}{" "}
              <span className="topbar-sep">·</span> FINANCE{" "}
              <span className="topbar-sep">·</span> All Institutions
            </span>
            <div className="top-avatar">{(user?.full_name || "F")[0]}</div>
          </div>
        </header>
        <div className="page-wrap">
          {active === "dashboard" ? (
            <FinanceDashboard refreshKey={refreshKey} onNavigate={setActive} />
          ) : active === "academic-masters" ? (
            <AcademicMasters refreshKey={refreshKey} />
          ) : active === "fee-structures" ? (
            <FeeStructures
              refreshKey={refreshKey}
              user={user}
              onChanged={(m) => {
                refresh();
                setToast(m);
              }}
            />
          ) : active === "ledger" ? (
            <LedgerPage refreshKey={refreshKey} />
          ) : active === "offline-payment" ? (
            <OfflinePaymentPage
              refreshKey={refreshKey}
              onChanged={(message) => {
                refresh();
                setToast(message);
              }}
            />
          ) : active === "collection-report" ? (
            <CollectionPage refreshKey={refreshKey} />
          ) : (
            <FinanceResource
              resource={active}
              refreshKey={refreshKey}
              user={user}
              onChanged={(m) => {
                refresh();
                setToast(m);
              }}
            />
          )}
          <footer className="page-footer">
            © {new Date().getFullYear()} KMCT ERP <span>·</span> Finance Admin
            Portal{" "}
            <span className="footer-status">
              <i /> Finance workspace
            </span>
          </footer>
        </div>
      </main>
      {toast && (
        <div className="toast">
          <Check size={17} />
          {toast}
        </div>
      )}
    </div>
  );
}
function Header({ title, subtitle, actions }) {
  return (
    <div className="page-header">
      <div>
        <div className="eyebrow">KMCT ERP · FINANCE ADMIN</div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {actions && <div className="header-actions">{actions}</div>}
    </div>
  );
}

function financeStatusClass(value) {
  const status = String(value ?? "").toLowerCase();
  if (status === "success" || status === "paid") return "success";
  if (status === "pending") return "pending";
  if (["failed", "rejected", "cancelled", "canceled"].includes(status)) {
    return "failed";
  }
  return "neutral";
}

function FinanceDashboard({ refreshKey, onNavigate }) {
  const [data, setData] = useState(null),
    [error, setError] = useState("");
  useEffect(() => {
    api("/api/finance/dashboard")
      .then(setData)
      .catch((e) => setError(e.message));
  }, [refreshKey]);
  const cards = data
    ? [
        ["Students", data.students, GraduationCap, "blue"],
        ["Total billed", money(data.billed), Wallet, "violet"],
        ["Fees collected", money(data.collected), CreditCard, "green"],
        ["Outstanding", money(data.outstanding), FileText, "amber"],
      ]
    : [];
  const max = Math.max(
    1,
    ...(data?.monthly_collection || []).map((x) => x.amount),
  );
  return (
    <>
      <Header
        title="Finance dashboard"
        subtitle="Fee configuration through collection reporting."
      />
      {error && (
        <div className="banner error-banner">
          <AlertCircle size={16} />
          {error}
        </div>
      )}
      <div className="stats-grid finance-stats">
        {cards.map(([name, value, Icon, color]) => (
          <div className="stat-card" key={name}>
            <div className={`stat-icon ${color}`}>
              <Icon size={18} />
            </div>
            <div className="stat-label">{name}</div>
            <div className="stat-value">{value}</div>
            <div className="stat-hint">
              {name === "Students"
                ? "Registered students"
                : "All-institution financial summary"}
            </div>
          </div>
        ))}
      </div>
      <section className="panel chart-panel finance-chart">
        <div className="panel-head">
          <div>
            <h3>Monthly Fee Collection</h3>
            <p>Successful payments received by month across all institutions</p>
          </div>
          <span className="panel-chip">Last 6 months</span>
        </div>
        <div className="chart-area">
          {(data?.monthly_collection || []).map((m) => (
            <div className="chart-column" key={m.month}>
              <div className="chart-amount">{money(m.amount)}</div>
              <div className="chart-bar-wrap">
                <div
                  className="chart-bar"
                  style={{ height: `${Math.max(3, (m.amount / max) * 100)}%` }}
                />
              </div>
              <div className="chart-month">{m.label}</div>
            </div>
          ))}
        </div>
      </section>
    </>
  );
}

function FeeStructures({ refreshKey, onChanged, user }) {
  const [rows, setRows] = useState([]),
    [courses, setCourses] = useState([]),
    [batches, setBatches] = useState([]),
    [heads, setHeads] = useState([]),
    [institutions, setInstitutions] = useState([]),
    [copying, setCopying] = useState(false),
    [form, setForm] = useState({
      institution_id: "",
      course_id: "",
      batch_id: "",
      fee_head_id: "",
      amount: "",
      due_date: "",
    }),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [query, setQuery] = useState("");
  const load = useCallback(async () => {
    setError("");
    try {
      const [r, c, h, masters] = await Promise.all([
        api("/api/finance/fee-structures"),
        api("/api/finance/courses"),
        api("/api/finance/fee-heads"),
        api("/api/finance/academic-masters"),
      ]);
      setRows(r);
      setCourses(c);
      setHeads(h);
      setInstitutions(masters.institutions || []);
      setBatches(masters.batches || []);
    } catch (e) {
      setError(e.message);
    }
  }, []);
  useEffect(() => {
    load();
  }, [load, refreshKey]);
  async function save(e) {
    e.preventDefault();
    setError("");
    if (!form.institution_id) {
      setError("Select an institution before creating a fee structure.");
      return;
    }
    if (!form.batch_id) {
      setError("Select a batch from the Super Admin Batch Master.");
      return;
    }
    setBusy(true);
    try {
      await api("/api/finance/fee-structures", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          institution_id: Number(form.institution_id),
          course_id: form.course_id ? Number(form.course_id) : null,
          batch_id: Number(form.batch_id),
          fee_head_id: form.fee_head_id ? Number(form.fee_head_id) : null,
          amount: Number(form.amount),
        }),
      });
      setForm({
        institution_id: "",
        course_id: "",
        batch_id: "",
        fee_head_id: "",
        amount: "",
        due_date: "",
      });
      setCopying(false);
      await load();
      onChanged(
        copying
          ? "Fee structure copy created successfully."
          : "Fee structure created successfully.",
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  function copyStructure(row) {
    const batchLabel = row.batch_label || row.academic_year;
    const matchingBatch = batches.find(
      (batch) =>
        Number(batch.institution_id) === Number(row.institution_id) &&
        Number(batch.course_id) === Number(row.course_id) &&
        batch.label === batchLabel,
    );
    setForm({
      institution_id: String(row.institution_id ?? ""),
      course_id: String(row.course_id ?? ""),
      batch_id: String(row.batch_id || matchingBatch?.id || ""),
      fee_head_id: String(row.fee_head_id ?? ""),
      amount: String(row.amount ?? ""),
      due_date: row.due_date || "",
    });
    setCopying(true);
    setError("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }
  function cancelCopy() {
    setCopying(false);
    setForm({
      institution_id: "",
      course_id: "",
      batch_id: "",
      fee_head_id: "",
      amount: "",
      due_date: "",
    });
  }
  async function assign(id) {
    try {
      const r = await api(`/api/finance/fee-structures/${id}/assign`, {
        method: "POST",
      });
      onChanged(r.message);
      await load();
    } catch (e) {
      setError(e.message);
    }
  }
  const filtered = rows.filter((r) =>
    JSON.stringify(r).toLowerCase().includes(query.toLowerCase()),
  );
  const availableBatches = batches.filter(
    (batch) =>
      batch.is_active &&
      Number(batch.institution_id) === Number(form.institution_id) &&
      Number(batch.course_id) === Number(form.course_id),
  );
  return (
    <>
      <Header
        title="Fee Structure"
        subtitle="Create fee structures by course and fee head; assign fees to students in one click."
      />
      {error && (
        <div className="banner error-banner">
          <AlertCircle size={16} />
          {error}
        </div>
      )}
      <section className="panel finance-form-panel">
        <div className="panel-head">
          <div>
            <h3>
              {copying ? "Create Fee Structure Copy" : "Create Fee Structure"}
            </h3>
            <p>
              {copying
                ? "Review and edit the copied values, then save to create a new fee structure."
                : "Configure the amount and due date for a course, batch and fee head."}
            </p>
          </div>
        </div>
        <form className="fee-create-form" onSubmit={save}>
          <label>
            Institution
            <select
              className="institution-course-select"
              required
              value={form.institution_id || ""}
              onChange={(e) =>
                setForm({
                  ...form,
                  institution_id: e.target.value,
                  course_id: "",
                  batch_id: "",
                  fee_head_id: "",
                })
              }
            >
              <option value="">Select institution</option>
              {institutions.map((institution) => (
                <option key={institution.id} value={institution.id}>
                  {[institution.code, institution.name]
                    .filter(Boolean)
                    .join(" · ")}
                </option>
              ))}
            </select>
          </label>
          <label>
            Course
            <select
              className="institution-course-select"
              required
              value={form.course_id}
              onChange={(e) =>
                setForm({
                  ...form,
                  course_id: e.target.value,
                  batch_id: "",
                })
              }
            >
              <option value="">Select course</option>
              {courses
                .filter(
                  (c) =>
                    !form.institution_id ||
                    Number(c.institution_id) === Number(form.institution_id),
                )
                .map((c) => (
                  <option value={c.id} key={c.id}>
                    {c.name}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Fee Head
            <select
              required
              value={form.fee_head_id}
              onChange={(e) =>
                setForm({ ...form, fee_head_id: e.target.value })
              }
            >
              <option value="">Select fee head</option>
              {heads
                .filter(
                  (h) =>
                    !form.institution_id ||
                    Number(h.institution_id) === Number(form.institution_id),
                )
                .map((h) => (
                  <option value={h.id} key={h.id}>
                    {h.name}
                  </option>
                ))}
            </select>
          </label>
          <label>
            Amount (₹)
            <input
              type="number"
              min="0"
              step="0.01"
              required
              placeholder="Enter amount"
              value={form.amount}
              onChange={(e) => setForm({ ...form, amount: e.target.value })}
            />
          </label>
          <label>
            Due Date
            <input
              type="date"
              value={form.due_date}
              onChange={(e) => setForm({ ...form, due_date: e.target.value })}
            />
          </label>
          <label>
            Batch
            <select
              className="institution-course-select"
              required
              disabled={!form.institution_id || !form.course_id}
              value={form.batch_id}
              onChange={(e) => setForm({ ...form, batch_id: e.target.value })}
            >
              <option value="">Select batch</option>
              {availableBatches.map((batch) => (
                <option value={batch.id} key={batch.id}>
                  {batch.label}
                </option>
              ))}
            </select>
            {!form.institution_id || !form.course_id ? (
              <small className="fee-batch-hint">
                Select an institution and course first.
              </small>
            ) : availableBatches.length === 0 ? (
              <small className="fee-batch-hint">
                No active batch matches this institution and course. Add or
                activate one in Super Admin &gt; Batches.
              </small>
            ) : null}
          </label>
          <div className="fee-form-actions">
            <button
              className={`primary-btn ${copying ? "" : "save-btn"}`}
              disabled={busy}
            >
              {busy ? "Saving…" : copying ? "Create Copy" : "Save"}{" "}
              <Check size={15} />
            </button>
            {copying && (
              <button
                type="button"
                className="secondary-btn"
                onClick={cancelCopy}
              >
                Cancel Copy
              </button>
            )}
          </div>
        </form>
      </section>
      <section className="panel list-panel finance-table-panel">
        <div className="panel-head panel-table-head">
          <div>
            <h3>Fee Structures</h3>
            <p>
              Fee configuration and student assignment across all institutions
            </p>
          </div>
          <div className="search-box">
            <Search size={15} />
            <input
              placeholder="Search fee structures…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
        </div>
        <p className="copy-help">
          <Copy size={13} /> Use the copy icon in the Action column to pre-fill
          a new fee structure. It will not be saved until you submit the form.
        </p>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>INSTITUTION</th>
                <th>COURSE</th>
                <th>FEE HEAD</th>
                <th>AMOUNT</th>
                <th>DUE DATE</th>
                <th>BATCH</th>
                <th>STATUS</th>
                <th>ACTION</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => (
                <tr key={r.id}>
                  <td>{r.id}</td>
                  <td>{r.institution_name || "—"}</td>
                  <td>
                    {courses.find((c) => c.id === r.course_id)?.name ||
                      r.course_id ||
                      "—"}
                  </td>
                  <td>
                    {heads.find((h) => h.id === r.fee_head_id)?.name ||
                      r.fee_head_id ||
                      "—"}
                  </td>
                  <td>{money(r.amount)}</td>
                  <td>{r.due_date || "—"}</td>
                  <td>{r.batch_label || r.academic_year || "—"}</td>
                  <td>
                    <span className="status-label enabled">
                      <i />
                      Active
                    </span>
                  </td>
                  <td>
                    <button
                      type="button"
                      className="row-icon copy"
                      title="Copy fee structure into the form above"
                      aria-label="Copy fee structure"
                      onClick={() => copyStructure(r)}
                    >
                      <Copy size={15} />
                    </button>
                    <button className="assign-btn" onClick={() => assign(r.id)}>
                      Assign to Students
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!filtered.length && (
            <div className="empty-state">
              <b>No fee structures found</b>
              <span>Create a fee structure above to get started.</span>
            </div>
          )}
        </div>
      </section>
    </>
  );
}
function TablePage({ title, subtitle, endpoint, columns, refreshKey }) {
  const [rows, setRows] = useState([]),
    [error, setError] = useState(""),
    [query, setQuery] = useState("");
  useEffect(() => {
    api(endpoint)
      .then(setRows)
      .catch((e) => setError(e.message));
  }, [endpoint, refreshKey]);
  const filtered = rows.filter((r) =>
    JSON.stringify(r).toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <>
      <Header
        title={title}
        subtitle={subtitle}
        actions={
          <button
            className="secondary-btn"
            onClick={() =>
              download(
                `${title.toLowerCase().replaceAll(" ", "-")}.csv`,
                filtered,
              )
            }
          >
            <Download size={15} /> Export CSV
          </button>
        }
      />
      {error && (
        <div className="banner error-banner">
          <AlertCircle size={16} />
          {error}
        </div>
      )}
      <section className="panel list-panel">
        <div className="list-toolbar">
          <div className="search-box">
            <Search size={15} />
            <input
              placeholder={`Search ${title.toLowerCase()}…`}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <span className="result-count">{filtered.length} records</span>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                {columns.map((c) => (
                  <th key={c}>{pretty(c)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => (
                <tr key={r.id}>
                  {columns.map((c) => (
                    <td key={c}>
                      {c === "amount" ? (
                        money(r[c])
                      ) : c === "status" ? (
                        <span
                          className={`action-pill ${financeStatusClass(r[c])}`}
                        >
                          {r[c] ?? "—"}
                        </span>
                      ) : (
                        (r[c] ?? "—")
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          {!filtered.length && (
            <div className="empty-state">
              <b>No records found</b>
              <span>Records will appear here when created or imported.</span>
            </div>
          )}
        </div>
      </section>
    </>
  );
}

function AcademicMasters({ refreshKey }) {
  const [data, setData] = useState({}),
    [error, setError] = useState("");
  useEffect(() => {
    api("/api/finance/academic-masters")
      .then(setData)
      .catch((e) => setError(e.message));
  }, [refreshKey]);
  const groups = [
    ["Institutions", "institutions", ["code", "name", "is_active"]],
    [
      "Academic Years",
      "academic_years",
      ["label", "institution_name", "start_date", "end_date", "is_current"],
    ],
    [
      "Courses / Programmes",
      "courses",
      ["code", "name", "institution_name", "programme_type", "duration_years"],
    ],
    [
      "Batches",
      "batches",
      ["label", "institution_name", "course_name", "start_year", "end_year"],
    ],
    [
      "Semesters / Years",
      "semesters",
      ["label", "institution_name", "course_name", "sequence"],
    ],
  ];
  return (
    <>
      <Header
        title="Academic Masters"
        subtitle="Institution, academic year, course, batch and semester reference data."
      />
      {error && (
        <div className="banner error-banner">
          <AlertCircle size={16} />
          {error}
        </div>
      )}
      {groups.map(([title, key, cols]) => (
        <section className="panel list-panel academic-master-panel" key={key}>
          <div className="panel-head">
            <div>
              <h3>{title}</h3>
              <p>Reference data used by fee configuration</p>
            </div>
          </div>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  {cols.map((c) => (
                    <th key={c}>{pretty(c)}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {(data[key] || []).map((row) => (
                  <tr key={row.id}>
                    {cols.map((c) => (
                      <td key={c}>
                        {row[c] === true
                          ? "Yes"
                          : row[c] === false
                            ? "No"
                            : (row[c] ?? "—")}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
            {!(data[key] || []).length && (
              <div className="empty-state">
                <b>No {title.toLowerCase()} available</b>
                <span>Configure this master in the Main Admin portal.</span>
              </div>
            )}
          </div>
        </section>
      ))}
    </>
  );
}
function LedgerPage({ refreshKey }) {
  const [rows, setRows] = useState([]),
    [students, setStudents] = useState([]),
    [modal, setModal] = useState(false),
    [form, setForm] = useState({
      student_id: "",
      amount: "",
      due_date: "",
      narration: "",
    }),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [query, setQuery] = useState("");
  const load = useCallback(
    () =>
      Promise.all([api("/api/finance/ledger"), api("/api/finance/students")])
        .then(([r, s]) => {
          setRows(r);
          setStudents(s);
        })
        .catch((e) => setError(e.message)),
    [],
  );
  useEffect(() => {
    load();
  }, [load, refreshKey]);
  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await api("/api/finance/fee-assignments", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          student_id: Number(form.student_id),
          amount: Number(form.amount),
        }),
      });
      setModal(false);
      setForm({ student_id: "", amount: "", due_date: "", narration: "" });
      await load();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  const filtered = rows.filter((r) =>
    JSON.stringify(r).toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <>
      <Header
        title="Students & Ledger"
        subtitle="Student fee assignments, opening balances and outstanding dues."
        actions={
          <button className="primary-btn" onClick={() => setModal(true)}>
            <Plus size={16} /> Assign Fee
          </button>
        }
      />
      {error && (
        <div className="banner error-banner">
          <AlertCircle size={16} />
          {error}
        </div>
      )}
      <section className="panel list-panel">
        <div className="list-toolbar">
          <div className="search-box">
            <Search size={15} />
            <input
              placeholder="Search students or ledger…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <span className="result-count">{filtered.length} records</span>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                {[
                  "student_no",
                  "student_name",
                  "institution_name",
                  "amount",
                  "status",
                  "due_date",
                ].map((c) => (
                  <th key={c}>{pretty(c)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => (
                <tr key={r.id}>
                  <td>{r.student_no}</td>
                  <td>{r.student_name}</td>
                  <td>{money(r.amount)}</td>
                  <td>
                    <span
                      className={`action-pill ${String(r.status).toLowerCase() === "paid" ? "login" : "neutral"}`}
                    >
                      {r.status}
                    </span>
                  </td>
                  <td>{r.due_date || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!filtered.length && (
            <div className="empty-state">
              <b>No ledger entries found</b>
              <span>
                Assign a fee to a student to create the first ledger entry.
              </span>
            </div>
          )}
        </div>
      </section>
      {modal && (
        <div
          className="modal-backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setModal(false);
          }}
        >
          <div className="modal-card">
            <div className="modal-head">
              <div>
                <div className="eyebrow">STUDENT FEE MAPPING</div>
                <h2>Assign Fee / Opening Balance</h2>
              </div>
              <button className="icon-btn" onClick={() => setModal(false)}>
                <X size={18} />
              </button>
            </div>
            <form onSubmit={submit}>
              <div className="form-grid">
                <label className="field span-two">
                  Student
                  <select
                    required
                    value={form.student_id}
                    onChange={(e) =>
                      setForm({ ...form, student_id: e.target.value })
                    }
                  >
                    <option value="">Select student</option>
                    {students.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.student_no} · {s.full_name} ·{" "}
                        {s.institution_name || "Institution not assigned"}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field span-two">
                  Institution
                  <input
                    readOnly
                    value={
                      students.find(
                        (s) => String(s.id) === String(form.student_id),
                      )?.institution_name || "Selected from student record"
                    }
                  />
                </label>
                <label className="field">
                  Amount (₹)
                  <input
                    required
                    type="number"
                    min="1"
                    value={form.amount}
                    onChange={(e) =>
                      setForm({ ...form, amount: e.target.value })
                    }
                  />
                </label>
                <label className="field">
                  Due Date
                  <input
                    type="date"
                    value={form.due_date}
                    onChange={(e) =>
                      setForm({ ...form, due_date: e.target.value })
                    }
                  />
                </label>
                <label className="field span-two">
                  Narration
                  <input
                    value={form.narration}
                    onChange={(e) =>
                      setForm({ ...form, narration: e.target.value })
                    }
                    placeholder="Fee assignment or opening balance"
                  />
                </label>
              </div>
              <div className="modal-actions">
                <button
                  type="button"
                  className="secondary-btn"
                  onClick={() => setModal(false)}
                >
                  Cancel
                </button>
                <button
                  className="primary-btn save-btn"
                  disabled={busy}
                >
                  {busy ? "Saving…" : "Save assignment"} <Check size={15} />
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}

function OfflinePaymentPage({ refreshKey, onChanged }) {
  const [selectedStudent, setSelectedStudent] = useState(null),
    [studentQuery, setStudentQuery] = useState(""),
    [studentResults, setStudentResults] = useState([]),
    [studentSearchError, setStudentSearchError] = useState(""),
    [searchLoading, setSearchLoading] = useState(false),
    [recentPayments, setRecentPayments] = useState([]),
    [form, setForm] = useState({
      amount: "",
      payment_mode: "Cash",
      paid_date: localToday(),
      payment_reference: "",
      remarks: "",
    }),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const load = useCallback(
    () =>
      api("/api/finance/offline-payments/recent")
        .then((payments) => {
          setRecentPayments(payments);
          setError("");
        })
        .catch((e) => setError(e.message)),
    [],
  );
  useEffect(() => {
    load();
  }, [load, refreshKey]);
  useEffect(() => {
    const query = studentQuery.trim();
    setStudentResults([]);
    setStudentSearchError("");
    if (selectedStudent || query.length < 2) {
      setSearchLoading(false);
      return;
    }

    const controller = new AbortController();
    setSearchLoading(true);
    const timeout = setTimeout(() => {
      api(`/api/finance/students/search?q=${encodeURIComponent(query)}`, {
        signal: controller.signal,
      })
        .then(setStudentResults)
        .catch((e) => {
          if (e.name !== "AbortError") setStudentSearchError(e.message);
        })
        .finally(() => {
          if (!controller.signal.aborted) setSearchLoading(false);
        });
    }, 300);
    return () => {
      clearTimeout(timeout);
      controller.abort();
    };
  }, [studentQuery, selectedStudent]);

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (!selectedStudent) {
      setError("Search for and select a student before recording payment.");
      return;
    }
    setBusy(true);
    try {
      const payment = await api("/api/finance/offline-payments", {
        method: "POST",
        body: JSON.stringify({
          ...form,
          student_id: Number(selectedStudent.id),
          amount: Number(form.amount),
        }),
      });
      setSelectedStudent(null);
      setStudentQuery("");
      setForm({
        amount: "",
        payment_mode: "Cash",
        paid_date: localToday(),
        payment_reference: "",
        remarks: "",
      });
      await load();
      onChanged(`Offline payment recorded · Receipt ${payment.receipt_number}`);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <Header
        title="Student Offline Payment"
        subtitle="Record fees received by the Finance Office and issue a receipt."
      />
      {error && (
        <div className="banner error-banner">
          <AlertCircle size={16} />
          {error}
        </div>
      )}
      <section className="panel finance-form-panel">
        <div className="panel-head">
          <div>
            <h3>Record payment</h3>
            <p>Payment details will appear in the student's payment history and receipts.</p>
          </div>
        </div>
        <form className="fee-create-form" onSubmit={submit}>
          <label className="field span-two offline-student-lookup">
            Student
            <input
              type="search"
              required
              autoComplete="off"
              placeholder="Search by name or student ID prefix (at least 2 characters)"
              value={
                selectedStudent
                  ? `${selectedStudent.student_no} · ${selectedStudent.full_name}`
                  : studentQuery
              }
              onChange={(e) => {
                setSelectedStudent(null);
                setStudentQuery(e.target.value);
              }}
            />
            {searchLoading && (
              <div className="offline-student-search-status" aria-live="polite">
                Searching students…
              </div>
            )}
            {studentSearchError && (
              <div className="offline-student-search-error">{studentSearchError}</div>
            )}
            {!searchLoading &&
              !studentSearchError &&
              !selectedStudent &&
              studentQuery.trim().length >= 2 &&
              !studentResults.length && (
                <div className="offline-student-search-status" aria-live="polite">
                  No matching students found.
                </div>
              )}
            {!selectedStudent && !!studentResults.length && (
              <div className="offline-student-search-results">
                {studentResults.map((student) => (
                  <button
                    type="button"
                    key={student.id}
                    onClick={() => {
                      setSelectedStudent(student);
                      setStudentQuery(`${student.student_no} · ${student.full_name}`);
                      setStudentResults([]);
                    }}
                  >
                    <b>{student.student_no} · {student.full_name}</b>
                    <small>{student.institution_name || "Institution not assigned"}</small>
                  </button>
                ))}
              </div>
            )}
          </label>
          <label className="field">
            Amount (₹)
            <input
              required
              type="number"
              min="0.01"
              step="0.01"
              value={form.amount}
              onChange={(e) => setForm({ ...form, amount: e.target.value })}
            />
          </label>
          <label className="field">
            Payment mode
            <select
              required
              value={form.payment_mode}
              onChange={(e) => setForm({ ...form, payment_mode: e.target.value })}
            >
              {["Cash", "UPI", "Bank Transfer", "Cheque", "Demand Draft"].map(
                (mode) => (
                  <option key={mode} value={mode}>
                    {mode}
                  </option>
                ),
              )}
            </select>
          </label>
          <label className="field">
            Payment date
            <input
              required
              type="date"
              value={form.paid_date}
              onChange={(e) => setForm({ ...form, paid_date: e.target.value })}
            />
          </label>
          <label className="field">
            Reference / transaction number
            <input
              maxLength="120"
              value={form.payment_reference}
              onChange={(e) =>
                setForm({ ...form, payment_reference: e.target.value })
              }
              placeholder="Optional"
            />
          </label>
          <label className="field span-two">
            Notes
            <input
              maxLength="500"
              value={form.remarks}
              onChange={(e) => setForm({ ...form, remarks: e.target.value })}
              placeholder="Optional payment notes"
            />
          </label>
          <div className="fee-form-actions span-two">
            <button className="primary-btn" disabled={busy || !selectedStudent}>
              {busy ? "Recording…" : "Record payment"} <Check size={15} />
            </button>
          </div>
        </form>
      </section>
      <section className="panel list-panel">
        <div className="panel-head">
          <div>
            <h3>Recent offline payments</h3>
            <p>Most recently recorded payments across institutions.</p>
          </div>
        </div>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                {["receipt_number", "student_no", "student_name", "amount", "payment_mode", "payment_reference", "paid_at"].map((column) => (
                  <th key={column}>{pretty(column)}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {recentPayments.map((payment) => (
                <tr key={payment.id}>
                  <td>{payment.receipt_number || "—"}</td>
                  <td>{payment.student_no}</td>
                  <td>{payment.student_name}</td>
                  <td>{money(payment.amount)}</td>
                  <td>{payment.payment_mode}</td>
                  <td>{payment.payment_reference || "—"}</td>
                  <td>{payment.paid_at ? new Date(payment.paid_at).toLocaleDateString("en-IN") : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {!recentPayments.length && (
            <div className="empty-state">
              <b>No offline payments recorded yet</b>
              <span>Newly recorded payments will appear here.</span>
            </div>
          )}
        </div>
      </section>
    </>
  );
}

function CollectionPage({ refreshKey }) {
  return (
    <TablePage
      title="Collection Report"
      subtitle="Payment collections and transaction status."
      endpoint="/api/finance/collection-report"
      columns={[
        "student_no",
        "student_name",
        "institution_name",
        "amount",
        "payment_mode",
        "payment_reference",
        "receipt_number",
        "status",
        "paid_at",
      ]}
      refreshKey={refreshKey}
    />
  );
}
function FinanceResource({ resource, refreshKey, onChanged, user }) {
  const meta = configs[resource];
  const [rows, setRows] = useState([]),
    [modal, setModal] = useState(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [query, setQuery] = useState("");
  const load = useCallback(
    () =>
      api(`/api/finance/${resource}`)
        .then(setRows)
        .catch((e) => setError(e.message)),
    [resource],
  );
  const [refs, setRefs] = useState({
    institutions: [],
    feeStructures: [],
    feeCategories: [],
  });
  useEffect(() => {
    load();
  }, [load, refreshKey]);
  useEffect(() => {
    Promise.all([
      api("/api/finance/academic-masters").catch(() => ({ institutions: [] })),
      api("/api/finance/fee-structures").catch(() => []),
      api("/api/finance/fee-categories").catch(() => []),
    ]).then(([masters, feeStructures, feeCategories]) =>
      setRefs({
        institutions: masters.institutions || [],
        feeStructures,
        feeCategories,
      }),
    );
  }, [refreshKey]);
  const filtered = rows.filter((r) =>
    JSON.stringify(r).toLowerCase().includes(query.toLowerCase()),
  );
  async function save(e) {
    e.preventDefault();
    setError("");
    const missing = meta.fields.find(
      ([k, label, , required]) =>
        required &&
        (modal[k] === undefined || modal[k] === null || modal[k] === ""),
    );
    if (missing) {
      setError(`${missing[1]} is required.`);
      return;
    }
    setBusy(true);
    try {
      const body = {};
      meta.fields.forEach(([k, , t]) => {
        let v = modal[k];
        if (t === "number") v = v === "" ? 0 : Number(v);
        if (t === "boolean") v = Boolean(v);
        if (t === "reference" || t === "fee-category-reference")
          v = v === "" ? null : Number(v);
        body[k] = v;
      });
      await api(`/api/finance/${resource}${modal.id ? `/${modal.id}` : ""}`, {
        method: modal.id ? "PATCH" : "POST",
        body: JSON.stringify(body),
      });
      setModal(null);
      await load();
      onChanged(`${meta.singular} saved.`);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  async function remove(row) {
    if (!confirm(`Delete ${meta.singular.toLowerCase()}?`)) return;
    try {
      await api(`/api/finance/${resource}/${row.id}`, { method: "DELETE" });
      await load();
      onChanged("Record deleted.");
    } catch (e) {
      setError(e.message);
    }
  }
  return (
    <>
      <Header
        title={meta.title}
        subtitle={`Configure and maintain ${meta.title.toLowerCase()} across all institutions.`}
        actions={
          <button
            className="primary-btn"
            onClick={() => setModal({ institution_id: "" })}
          >
            <Plus size={16} /> Add {meta.singular}
          </button>
        }
      />
      {error && (
        <div className="banner error-banner">
          <AlertCircle size={16} />
          {error}
        </div>
      )}
      <section className="panel list-panel">
        <div className="list-toolbar">
          <div className="search-box">
            <Search size={15} />
            <input
              placeholder={`Search ${meta.title.toLowerCase()}…`}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <span className="result-count">{filtered.length} records</span>
        </div>
        {[
          "fee-heads",
          "fee-categories",
          "scholarships",
          "installments",
        ].includes(resource) &&
          filtered.length > 0 && (
            <p className="copy-help">
              <Copy size={13} /> Copy is between Edit and Delete in each row’s
              Actions column.
            </p>
          )}
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                {meta.cols.map((c) => (
                  <th key={c}>{pretty(c)}</th>
                ))}
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filtered.map((r) => (
                <tr key={r.id}>
                  {meta.cols.map((c) => (
                    <td key={c}>
                      {typeof r[c] === "boolean"
                        ? r[c]
                          ? "Yes"
                          : "No"
                        : c === "amount"
                          ? money(r[c])
                          : c === "institution_id"
                            ? r.institution_name ||
                              r.institution_code ||
                              r[c] ||
                              "—"
                            : (r[c] ?? "—")}
                    </td>
                  ))}
                  <td>
                    <button
                      type="button"
                      className="row-icon edit"
                      title="Edit"
                      aria-label={`Edit ${meta.singular}`}
                      onClick={() => setModal(r)}
                    >
                      <Pencil size={14} />
                    </button>
                    {[
                      "fee-heads",
                      "fee-categories",
                      "scholarships",
                      "installments",
                    ].includes(resource) && (
                      <button
                        type="button"
                        className="row-icon copy"
                        title="Copy / Duplicate (opens a pre-filled form)"
                        aria-label={`Copy ${meta.singular}`}
                        onClick={() => {
                          const { id, ...copy } = r;
                          setModal({
                            ...copy,
                            _duplicate: true,
                            institution_id: copy.institution_id || "",
                          });
                        }}
                      >
                        <Copy size={14} />
                      </button>
                    )}
                    <button
                      type="button"
                      className="row-icon delete"
                      title="Delete"
                      aria-label={`Delete ${meta.singular}`}
                      onClick={() => remove(r)}
                    >
                      <Trash2 size={14} />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {!filtered.length && (
            <div className="empty-state">
              <b>No records found</b>
              <span>Add a record to begin configuration.</span>
            </div>
          )}
        </div>
      </section>
      {modal && (
        <div
          className="modal-backdrop"
          onMouseDown={(e) => {
            if (e.target === e.currentTarget) setModal(null);
          }}
        >
          <div className="modal-card">
            <div className="modal-head">
              <div>
                <div className="eyebrow">FINANCE CONFIGURATION</div>
                <h2>
                  {modal.id ? "Edit" : modal._duplicate ? "Duplicate" : "Add"}{" "}
                  {meta.singular}
                </h2>
              </div>
              <button className="icon-btn" onClick={() => setModal(null)}>
                <X size={18} />
              </button>
            </div>
            <form onSubmit={save}>
              <div className="form-grid">
                {meta.fields.map(([k, label, type, required, options]) =>
                  type === "fee-category-reference" ? (
                    <label className="field" key={k}>
                      {label}
                      <select
                        value={modal[k] ?? ""}
                        onChange={(e) =>
                          setModal({ ...modal, [k]: e.target.value })
                        }
                      >
                        <option value="">Select category</option>
                        {refs.feeCategories
                          .filter(
                            (category) =>
                              !modal.institution_id ||
                              Number(category.institution_id) ===
                                Number(modal.institution_id),
                          )
                          .map((category) => (
                            <option key={category.id} value={category.id}>
                              {category.name}
                            </option>
                          ))}
                      </select>
                    </label>
                  ) : type === "reference" ? (
                    k === "institution_id" ? (
                      <label className="field" key={k}>
                        {label}
                        <select
                          className="institution-course-select"
                          required={required}
                          value={modal[k] ?? ""}
                          onChange={(e) =>
                            setModal({
                              ...modal,
                              [k]: e.target.value,
                              ...(resource === "fee-heads"
                                ? { category_id: "" }
                                : {}),
                            })
                          }
                        >
                          <option value="">Select institution</option>
                          {refs.institutions.map((institution) => (
                            <option key={institution.id} value={institution.id}>
                              {[institution.code, institution.name]
                                .filter(Boolean)
                                .join(" · ")}
                            </option>
                          ))}
                        </select>
                      </label>
                    ) : (
                      <label className="field" key={k}>
                        {label}
                        <select
                          required={required}
                          value={modal[k] ?? ""}
                          onChange={(e) =>
                            setModal({ ...modal, [k]: e.target.value })
                          }
                        >
                          <option value="">Select {label.toLowerCase()}</option>
                          {refs.feeStructures.map((o) => (
                            <option
                              key={o.id}
                              value={o.id}
                            >{`${o.institution_name || "Institution"} · ${o.id} · ${o.academic_year || "Fee structure"} · ₹${o.amount}`}</option>
                          ))}
                        </select>
                      </label>
                    )
                  ) : type === "boolean" ? (
                    <label className="toggle-field" key={k}>
                      {label}
                      <input
                        type="checkbox"
                        checked={Boolean(modal[k])}
                        onChange={(e) =>
                          setModal({ ...modal, [k]: e.target.checked })
                        }
                      />
                    </label>
                  ) : (
                    <label className="field" key={k}>
                      {label}
                      {type === "select" ? (
                        <select
                          required={required}
                          value={modal[k] ?? ""}
                          onChange={(e) =>
                            setModal({ ...modal, [k]: e.target.value })
                          }
                        >
                          <option value="">Select</option>
                          {options.map((o) => (
                            <option key={o}>{o}</option>
                          ))}
                        </select>
                      ) : (
                        <input
                          required={required}
                          type={type}
                          value={modal[k] ?? ""}
                          onChange={(e) =>
                            setModal({ ...modal, [k]: e.target.value })
                          }
                        />
                      )}
                    </label>
                  ),
                )}
              </div>
              <div className="modal-actions">
                <button
                  type="button"
                  className="secondary-btn"
                  onClick={() => setModal(null)}
                >
                  Cancel
                </button>
                <button
                  className={`primary-btn ${modal._duplicate ? "" : "save-btn"}`}
                  disabled={busy}
                >
                  {busy
                    ? "Saving…"
                    : modal._duplicate
                      ? "Create duplicate"
                      : "Save"}{" "}
                  <Check size={15} />
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </>
  );
}
function download(name, rows) {
  if (!rows.length) return;
  const keys = Object.keys(rows[0]);
  const csv = [
    keys.join(","),
    ...rows.map((r) =>
      keys
        .map((k) => `"${String(r[k] ?? "").replaceAll('"', '""')}"`)
        .join(","),
    ),
  ].join("\n");
  const a = document.createElement("a");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}
