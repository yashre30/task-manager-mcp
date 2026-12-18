# Personal Task Manager MCP Server

A personal task manager that an AI assistant can use. You chat with Claude in plain English, for example "add a task to submit my report by Friday," and Claude saves it through this server. Tasks are stored in a local SQLite database.

The project is built on the **Model Context Protocol (MCP)**, an open standard that lets AI assistants use external tools and data.

## How it works

The same code runs in two modes:

| Mode | Used by | How it runs |
|---|---|---|
| **Local (stdio)** | Claude Desktop, Cursor, MCP Inspector | The client starts the server as a background process |
| **HTTP** | Deployed live server, remote clients | Runs as a web service on a URL, protected by an API key |

```
You → Claude Desktop → MCP tools (server.py) → TaskStore (db.py) → data/tasks.db
                                                     ↑
Live users / clients → HTTPS + API key → http_app.py ┘
```

- `db.py` creates the table, validates input, and runs all queries.
- `server.py` defines the tools the AI can call and the summary resource.
- `http_app.py` wraps the same tools in a web app with an API-key check and a `/health` endpoint.
- `tests/test_db.py` checks the database logic automatically.

## Features

| Name | Type | What it does |
|---|---|---|
| `add_task` | Tool | Creates a task with a title, description, priority, and optional due date |
| `list_tasks` | Tool | Lists tasks, optionally filtered by status or priority |
| `search_tasks` | Tool | Finds tasks whose title or description contains text |
| `complete_task` | Tool | Marks a task as done |
| `delete_task` | Tool | Permanently deletes a task |
| `tasks://summary` | Resource | Shows counts of open, completed, and overdue tasks |

Open high-priority tasks appear first in lists, and dated tasks are sorted by due date.

## Tech stack

| Part | Technology | Purpose |
|---|---|---|
| Language | Python 3.10+ | Application code |
| Storage | SQLite (built into Python) | Stores tasks in one file, no separate install |
| MCP server | `mcp` SDK (FastMCP) | Tools and resources for AI clients |
| HTTP server | Uvicorn | Runs the web app |
| Tests | pytest | Automated checks |
| Containers | Docker | Runs the app the same way everywhere |
| Hosting (optional) | Render or Railway | Public HTTPS URL |
| Source control | Git and GitHub | Stores and shares the code |

## Project structure

```
task-manager-mcp/
├── task_manager/
│   ├── __init__.py    # Package marker
│   ├── db.py          # SQLite storage and validation
│   ├── server.py      # MCP tools and resource (local mode)
│   └── http_app.py    # HTTP app with API-key auth (deployment mode)
├── tests/
│   └── test_db.py     # Unit tests for the storage layer
├── Dockerfile
├── requirements.txt
├── requirements-dev.txt
├── pytest.ini
├── .gitignore
└── README.md
```

## Prerequisites

- Python 3.10 or newer
- Node.js 18 or newer (only for the MCP Inspector)
- Git
- Claude Desktop (optional, to use the tools from chat)
- Docker Desktop (optional, to run in a container)

## Part 1: Run locally

### 1. Set up the environment

From the project folder:

