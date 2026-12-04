# TaskFlow 

## Goal and scope

Build a responsive team task and project management MVP with registration/login, project and task management, task assignment, dashboard analytics, and authorization. The target is a working local application, not a production-hardened multi-tenant SaaS launch.

### MVP assumptions

- A project owner adds collaborators by the email address of an already registered user. Invitations, email delivery, and public sign-up links are out of scope.
- Each project has one owner and zero or more members. The owner manages project settings and membership; members can view the project and create/update/delete its tasks.
- Users can only discover projects they own or belong to, and tasks belonging to those projects.
- Dashboard analytics are scoped to the signed-in user's accessible projects and tasks.
- Use a single MySQL database and Alembic migrations. Run frontend and backend locally; Docker deployment, CI/CD, email, password reset, refresh tokens, and advanced audit/history features are deferred.
- Access JWTs are set in HttpOnly cookies; state-changing requests use CSRF protection and same-origin checks. Use secure cookie settings in production and a documented local-development configuration.
- Dates are stored as UTC timestamps, with due dates represented as dates; analytics use a documented consistent timezone.

## Architecture

```text
React SPA (Vite)
  Pages / feature components
       | React Router, auth context, reusable UI
       | centralized Axios client (credentials + CSRF)
       v
FastAPI REST API (/api)
  Routers -> services (authorization + business rules)
          -> SQLAlchemy models / Pydantic schemas
       |
       v
MySQL (Alembic-managed schema)
```

- **Frontend:** React and JavaScript with Vite; Tailwind CSS for responsive styling; React Router for public/protected routes; a centralized Fetch API client; Recharts for dashboard visualizations; Lucide icons; and a shared toast provider.
- **Backend:** FastAPI routers own HTTP concerns, Pydantic schemas validate input/output, service functions enforce project membership and business rules, and SQLAlchemy models represent persisted data. A shared dependency supplies the authenticated user and a request-scoped database session.
- **Authentication and authorization:** Hash passwords with Argon2 using a maintained password-hashing library. Issue a short-lived signed JWT returned by the login API and send it as a Bearer token on protected requests. The current frontend stores the token in local storage and clears it on sign-out; CSRF tokens are not used because authentication is not cookie-based. Check project ownership/membership in backend services for every project/task/member operation; frontend route guards are UX only.
- **Configuration:** Read database URL, JWT signing key, token expiry, cookie settings, CORS origins, and API base URL from environment variables. Commit only `.env.example` with placeholders. Do not commit credentials.
- **Validation and errors:** Use allowlists for sort fields and enum values; return consistent HTTP errors for unauthenticated, unauthorized, missing, and invalid resources. Add database constraints for uniqueness and relationships and translate expected integrity conflicts to clear API errors.

## Proposed folder structure

```text
TaskFlow/
├── frontend/
│   ├── .env.example
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   └── src/
│       ├── main.jsx
│       ├── App.jsx
│       ├── api/
│       │   ├── client.js
│       │   ├── auth.js
│       │   ├── projects.js
│       │   ├── tasks.js
│       │   └── dashboard.js
│       ├── components/
│       │   ├── ui/                 # Button, Input, Select, Modal, Badge, Spinner
│       │   ├── layout/             # AppShell, Sidebar, Topbar, MobileNav
│       │   ├── feedback/           # ToastProvider, EmptyState, ErrorState
│       │   └── forms/              # ConfirmDialog, DateField
│       ├── features/
│       │   ├── auth/               # AuthProvider, ProtectedRoute, auth forms
│       │   ├── dashboard/          # KPI cards, charts, activity/task summaries
│       │   ├── projects/           # project list, detail, forms, member management
│       │   └── tasks/              # task table, filters, form, status/priority badges
│       ├── pages/                  # Login, Register, Dashboard, Projects, ProjectDetail
│       ├── hooks/
│       ├── utils/
│       └── styles/
├── backend/
│   ├── .env.example
│   ├── pyproject.toml              # or requirements.txt; choose one
│   ├── alembic.ini
│   ├── alembic/
│   │   └── versions/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/                   # settings, security, exceptions
│   │   ├── db/                     # session, base, dependencies
│   │   ├── models/                 # user, project, project_member, task
│   │   ├── schemas/                # auth, user, project, member, task, dashboard
│   │   ├── routers/                # auth, users, projects, tasks, dashboard
│   │   └── services/               # auth, projects, membership, tasks, analytics
│   └── tests/
│       ├── conftest.py
│       ├── test_auth.py
│       ├── test_projects.py
│       ├── test_members.py
│       ├── test_tasks.py
│       └── test_dashboard.py
├── .gitignore
└── README.md
```

Keep the initial implementation deliberately small: avoid a generic repository framework, elaborate domain-event system, or duplicated frontend state-management layer.

