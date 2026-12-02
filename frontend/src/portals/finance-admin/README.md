# Finance Admin frontend

`FinanceAdminPortal.jsx` contains the Finance Admin dashboard, fee structures, student ledger, offline payment entry, collection reports and finance configuration screens. Offline payment entries are added to the student's payment history and ledger, and issue a receipt using the institution's active receipt series when configured. Student-submitted online payment requests appear in the collection report as Pending; they are not treated as collected fees. It calls `/api/finance/*` through the shared API client.

Fee structures select an active Batch Master record created by Super Admin, scoped to the selected institution and course.

Use this folder for Finance Admin UI changes. The payment gateway and other external integrations should be implemented on the backend, not in browser code.
