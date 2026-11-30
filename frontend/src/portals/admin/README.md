# Institution Admin portal

This folder contains only the Institution Admin frontend.

- `AdminPortal.jsx` — portal shell, sidebar and page selection.
- `admin.css` — Admin-specific styling; colours and shared components use the shared KMCT theme.
- `pages/DashboardPage.jsx` — dashboard summaries and quick actions.
- `pages/StudentsPage.jsx` — admissions, student master/profile, bulk import, documents, academic mappings, promotion, status and Student Portal account creation.
- `pages/AcademicPages.jsx` — attendance monitoring, timetable and faculty allocation.
- `pages/CommunicationPages.jsx` — notices and user access.
- `pages/ReportsPage.jsx` — student and academic reports.

The matching backend APIs are in `backend/app/routers/admin.py`. Common student, user, course, class and attendance records remain in the shared database. Finance configuration and financial transactions remain in Finance Admin.
