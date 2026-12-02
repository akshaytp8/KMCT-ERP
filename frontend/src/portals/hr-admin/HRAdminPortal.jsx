import React, { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  CalendarDays,
  Check,
  ChevronRight,
  Clock,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Plus,
  Search,
  ShieldCheck,
  Users,
  BriefcaseBusiness,
  ClipboardCheck,
  X,
  CheckCircle2,
  Building2,
} from "lucide-react";
import { api, clearToken } from "../../shared/api/client";
import LeaveManagementPage from "../../shared/LeaveManagementPage";

const NAV = [
  { title: "OVERVIEW", items: [["dashboard", "Dashboard", LayoutDashboard]] },
  { title: "EMPLOYEE MANAGEMENT", items: [["employees", "Employees", Users]] },
  { title: "TIME & ATTENDANCE", items: [["attendance", "Attendance", Clock]] },
  {
    title: "REQUESTS & APPROVALS",
    items: [
      ["leave", "Leave Requests", CalendarDays],
      ["leave-settings", "Leave Entitlements", Users],
      ["od", "OD / C-Off", ClipboardCheck],
    ],
  },
];

const money = (n) => new Intl.NumberFormat("en-IN").format(Number(n || 0));
const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};
const timeLabel = (value) =>
  value
    ? new Date(`2000-01-01T${value}`).toLocaleTimeString("en-IN", {
        hour: "2-digit",
        minute: "2-digit",
      })
    : "—";
