# HR Admin frontend

`HRAdminPortal.jsx` contains employee management, daily attendance, leave requests, leave policy quotas and individual leave balances, OD / C-Off and HR audit screens. HR Admins can add, edit and deactivate leave types, target all/teaching/non-teaching faculty, classify employees, and update individual balances through the `/api/hr/leave-settings` and `/api/hr/leave-balances` endpoints.

Attendance is calculated from completed punch times: under 4 hours is Absent, 4 to under 8 hours is Half Day, and at least 8 hours is Present. HOD and Principal approval records an OD date as On Duty. Faculty C-Off credits expire 30 calendar days after the earned date; C-Off leave requests require two-level approval and cannot exceed unexpired credits.

Use this folder for HR Admin UI changes. Biometric device integration should be connected through backend services.
