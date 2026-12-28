# AI Personal Finance Manager

A Windows desktop starter application built with Python, PySide6 and SQLite.

## Features
- Dashboard with current-month income, expenses, net cash flow and savings rate
- Add, edit and delete income/expense transactions
- Transaction filtering and CSV export
- Loan EMI calculator and loan register
- Monthly category budgets
- Offline explainable financial insights, spending trend estimate and financial health indicator
- Local SQLite database; no paid API or cloud account required

## Requirements
- Python 3.10+
- Windows 10/11 (also runs on Linux/macOS with PySide6)

## Run
```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

## Build Windows EXE
```bash
pip install pyinstaller
pyinstaller --noconfirm --windowed --onefile --name "AI_Personal_Finance_Manager" main.py
```
The EXE will be in `dist/`.

## Data location
Database is created automatically at:
`%USERPROFILE%\AI_Personal_Finance_Manager\finance.db`

## Notes
The offline AI insights are transparent heuristic estimates, not a trained predictive model or financial advice. Add several months of accurate transactions for more useful trend analysis. The included initial sample entries can be edited or deleted.