const durationLabel = (minutes) =>
  minutes == null ? "—" : `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
function Status({ value }) {
  let v = String(value || "Pending");
  let cls =
    v.toLowerCase().includes("approved") || v === "Present"
      ? "good"
      : v === "Absent" || v === "Rejected"
        ? "bad"
        : v === "Not Marked"
          ? "warn"
          : "info";
  return <span className={`hr-status ${cls}`}>{v}</span>;
}
function Header({ title, desc, action }) {
  return (
    <div className="page-header">
      <div>
        <div className="eyebrow">KMCT ERP · HR ADMIN</div>
        <h1>{title}</h1>
        <p>{desc}</p>
      </div>
      {action}
    </div>
  );
}
function Table({ columns, rows, empty = "No records found" }) {
  return (
    <div className="panel">
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {columns.map((c) => (
                <th key={c.key}>{c.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length ? (
              rows.map((r, i) => (
                <tr key={r.id || r.employee_id || i}>
                  {columns.map((c) => (
                    <td key={c.key}>
                      {c.render ? c.render(r) : (r[c.key] ?? "—")}
                    </td>
                  ))}
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={columns.length}>
                  <div className="empty-state">{empty}</div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
export default function HRPortal({ user, onLogout }) {
  const [active, setActive] = useState("dashboard"),
    [menuOpen, setMenuOpen] = useState(false),
    [refresh, setRefresh] = useState(0),
    [toast, setToast] = useState("");
  const [date, setDate] = useState(today());
  const reload = () => setRefresh((x) => x + 1);
  useEffect(() => {
    if (!toast) return;
    let t = setTimeout(() => setToast(""), 3000);
    return () => clearTimeout(t);
  }, [toast]);
  const title =
    NAV.flatMap((g) => g.items).find((x) => x[0] === active)?.[1] ||
    "Dashboard";
  return (
    <div className="app-shell">
      <aside className={`sidebar ${menuOpen ? "open" : ""}`}>
        <div className="brand">
          <div className="brand-mark">
            KMCT <span>ERP</span>
          </div>
          <div className="brand-sub">
            {user?.institution_name || "Institution workspace"}
          </div>
          <button className="mobile-close" onClick={() => setMenuOpen(false)}>
            <X size={18} />
          </button>
        </div>
        <div className="institution-chip">
          <span className="institution-dot" />
          <span>
            <b>{user?.institution_name || "Institution not assigned"}</b>
            <small>HR workspace</small>
          </span>
        </div>
        <nav className="nav-list">
          {NAV.map((g) => (
            <div className="nav-group" key={g.title}>
              <div className="nav-heading">{g.title}</div>
              {g.items.map(([id, label, Icon]) => (
                <button
                  key={id}
                  className={`nav-item ${active === id ? "active" : ""}`}
                  onClick={() => {
                    setActive(id);
                    setMenuOpen(false);
                  }}
                >
                  <Icon size={17} />
                  <span>{label}</span>
                  {active === id && <span className="active-indicator" />}
                </button>
              ))}
            </div>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <div className="secure-note">
            <ShieldCheck size={15} />
            <span>Secure HR session</span>
          </div>
          <div className="profile-row">
            <div className="avatar">{(user?.full_name || "H")[0]}</div>
            <div className="profile-copy">
              <b>{user?.full_name || "HR Admin"}</b>
              <small>HR ADMIN</small>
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
              <b>{title}</b>
            </div>
          </div>
          <div className="topbar-right">
            <span className="topbar-institution">
              {user?.full_name || "HR Admin"}{" "}
              <span className="topbar-sep">·</span> HR{" "}
              <span className="topbar-sep">·</span>{" "}
              {user?.institution_name || "Institution not assigned"}
            </span>
            <div className="top-avatar">{(user?.full_name || "H")[0]}</div>
          </div>
        </header>
        <div className="page-wrap">
          {active === "dashboard" ? (
            <Dashboard
              refresh={refresh}
              go={setActive}
              institutionName={user?.institution_name}
            />
          ) : active === "employees" ? (
            <Employees
              refresh={refresh}
              changed={(m) => {
                reload();
                setToast(m);
              }}
              institutionName={user?.institution_name}
            />
          ) : active === "attendance" ? (
            <Attendance
              date={date}
              setDate={setDate}
              refresh={refresh}
              changed={(m) => {
                reload();
                setToast(m);
              }}
              today={today()}
            />
          ) : active === "leave" ? (
            <Leave
              refresh={refresh}
              changed={(m) => {
                reload();
                setToast(m);
              }}
            />
          ) : active === "leave-settings" ? (
            <LeaveManagementPage
              refreshKey={refresh}
              onChanged={(message) => {
                reload();
                setToast(message);
              }}
              portalLabel="HR ADMIN"
            />
          ) : active === "od" ? (
            <ODCoff
              refresh={refresh}
              changed={(m) => {
                reload();
                setToast(m);
              }}
            />
          ) : (
            <Appraisals
              refresh={refresh}
              changed={(m) => {
                reload();
                setToast(m);
              }}
            />
          )}
          <footer className="page-footer">
            © {new Date().getFullYear()} KMCT ERP <span>·</span> HR Admin Portal{" "}
            <span className="footer-status">
              <i /> HR workspace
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
function Dashboard({ refresh, go, institutionName }) {
  const [d, setD] = useState(null),
    [err, setErr] = useState("");
  useEffect(() => {
    api("/api/hr/dashboard")
      .then(setD)
      .catch((e) => setErr(e.message));
  }, [refresh]);
  const cards = d
    ? [
        ["Employees", d.employees, Users, "blue"],
        ["Present Today", d.present_today, CheckCircle2, "green"],
        [
          "Pending Leave Requests",
          d.pending_leave_requests,
          CalendarDays,
          "amber",
        ],
      ]
    : [];
  return (
    <>
      <Header title="HR dashboard" desc="Employee and attendance management." />
      {err && (
        <div className="banner error-banner">
          <AlertCircle size={16} />
          {err}
        </div>
      )}
      <div className="stats-grid hr-stats">
        {cards.map(([n, v, I, c]) => (
          <div className="stat-card" key={n}>
            <div className={`stat-icon ${c}`}>
              <I size={18} />
            </div>
            <div className="stat-label">{n}</div>
            <div className="stat-value">{money(v)}</div>
            <div className="stat-hint">
              {institutionName || "All institutions"}
            </div>
          </div>
        ))}
      </div>
    </>
  );
}
function Employees({ refresh, changed, institutionName }) {
  const [rows, setRows] = useState([]),
    [q, setQ] = useState(""),
    [show, setShow] = useState(false),
    [facultyTypes, setFacultyTypes] = useState({}),
    [form, setForm] = useState({
      employee_no: "",
      full_name: "",
      department: "",
      designation: "",
      faculty_type: "",
      status: "Active",
    }),
    [savingFacultyType, setSavingFacultyType] = useState(null),
    [err, setErr] = useState("");
  useEffect(() => {
    api("/api/hr/employees")
      .then((employees) => {
        setRows(employees);
        setFacultyTypes(Object.fromEntries(
          employees.map((employee) => [
            employee.id,
            employee.faculty_type || "",
          ]),
        ));
      })
      .catch((e) => setErr(e.message));
  }, [refresh]);
  const filtered = rows.filter((x) =>
    (x.full_name + " " + x.employee_no + " " + (x.department || ""))
      .toLowerCase()
      .includes(q.toLowerCase()),
  );
  async function save(e) {
    e.preventDefault();
    try {
      await api("/api/hr/employees", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setShow(false);
      setForm({
        employee_no: "",
        full_name: "",
        department: "",
        designation: "",
        faculty_type: "",
        status: "Active",
      });
      changed("Employee created successfully");
    } catch (e) {
      setErr(e.message);
    }
  }
  async function saveFacultyType(employee) {
    setSavingFacultyType(employee.id);
    setErr("");
    try {
      await api(`/api/hr/employees/${employee.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          faculty_type: facultyTypes[employee.id] || null,
        }),
      });
      changed(`${employee.full_name} faculty type updated`);
    } catch (e) {
      setErr(e.message);
    } finally {
      setSavingFacultyType(null);
    }
  }
  return (
    <>
      <Header
        title="Employee management"
        desc="Maintain employee master records, departments and designations."
        action={
          <button className="primary-btn" onClick={() => setShow(true)}>
            <Plus size={16} /> Add employee
          </button>
        }
      />
      <div className="toolbar">
        <div className="searchbox">
          <Search size={16} />
          <input
            placeholder="Search employee, code or department"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <span className="panel-chip">{rows.length} employees</span>
      </div>
      {err && <div className="banner error-banner">{err}</div>}
      <Table
        columns={[
          { key: "employee_no", label: "EMPLOYEE CODE" },
          { key: "full_name", label: "EMPLOYEE" },
          { key: "institution_name", label: "INSTITUTION" },
          { key: "department", label: "DEPARTMENT" },
          { key: "designation", label: "DESIGNATION" },
          {
            key: "faculty_type",
            label: "FACULTY TYPE",
            render: (employee) => (
              <select
                className="leave-management-input"
                value={facultyTypes[employee.id] ?? ""}
                onChange={(event) =>
                  setFacultyTypes({
                    ...facultyTypes,
                    [employee.id]: event.target.value,
                  })
                }
                aria-label={`${employee.full_name} faculty type`}
              >
                <option value="">Unassigned</option>
                <option value="TEACHING">Teaching</option>
                <option value="NON_TEACHING">Non-teaching</option>
              </select>
            ),
          },
          {
            key: "faculty_type_action",
            label: "ACTION",
            render: (employee) => (
              <button
                type="button"
                className="primary-btn save-btn"
                disabled={savingFacultyType === employee.id}
                onClick={() => saveFacultyType(employee)}
              >
                Save type
              </button>
            ),
          },
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },
        ]}
        rows={filtered}
      />
      {show && (
        <Modal title="Add employee" close={() => setShow(false)}>
          <form className="hr-form" onSubmit={save}>
            <label>
              Institution
              <input
                value={institutionName || "Institution not assigned"}
                readOnly
              />
            </label>
            {[
              ["employee_no", "Employee code"],
              ["full_name", "Full name"],
              ["department", "Department"],
              ["designation", "Designation"],
            ].map(([k, l]) => (
              <label key={k}>
                {l}
                <input
                  required={["employee_no", "full_name"].includes(k)}
                  value={form[k]}
                  onChange={(e) => setForm({ ...form, [k]: e.target.value })}
                />
              </label>
            ))}
            <label>
              Faculty type
              <select
                value={form.faculty_type}
                onChange={(e) =>
                  setForm({ ...form, faculty_type: e.target.value })
                }
              >
                <option value="">Unassigned</option>
                <option value="TEACHING">Teaching</option>
                <option value="NON_TEACHING">Non-teaching</option>
              </select>
            </label>
            <label>
              Status
              <select
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
              >
                <option>Active</option>
                <option>Inactive</option>
              </select>
            </label>
            <button className="primary-btn save-btn full">Save employee</button>
          </form>
        </Modal>
      )}
    </>
  );
}

