# Faculty / HOD / Principal Portal

The portal is split by UI responsibility so each area can be edited without navigating a single large component.

## Frontend files
- `FacultyPortal.jsx`: common role-aware shell and sidebar routing.
- `pages/OverviewPages.jsx`: dashboard, profile and employee attendance view.
- `pages/AcademicPages.jsx`: timetable, classes, students, student attendance, attendance corrections, assessments/marks, lesson plans, calendar, LMS, feedback and notices.
- `pages/RequestPages.jsx`: faculty leave and OD/C-Off requests.
- `pages/ApprovalsPages.jsx`: HOD/Principal approvals and employee directory.
- `components/Shared.jsx`: shared table, form field, header, status, error and data-loading components.
- `utils.js`: shared date, number and role-label helpers.
- `faculty.css`: portal styles.

## Faculty navigation
Dashboard, My Profile, Faculty Attendance, My Timetable, My Classes, Student List, Student Attendance Entry, Attendance Correction Request, Internal Assessment & Marks, Lesson Plans, Academic Calendar, LMS Materials & Assignments, Student Feedback, Notices & Notifications, My Leave and My OD / C-Off.

## HOD navigation
Dashboard, Approvals (Level 1), Employees. HOD handles the first approval stage, attendance correction review and submitted-mark verification.

## Principal navigation
Dashboard, Approvals (Level 2), Employees. Principal sees only requests that have passed the HOD stage and provides final approval.

## Backend
`backend/app/routers/faculty.py` owns `/api/faculty/*` routes. Academic and workflow models are in `backend/app/models.py`. HR Admin or Super Admin can link a Faculty login to an employee using `POST /api/faculty/profiles/link` with `{ "user_id": 1, "employee_id": 1 }`.