## Database tables and relationships

### `users`

| Column | Type / rule |
|---|---|
| `id` | Integer or UUID primary key (choose one consistently) |
| `name` | Required, bounded string |
| `email` | Required, normalized, unique, indexed |
| `password_hash` | Required; never exposed in API schemas |
| `created_at`, `updated_at` | UTC timestamps |

### `projects`

| Column | Type / rule |
|---|---|
| `id` | Primary key |
| `owner_id` | Required FK to `users.id`, indexed |
| `name` | Required, bounded string |
| `description` | Optional text |
| `created_at`, `updated_at` | UTC timestamps |

### `project_members`

| Column | Type / rule |
|---|---|
| `project_id` | FK to `projects.id`, part of composite primary key |
| `user_id` | FK to `users.id`, part of composite primary key |
| `role` | `owner` or `member`; project creator's row is `owner` |
| `joined_at` | UTC timestamp |

Maintain exactly one owner membership per project in service logic and create it transactionally with the project. Enforce unique `(project_id, user_id)`. Do not allow removing the owner in the MVP.

### `tasks`

| Column | Type / rule |
|---|---|
| `id` | Primary key |
| `project_id` | Required FK to `projects.id`, indexed |
| `assignee_id` | Nullable FK to `users.id`, indexed |
| `created_by_id` | Required FK to `users.id` |
| `title` | Required, bounded string |
| `description` | Optional text |
| `status` | `todo`, `in_progress`, or `completed`; default `todo` |
| `priority` | `low`, `medium`, or `high`; default `medium` |
| `due_date` | Nullable date |
| `created_at`, `updated_at` | UTC timestamps |

Relationships: `User 1—N Projects` as owner; `User N—M Projects` through `project_members`; `Project 1—N Tasks`; `User 1—N Tasks` as optional assignee; and `User 1—N Tasks` as creator. Validate that an assignee is a member of the task's project. Task discussion and notifications are implemented in separate additive tables and must remain scoped to project access.

## API endpoints

All endpoints are under `/api/v1`. JSON uses `snake_case`; timestamps are ISO 8601. Protected routes require a valid access cookie; mutating routes also require the CSRF mechanism. Paginated list endpoints return `{ "items": [...], "total": n, "page": n, "page_size": n }`.

### Authentication and account

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/auth/register` | Create account; validate and normalize email; return safe user representation and set auth cookie |
| `POST` | `/auth/login` | Verify credentials and set auth cookie |
| `POST` | `/auth/logout` | Clear auth cookie |
| `GET` | `/auth/me` | Return current user's safe profile; `401` if unauthenticated |
| `GET` | `/auth/csrf` | Issue/return CSRF token for cookie-authenticated client requests |
| `GET` | `/users/search?email=` | Find a registered user by exact/normalized email for adding as a member; return minimal profile, only to project owners |

### Projects and members

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/projects` | List accessible projects; support `search`, `page`, `page_size`, `sort_by`, `sort_order` |
| `POST` | `/projects` | Create project; caller becomes owner/member |
| `GET` | `/projects/{project_id}` | Get accessible project details |
| `PATCH` | `/projects/{project_id}` | Update name/description; owner only |
| `DELETE` | `/projects/{project_id}` | Delete project and its tasks/members; owner only |
| `GET` | `/projects/{project_id}/members` | List project members; project members only |
| `POST` | `/projects/{project_id}/members` | Add an existing registered user by email; owner only |
| `DELETE` | `/projects/{project_id}/members/{user_id}` | Remove member; owner only; prevent owner removal |

### Tasks

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/projects/{project_id}/tasks` | List tasks in accessible project; support `search`, `status`, `priority`, `assignee_id`, `due_before`, `sort_by`, `sort_order`, pagination |
| `POST` | `/projects/{project_id}/tasks` | Create task; optional assignee must be a project member |
| `GET` | `/tasks/{task_id}` | Get task if caller can access its project |
| `PATCH` | `/tasks/{task_id}` | Update task fields; validate enum values and assignee membership |
| `DELETE` | `/tasks/{task_id}` | Delete task if caller can access its project |

### Dashboard and health

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/dashboard/summary?range=30d` | Project/task counts, statuses, priorities, overdue count, and bounded daily/weekly trend series for accessible projects |
| `GET` | `/health` | Liveness check without exposing credentials or database internals |

Use explicit response schemas for every endpoint. Reject unsupported sort keys rather than interpolating client input into SQL. Perform access checks before returning resource details to prevent cross-project data disclosure.

## Frontend pages and reusable components

### Pages and routes

