# Phase 4 — Business Intelligence and Inventory Analytics

## Scope
Phase 4 adds an analytics layer to the Phase 3 application without changing the underlying inventory rules. It provides configurable 7-, 30-, 90- and 365-day operational reporting.

## Features
- Inbound units received and outbound units issued in the selected period.
- Net movement and count of inbound/outbound movement records.
- Daily inbound/outbound activity series.
- Top five products by recorded outbound units.
- Current reorder attention list.
- Products with no recorded stock movement in the last 30 days (or no movement history).
- JSON API at `GET /api/analytics?days=30`.

## Important data limitations
The application currently records inventory movements, not verified sales transactions. An `OUT` movement may represent a sale, damage, internal use, or another reason. Therefore outbound units are operational stock-issue metrics, **not confirmed sales volume**. This phase does not calculate revenue, gross profit, customer demand, inventory turnover, or predictive forecasts. Those require additional sales, purchasing, and cost-history data.

## Run and test
```powershell
pip install -r requirements-dev.txt
$env:PYTHONPATH = "src;."
python -m unittest discover -s tests -v
uvicorn webapp.main:app --reload
```

Open `http://127.0.0.1:8000` and choose a reporting period in the Inventory analytics section. API documentation is available at `http://127.0.0.1:8000/docs`.

## Attribution
Powered by Crevatec. Developed by Olakunle Sunday Olalekan, Head of Operations, Crevatec.

**Creating Value Through Tech Synergies.**
