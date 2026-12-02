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
- Pay Fees records a Pending online-payment request in student history and the Finance collection report. It does not collect money or mark a payment successful; connect and verify a gateway before accepting real payments.
- Fee summaries show billed, paid and outstanding amounts by fee head, including partially paid assignments.
- Receipt Download displays payment details recorded by Finance and can print individual receipts. Offline payments use the institution's active receipt series when configured.
- Examination and Results, LMS, Library, Hostel, Transport, Certificates and Grievance Management are listed as future modules in the source project document and are not represented as completed Student Portal modules.
