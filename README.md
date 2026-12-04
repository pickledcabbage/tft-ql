# Setup Instructions
## Backend
1. Install uv: `curl -LsSf https://astral.sh/uv/install.sh | sh` (or `brew install uv`)
2. Run `uv sync` (creates `.venv` and installs dependencies, including the dev group)
3. Run commands with `uv run`, e.g. `uv run python tft/interpreter/server.py`

## Frontend
1. Go to frontend folder `frontend/tft-frontend`
2. install `npm`
3. Run `npm install`
4. Use `npm start` to start local server (use `--host` to specify ip address)
Note: don't forget to point `frontend/tft-frontend/src/Config.tsx` to your backend

## Database
1. Install docker here: https://docs.docker.com/engine/install/ubuntu/
2. Install mongoDB and CLI here: https://www.mongodb.com/docs/atlas/cli/current/install-atlas-cli/
3. Run `sudo atlas deployments setup myLocalRs1 --type local --force` to create local deployment

## Known Issues
1. If you stop the backend server screen, it can become a daemon taking up the socket. You can use `lsof -n -P -i :10000` to find the program using the socket and kill it.