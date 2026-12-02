import React, { useEffect, useState } from "react";
import {
  Activity,
  Bell,
  CalendarDays,
  Check,
  ChevronRight,
  CircleHelp,
  CreditCard,
  FileText,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  ReceiptText,
  ShieldCheck,
  UserRound,
  Wallet,
  X,
  Award,
  ClipboardList,
} from "lucide-react";
import { api } from "../../shared/api/client";
import { Dashboard, Profile, AcademicDetails } from "./pages/OverviewPages";
import { Fees, Scholarship, Payments } from "./pages/FinancePages";
import { Attendance, Timetable, Notices } from "./pages/AcademicPages";
import { Support } from "./pages/SupportPages";
import "./student.css";


const NAV = [
  {
    title: "OVERVIEW",
    items: [
      ["profile", "My Profile", UserRound],
    ],
  },
  {
    title: 'FEE DETAILS',
    items: [
      ['fee-summary', 'My Fees', Wallet],
      ['online-payment', 'Pay Fees', CreditCard],
      ['payment-history', 'Payment History', ReceiptText],
      ["receipts", "Receipt Download", ReceiptText],
    ],
  },
];

const TITLES = Object.fromEntries(
  NAV.flatMap((g) => g.items.map(([id, label]) => [id, label])),
);

export default function StudentPortal({ user, onLogout }) {
  const [active,setActive]=useState('fee-summary');
  const [menuOpen, setMenuOpen] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [toast, setToast] = useState("");
  const [overview, setOverview] = useState(null);
  const reload = () => setRefresh((v) => v + 1);
  const changed = (message) => {
    reload();
    setToast(message);
  };
  useEffect(() => {
    api("/api/student/overview")
      .then(setOverview)
      .catch(() => setOverview(null));
  }, [refresh]);
  useEffect(() => {
    if (!toast) return;
    const t = setTimeout(() => setToast(""), 3200);
    return () => clearTimeout(t);
  }, [toast]);
  let page;
  const props = { refresh, changed, overview, go: setActive };
  if (active === "dashboard") page = <Dashboard {...props} />;
  else if (active === "profile") page = <Profile {...props} />;
  else if (active === "academic") page = <AcademicDetails {...props} />;
  else if (
    [
      "fee-summary",
      "fee-heads",
      "outstanding",
      "opening-balance",
      "fee-statement",
    ].includes(active)
  )
    page = <Fees {...props} mode={active} />;
  else if (["scholarships", "scholarship-status"].includes(active))
    page = <Scholarship {...props} mode={active} />;
  else if (
    [
      "online-payment",
      "payment-history",
      "payment-status",
      "receipts",
    ].includes(active)
  )
    page = <Payments {...props} mode={active} />;
  else if (["attendance-summary", "attendance-history"].includes(active))
    page = <Attendance {...props} mode={active} />;
  else if (active === "timetable") page = <Timetable {...props} />;
  else if (active === "notices") page = <Notices {...props} />;
  else if (active === "support") page = <Support {...props} />;
  return (
    <div className="app-shell student-shell">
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
            <small>Student workspace</small>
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
            <span>Secure Student session</span>
          </div>
          <div className="profile-row">
            <div className="avatar">{(user?.full_name || "S")[0]}</div>
            <div className="profile-copy">
              <b>{user?.full_name || "Student"}</b>
              <small>Student</small>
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
              <b>{TITLES[active] || "Dashboard"}</b>
            </div>
          </div>
          <div className="topbar-right">
            <span className="topbar-institution">
              {user?.full_name} <span className="topbar-sep">·</span> Student{" "}
              <span className="topbar-sep">·</span>{" "}
              {user?.institution_name || "Institution not assigned"}
            </span>
            <div className="top-avatar">{(user?.full_name || "S")[0]}</div>
          </div>
        </header>
        <div className="page-wrap">
          {page}
          <footer className="page-footer">
            © {new Date().getFullYear()} KMCT ERP <span>·</span> Student Portal{" "}
            <span className="footer-status">
              <i /> Student workspace
            </span>
          </footer>
        </div>
      </main>
      {toast && (
        <div className="toast student-toast">
          <Check size={17} />
          {toast}
        </div>
      )}
    </div>
  );
}
