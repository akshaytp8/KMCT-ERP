import React, { useEffect, useState } from "react";
import {
  Bell,
  BookOpen,
  CalendarCheck,
  CalendarClock,
  CalendarDays,
  Check,
  ChevronRight,
  ClipboardCheck,
  ClipboardList,
  Clock,
  FileCheck2,
  GraduationCap,
  LayoutDashboard,
  Library,
  LogOut,
  Menu,
  MessageSquare,
  NotebookTabs,
  ShieldCheck,
  UserRound,
  Users,
  X,
} from "lucide-react";
import { roleLabel } from "./utils";
import { Dashboard, Profile, MyAttendance } from "./pages/OverviewPages";
import {
  Timetable,
  Classes,
  Students,
  StudentAttendance,
  Corrections,
  Assessments,
  LessonPlans,
  CalendarPage,
  LMSPage,
  FeedbackPage,
  NoticesPage,
} from "./pages/AcademicPages";
import { MyLeave, MyODCoff, MyAppraisal } from "./pages/RequestPages";
import { Approvals, EmployeesDirectory } from "./pages/ApprovalsPages";
import "./faculty.css";


const FACULTY_NAV = [
  {
    title: 'MY REQUESTS',
    items: [
      ['leave', 'My Leave', CalendarClock],
      ['od-coff', 'My OD / C-Off Leave', ClipboardList],
    ],
  },
];

const APPROVER_NAV = [
  { title: "OVERVIEW", items: [["dashboard", "Dashboard", LayoutDashboard]] },
  { title: "APPROVALS", items: [["approvals", "Approvals", ClipboardCheck]] },
  { title: "INSTITUTION", items: [["employees", "Employees", Users]] },
];
export default function FacultyPortal({ user, onLogout }) {
  const isFaculty = user?.role === "FACULTY";
  const nav = isFaculty ? FACULTY_NAV : APPROVER_NAV;
  const [active,setActive]=useState(isFaculty?'leave':'dashboard');
  const [menuOpen, setMenuOpen] = useState(false),
    [refresh, setRefresh] = useState(0),
    [toast, setToast] = useState("");
  const reload = () => setRefresh((x) => x + 1);
  useEffect(() => {
    if (!toast) return;
    const timer = setTimeout(() => setToast(""), 3200);
    return () => clearTimeout(timer);
  }, [toast]);
  const title =
    nav.flatMap((g) => g.items).find((x) => x[0] === active)?.[1] ||
    "Dashboard";
  const changed = (message) => {
    reload();
    setToast(message);
  };
  let content;
  if (active === "dashboard")
    content = <Dashboard user={user} refresh={refresh} go={setActive} />;
  else if (active === "profile") content = <Profile refresh={refresh} />;
  else if (active === "my-attendance")
    content = <MyAttendance refresh={refresh} />;
  else if (active === "timetable") content = <Timetable refresh={refresh} />;
  else if (active === "classes") content = <Classes refresh={refresh} />;
  else if (active === "students") content = <Students refresh={refresh} />;
  else if (active === "student-attendance")
    content = <StudentAttendance refresh={refresh} changed={changed} />;
  else if (active === "corrections")
    content = <Corrections refresh={refresh} changed={changed} />;
  else if (active === "assessments")
    content = (
      <Assessments refresh={refresh} changed={changed} role={user.role} />
    );
  else if (active === "lesson-plans")
    content = <LessonPlans refresh={refresh} changed={changed} />;
  else if (active === "calendar") content = <CalendarPage refresh={refresh} />;
  else if (active === "lms")
    content = <LMSPage refresh={refresh} changed={changed} />;
  else if (active === "feedback") content = <FeedbackPage refresh={refresh} />;
  else if (active === "notices") content = <NoticesPage refresh={refresh} />;
  else if (active === "leave")
    content = <MyLeave refresh={refresh} changed={changed} />;
  else if (active === "od-coff")
    content = <MyODCoff refresh={refresh} changed={changed} />;
  else if (active === "my-appraisal")
    content = <MyAppraisal refresh={refresh} changed={changed} />;
  else if (active === "approvals")
    content = (
      <Approvals refresh={refresh} changed={changed} role={user.role} />
    );
  else if (active === "employees")
    content = <EmployeesDirectory refresh={refresh} />;
  return (
    <div className="app-shell faculty-shell">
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
            <small>{roleLabel(user.role)} workspace</small>
          </span>
        </div>
        <nav className="nav-list">
          {nav.map((g) => (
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
            <span>Secure {roleLabel(user.role)} session</span>
          </div>
          <div className="profile-row">
            <div className="avatar">{(user?.full_name || "F")[0]}</div>
            <div className="profile-copy">
              <b>{user?.full_name || "Faculty"}</b>
              <small>{roleLabel(user.role)}</small>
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
              {user?.full_name} <span className="topbar-sep">·</span>{" "}
              {roleLabel(user.role)} <span className="topbar-sep">·</span>{" "}
              {user?.institution_name || "Institution not assigned"}
            </span>
            <div className="top-avatar">{(user?.full_name || "F")[0]}</div>
          </div>
        </header>
        <div className="page-wrap">
          {content}
          <footer className="page-footer">
            © {new Date().getFullYear()} KMCT ERP <span>·</span>{" "}
            {roleLabel(user.role)} Portal{" "}
            <span className="footer-status">
              <i /> Academic workspace
            </span>
          </footer>
        </div>
      </main>
      {toast && (
        <div className="toast faculty-toast">
          <Check size={17} />
          {toast}
        </div>
      )}
    </div>
  );
}