function Attendance({ date, setDate, refresh, changed, today }) {
  const [rows, setRows] = useState([]),
    [err, setErr] = useState(""),
    [busy, setBusy] = useState("");

  useEffect(() => {
    setErr("");
    api("/api/hr/attendance?attendance_date=" + date)
      .then(setRows)
      .catch((e) => setErr(e.message));
  }, [date, refresh]);

  async function punch(r, action) {
    setBusy(`${r.employee_id}-${action}`);
    setErr("");
    try {
      await api(`/api/hr/attendance/${action}`, {
        method: "POST",
        body: JSON.stringify({ employee_id: r.employee_id }),
      });
      changed(
        `${r.full_name}: ${action === "punch-in" ? "Punch in recorded" : "Punch out recorded"}`,
      );
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy("");
    }
  }

  async function mark(r, status) {
    setBusy(`${r.employee_id}-${status}`);
    setErr("");
    try {
      await api("/api/hr/attendance/mark", {
        method: "POST",
        body: JSON.stringify({
          employee_id: r.employee_id,
          attendance_date: date,
          status: status,
        }),
      });
      changed(`${r.full_name}: marked ${status}`);
    } catch (e) {
      setErr(e.message);
    } finally {
      setBusy("");
    }
  }

  return (
    <>
      <Header
        title="Daily Employee Attendance"
        desc="Present requires 8 working hours. Under 4 hours is Absent; 4 to under 8 hours is Half Day."
        action={
          <label className="date-field">
            Attendance date
            <input
              type="date"
              value={date}
              onChange={(e) => setDate(e.target.value)}
            />
          </label>
        }
      />

      {err && <div className="banner error-banner">{err}</div>}

      <Table
        columns={[
          { key: "employee_no", label: "CODE" },
          { key: "full_name", label: "EMPLOYEE" },
          { key: "in_time", label: "IN", render: (r) => timeLabel(r.in_time) },
          {
            key: "out_time",
            label: "OUT",
            render: (r) => timeLabel(r.out_time),
          },
          {
            key: "working_minutes",
            label: "WORKED",
            render: (r) =>
              r.working_minutes == null
                ? "—"
                : `${Math.floor(r.working_minutes / 60)}h ${r.working_minutes % 60}m`,
          },
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },

          {
            key: "punch",
            label: "PUNCH IN / OUT",
            render: (r) => {
              if (date !== today) {
                return <span className="muted">View only</span>;
              }

              if (r.out_time) {
                return <Status value="Completed" />;
              }

              if (!r.in_time) {
                if (r.status === "Absent") {
                  return <Status value="Absent" />;
                }
                return (
                  <button
                    className="mark-present"
                    disabled={!!busy}
                    onClick={() => punch(r, "punch-in")}
                  >
                    {busy === `${r.employee_id}-punch-in`
                      ? "Saving..."
                      : "Punch In"}
                  </button>
                );
              }

              return (
                <button
                  className="mark-absent"
                  disabled={!!busy}
                  onClick={() => punch(r, "punch-out")}
                >
                  {busy === `${r.employee_id}-punch-out`
                    ? "Saving..."
                    : "Punch Out"}
                </button>
              );
            },
          },

          {
            key: "mark",
            label: "MARK ATTENDANCE",
            render: (r) =>
              r.od_approved ? (
                <Status value="On Duty" />
              ) : (
                <div className="mark-actions">
                  <button
                    className="mark-present"
                    disabled={!!busy || r.working_minutes == null || r.working_minutes < 480}
                    title="Present requires at least 8 completed working hours."
                    onClick={() => mark(r, "Present")}
                  >
                    Present
                  </button>

                  <button
                    className="mark-absent"
                    disabled={!!busy}
                    onClick={() => mark(r, "Absent")}
                  >
                    Absent
                  </button>
                </div>
              ),
          },
        ]}
        rows={rows}
        empty="No active employees found. Add employees first."
      />
    </>
  );
}

