import React, { useEffect, useState } from "react";
import {
  Activity,
  Bell,
  BookOpen,
  CalendarDays,
  ChevronRight,
  ClipboardList,
  FileText,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Settings,
  ShieldCheck,
  Users,
  UserPlus,
  X,
} from "lucide-react";
import { DashboardPage } from "./pages/DashboardPage";
import { StudentsPage } from "./pages/StudentsPage";
import { AttendancePage, TimetablePage } from "./pages/AcademicPages";
import { NoticesPage, UserAccessPage } from "./pages/CommunicationPages";
import { ReportsPage } from "./pages/ReportsPage";
import "./admin.css";

const NAV = [
  { title: "OVERVIEW", items: [["dashboard", "Dashboard", LayoutDashboard]] },
  {
    title: "STUDENT ADMINISTRATION",
    items: [
      ["admission", "Student Admission", UserPlus],
      ["students", "Student Master", Users],
      ["bulk-import", "Student Bulk Import", ClipboardList],
      ["documents", "Student Documents", FileText],
      ["course-batch", "Course & Batch Mapping", BookOpen],
      ["academic-year", "Academic Year Mapping", CalendarDays],
      ["semester", "Semester / Year Mapping", GraduationCap],
      ["promotion", "Student Promotion", Activity],
      ["status", "Student Status Management", Settings],
    ],
  },
  {
    title: "ACADEMIC OPERATIONS",
    items: [
      ["attendance", "Attendance Monitoring", ClipboardList],
      ["timetable", "Timetable Management", CalendarDays],
      ["faculty-allocation", "Faculty Allocation", Users],
    ],
  },
  {
    title: "COMMUNICATION & ACCESS",
    items: [
      ["notices", "Notices & Communication", Bell],
      ["user-access", "User Access Management", ShieldCheck],
    ],
  },
  {
    title: "REPORTS",
    items: [
      ["student-reports", "Student Reports", FileText],
      ["academic-reports", "Academic Reports", GraduationCap],
    ],
  },
];
const TITLES = Object.fromEntries(
  NAV.flatMap((group) => group.items.map(([id, label]) => [id, label])),
);

export default function AdminPortal({ user, onLogout }) {
  const [active, setActive] = useState("dashboard");
  const [menuOpen, setMenuOpen] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [toast, setToast] = useState("");
  const [error, setError] = useState("");
  const reload = () => setRefresh((v) => v + 1);
  const changed = (message) => {
    reload();
    setToast(message);
    setError("");
  };
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(""), 3200);
    return () => clearTimeout(timer);
  }, [toast]);
  let page;
  const shared = { refresh, changed, go: setActive };
  if (active === "dashboard") page = <DashboardPage {...shared} />;
  else if (
    [
      "admission",
      "students",
      "bulk-import",
      "documents",
      "course-batch",
      "academic-year",
      "semester",
      "promotion",
      "status",
    ].includes(active)
  )
    page = <StudentsPage {...shared} user={user} mode={active} />;
  else if (active === "attendance") page = <AttendancePage {...shared} />;
  else if (["timetable", "faculty-allocation"].includes(active))
    page = <TimetablePage {...shared} user={user} mode={active} />;
  else if (active === "notices") page = <NoticesPage {...shared} />;
  else if (active === "user-access") page = <UserAccessPage {...shared} />;
  else if (["student-reports", "academic-reports"].includes(active))
    page = <ReportsPage {...shared} mode={active} />;
  const title = TITLES[active] || "Dashboard";
  return (
    <div className="app-shell admin-shell">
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
            <small>Admin workspace</small>
          </span>
        </div>
        <nav className="nav-list">
          {NAV.map((group) => (
            <div className="nav-group" key={group.title}>
              <div className="nav-heading">{group.title}</div>
              {group.items.map(([id, label, Icon]) => (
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
            <span>Secure Admin session</span>
          </div>
          <div className="profile-row">
            <div className="avatar">{(user?.full_name || "A")[0]}</div>
            <div className="profile-copy">
              <b>{user?.full_name || "Admin"}</b>
              <small>ADMIN</small>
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
              {user?.full_name} <span className="topbar-sep">·</span> Admin{" "}
              <span className="topbar-sep">·</span>{" "}
              {user?.institution_name || "Institution not assigned"}
            </span>
            <div className="top-avatar">{(user?.full_name || "A")[0]}</div>
          </div>
        </header>
        <div className="page-wrap">
          {page}
          <footer className="page-footer">
            © {new Date().getFullYear()} KMCT ERP <span>·</span> Admin Portal{" "}
            <span className="footer-status">
              <i /> Institution workspace
            </span>
          </footer>
        </div>
      </main>
      {toast && (
        <div className="toast admin-toast">
          <span>✓</span>
          {toast}
        </div>
      )}
      {error && (
        <div className="admin-global-error">
          {error}
          <button onClick={() => setError("")}>Dismiss</button>
        </div>
      )}
    </div>
  );
}
