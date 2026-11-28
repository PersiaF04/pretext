# Start Pretext and a cloudflared tunnel. Copy the printed https URL into PUBLIC_URL in .env, then restart the app.
# Keep the laptop plugged in with sleep off: the quick-tunnel URL changes if the tunnel restarts.
param([int]$Port = 8000)
Start-Process -NoNewWindow cloudflared -ArgumentList "tunnel", "--url", "http://localhost:$Port"
uv run uvicorn app.main:app --host 127.0.0.1 --port $Port