function Leave({ refresh, changed }) {
  const [rows, setRows] = useState([]),
    [err, setErr] = useState("");
  const load = () =>
    api("/api/hr/leave-requests")
      .then(setRows)
      .catch((e) => setErr(e.message));
  useEffect(() => {
    load();
  }, [refresh]);
  return (
    <>
      <Header
        title="Leave requests"
        desc="Monitor employee leave requests. HOD completes Level 1 and Principal completes Level 2 approval."
      />
      <div className="approval-note">
        <CheckCircle2 size={17} /> Approval actions are available in the HOD and
        Principal portals. HR Admin can monitor request status and
        balances.{" "}
      </div>
      {err && <div className="banner error-banner">{err}</div>}
      <Table
        columns={[
          { key: "employee_no", label: "CODE" },
          { key: "employee_name", label: "EMPLOYEE" },
          { key: "leave_type", label: "LEAVE TYPE" },
          { key: "start_date", label: "FROM" },
          { key: "end_date", label: "TO" },
          { key: "days", label: "DAYS" },
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },
        ]}
        rows={rows}
        empty="No leave requests found."
      />
    </>
  );
}
function ODCoff({ refresh, changed }) {
  const [tab, setTab] = useState("od-requests"),
    [rows, setRows] = useState([]),
    [err, setErr] = useState("");
  useEffect(() => {
    api("/api/hr/" + tab)
      .then(setRows)
      .catch((e) => setErr(e.message));
  }, [tab, refresh]);
  const cols =
    tab === "od-requests"
      ? [
          { key: "employee_id", label: "EMPLOYEE ID" },
          { key: "od_date", label: "DATE" },
          { key: "location", label: "LOCATION" },
          { key: "purpose", label: "PURPOSE" },
        ]
      : tab === "coff-credits"
      ? [
          { key: "employee_id", label: "EMPLOYEE ID" },
          { key: "earned_date", label: "EARNED DATE" },
          { key: "days", label: "DAYS" },
          { key: "reason", label: "REASON" },
        ]
      : [
          { key: "employee_id", label: "EMPLOYEE ID" },
          { key: "utilisation_date", label: "LEAVE DATE" },
          { key: "days", label: "DAYS" },
          { key: "reason", label: "REASON" },
        ];
  return (
    <>
      <Header
        title="OD / Compensatory Off"
        desc="Monitor approved On Duty dates, C-Off credits and C-Off leave usage."
      />
      <div className="tab-row">
        <button
          className={tab === "od-requests" ? "selected" : ""}
          onClick={() => setTab("od-requests")}
        >
          On Duty
        </button>
        <button
          className={tab === "coff-credits" ? "selected" : ""}
          onClick={() => setTab("coff-credits")}
        >
          C-Off Credits
        </button>
        <button
          className={tab === "coff-utilisation" ? "selected" : ""}
          onClick={() => setTab("coff-utilisation")}
        >
          C-Off Utilisation
        </button>
      </div>
      {err && <div className="banner error-banner">{err}</div>}
      <Table
        columns={[
          ...cols,
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },
        ]}
        rows={rows}
        empty="No requests found."
      />
    </>
  );
}
function Modal({ title, close, children }) {
  return (
    <div
      className="hr-modal-backdrop"
      onMouseDown={(e) => e.target === e.currentTarget && close()}
    >
      <div className="hr-modal">
        <div className="hr-modal-head">
          <b>{title}</b>
          <button className="icon-btn" onClick={close}>
            <X size={18} />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

function Appraisals({ refresh, changed }) {
  const [rows, setRows] = useState([]),
    [employees, setEmployees] = useState([]),
    [err, setErr] = useState("");
  const [form, setForm] = useState({ employee_id: "", period: "" });
  async function load() {
    try {
      const [a, e] = await Promise.all([
        api("/api/hr/appraisals"),
        api("/api/hr/employees"),
      ]);
      setRows(a);
      setEmployees(e);
    } catch (e) {
      setErr(e.message);
    }
  }
  useEffect(() => {
    load();
  }, [refresh]);
  async function start(e) {
    e.preventDefault();
    setErr("");
    try {
      await api("/api/hr/appraisals", {
        method: "POST",
        body: JSON.stringify({
          employee_id: Number(form.employee_id),
          period: form.period,
        }),
      });
      setForm({ employee_id: "", period: "" });
      await load();
      changed(
        "Appraisal cycle started. Employee can now submit self-appraisal.",
      );
    } catch (e) {
      setErr(e.message);
    }
  }
  async function decision(row, decision) {
    let rating = null;
    if (decision === "Approve") {
      const value = window.prompt(
        "Enter HR appraisal rating from 1 to 5:",
        "4",
      );
      if (value === null) return;
      rating = Number(value);
      if (!Number.isFinite(rating) || rating < 1 || rating > 5) {
        setErr("Rating must be a number from 1 to 5.");
        return;
      }
    }
    try {
      await api(`/api/hr/appraisals/${row.id}/final-decision`, {
        method: "POST",
        body: JSON.stringify({ decision, rating }),
      });
      await load();
      changed(`HR appraisal ${decision.toLowerCase()}d.`);
    } catch (e) {
      setErr(e.message);
    }
  }
  return (
    <>
      <Header
        title="Employee appraisal"
        desc="Start an appraisal cycle, monitor employee self-appraisal, HOD evaluation and Principal review, then complete final HR approval."
      />
      <div className="approval-note">
        <CheckCircle2 size={17} /> Workflow: HR starts a cycle → Employee
        self-appraisal → HOD evaluation → Principal review → HR review and final
        approval.
      </div>
      {err && <div className="banner error-banner">{err}</div>}
      <div className="panel hr-form-panel">
        <div className="panel-head">
          <h3>Start appraisal cycle</h3>
          <span className="panel-chip">Self-appraisal first</span>
        </div>
        <form className="hr-form" onSubmit={start}>
          <label>
            Employee
            <select
              required
              value={form.employee_id}
              onChange={(e) =>
                setForm({ ...form, employee_id: e.target.value })
              }
            >
              <option value="">Select employee</option>
              {employees.map((x) => (
                <option value={x.id} key={x.id}>
                  {x.employee_no} · {x.full_name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Appraisal period
            <input
              required
              value={form.period}
              onChange={(e) => setForm({ ...form, period: e.target.value })}
              placeholder="2026 Annual"
            />
          </label>
          <button className="primary-btn full">Start appraisal</button>
        </form>
      </div>
      <Table
        columns={[
          { key: "employee_id", label: "EMPLOYEE ID" },
          { key: "period", label: "APPRAISAL PERIOD" },
          { key: "self_rating", label: "SELF RATING" },
          { key: "hod_rating", label: "HOD RATING" },
          { key: "principal_rating", label: "PRINCIPAL RATING" },
          { key: "hr_rating", label: "HR RATING" },
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },
          {
            key: "action",
            label: "ACTION",
            render: (r) => (
              <div className="mark-actions">
                <button
                  className="mark-present"
                  disabled={r.status !== "Pending HR"}
                  onClick={() => decision(r, "Approve")}
                >
                  Final approve
                </button>
                <button
                  className="mark-absent"
                  disabled={r.status !== "Pending HR"}
                  onClick={() => decision(r, "Reject")}
                >
                  Reject
                </button>
              </div>
            ),
          },
        ]}
        rows={rows}
      />
    </>
  );
}
