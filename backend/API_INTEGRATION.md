# TaskFlow API integration

This document describes the current FastAPI contract for a React client. The
backend is available at `http://localhost:8000` by default; interactive OpenAPI
documentation is at `/docs` and the machine-readable schema is at `/openapi.json`.
All application endpoints use the `/api` prefix except `/health`.

The React application uses the API for authentication, projects, memberships,
tasks, dashboard aggregates, workload, and project activity. It does not use
hardcoded project, member, or task records.

## Requests, authentication, and responses

- Send JSON requests with `Content-Type: application/json`.
- Public routes are `/health`, `/api/auth/register`, and `/api/auth/login`.
- For protected routes, send `Authorization: Bearer <access_token>`. Login
  returns the token in `access_token`; the token expires after the configured
  `ACCESS_TOKEN_EXPIRE_MINUTES` (30 minutes by default).
- IDs are integers. Request keys use `snake_case`.
- Date-only fields use ISO 8601 `YYYY-MM-DD`. `created_at` values are serialized
  as ISO 8601 datetimes; they currently have no timezone offset in the response.
- A `204 No Content` response has no JSON body.
- Most errors use `{"detail": "message"}`. Request validation errors use
  `{"detail": [{"loc": [...], "msg": "...", "type": "..."}]}`. Clients should
  handle `detail` as either a string or an array.
- Database errors handled by the global handler return `503` with
  `{"detail": "A database operation is temporarily unavailable"}`. Some router
  service failures return `500` with `{"detail": "A database error occurred"}`;
  dashboard failures use `{"detail": "Could not load dashboard statistics"}`.

The configured browser origin is `FRONTEND_URL` (default
`http://localhost:5173`). CORS allows that origin, credentials, all methods,
and all headers. Set `FRONTEND_URL` to the exact origin used by React, including
scheme and port.

## Endpoint reference

### Health and authentication

| Endpoint | Method | Auth | Request body / query | Success | Possible errors |
|---|---|---|---|---|---|
| `/health` | GET | No | None | `200` `{"status":"ok"}` | — |
| `/api/auth/register` | POST | No | `{"name":"Alex Morgan","email":"alex@example.com","password":"..."}` | `201` `UserResponse` | `409` email already registered; `422` invalid body; `500` database error |
| `/api/auth/login` | POST | No | `{"email":"alex@example.com","password":"..."}` | `200` `AuthTokenResponse` | `401` invalid email/password; `422` invalid body; `500` database error |
| `/api/auth/me` | GET | Bearer | None | `200` `UserResponse` | `401` missing/invalid/expired token |

`UserResponse`:

```json
{
  "id": 12,
  "name": "Alex Morgan",
  "email": "alex@example.com",
  "profile_photo": null,
  "created_at": "2026-12-02T10:30:00"
}
```

`profile_photo` is a nullable image data URL. Profile-photo uploads accept
JPEG, PNG, or GIF images up to 1 MiB.

`AuthTokenResponse`:

```json
{
  "access_token": "<jwt>",
  "token_type": "bearer",
  "user": {
    "id": 12,
    "name": "Alex Morgan",
    "email": "alex@example.com",
    "profile_photo": null,
    "created_at": "2026-12-02T10:30:00"
  }
}
```

Registration and login normalize email addresses to lowercase. Passwords must
be 8–128 characters at registration.

### Projects

`ProjectResponse` fields are `id`, `name`, `description`, `project_key`,
`owner_id`, `owner_name`, `status`, `start_date`, `deadline`, `priority`,
`category`, and `created_at`. Status is `Active`, `Completed`, or `On Hold`.
Priority is `LOW`, `MEDIUM`, or `HIGH`; `deadline`, `project_key`, and
`category` may be `null`.

