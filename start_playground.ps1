# Start the Theralytiq AI Agent Playground
Write-Host "Starting Theralytiq AI Playground..." -ForegroundColor Green
Write-Host "Access it at http://127.0.0.1:18081 once running." -ForegroundColor Cyan

uv run adk web app --host 127.0.0.1 --port 18081 --reload_agents