- `/login` — email/password form, validation, loading and server-error feedback.
- `/register` — name/email/password form, validation and duplicate-email feedback.
- `/` — redirect to dashboard when authenticated; otherwise login.
- `/dashboard` — KPI cards, task status and priority charts, short task list, and useful empty state.
- `/projects` — searchable/sortable project list, create-project dialog, empty state.
- `/projects/:projectId` — project summary, member list/add/remove, task list, filters/sorting, and task create/edit controls.
- Unknown route — not-found page.
- `ProtectedRoute` guards app routes; auth state is initialized using `/auth/me`, not assumed from stale client state.

### Reusable components

- **App shell:** `AppShell`, fixed desktop `Sidebar`, `Topbar`, responsive mobile navigation, profile/logout menu.
- **Primitives:** `Button`, `Input`, `Select`, `Textarea`, `Modal`, `ConfirmDialog`, `Badge`, `Card`, `Spinner`, `Skeleton`.
- **Feedback:** `ToastProvider`, `EmptyState`, `ErrorState`, inline field errors, loading/disabled states.
- **Projects:** `ProjectCard`/`ProjectRow`, `ProjectForm`, `MemberList`, `AddMemberForm`.
- **Tasks:** `TaskTable`/responsive task list, `TaskForm`, `TaskFilters`, `StatusBadge`, `PriorityBadge`, `AssigneePicker`.
- **Dashboard:** `StatCard`, `TasksByStatusChart`, `PriorityChart`, `TaskTrendChart`, `UpcomingTasks`.

Centralize Axios base URL, `withCredentials`, CSRF header handling, and response error normalization in `api/client.js`. Keep endpoint functions in the `api/` modules; pages/components should not construct fetch URLs inline.

## Development stages and task breakdown

Sequence is optimized for a single developer over three days. Keep each day ending in a runnable state.

### Day 1 — Scaffold, database, authentication

- [x] T001 Create the `frontend/` and `backend/` skeleton, `.gitignore`, `.env.example` files, and README run instructions.
- [x] T002 Initialize Vite React app and configure Tailwind, React Router, the centralized Fetch API client, Recharts, and Lucide.
- [x] T003 Initialize FastAPI app and configure settings, SQLAlchemy session, MySQL connection, CORS, and `/api` routing.
- [x] T004 Define SQLAlchemy `User`, `Project`, `ProjectMember`, and `Task` models and generate the initial Alembic migration.
- [x] T005 Implement Argon2 password hashing, Bearer JWT issuance/validation, registration/login/me routes, and safe auth schemas. Client sign-out clears the local token.
- [x] T006 Add backend auth tests for registration, duplicate email, login failure/success, and protected routes.
- [x] T007 Build frontend API client, auth provider, login/register forms, protected routes, and initial app shell.

**Day 1 checkpoint:** database migration applies; users can register/login, reload while their Bearer JWT remains valid, sign out, and access protected pages.

### Day 2 — Projects, membership, task management

- [x] T008 Implement project list/create/detail/update/delete services and routes with owner/member authorization.
- [x] T009 Implement project member list/add/remove routes; enforce owner-only membership changes and owner retention.
- [x] T010 Implement task CRUD, project-scoped access checks, assignee membership validation, enums, due dates, pagination, search, filters, and allowlisted sorting.
- [x] T011 Add backend tests for project ownership, member access, cross-project denial, member lifecycle, task validation, and filters.
- [x] T012 Build Projects page, project form, project detail route, membership controls, task list, task form, and filters.
- [x] T013 Add toast notifications, confirmation dialogs for destructive actions, loading/skeleton states, and empty/error states to project/task flows.

**Day 2 checkpoint:** project owners manage projects and memberships; Owners and Team Leads manage tasks; Members can update status/progress only on tasks assigned to them. Backend tests verify authorization.

### Day 3 — Dashboard, responsive polish, end-to-end verification

- [x] T014 Implement dashboard aggregation endpoint for scoped project/task KPIs, status/priority breakdowns, overdue tasks, and recent trend data.
- [x] T015 Build dashboard KPI cards and Recharts visualizations with loading, empty, error, and small-screen behavior.
- [x] T016 Finish responsive sidebar/navigation and verify task/project screens at mobile (390px), tablet (768px), and desktop (1400px) breakpoints.
- [x] T017 Add focused frontend validation for auth flows, route protection, API errors, task discussion, notifications, and dashboard rendering using Vitest.
- [x] T018 Verify Alembic migration state; run backend tests, frontend tests, and frontend production build.
- [x] T019 Write README setup, environment-variable reference, migration commands, local run instructions, test commands, and MVP limitations.
- [x] T020 Verify the isolated owner/Team Lead/member workflow: register accounts, create a project, add members, appoint the Team Lead, assign a task, confirm notifications, filter and update/complete the task, inspect workload/analytics, and exchange a task question/reply. Backend authorization tests verify project isolation.
- [x] T021 Add project-scoped in-app notifications for task assignment/progress and task discussion threads with replies.
- [x] T022 Add the additive comments/notifications migration, optional SMTP configuration, API documentation, and focused authorization/migration tests.

