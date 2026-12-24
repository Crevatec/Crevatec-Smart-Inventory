# Crevatec Smart Inventory

**Creating Value Through Tech Synergies.**

An inventory project that grows in two stages: four learning levels, then one combined web application.
Developed by Olakunle Sunday Olalekan, Head of Operations, Crevatec.

| Stage | Folder | What it is |
| --- | --- | --- |
| Version 1 | `levels/` | Four improved levels: command line, browser, PHP and MySQL, sales analytics |
| Version 2 | `src/`, `webapp/` | One application with accounts, purchases, sales, reports and exports |

The levels and the application keep separate data. The untouched first release is preserved at the `v1.0.0` tag.

Commands below are for Windows PowerShell, starting in the repository folder.

![Version 2 dashboard](docs/screenshots/10-app-overview.png)

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

## Version 1: the levels

| Level | Features | Run |
| --- | --- | --- |
| 1 Beginner | Add and view stock, input checks, saved between runs | `python levels\01-Beginner.py` |
| 2 Intermediate | Add, edit, delete, saved in the browser | `start levels\02-Intermediate.html` |
| 3 Professional | Login, add stock, record sales (needs PHP and MySQL) | see below |
| 4 Expert | Sales audit of Level 3, or SQLite analytics with a weekly forecast | see below |

### Level 3

Create a database named `crevatec_inventory`, import `levels/schema.sql` into it (phpMyAdmin's Import tab works), then:

```powershell
cd levels
$env:CREVATEC_DB_USER = "your-database-user"
$env:CREVATEC_DB_PASS = "your-database-password"
php 03-create-user.php yourname
php -S 127.0.0.1:8080
```

Open `http://127.0.0.1:8080/03-Professional.php`. If you already have a `stock` table from the first release, start with a new database.

### Level 4

With the same two variables set, `python "levels\04-Expert.py"` reports sales recorded in Level 3.

The SQLite version needs no server:

```powershell
python "levels\04-Expert Sqlite.py" demo
python "levels\04-Expert Sqlite.py"
```

`demo` adds made-up sample data. Use `add NAME QTY PRICE` and `sell NAME QTY` for your own. The forecast needs four weeks of sales. It is a straight-line trend, and the report shows its error beside that of a plain average. On the sample data the plain average is better for some items.

## Version 2: the web application

```powershell
$env:PYTHONPATH = "src;."
$env:CREVATEC_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
python -m uvicorn webapp.main:app
```

Open `http://127.0.0.1:8000` and create the administrator account (password of 12 or more characters).

- Products, stock movements, low-stock alerts and search.
- Sales and purchases, with average stock cost, revenue and gross profit.
- CSV, Excel and PDF sales exports.
- Administrator, manager and staff roles.

## Screenshots

Version 1, the four levels:

![Level 1 command line](docs/screenshots/01-level1-command-line.png)
![Level 2 web page](docs/screenshots/02-level2-web-page.png)
![Level 3 sign in](docs/screenshots/03-level3-sign-in.png)
![Level 3 signed in](docs/screenshots/04-level3-signed-in.png)
![Level 3 records](docs/screenshots/05-level3-records.png)
![Level 3 more records](docs/screenshots/06-level3-records-more.png)
![Level 4 report on sample data](docs/screenshots/07-level4-report.png)
![Level 4 chart](docs/screenshots/08-level4-chart.png)

Version 2, the web application:

![First administrator setup](docs/screenshots/09-app-setup.png)
![Products and financial snapshot](docs/screenshots/11-app-products-and-financials.png)
![Sales and purchases](docs/screenshots/12-app-sales-and-purchases.png)

## Tests

```powershell
$env:PYTHONPATH = "src;."
python -m unittest discover -s tests -v
```

The automated tests cover the application, Level 1 and Level 4 (SQLite).

## Limits

- Not deployed. Read [SECURITY.md](SECURITY.md) and [DEPLOYMENT.md](DEPLOYMENT.md) first, and create the first administrator before others can reach a new installation.
- No demand forecasting in the web application.
- Customers, suppliers, categories, warehouses and extra users are available through the API only.
- Level 3 has no limit on repeated login attempts. Run it on your own computer only.

## Project status

| Stage | Work | Status |
|---|---|---|
| 1 | Four learning levels, improved | Complete |
| 2 | Inventory engine, web app, business records | Complete |
| 3 | Automated tests and basic security measures | Complete |
| 4 | Public deployment | Pending |

This is a portfolio project and has not had a formal security audit.

## Licence

Apache License 2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). Anyone redistributing the work must keep the attribution in `NOTICE`.