| Endpoint | Method | Auth | Request body / query | Success | Possible errors |
|---|---|---|---|---|---|
| `/api/projects` | POST | Bearer | `{"name":"Website redesign","description":"Optional","project_key":"WEB-REDESIGN","status":"Active","start_date":"2026-12-02","deadline":"2026-12-18","priority":"MEDIUM","category":"Web"}`. `start_date` defaults to today for older clients; the UI requires it and a target date. | `201` `ProjectResponse` | `401`, `409` duplicate project key, `422`, `500` |
| `/api/projects` | GET | Bearer | Query: `search`, `status`, `page` (default 1), `page_size` (default 20, max 100). | `200` `ProjectListResponse` | `401`, `422`, `500` |
| `/api/projects/{project_id}` | GET | Bearer | Path integer `project_id` | `200` `ProjectResponse` | `401`, `404` missing or inaccessible, `500` |
| `/api/projects/{project_id}` | PUT | Bearer | Any subset of `name`, `description`, `project_key`, `status`, `start_date`, `deadline`, `priority`, `category` | `200` `ProjectResponse` | `401`, `403` not owner, `404` missing or inaccessible, `409` duplicate project key, `422`, `500` |
| `/api/projects/{project_id}` | DELETE | Bearer | Path integer `project_id` | `204` no body | `401`, `403` not owner, `404` missing or inaccessible, `500` |
| `/api/projects/{project_id}/members` | GET | Bearer | None | `200` array of `ProjectMemberResponse` (`id`, `project_id`, `user_id`, `name`, `email`, `role`, `joined_at`) | `401`, `404` inaccessible project, `500` |
| `/api/projects/{project_id}/members` | POST | Bearer | `{"email":"member@example.com"}` | `201` `ProjectMemberResponse` | `401`, `403` not owner, `404` project/user missing or inaccessible, `409` already a member, `422`, `500` |
| `/api/projects/{project_id}/members/{user_id}` | DELETE | Bearer | Path IDs | `204` no body | `401`, `403` not owner, `404` project/member missing, `409` owner cannot be removed, `500` |
| `/api/projects/{project_id}/members/{user_id}/role` | PATCH | Bearer | `{"role":"TEAM_LEAD"}` or `{"role":"MEMBER"}` | `200` `ProjectMemberResponse` | `401`, `403` not owner, `404` project/member missing, `409` owner role change, `422` invalid role, `500` |
| `/api/projects/{project_id}/eligible-users` | GET | Bearer | Query: `search`, `page` (default 1), `page_size` (default 20, max 100) | `200` `{items:[{id,name,email}],total,page,page_size}` | `401`, `403` not owner, `404` inaccessible project, `422`, `500` |
| `/api/projects/{project_id}/workload` | GET | Bearer | Path `project_id` | `200` `{project_id,project_name,members:[{user_id,name,email,role,total_assigned_tasks,todo_tasks,in_progress_tasks,completed_tasks,overdue_tasks,completion_percentage}]}` | `401`, `403` not owner or Team Lead, `404` inaccessible project, `500` |
| `/api/projects/{project_id}/activities` | GET | Bearer | Query: `page` (default 1), `page_size` (default 20, max 100) | `200` `{items:[{id,project_id,task_id,actor_user_id,actor_name,action,description,created_at}],total,page,page_size}` | `401`, `404` inaccessible project, `422`, `500` |

`ProjectListResponse`:

```json
{
  "items": [],
  "total": 0,
  "page": 1,
  "page_size": 20
}
```

`ProjectMemberResponse` contains `id`, `project_id`, `user_id`, `name`, `email`,
`role` (`OWNER`, `TEAM_LEAD`, or `MEMBER`), and `joined_at`. Each project has one
OWNER membership synchronized with `projects.owner_id`; there can be at most one
TEAM_LEAD. Only the owner can add/remove members, change roles, update settings,
or delete a project. Members can read project and member information. Removing
a member immediately removes project and task access. Deleting a project also
deletes its tasks, memberships, and activity history.
`GET /api/projects/{project_id}/activities` returns recent activity to any
project member; deleting a task retains its activity while setting that event's
`task_id` to `null`.

### Tasks

`TaskResponse` fields are `id`, `title`, `description`, `project_id`,
`project_name`, `assigned_to`, `assigned_to_name`, `assigned_to_email`,
`assigned_at`, `created_by`, `created_by_name`, `priority`, `status`,
`due_date`, `progress`, `created_at`, and `updated_at`.
`assigned_to` and `due_date` may be `null`. Priority is `LOW`, `MEDIUM`, or
`HIGH`; status is `TODO`, `IN_PROGRESS`, or `COMPLETED`. Progress is an integer
from 0 to 100.