**Day 3 checkpoint (verified 2026-12-02):** Backend and frontend automated tests pass, the frontend production build succeeds, migrations apply to a clean isolated SQLite database, and the owner/Team Lead/member browser workflow and responsive viewport checks pass.

**Status update (2026-12-02):** Checked items have implementation or test evidence. The implementation uses Bearer JWT authentication and `/api` routes. Sign-out is client-side token removal; the API does not expose a token-revocation/logout endpoint.

**Runtime verification (2026-12-02):** Validated with a fresh SQLite database and three temporary test accounts; no development user/project data was read or modified. The configured MySQL migration revision was queried read-only and is `f38b2a1c9d74 (head)`. In the browser, the owner created a project, added a Team Lead and member, and appointed the Team Lead; the Team Lead assigned a task to the member; the member received an in-app assignment notification, viewed the task in My Tasks, changed its status to In Progress and Completed, and exchanged a question/reply with the Team Lead. The owner and Team Lead saw the updated task, dashboard totals, and 100% member workload. Member attempts to add another project member and reassign the task returned 403; accessing an inaccessible project returned 404. Dashboard, projects, project details, and My Tasks were checked at 390px, 768px, and 1400px; no page-level horizontal overflow remained, and the My Tasks mobile card opened its detail view. Evidence: backend 36 tests passed (one Starlette deprecation warning); frontend 14 tests passed; production build passed; `/health` returned 200; all migrations applied to SQLite.

## Validation and acceptance criteria

1. A user can register, log in, reload while the Bearer JWT is valid, and sign out by clearing the local token. Passwords are never stored or returned in plaintext.
2. A project owner can create, edit, delete, and add/remove registered project members; members cannot perform owner-only operations.
3. Project members can view tasks; Owners and Team Leads manage task CRUD and assignments; Members update status/progress only on their assigned tasks. Status, priority, assignee, and due date are validated.
4. A user outside a project cannot enumerate or access its project, members, tasks, or dashboard contribution by guessing IDs.
5. Dashboard counts and charts agree with the underlying visible projects/tasks, including overdue and status/priority breakdowns.
6. Every async screen has loading, empty, error, and success feedback where applicable; core flows remain usable on mobile widths.
7. Fresh setup instructions work with environment-provided configuration; no real credentials are checked into the repository.

## Deliberately deferred

Email invitations/verification, password reset, refresh-token rotation, organization/workspace hierarchy, granular custom roles, file attachments, realtime updates, recurring tasks, drag-and-drop Kanban, exports, deployment automation, and advanced analytics. Revisit only after the MVP acceptance criteria pass.

## Requirement mapping

The prompt did not provide formal requirement IDs; IDs below are assigned for traceability.

| REQ ID | Requirement | Plan items | Implementation evidence |
|---|---|---|---|
| REQ-001 | User registration and login | T005–T007 | `backend/app/routers/auth.py`, frontend auth pages/provider |
| REQ-002 | Dashboard with project/task analytics | T014–T015 | `backend/app/services/analytics.py`, dashboard page and charts |
| REQ-003 | Project CRUD | T008, T012 | project router/service/model and project pages/forms |
| REQ-004 | Task CRUD | T010, T012 | task router/service/model and task form/list |
| REQ-005 | Assign tasks to users | T009–T010, T012 | project membership service, assignee validation/picker |
| REQ-006 | Low/Medium/High priorities | T004, T010, T012 | task enum/schema and priority badge/filter/chart |
| REQ-007 | Todo/In Progress/Completed statuses | T004, T010, T012 | task enum/schema and status badge/filter/chart |
| REQ-008 | Task due dates | T004, T010, T012 | task model/schema, date input, overdue calculation |
| REQ-009 | Search, filtering, and sorting | T010, T012 | list query parameters and task/project filters |
| REQ-010 | Responsive dashboard UI | T002, T007, T012, T015–T016 | Tailwind app shell, responsive pages and charts |
| REQ-011 | Project and task analytics charts | T014–T015 | dashboard aggregation schema and Recharts components |
| REQ-012 | Toast notifications | T013 | shared toast provider and mutation feedback |
| REQ-013 | Loading states | T013, T015 | shared spinner/skeleton and page/query loading states |
| REQ-014 | Empty states | T013, T015 | reusable empty states for project/task/dashboard views |
| REQ-015 | Protected frontend routes | T007 | auth provider and `ProtectedRoute` |
| REQ-016 | Backend authorization and validation | T005, T008–T011 | auth dependencies, scoped services, schemas and tests |
| REQ-017 | Separated frontend/backend architecture and environment configuration | T001–T004, T019 | proposed folder structure, settings, `.env.example`, README |
