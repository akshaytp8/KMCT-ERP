# Student Portal

This portal implements the 20 key screens in Section 5.2 of `FinHR Final.docx`. It uses the common login, shared API client, common FastAPI backend and the same PostgreSQL database as the other portals.

## Frontend files
- `StudentPortal.jsx` — student-only navigation, shell and page routing.
- `pages/OverviewPages.jsx` — dashboard, profile and academic details.
- `pages/FinancePages.jsx` — fee views, scholarship application/status and payment views.
- `pages/AcademicPages.jsx` — attendance summary/history, timetable and notices.
- `pages/SupportPages.jsx` — help and support tickets.
- `pages/shared.jsx` — shared student UI helpers and data loading.
- `student.css` — Student Portal styling using the KMCT blue theme.

## Backend
`backend/app/routers/student.py` owns Student Portal APIs. Every endpoint resolves the authenticated user through `StudentPortalProfile` and reads only that student's records. `StudentPortalProfile`, `StudentScholarshipApplication` and `StudentSupportTicket` are student portal data models.

## Demo login
- Username: `student`
- Password: `Student123!`
- Linked demo student: `NCP2024001` (Aarav Menon)

## Important limitations
- Online payment is disabled until the payment gateway has server-side initiation, signed callback verification and reconciliation. No fake payment success is created.
- Receipt Download can display/print successful payment records; a production receipt template and receipt-series integration remain to be completed in the Finance workflow.
- Examination and Results, LMS, Library, Hostel, Transport, Certificates and Grievance Management are listed as future modules in the source project document and are not represented as completed Student Portal modules.