| Endpoint | Method | Auth | Request body / query | Success | Possible errors |
|---|---|---|---|---|---|
| `/api/tasks` | POST | Bearer | `{"title":"Prepare kickoff","project_id":5,"description":"Optional","assigned_to":12,"priority":"MEDIUM","status":"TODO","due_date":"2026-12-18","progress":0}`. Required: `title`, `project_id`. | `201` `TaskResponse` | `401`, `403` member cannot create tasks, `404` project missing/inaccessible, `422` invalid body or assignee not a project member, `500` |
| `/api/tasks` | GET | Bearer | Query: `search`, `project_id`, `status`, `priority`, `assigned_to`, `due_after`, `due_before`, `sort_by` (`id`, `title`, `status`, `priority`, `due_date`, `created_at`, `progress`; default `created_at`), `sort_order` (`asc`/`desc`, default `desc`), `page` (default 1), `page_size` (default 20, max 100). | `200` `TaskListResponse` | `401`, `422`, `500` |
| `/api/tasks/mine` | GET | Bearer | Query: `search`, `status`, `priority`, `due_after`, `due_before`, `sort_by`, `sort_order`, `page`, `page_size`. Returns only tasks assigned to the authenticated user. | `200` `TaskListResponse` | `401`, `422`, `500` |
| `/api/tasks/{task_id}` | GET | Bearer | Path integer `task_id` | `200` `TaskResponse` | `401`, `404` missing or inaccessible, `500` |
| `/api/tasks/{task_id}` | PUT | Bearer | Any subset of `title`, `description`, `assigned_to`, `priority`, `status`, `due_date`, `progress`. Set `assigned_to` to `null` to unassign. Members may update only `status` and/or `progress` on tasks assigned to them. | `200` `TaskResponse` | `401`, `403` role does not permit the change, `404` missing or inaccessible, `422` invalid body or assignee not a project member, `500` |
| `/api/tasks/{task_id}` | DELETE | Bearer | Path integer `task_id` | `204` no body | `401`, `403` only owner/team lead, `404` missing or inaccessible, `500` |
| `/api/tasks/{task_id}/comments` | GET | Bearer | Path integer `task_id` | `200` `{"items":[TaskCommentResponse,...]}` in chronological order | `401`, `404` task missing or inaccessible, `500` |
| `/api/tasks/{task_id}/comments` | POST | Bearer | `{"body":"Which release notes should I use?","parent_comment_id":null}`. Set `parent_comment_id` to a top-level comment ID to reply. | `201` `TaskCommentResponse` | `401`, `404` task missing/inaccessible, `422` blank body or invalid reply target, `500` |

`TaskListResponse` has the same pagination shape as the project list response:
`items`, `total`, `page`, and `page_size`. OWNER and TEAM_LEAD can create,
update, assign, and delete project tasks. MEMBER can only update status and
progress on tasks assigned to them. All project members can read project tasks.
An assignee must be the project owner or a project member. Completing a task
sets progress to 100. `assigned_at` is set when the task is assigned and cleared
when unassigned.

Task discussion responses contain `id`, `task_id`, `author_id`, `author_name`,
`parent_comment_id`, `body`, and `created_at`. All current project members may
read and comment on project tasks. Replies must reference a top-level comment
on the same task. Removed or non-member users cannot access a task discussion.

### Notifications

| Endpoint | Method | Auth | Request body / query | Success | Possible errors |
|---|---|---|---|---|---|
| `/api/notifications` | GET | Bearer | Query: `page` (default 1), `page_size` (default 20, max 100) | `200` `{items:[NotificationResponse,...],total,unread_count,page,page_size}` | `401`, `503` |
| `/api/notifications/{notification_id}/read` | PATCH | Bearer | Path integer `notification_id` | `200` `NotificationResponse` | `401`, `404` missing, belongs to another user, or project access was removed; `503` |
| `/api/notifications/read-all` | PATCH | Bearer | None | `200` `{"updated_count":2}` | `401`, `503` |

Notifications are private to their recipient and project access is checked when
reading or marking them. New task assignments notify the assignee. Status or
progress updates notify the project owner, current Team Lead(s), and task
creator, excluding the actor. Task comments and replies notify the other task
participants, project owner, and current Team Lead(s), excluding the author.
Deleting a project also deletes its notifications.
Task-assignment notifications include priority, status, progress, the due date
when set, and a short preview of the task description.

