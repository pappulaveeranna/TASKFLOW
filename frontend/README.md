# TaskFlow frontend

The React/Vite frontend uses the FastAPI backend for authentication, projects,
tasks, notifications, and task discussion. It does not use mock project/task
records or access MySQL directly.

## Run locally

From the repository root, start the backend first, then in another PowerShell
terminal run:

```powershell
cd frontend
npm ci
Copy-Item .env.example .env.local
npm run dev
```

Set `VITE_API_URL` in `.env.local` if the backend is not at
`http://localhost:8000`.

Run tests and build:

```powershell
npm test
npm run build
```

See the root [README](../README.md) for MySQL, backend, migration, and SMTP
setup.
