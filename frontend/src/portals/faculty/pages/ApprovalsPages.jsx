import React, { useState } from "react";
import { api } from "../../../shared/api/client";
import {
  Header,
  ErrorBanner,
  useResource,
  Table,
  Status,
} from "../components/Shared";

export function Approvals({ refresh, changed, role }) {
  const { data, error } = useResource("/api/faculty/approvals", refresh);
  const { data: appraisals, error: appraisalError } = useResource(
    "/api/faculty/appraisals",
    refresh,
  );
  const [err, setErr] = useState("");
  async function decide(kind, id, decision) {
    setErr("");
    try {
      const result = await api(`/api/faculty/approvals/${kind}/${id}/decision`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      if (kind === "coff-use" && decision === "Approve" && result.status === "Expired") {
        changed("C-Off leave approval cancelled because the credit expired before the leave date.");
        return;
      }
      if (kind === "coff-use" && decision === "Approve" && result.status === "Rejected") {
        changed("C-Off leave request rejected because the available balance is insufficient.");
        return;
      }
      changed(`${kind.toUpperCase()} ${decision.toLowerCase()}d.`);
    } catch (e) {
      setErr(e.message);
    }
  }
  async function verify(id, decision) {
    setErr("");
    try {
      await api(`/api/faculty/assessments/${id}/verify`, {
        method: "POST",
        body: JSON.stringify({ decision }),
      });
      changed(`Marks ${decision.toLowerCase()}d.`);
    } catch (e) {
      setErr(e.message);
    }
  }
  async function reviewAppraisal(id, decision) {
    setErr("");
    let rating = null;
    if (decision === "Approve") {
      const value = window.prompt("Enter appraisal rating from 1 to 5:", "4");
      if (value === null) return;
      rating = Number(value);
      if (!Number.isFinite(rating) || rating < 1 || rating > 5) {
        setErr("Rating must be a number from 1 to 5.");
        return;
      }
    }
    try {
      await api(`/api/faculty/appraisals/${id}/decision`, {
        method: "POST",
        body: JSON.stringify({ decision, rating }),
      });
      changed(`Appraisal ${decision.toLowerCase()}d.`);
    } catch (e) {
      setErr(e.message);
    }
  }
  const actions = (kind) => (r) => (
    <div className="faculty-action-pair">
      <button
        className="mark-present"
        onClick={() => decide(kind, r.id, "Approve")}
      >
        Approve
      </button>
      <button
        className="mark-absent"
        onClick={() => decide(kind, r.id, "Reject")}
      >
        Reject
      </button>
    </div>
  );
  return (
    <>
      <Header
        title={`Approvals · Level ${role === "HOD" ? 1 : 2}`}
        desc={
          role === "HOD"
            ? "Review requests at Level 1. Approved requests move to the Principal."
            : "Final review of requests approved by the HOD."
        }
      />
      <ErrorBanner error={err || error || appraisalError} />
      <h3 className="faculty-section-title">
        Leave Approvals (Level {role === "HOD" ? 1 : 2})
      </h3>
      <Table
        columns={[
          { key: "employee_name", label: "EMPLOYEE" },
          { key: "leave_type", label: "TYPE" },
          { key: "start_date", label: "FROM" },
          { key: "end_date", label: "TO" },
          { key: "days", label: "DAYS" },
          { key: "reason", label: "REASON" },
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },
          { key: "action", label: "ACTION", render: actions("leave") },
        ]}
        rows={data.leaves || []}
      />
      <h3 className="faculty-section-title">OD Requests</h3>
      <Table
        columns={[
          { key: "employee_name", label: "EMPLOYEE" },
          { key: "od_date", label: "DATE" },
          { key: "location", label: "LOCATION" },
          { key: "purpose", label: "PURPOSE" },
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },
          { key: "action", label: "ACTION", render: actions("od") },
        ]}
        rows={data.od || []}
      />
      <h3 className="faculty-section-title">C-Off Leave Requests (Extra Duty)</h3>
      <Table
        columns={[
          { key: "employee_name", label: "EMPLOYEE" },
          { key: "earned_date", label: "WORKED ON" },
          { key: "days", label: "DAYS" },
          { key: "reason", label: "REASON" },
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },
          { key: "action", label: "ACTION", render: actions("coff") },
        ]}
        rows={data.coff || []}
      />
      <h3 className="faculty-section-title">C-Off Leave Usage Requests</h3>
      <Table
        columns={[
          { key: "employee_name", label: "EMPLOYEE" },
          { key: "utilisation_date", label: "LEAVE DATE" },
          { key: "days", label: "DAYS" },
          { key: "reason", label: "REASON" },
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },
          { key: "action", label: "ACTION", render: actions("coff-use") },
        ]}
        rows={data.coff_usage || []}
      />
    </>
  );
}

export function EmployeesDirectory({ refresh }) {
  const { data, error } = useResource("/api/faculty/employees", refresh);
  return (
    <>
      <Header
        title="Employees"
        desc="Institution employee directory for HOD / Principal review."
      />
      <ErrorBanner error={error} />
      <Table
        columns={[
          { key: "employee_no", label: "EMPLOYEE ID" },
          { key: "full_name", label: "EMPLOYEE" },
          { key: "department", label: "DEPARTMENT" },
          { key: "designation", label: "DESIGNATION" },
          {
            key: "status",
            label: "STATUS",
            render: (r) => <Status value={r.status} />,
          },
        ]}
        rows={data}
      />
    </>
  );
}
