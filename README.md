# Crypto Radar starter

This is a starter web service, not a validated trading scanner.

## Endpoints
- `/health`: process health.
- `/scan`: one-time public ticker scan attempt for Gate.io and LBank.
- `/status`: number of saved snapshot rows and latest timestamp.
- `/recent`: latest stored rows.
- `/docs`: interactive API documentation.

## Important limitations
- The exchange endpoints and response parsing have NOT been live-tested in this build environment.
- LBank may return a different response format; failures are reported in `/scan`.
- Automatic scheduled scanning is not enabled.
- No pre-move score, CVD, order-book analysis, backtest, or buy/sell execution is implemented.
- A successful deployment does not prove market-data collection works. Check `/health`, then `/scan`, and require `ok: true` with nonzero rows for each venue.

## Railway deployment
Upload every file in this folder to the root of your GitHub repository. Connect the repo to Railway. Railway should build using the Dockerfile. After deployment, test `/health` and `/scan`.

For persistent SQLite snapshots, add a Railway Volume mounted at `/data`. The default database path is `/data/radar.db`.
