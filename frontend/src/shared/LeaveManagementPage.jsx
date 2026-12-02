import React, { useEffect, useState } from "react";
import { Pencil, Trash2 } from "lucide-react";
import { api } from "./api/client";
import "./leave-management.css";

const rowKey = (row) => `${row.employee_id}-${row.leave_type_id}`;

export default function LeaveManagementPage({
  refreshKey,
  onChanged,
  portalLabel,
}) {
  const [tab, setTab] = useState("policy");
  const [policies, setPolicies] = useState([]);
  const [policyValues, setPolicyValues] = useState({});
  const [editingPolicyId, setEditingPolicyId] = useState(null);
  const [newLeave, setNewLeave] = useState({
    name: "",
    annual_quota: "",
    faculty_type: "ALL",
    is_paid: true,
    institution_id: "",
  });
  const [institutions, setInstitutions] = useState([]);
  const [search, setSearch] = useState("");
  const [balances, setBalances] = useState([]);
  const [searched, setSearched] = useState(false);
  const [balanceValues, setBalanceValues] = useState({});
  const [error, setError] = useState("");
  const [busyKey, setBusyKey] = useState("");

  const loadPolicies = async () => {
    try {
      const rows = await api("/api/hr/leave-settings");
      setPolicies(rows);
      setPolicyValues(Object.fromEntries(
        rows.map((row) => [
          row.id,
          {
            name: row.name,
            annual_quota: String(row.annual_quota ?? 0),
            faculty_type: row.faculty_type || "ALL",
            is_paid: row.is_paid !== false,
          },
        ]),
      ));
    } catch (e) {
      setError(e.message);
    }
  };

  const loadBalances = async (term) => {
    const query = term.trim();
    if (query.length < 2) {
      setError("Enter at least two characters to search employees.");
      return;
    }
    setSearched(false);
    setBalances([]);
    setBalanceValues({});
    try {
      const rows = await api(
        `/api/hr/leave-balances?search=${encodeURIComponent(query)}`,
      );
      setBalances(rows);
      setSearched(true);
      setBalanceValues(Object.fromEntries(
        rows.map((row) => [
          rowKey(row),
          {
            opening_balance: String(row.opening_balance ?? 0),
            credited: String(row.credited ?? 0),
          },
        ]),
      ));
      setError("");
    } catch (e) {
      setError(e.message);
    }
  };

  useEffect(() => {
    setError("");
    loadPolicies();
    if (search.trim().length >= 2 && tab === "balances") {
      loadBalances(search);
    }
  }, [refreshKey]);

  useEffect(() => {
    if (portalLabel === "SUPER ADMIN") {
      api("/api/admin/institutions")
        .then(setInstitutions)
        .catch((e) => setError(e.message));
    }
  }, [portalLabel]);

  const savePolicy = async (row) => {
    const values = policyValues[row.id] || {
      name: row.name,
      annual_quota: String(row.annual_quota ?? 0),
      faculty_type: row.faculty_type || "ALL",
      is_paid: row.is_paid !== false,
    };
    const name = values.name.trim();
    const value = Number(values.annual_quota);
    if (
      !name ||
      name.length > 80 ||
      !values.annual_quota.trim() ||
      !Number.isFinite(value) ||
      value < 0
    ) {
      setError("Enter a leave name and a non-negative annual entitlement.");
      return;
    }
    setBusyKey(`policy-${row.id}`);
    setError("");
    try {
      const updated = await api(`/api/hr/leave-settings/${row.id}`, {
        method: "PATCH",
        body: JSON.stringify({
          name,
          annual_quota: value,
          faculty_type: values.faculty_type,
          is_paid: values.is_paid,
        }),
      });
      setEditingPolicyId(null);
      onChanged(
        `${name} updated for ${updated.employee_balances_updated} employees.`,
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyKey("");
    }
  };

  const deletePolicy = async (row) => {
    if (
      !window.confirm(
        `Delete ${row.name}? It will be hidden from new requests, while existing balances and leave history are retained.`,
      )
    ) {
      return;
    }
    setBusyKey(`delete-policy-${row.id}`);
    setError("");
    try {
      await api(`/api/hr/leave-settings/${row.id}`, { method: "DELETE" });
      setPolicies((current) => current.filter((policy) => policy.id !== row.id));
      onChanged(`${row.name} deleted. Existing leave history is retained.`);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyKey("");
    }
  };

  const createLeave = async (event) => {
    event.preventDefault();
    const name = newLeave.name.trim();
    const quota = Number(newLeave.annual_quota);
    if (!name || !newLeave.annual_quota.trim() || !Number.isFinite(quota) || quota < 0) {
      setError("Enter a leave name and a non-negative annual entitlement.");
      return;
    }
    setBusyKey("create-leave");
    setError("");
    try {
      const payload = {
        name,
        annual_quota: quota,
        faculty_type: newLeave.faculty_type,
        is_paid: newLeave.is_paid,
      };
      if (portalLabel === "SUPER ADMIN") {
        payload.institution_id = newLeave.institution_id || null;
      }
      const created = await api("/api/hr/leave-settings", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      setNewLeave({
        name: "",
        annual_quota: "",
        faculty_type: "ALL",
        is_paid: true,
        institution_id: "",
      });
      onChanged(
        `${created.name} added for ${created.employee_balances_updated} employees.`,
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyKey("");
    }
  };

  const saveBalance = async (row) => {
    const key = rowKey(row);
    const values = balanceValues[key] || {
      opening_balance: String(row.opening_balance ?? 0),
      credited: String(row.credited ?? 0),
    };
    const opening = Number(values.opening_balance);
    const credited = Number(values.credited);
    if (
      !values.opening_balance.trim() ||
      !values.credited.trim() ||
      !Number.isFinite(opening) ||
      !Number.isFinite(credited) ||
      opening < 0 ||
      credited < 0
    ) {
      setError("Entitlement and credited days must be non-negative numbers.");
      return;
    }
    setBusyKey(key);
    setError("");
    try {
      await api(
        `/api/hr/leave-balances/${row.employee_id}/${row.leave_type_id}`,
        {
          method: "PATCH",
          body: JSON.stringify({
            opening_balance: opening,
            credited,
          }),
        },
      );
      onChanged(`${row.employee_name} ${row.leave_type} balance updated.`);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusyKey("");
    }
  };

  return (
    <>
      <div className="page-header">
        <div>
          <div className="eyebrow">{portalLabel} · HR CONTROL</div>
          <h1>Leave Entitlements &amp; Balances</h1>
          <p>Set leave policy quotas or adjust an individual faculty balance.</p>
        </div>
      </div>
      <div className="leave-management-tabs">
        <button
          type="button"
          className={tab === "policy" ? "selected" : ""}
          onClick={() => {
            setTab("policy");
            setError("");
          }}
        >
          Policy quotas
        </button>
        <button
          type="button"
          className={tab === "balances" ? "selected" : ""}
          onClick={() => {
            setTab("balances");
            setError("");
          }}
        >
          Individual faculty balances
        </button>
      </div>
      {error && <div className="banner error-banner">{error}</div>}

      {tab === "policy" ? (
        <>
          <p className="leave-management-note">
            Updating a policy applies its entitlement to all current employee
            balances in the selected faculty type and institution. Leave
            already used and additional credited days are retained.
            Classify employees in Employee Management before assigning
            Teaching-only or Non-teaching-only leave types.
          </p>
          <form className="leave-management-create" onSubmit={createLeave}>
            <label>
              Leave name
              <input
                required
                maxLength="80"
                value={newLeave.name}
                onChange={(event) =>
                  setNewLeave({ ...newLeave, name: event.target.value })
                }
                placeholder="e.g. Maternity Leave"
              />
            </label>
            <label>
              Annual entitlement
              <input
                required
                type="number"
                min="0"
                step="0.5"
                value={newLeave.annual_quota}
                onChange={(event) =>
                  setNewLeave({
                    ...newLeave,
                    annual_quota: event.target.value,
                  })
                }
              />
            </label>
            <label>
              Faculty type
              <select
                value={newLeave.faculty_type}
                onChange={(event) =>
                  setNewLeave({
                    ...newLeave,
                    faculty_type: event.target.value,
                  })
                }
              >
                <option value="ALL">All faculty types</option>
                <option value="TEACHING">Teaching</option>
                <option value="NON_TEACHING">Non-teaching</option>
              </select>
            </label>
            {portalLabel === "SUPER ADMIN" && (
              <label>
                Institution
                <select
                  value={newLeave.institution_id}
                  onChange={(event) =>
                    setNewLeave({
                      ...newLeave,
                      institution_id: event.target.value,
                    })
                  }
                >
                  <option value="">All institutions</option>
                  {institutions.map((institution) => (
                    <option key={institution.id} value={institution.id}>
                      {institution.name}
                    </option>
                  ))}
                </select>
              </label>
            )}
            <label className="leave-management-paid">
              <input
                type="checkbox"
                checked={newLeave.is_paid}
                onChange={(event) =>
                  setNewLeave({ ...newLeave, is_paid: event.target.checked })
                }
              />
              Paid leave
            </label>
            <button
              type="submit"
              className="primary-btn"
              disabled={busyKey === "create-leave"}
            >
              Add leave type
            </button>
          </form>
          <div className="panel list-panel">
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>LEAVE TYPE</th>
                    <th>INSTITUTION</th>
                    <th>FACULTY TYPE</th>
                    <th>ANNUAL ENTITLEMENT</th>
                    <th>PAID</th>
                    <th>ELIGIBLE EMPLOYEES</th>
                    <th>ACTION</th>
                  </tr>
                </thead>
                <tbody>
                  {policies.map((row) => (
                    <tr key={row.id}>
                      <td>
                        {editingPolicyId === row.id ? (
                          <input
                            className="leave-management-input"
                            maxLength="80"
                            aria-label={`${row.name} leave name`}
                            value={policyValues[row.id]?.name ?? row.name}
                            onChange={(event) =>
                              setPolicyValues({
                                ...policyValues,
                                [row.id]: {
                                  ...(policyValues[row.id] || {}),
                                  name: event.target.value,
                                },
                              })
                            }
                          />
                        ) : row.name}
                      </td>
                      <td>{row.institution_name}</td>
                      <td>
                        {editingPolicyId === row.id ? (
                          <select
                            className="leave-management-input"
                            value={
                              policyValues[row.id]?.faculty_type ||
                              row.faculty_type ||
                              "ALL"
                            }
                            onChange={(event) =>
                              setPolicyValues({
                                ...policyValues,
                                [row.id]: {
                                  ...(policyValues[row.id] || {}),
                                  faculty_type: event.target.value,
                                },
                              })
                            }
                            aria-label={`${row.name} applies to faculty type`}
                          >
                            <option value="ALL">All</option>
                            <option value="TEACHING">Teaching</option>
                            <option value="NON_TEACHING">Non-teaching</option>
                          </select>
                        ) : row.faculty_type === "TEACHING" ? (
                          "Teaching"
                        ) : row.faculty_type === "NON_TEACHING" ? (
                          "Non-teaching"
                        ) : (
                          "All"
                        )}
                      </td>
                      <td>
                        {editingPolicyId === row.id ? (
                          <input
                            className="leave-management-input"
                            type="number"
                            min="0"
                            step="0.5"
                            aria-label={`${row.name} annual entitlement`}
                            value={
                              policyValues[row.id]?.annual_quota ??
                              String(row.annual_quota ?? 0)
                            }
                            onChange={(event) =>
                              setPolicyValues({
                                ...policyValues,
                                [row.id]: {
                                  ...(policyValues[row.id] || {}),
                                  annual_quota: event.target.value,
                                },
                              })
                            }
                          />
                        ) : (
                          row.annual_quota
                        )}
                      </td>
                      <td>
                        {editingPolicyId === row.id ? (
                          <select
                            className="leave-management-input"
                            value={
                              policyValues[row.id]?.is_paid === false
                                ? "false"
                                : "true"
                            }
                            onChange={(event) =>
                              setPolicyValues({
                                ...policyValues,
                                [row.id]: {
                                  ...(policyValues[row.id] || {}),
                                  is_paid: event.target.value === "true",
                                },
                              })
                            }
                            aria-label={`${row.name} paid leave setting`}
                          >
                            <option value="true">Paid</option>
                            <option value="false">Unpaid</option>
                          </select>
                        ) : row.is_paid ? (
                          "Paid"
                        ) : (
                          "Unpaid"
                        )}
                      </td>
                      <td>{row.eligible_count}</td>
                      <td>
                        {editingPolicyId === row.id ? (
                          <div className="leave-management-actions">
                            <button
                              type="button"
                              className="primary-btn save-btn"
                              disabled={busyKey === `policy-${row.id}`}
                              onClick={() => savePolicy(row)}
                            >
                              Save
                            </button>
                            <button
                              type="button"
                              className="secondary-btn"
                              disabled={busyKey === `policy-${row.id}`}
                              onClick={() => {
                                setEditingPolicyId(null);
                                setPolicyValues({
                                  ...policyValues,
                                  [row.id]: {
                                    name: row.name,
                                    annual_quota: String(row.annual_quota ?? 0),
                                    faculty_type: row.faculty_type || "ALL",
                                    is_paid: row.is_paid !== false,
                                  },
                                });
                              }}
                            >
                              Cancel
                            </button>
                          </div>
                        ) : (
                          <div className="leave-management-actions">
                            <button
                              type="button"
                              className="row-icon edit"
                              disabled={busyKey === `delete-policy-${row.id}`}
                              title={`Edit ${row.name}`}
                              aria-label={`Edit ${row.name}`}
                              onClick={() => {
                                setPolicyValues({
                                  ...policyValues,
                                  [row.id]: {
                                    name: row.name,
                                    annual_quota: String(row.annual_quota ?? 0),
                                    faculty_type: row.faculty_type || "ALL",
                                    is_paid: row.is_paid !== false,
                                  },
                                });
                                setEditingPolicyId(row.id);
                              }}
                            >
                              <Pencil size={14} />
                            </button>
                            <button
                              type="button"
                              className="row-icon delete"
                              disabled={busyKey === `delete-policy-${row.id}`}
                              title={`Delete ${row.name}`}
                              aria-label={`Delete ${row.name}`}
                              onClick={() => deletePolicy(row)}
                            >
                              <Trash2 size={14} />
                            </button>
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                  {!policies.length && (
                    <tr>
                      <td colSpan="7">No leave types configured.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      ) : (
        <>
          <p className="leave-management-note">
            Search by employee name or code (up to 50 matches). Individual
            changes do not alter the institution policy or the days already used.
          </p>
          <form
            className="leave-management-search"
            onSubmit={(event) => {
              event.preventDefault();
              loadBalances(search);
            }}
          >
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Search employee name or code"
              aria-label="Search faculty by name or employee code"
            />
            <button type="submit" className="primary-btn">
              Search
            </button>
          </form>
          <div className="panel list-panel">
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>EMPLOYEE CODE</th>
                    <th>EMPLOYEE</th>
                    <th>INSTITUTION</th>
                    <th>FACULTY TYPE</th>
                    <th>LEAVE TYPE</th>
                    <th>ENTITLEMENT</th>
                    <th>EXTRA CREDIT</th>
                    <th>USED</th>
                    <th>AVAILABLE</th>
                    <th>ACTION</th>
                  </tr>
                </thead>
                <tbody>
                  {balances.map((row) => {
                    const key = rowKey(row);
                    const values = balanceValues[key] || {
                      opening_balance: String(row.opening_balance ?? 0),
                      credited: String(row.credited ?? 0),
                    };
                    return (
                      <tr key={key}>
                        <td>{row.employee_no}</td>
                        <td>{row.employee_name}</td>
                        <td>{row.institution_name}</td>
                        <td>
                          {row.employee_faculty_type === "TEACHING"
                            ? "Teaching"
                            : row.employee_faculty_type === "NON_TEACHING"
                              ? "Non-teaching"
                              : "Unassigned"}
                        </td>
                        <td>{row.leave_type}</td>
                        <td>
                          <input
                            className="leave-management-input"
                            type="number"
                            min="0"
                            step="0.5"
                            aria-label={`${row.employee_name} ${row.leave_type} entitlement`}
                            value={values.opening_balance}
                            onChange={(event) =>
                              setBalanceValues({
                                ...balanceValues,
                                [key]: {
                                  ...values,
                                  opening_balance: event.target.value,
                                },
                              })
                            }
                          />
                        </td>
                        <td>
                          <input
                            className="leave-management-input"
                            type="number"
                            min="0"
                            step="0.5"
                            aria-label={`${row.employee_name} ${row.leave_type} additional credit`}
                            value={values.credited}
                            onChange={(event) =>
                              setBalanceValues({
                                ...balanceValues,
                                [key]: {
                                  ...values,
                                  credited: event.target.value,
                                },
                              })
                            }
                          />
                        </td>
                        <td>{row.used}</td>
                        <td>
                          {Math.max(
                            Number(values.opening_balance || 0) +
                              Number(values.credited || 0) -
                              Number(row.used || 0),
                            0,
                          )}
                        </td>
                        <td>
                          <button
                            type="button"
                            className="primary-btn save-btn"
                            disabled={busyKey === key}
                            onClick={() => saveBalance(row)}
                          >
                            Save
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                  {!balances.length && !searched && (
                    <tr>
                      <td colSpan="10">
                        Search for a faculty member to edit balances.
                      </td>
                    </tr>
                  )}
                  {!balances.length && searched && (
                    <tr>
                      <td colSpan="10">
                        No matching employee balances found.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </>
      )}
    </>
  );
}
