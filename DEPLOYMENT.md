# Deployment and Portfolio Publication — Phase 7

## Release profile

- Application: FastAPI + SQLite + responsive browser dashboard.
- Python: 3.12 recommended.
- Production authentication: enabled by default for `webapp.main:app`.
- Runtime database: set `CREVATEC_INVENTORY_DB` to a persistent path outside the public web directory.
- Run one Uvicorn worker with SQLite. Use a managed database before scaling horizontally.

## Option A — Render deployment

1. Push this project to a Git repository that you control after reviewing the release checklist.
2. In Render, create a new Blueprint and select the repository containing `render.yaml`.
3. Review the generated service and persistent disk settings, then deploy.
4. Render generates `CREVATEC_SECRET_KEY`; keep it private and do not replace it with a committed value.
5. After deployment, set `CREVATEC_ALLOWED_HOSTS` to the exact assigned hostname (or retain `*` only if your platform's routing model requires it and you accept that trade-off). Set `CREVATEC_CORS_ORIGINS` to the exact HTTPS origin.
6. Open `/health`, then open the root dashboard and create the first administrator account.
7. Add products and test a sale, a purchase receipt, a logout/login cycle and CSV/XLSX/PDF exports.
8. Back up the persistent disk/database before upgrades. Confirm restore by deploying a test copy.

The included Render blueprint is a deployment template. A live service is not created until the repository is connected and the deployment is approved in Render.

## Option B — Docker

```bash
docker build -t crevatec-smart-inventory .
docker run -d --name crevatec-inventory \
  -p 8000:8000 \
  -e CREVATEC_SECRET_KEY="REPLACE_WITH_A_LONG_RANDOM_SECRET" \
  -e CREVATEC_ALLOWED_HOSTS="your-domain.example" \
  -e CREVATEC_CORS_ORIGINS="https://your-domain.example" \
  -v crevatec-data:/var/lib/crevatec \
  crevatec-smart-inventory
```

Terminate TLS at a trusted reverse proxy or hosting platform. Do not expose the container's database volume publicly.

## Option C — Namecheap cPanel / Passenger

This option is available only if the specific Namecheap hosting plan exposes **Setup Python App / Passenger** and supports the required Python version. cPanel plans differ; verify this feature in the hosting control panel before choosing this path.

1. Create a Python application in cPanel and select Python 3.12 if offered (otherwise use the highest supported version compatible with requirements).
2. Set the application root to a private directory, not `public_html`.
3. Upload the project source into that application root.
4. Create the virtual environment through cPanel and install `requirements.txt`.
5. Set the startup file to `passenger_wsgi.py` and entry point to `application`.
6. Set environment variables in the Python application interface: `CREVATEC_AUTH_REQUIRED=true`, a unique `CREVATEC_SECRET_KEY`, `CREVATEC_INVENTORY_DB` pointing to a writable persistent directory outside `public_html`, and exact allowed host/origin values.
7. Restart the application from cPanel and test `/health`.
8. Configure the domain/subdomain and HTTPS in cPanel. Never place SQLite files, `.env`, backups or virtual environments under the public document root.

If the plan does not offer Python App/Passenger or does not support the ASGI-to-WSGI adapter, use Render or another ASGI-capable host instead. Do not assume ordinary shared PHP hosting can run this FastAPI application.

## First-run administrator setup

Open the dashboard. If the database has no users, the login panel changes to **Create the first administrator**. The first account is always assigned the ADMIN role, regardless of the submitted role. Once created, public account bootstrap closes. Administrators can create additional users through the authenticated `POST /api/users` endpoint.

## Health and smoke tests

- `GET /health` should return status `ok`.
- Unauthenticated `GET /api/products` should return HTTP 401 when authentication is enabled.
- First-run admin creation should work once only.
- Login should return a bearer token; the dashboard should load with that token.
- STAFF accounts should be read-only; MANAGER can manage business workflows; ADMIN can manage accounts.
- Logout should revoke the token immediately.
- Create a product, complete a sale, receive a purchase and confirm stock balances.
- Download CSV, Excel and PDF reports from the authenticated dashboard.

## Portfolio publication checklist

- [ ] Review Crevatec copyright/licensing and any IP assignment arrangements before publication.
- [ ] Verify Apache-2.0 attribution and third-party dependency notices.
- [ ] Remove test databases, credentials, logs and personal data.
- [ ] Set production secrets and exact domain allowlists.
- [ ] Confirm HTTPS, backups and restore test.
- [ ] Run the full test suite and dependency audit.
- [ ] Add final screenshots and a short product walkthrough video.
- [ ] Publish repository, release notes, architecture and setup guide.
- [ ] Add the project to the Crevatec portfolio only after a live smoke test.

## Publication status

This package contains deployment configurations and a publication checklist. It is **deployment-ready as a project package**, but it is not represented as a live-hosted or publicly published service. That final step requires repository access, hosting account selection, domain configuration and deployment approval.