In-app notifications work without additional configuration. Email delivery is
disabled by default. To enable it, set `EMAIL_NOTIFICATIONS_ENABLED=true` and
provide `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`,
`SMTP_FROM_EMAIL`, and `SMTP_USE_TLS` in the backend environment. Keep real
credentials in the untracked local `.env`, never in `.env.example` or source
control. Each notification response reports `email_status` as `not_configured`,
`sent`, or `failed`; an email error does not roll back task or discussion data.

### Users and dashboard

| Endpoint | Method | Auth | Request body / query | Success | Possible errors |
|---|---|---|---|---|---|
| `/api/users/me` | GET | Bearer | None | `200` `UserResponse` | `401`, `404` user missing, `500` |
| `/api/users/me` | PUT | Bearer | `{"name":"Alex Morgan"}` | `200` `UserResponse` | `401`, `404` user missing, `422` invalid/blank name, `500` |
| `/api/users/me/photo` | PUT | Bearer | `{"photo_data":"data:image/png;base64,..."}` | `200` `UserResponse` | `401`, `404` user missing, `422` unsupported, invalid, or oversized image, `500` |
| `/api/users/me/password` | PUT | Bearer | `{"current_password":"...","new_password":"..."}`. New password must be 8–128 characters. | `204` no body | `400` current password is incorrect, `401`, `404` user missing, `422` invalid body, `500` |
| `/api/users` | GET | Bearer | Optional `search` query (matches eligible users by name or email) | `200` array of user summaries (`id`, `name`, `email`, `created_at`) | `401`, `500` |
| `/api/dashboard/stats` | GET | Bearer | None | `200` `DashboardStatsResponse` | `401`, `500` dashboard query failure |

`DashboardStatsResponse` includes `total_accessible_projects`, `owned_projects`,
`member_projects`, `my_assigned_tasks`, `active_projects`,
`total_accessible_tasks`, `todo_tasks`, `in_progress_tasks`,
`completed_tasks`, `overdue_tasks`, `completion_percentage`,
`tasks_by_priority`, `tasks_by_status`, and `project_progress`. Empty datasets
return zero counts/percentages and an empty `project_progress` list. Task status
and priority keys use `TODO` / `IN_PROGRESS` / `COMPLETED` and
`LOW` / `MEDIUM` / `HIGH`. Overdue counts exclude completed tasks.

## React field mapping

The React workspace maps server IDs to strings for route compatibility and maps
API `snake_case` fields to local `camelCase` display fields:

| Demo UI field | API field / handling |
|---|---|
| Project `id` | API integer `id`, represented as a string in route state |
| Project `projectKey`, `startDate`, `dueDate`, `ownerName` | API `project_key`, `start_date`, `deadline`, `owner_name` |
| Project `members` | Loaded from `/api/projects/{project_id}/members` |
| Task `projectId`, `projectName`, `assignedTo`, `assignedAt`, `createdByName` | API `project_id`, `project_name`, `assigned_to`, `assigned_at`, `created_by_name` |
| Task `dueDate` | API `due_date` |
| Task status/priority labels | API uppercase enums mapped to readable title case |

Both project and task list endpoints return paginated objects, not bare arrays.
`GET /api/users` returns users eligible through any project accessible to the
current user; it is not a membership list for a selected project. The API
validates assignment against the task's specific project and returns `422` for
an ineligible assignee.
The dedicated My Tasks screen uses `/api/tasks/mine`; members update tasks by
sending only a `status` field to `PUT /api/tasks/{task_id}`.

## OpenAPI / Swagger

Open `/docs` to inspect request and response schemas. Login uses JSON
(`email`/`password`); after login, use Swagger's Bearer authorization with the
returned access token for protected routes. The OpenAPI security scheme is HTTP
Bearer, not an OAuth password form.

## Apply migrations and run locally

From PowerShell, with backend environment variables and MySQL available:

```powershell
cd backend
.\venv\Scripts\Activate.ps1
alembic upgrade head
uvicorn app.main:app --reload
```

In another terminal:

```powershell
cd frontend
npm run dev
```

The role/task/activity/project-metadata/notification migrations are additive and preserve
existing project, membership, and task rows. The project metadata migration
backfills existing project start dates from their creation timestamps. Back up
the database before applying migrations to shared or production environments.
