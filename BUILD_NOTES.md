# KMCT ERP build and fix notes

## Faculty shared-component runtime fix
- Imported the shared `api` client into `frontend/src/portals/faculty/components/Shared.jsx`.
- Imported `AlertCircle` used by the `ErrorBanner` component.
- This fixes the reported `ReferenceError: api is not defined` from `useResource()` that crashed the Faculty/HOD/Principal dashboard.

## HR vs Faculty routing clarification
- `HR_ADMIN` is routed to `HRAdminPortal`.
- `FACULTY`, `HOD`, and `PRINCIPAL` are routed to `FacultyPortal`.
- The supplied browser-console screenshot stack trace references `FacultyPortal.jsx` and the Faculty `Dashboard` component, not `HRAdminPortal.jsx`.

## Validation performed
- Backend Python files compile successfully.
- Frontend package JSON parses successfully.
- Docker Compose YAML parses successfully.
- Verified `Shared.jsx` imports the exported `api` function and `AlertCircle` icon.
- Verified AppRouter's HR and Faculty role routing declarations.

## Validation limitation
- A full Vite production build was not run in this environment because `npm install` timed out before dependencies were installed. Rebuild on the user's machine using Docker Compose.