```powershell
cd C:\task-manager-mcp
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

On macOS or Linux, use `source .venv/bin/activate` instead of the activate line.

### 2. Run the tests

```powershell
pytest -v
```

All 11 tests should pass. They use a temporary database, so your real data is not affected.

### 3. Start the HTTP server

```powershell
$env:MCP_API_KEY = "dev-secret-change-me"
python -m uvicorn task_manager.http_app:app --port 8000
```

Leave this terminal running. Press **Ctrl+C** to stop it.

### 4. Check the server

In a second terminal:

```powershell
curl.exe http://127.0.0.1:8000/health
```

Expected result: `{"status":"ok"}`

Requests to `/mcp` without the header `Authorization: Bearer <your key>` are rejected with `401 Unauthorized`.

### 5. Test with the MCP Inspector (optional)

```powershell
npx @modelcontextprotocol/inspector .venv\Scripts\python.exe -m task_manager.server
```

Run this from the project root. Open the printed URL, click **Connect**, and try each tool.

## Part 2: Use with Claude Desktop

Open **Settings → Desktop app → Extensions → Edit config** and add this entry. Replace the paths with your own, using forward slashes:

```json
{
  "mcpServers": {
    "task-manager": {
      "command": "C:/task-manager-mcp/.venv/Scripts/python.exe",
      "args": ["-m", "task_manager.server"],
      "cwd": "C:/task-manager-mcp",
      "env": {
        "PYTHONPATH": "C:/task-manager-mcp",
        "TASKS_DB_PATH": "C:/task-manager-mcp/data/tasks.db"
      }
    }
  }
}
```

On macOS or Linux, the command is `.venv/bin/python` instead.

Fully quit Claude (system tray → **Quit**), then reopen it. Claude starts the server itself, so you don't run anything in a terminal. Try:

- "What tasks do I have open?"
- "Add a task to submit my project report by Friday, high priority."
- "Mark the report task as done."
- "Give me a task summary."

Close the Inspector and any manual server before using Claude, so the two don't share the database at the same time.

## Part 3: Run with Docker

Docker packages the app, Python, and all dependencies into one container.

### 1. Install and start Docker

Install **Docker Desktop** from docker.com, open it, and wait until it shows **Engine running**.

### 2. Build the image

```powershell
cd C:\task-manager-mcp
docker build -t task-manager-mcp .
```

The first build takes a few minutes. Later builds are faster.

### 3. Run the container

```powershell
docker run -d --name task-manager -p 8000:8000 -e MCP_API_KEY=dev-secret-change-me -v task-data:/data task-manager-mcp
```

- `-d` runs the container in the background
- `-p 8000:8000` connects port 8000 on your PC to the container
- `-e MCP_API_KEY=...` sets the access key
- `-v task-data:/data` stores the database in a Docker volume, so tasks survive restarts

### 4. Check it

```powershell
docker ps
curl.exe http://127.0.0.1:8000/health
```

Expected result: `{"status":"ok"}`

### 5. View logs and stop

```powershell
docker logs task-manager
docker stop task-manager
docker rm task-manager
```

Stopping and removing the container keeps the `task-data` volume, so your tasks remain. Run the `docker run` command again to start with the same data.

### Docker troubleshooting

| Problem | Fix |
|---|---|
| `Cannot connect to the Docker daemon` | Start Docker Desktop and wait for it to load |
| `port is already allocated` | Stop the local uvicorn server, or use `-p 8080:8000` and call port 8080 |
| Container exits right away | Run `docker logs task-manager` and read the error |
| `MCP_API_KEY must be set` | Add `-e MCP_API_KEY=...` to the run command |

## Part 4: Deploy live

1. Push the project to GitHub.
2. On Render or Railway, create a web service from the repository and choose **Docker** as the runtime.
3. Set these environment variables:
   - `MCP_API_KEY`: a long random secret
   - `TASKS_DB_PATH`: `/data/tasks.db`
4. Attach a persistent disk at `/data` so tasks survive redeploys.
5. Set the health check path to `/health`.
6. Your MCP endpoint will be `https://<your-app>/mcp`.

Generate a strong key with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Configuration

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `MCP_API_KEY` | Yes (HTTP mode) | none | Bearer token that protects `/mcp` |
| `TASKS_DB_PATH` | No | `data/tasks.db` | Location of the SQLite file |
| `PORT` | No | `8000` | Port used by the server |

## Security notes

- Never commit real API keys or the `data/` folder. `.gitignore` already excludes them.
- Use HTTPS in production. Most hosting platforms provide it automatically.
- Use a long random key outside of local testing.
- This is a single-user design. Everyone with the key sees the same task list.

## License

Add a license file if you plan to share the code publicly.
