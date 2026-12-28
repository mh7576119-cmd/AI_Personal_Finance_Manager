import sys, sqlite3, csv, os, shutil
from datetime import date, datetime
from pathlib import Path
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QStackedWidget, QFrame, QTableWidget, QTableWidgetItem,
    QHeaderView, QDialog, QFormLayout, QLineEdit, QComboBox, QDoubleSpinBox,
    QDateEdit, QTextEdit, QMessageBox, QGridLayout, QFileDialog, QSpinBox,
    QProgressBar
)
from PySide6.QtGui import QFont

APP_NAME = "AI Personal Finance Manager"
DATA_DIR = Path.home() / "AI_Personal_Finance_Manager"
DATA_DIR.mkdir(exist_ok=True)
DB_PATH = DATA_DIR / "finance.db"
CATEGORIES = ["Food", "Travel", "Rent", "EMI", "Shopping", "Medical", "Utilities",
              "Education", "Entertainment", "Investment", "Salary", "Business", "Other"]

def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con

def init_db():
    with connect() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS transactions(
          id INTEGER PRIMARY KEY AUTOINCREMENT, tx_date TEXT NOT NULL,
          tx_type TEXT NOT NULL, category TEXT NOT NULL, amount REAL NOT NULL,
          account TEXT DEFAULT 'Cash', note TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS loans(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          principal REAL NOT NULL, annual_rate REAL NOT NULL,
          months INTEGER NOT NULL, start_date TEXT NOT NULL,
          emi REAL NOT NULL, paid_months INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS budgets(
          id INTEGER PRIMARY KEY AUTOINCREMENT, month TEXT NOT NULL,
          category TEXT NOT NULL, amount REAL NOT NULL,
          UNIQUE(month, category));
        """)
        count = c.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
        if count == 0:
            today = date.today()
            samples = [
                ((today.replace(day=1)).isoformat(),"Income","Salary",27000,"Bank","Monthly salary"),
                (today.isoformat(),"Expense","Rent",4000,"Bank","Monthly rent"),
                (today.isoformat(),"Expense","Travel",1200,"Cash","Local travel"),
                (today.isoformat(),"Expense","Food",1800,"Cash","Groceries and meals"),
            ]
            c.executemany("INSERT INTO transactions(tx_date,tx_type,category,amount,account,note) VALUES(?,?,?,?,?,?)", samples)

def money(v):
    return "₹{:,.2f}".format(float(v or 0))

def month_key():
    return date.today().strftime("%Y-%m")

def emi_calc(principal, annual_rate, months):
    if months <= 0: return 0
    r = annual_rate / 1200
    if r == 0: return principal / months
    return principal * r * (1+r)**months / ((1+r)**months - 1)

def card(title, value, subtitle=""):
    f = QFrame()
    f.setObjectName("metric")
    l = QVBoxLayout(f)
    t = QLabel(title); t.setObjectName("metricTitle")
    v = QLabel(value); v.setObjectName("metricValue")
    s = QLabel(subtitle); s.setObjectName("muted")
    l.addWidget(t); l.addWidget(v); l.addWidget(s)
    return f

class TransactionDialog(QDialog):
    def __init__(self, parent=None, row=None):
        super().__init__(parent)
        self.setWindowTitle("Transaction details")
        self.setMinimumWidth(390)
        form = QFormLayout(self)
        self.dt = QDateEdit(); self.dt.setCalendarPopup(True); self.dt.setDisplayFormat("yyyy-MM-dd")
        self.dt.setDate(date.today())
        self.kind = QComboBox(); self.kind.addItems(["Expense","Income"])
        self.cat = QComboBox(); self.cat.setEditable(True); self.cat.addItems(CATEGORIES)
        self.amount = QDoubleSpinBox(); self.amount.setMaximum(999999999); self.amount.setDecimals(2); self.amount.setPrefix("₹ ")
        self.account = QComboBox(); self.account.setEditable(True); self.account.addItems(["Bank","Cash","UPI","Credit Card"])
        self.note = QLineEdit(); self.note.setPlaceholderText("Optional note")
        form.addRow("Date", self.dt); form.addRow("Type", self.kind); form.addRow("Category", self.cat)
        form.addRow("Amount", self.amount); form.addRow("Account", self.account); form.addRow("Note", self.note)
        buttons = QHBoxLayout()
        save = QPushButton("Save transaction"); save.clicked.connect(self.accept)
        cancel = QPushButton("Cancel"); cancel.setObjectName("secondary"); cancel.clicked.connect(self.reject)
        buttons.addWidget(cancel); buttons.addWidget(save); form.addRow(buttons)
        if row:
            self.dt.setDate(date.fromisoformat(row["tx_date"]))
            self.kind.setCurrentText(row["tx_type"]); self.cat.setCurrentText(row["category"])
            self.amount.setValue(row["amount"]); self.account.setCurrentText(row["account"] or "Bank")
            self.note.setText(row["note"] or "")

    def data(self):
        return (self.dt.date().toString("yyyy-MM-dd"), self.kind.currentText(),
                self.cat.currentText().strip() or "Other", self.amount.value(),
                self.account.currentText().strip() or "Cash", self.note.text().strip())

class LoanDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent); self.setWindowTitle("Add loan"); self.setMinimumWidth(380)
        f = QFormLayout(self)
        self.name = QLineEdit(); self.name.setPlaceholderText("e.g. Personal Loan")
        self.principal = QDoubleSpinBox(); self.principal.setMaximum(999999999); self.principal.setPrefix("₹ "); self.principal.setDecimals(2)
        self.rate = QDoubleSpinBox(); self.rate.setMaximum(100); self.rate.setDecimals(2); self.rate.setSuffix(" %")
        self.months = QSpinBox(); self.months.setRange(1,600); self.months.setValue(36)
        self.start = QDateEdit(); self.start.setCalendarPopup(True); self.start.setDate(date.today())
        self.emi_label = QLabel("EMI: ₹0.00")
        for label, w in [("Loan name",self.name),("Principal",self.principal),("Annual interest",self.rate),("Tenure (months)",self.months),("Start date",self.start),("Calculated EMI",self.emi_label)]:
            f.addRow(label,w)
        self.principal.valueChanged.connect(self.update_emi); self.rate.valueChanged.connect(self.update_emi); self.months.valueChanged.connect(self.update_emi)
        b=QPushButton("Save loan"); b.clicked.connect(self.accept); f.addRow(b)
    def update_emi(self):
        self.emi_label.setText("EMI: "+money(emi_calc(self.principal.value(),self.rate.value(),self.months.value())))
    def data(self):
        return (self.name.text().strip(), self.principal.value(), self.rate.value(), self.months.value(),
                self.start.date().toString("yyyy-MM-dd"), emi_calc(self.principal.value(),self.rate.value(),self.months.value()))

class FinanceApp(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle(APP_NAME); self.resize(1220,780)
        self.setMinimumSize(1000,650)
        root=QWidget(); self.setCentralWidget(root); outer=QHBoxLayout(root); outer.setContentsMargins(0,0,0,0); outer.setSpacing(0)
        side=QFrame(); side.setObjectName("sidebar"); side.setFixedWidth(230)
        sv=QVBoxLayout(side); brand=QLabel("◈  FINANCE AI"); brand.setObjectName("brand"); sv.addWidget(brand)
        sub=QLabel("PERSONAL MONEY OS"); sub.setObjectName("sideSub"); sv.addWidget(sub)
        self.stack=QStackedWidget()
        self.pages={}
        for name, builder in [("Dashboard",self.dashboard_page),("Transactions",self.transactions_page),("Loans & EMI",self.loans_page),("Budgets",self.budgets_page),("AI Insights",self.insights_page)]:
            page=builder(); self.pages[name]=page; self.stack.addWidget(page)
            btn=QPushButton(name); btn.setObjectName("nav"); btn.clicked.connect(lambda checked=False,n=name:self.navigate(n)); sv.addWidget(btn)
        sv.addStretch()
        backup=QPushButton("Export / Backup"); backup.setObjectName("nav"); backup.clicked.connect(self.export_data); sv.addWidget(backup)
        foot=QLabel("LOCAL DATABASE  •  OFFLINE"); foot.setObjectName("sideSub"); sv.addWidget(foot)
        outer.addWidget(side); main=QVBoxLayout(); main.setContentsMargins(26,22,26,20); main.addWidget(self.stack); outer.addLayout(main,1)
        self.statusBar().showMessage(f"Database: {DB_PATH}")
        self.apply_style(); self.refresh_all()

    def page_shell(self,title,desc):
        w=QWidget(); l=QVBoxLayout(w); l.setContentsMargins(0,0,0,0); l.setSpacing(16)
        h=QLabel(title); h.setObjectName("pageTitle"); l.addWidget(h)
        d=QLabel(desc); d.setObjectName("muted"); l.addWidget(d)
        return w,l

    def dashboard_page(self):
        w,l=self.page_shell("Overview","Your money, clearly organised.")
        self.kpis=QGridLayout(); l.addLayout(self.kpis)
        self.dash_summary=QLabel(); self.dash_summary.setObjectName("panel"); self.dash_summary.setWordWrap(True); l.addWidget(self.dash_summary)
        self.recent=QTableWidget(0,5); self.recent.setHorizontalHeaderLabels(["Date","Type","Category","Amount","Account"]); self.setup_table(self.recent); l.addWidget(self.recent,1)
        return w

    def transactions_page(self):
        w,l=self.page_shell("Transactions","Record and manage every income and expense.")
        bar=QHBoxLayout(); add=QPushButton("+ Add transaction"); add.clicked.connect(self.add_transaction); bar.addWidget(add)
        self.tx_filter=QComboBox(); self.tx_filter.addItems(["All","Expense","Income"]); self.tx_filter.currentTextChanged.connect(self.load_transactions)
        bar.addWidget(QLabel("Filter:")); bar.addWidget(self.tx_filter); bar.addStretch()
        edit=QPushButton("Edit selected"); edit.setObjectName("secondary"); edit.clicked.connect(self.edit_transaction)
        delete=QPushButton("Delete selected"); delete.setObjectName("danger"); delete.clicked.connect(self.delete_transaction)
        bar.addWidget(edit); bar.addWidget(delete); l.addLayout(bar)
        self.tx_table=QTableWidget(0,7); self.tx_table.setHorizontalHeaderLabels(["ID","Date","Type","Category","Amount","Account","Note"]); self.setup_table(self.tx_table); self.tx_table.setColumnHidden(0,True); l.addWidget(self.tx_table,1)
        return w

    def loans_page(self):
        w,l=self.page_shell("Loans & EMI","Calculate monthly instalments and track your loan commitments.")
        bar=QHBoxLayout(); add=QPushButton("+ Add loan"); add.clicked.connect(self.add_loan); bar.addWidget(add); bar.addStretch()
        self.loan_table=QTableWidget(0,7); self.loan_table.setHorizontalHeaderLabels(["ID","Loan","Principal","Rate","Tenure","Monthly EMI","Start date"]); self.setup_table(self.loan_table); self.loan_table.setColumnHidden(0,True); l.addLayout(bar); l.addWidget(self.loan_table,1)
        self.loan_total=QLabel(); self.loan_total.setObjectName("panel"); l.addWidget(self.loan_total)
        return w

    def budgets_page(self):
        w,l=self.page_shell("Monthly Budgets","Set category limits and monitor this month's spending.")
        bar=QHBoxLayout(); self.bcat=QComboBox(); self.bcat.setEditable(True); self.bcat.addItems(CATEGORIES)
        self.bamount=QDoubleSpinBox(); self.bamount.setMaximum(99999999); self.bamount.setPrefix("₹ "); self.bamount.setDecimals(2)
        save=QPushButton("Save / Update budget"); save.clicked.connect(self.save_budget)
        bar.addWidget(QLabel("Category")); bar.addWidget(self.bcat); bar.addWidget(QLabel("Monthly limit")); bar.addWidget(self.bamount); bar.addWidget(save); l.addLayout(bar)
        self.budget_table=QTableWidget(0,4); self.budget_table.setHorizontalHeaderLabels(["Category","Budget","Spent","Remaining"]); self.setup_table(self.budget_table); l.addWidget(self.budget_table,1)
        return w

    def insights_page(self):
        w,l=self.page_shell("AI Insights","Offline, explainable insights based on your recorded financial history.")
        self.insight_cards=QVBoxLayout(); l.addLayout(self.insight_cards)
        self.insight_text=QTextEdit(); self.insight_text.setReadOnly(True); self.insight_text.setObjectName("insight"); l.addWidget(self.insight_text,1)
        refresh=QPushButton("Refresh AI analysis"); refresh.clicked.connect(self.load_insights); l.addWidget(refresh)
        return w

    def setup_table(self,t):
        t.setAlternatingRowColors(True); t.setSelectionBehavior(QTableWidget.SelectRows); t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch); t.verticalHeader().setVisible(False)

    def navigate(self,n):
        self.stack.setCurrentWidget(self.pages[n])
        if n=="AI Insights": self.load_insights()
    def clear_layout(self,layout):
        while layout.count():
            item=layout.takeAt(0)
            if item.widget(): item.widget().deleteLater()
            elif item.layout(): self.clear_layout(item.layout())

    def totals(self):
        with connect() as c:
            rows=c.execute("SELECT tx_type,SUM(amount) total FROM transactions WHERE substr(tx_date,1,7)=? GROUP BY tx_type",(month_key(),)).fetchall()
        vals={r["tx_type"]:r["total"] or 0 for r in rows}
        return vals.get("Income",0), vals.get("Expense",0)

    def refresh_all(self):
        self.load_dashboard(); self.load_transactions(); self.load_loans(); self.load_budgets(); self.load_insights()

    def load_dashboard(self):
        inc,exp=self.totals(); net=inc-exp
        self.clear_layout(self.kpis)
        for i,w in enumerate([card("MONTHLY INCOME",money(inc),"Current month"),card("MONTHLY EXPENSE",money(exp),"Current month"),card("NET CASH FLOW",money(net),"Income minus expenses"),card("SAVINGS RATE",f"{(net/inc*100 if inc else 0):.1f}%","Current month")]):
            self.kpis.addWidget(w,0,i)
        self.dash_summary.setText(f"Monthly overview: You have recorded {money(inc)} income and {money(exp)} expenses this month. " +
                                  ("Your cash flow is positive. Keep building your savings." if net>=0 else "Your expenses exceed income. Review discretionary categories."))
        with connect() as c: rows=c.execute("SELECT tx_date,tx_type,category,amount,account FROM transactions ORDER BY tx_date DESC,id DESC LIMIT 8").fetchall()
        self.recent.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,val in enumerate([r["tx_date"],r["tx_type"],r["category"],money(r["amount"]),r["account"]]):
                self.recent.setItem(i,j,QTableWidgetItem(str(val)))

    def load_transactions(self):
        if not hasattr(self,"tx_table"): return
        f=self.tx_filter.currentText() if hasattr(self,"tx_filter") else "All"
        with connect() as c:
            if f=="All": rows=c.execute("SELECT * FROM transactions ORDER BY tx_date DESC,id DESC").fetchall()
            else: rows=c.execute("SELECT * FROM transactions WHERE tx_type=? ORDER BY tx_date DESC,id DESC",(f,)).fetchall()
        self.tx_table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            vals=[r["id"],r["tx_date"],r["tx_type"],r["category"],money(r["amount"]),r["account"],r["note"]]
            for j,v in enumerate(vals): self.tx_table.setItem(i,j,QTableWidgetItem(str(v)))

    def selected_id(self,table):
        row=table.currentRow()
        if row<0: return None
        item=table.item(row,0)
        return int(item.text()) if item else None

    def add_transaction(self):
        d=TransactionDialog(self)
        if d.exec():
            data=d.data()
            if data[3]<=0: QMessageBox.warning(self,"Invalid amount","Amount must be greater than zero."); return
            with connect() as c: c.execute("INSERT INTO transactions(tx_date,tx_type,category,amount,account,note) VALUES(?,?,?,?,?,?)",data)
            self.refresh_all()

    def edit_transaction(self):
        rid=self.selected_id(self.tx_table)
        if rid is None: QMessageBox.information(self,"Select row","Please select a transaction."); return
        with connect() as c: row=c.execute("SELECT * FROM transactions WHERE id=?",(rid,)).fetchone()
        d=TransactionDialog(self,row)
        if d.exec():
            with connect() as c: c.execute("UPDATE transactions SET tx_date=?,tx_type=?,category=?,amount=?,account=?,note=? WHERE id=?",(*d.data(),rid))
            self.refresh_all()

    def delete_transaction(self):
        rid=self.selected_id(self.tx_table)
        if rid is None: QMessageBox.information(self,"Select row","Please select a transaction."); return
        if QMessageBox.question(self,"Confirm delete","Delete selected transaction?")==QMessageBox.Yes:
            with connect() as c: c.execute("DELETE FROM transactions WHERE id=?",(rid,))
            self.refresh_all()

    def add_loan(self):
        d=LoanDialog(self)
        if d.exec():
            data=d.data()
            if not data[0] or data[1]<=0: QMessageBox.warning(self,"Invalid loan","Enter a loan name and principal amount."); return
            with connect() as c: c.execute("INSERT INTO loans(name,principal,annual_rate,months,start_date,emi) VALUES(?,?,?,?,?,?)",data)
            self.load_loans(); self.load_insights()

    def load_loans(self):
        if not hasattr(self,"loan_table"): return
        with connect() as c: rows=c.execute("SELECT * FROM loans ORDER BY id DESC").fetchall()
        self.loan_table.setRowCount(len(rows)); total=0
        for i,r in enumerate(rows):
            total+=r["emi"]
            vals=[r["id"],r["name"],money(r["principal"]),f'{r["annual_rate"]:.2f}%',r["months"],money(r["emi"]),r["start_date"]]
            for j,v in enumerate(vals): self.loan_table.setItem(i,j,QTableWidgetItem(str(v)))
        self.loan_total.setText(f"Total monthly EMI commitment:  {money(total)}")

    def save_budget(self):
        cat=self.bcat.currentText().strip()
        if not cat or self.bamount.value()<=0: QMessageBox.warning(self,"Invalid budget","Enter a category and positive budget."); return
        with connect() as c:
            c.execute("INSERT INTO budgets(month,category,amount) VALUES(?,?,?) ON CONFLICT(month,category) DO UPDATE SET amount=excluded.amount",(month_key(),cat,self.bamount.value()))
        self.load_budgets()

    def load_budgets(self):
        if not hasattr(self,"budget_table"): return
        with connect() as c:
            rows=c.execute("""SELECT b.category,b.amount,COALESCE(SUM(t.amount),0) spent
              FROM budgets b LEFT JOIN transactions t ON t.category=b.category AND t.tx_type='Expense' AND substr(t.tx_date,1,7)=b.month
              WHERE b.month=? GROUP BY b.id ORDER BY b.category""",(month_key(),)).fetchall()
        self.budget_table.setRowCount(len(rows))
        for i,r in enumerate(rows):
            vals=[r["category"],money(r["amount"]),money(r["spent"]),money(r["amount"]-r["spent"])]
            for j,v in enumerate(vals): self.budget_table.setItem(i,j,QTableWidgetItem(str(v)))

    def load_insights(self):
        if not hasattr(self,"insight_text"): return
        with connect() as c:
            rows=c.execute("SELECT tx_type,category,amount,tx_date FROM transactions").fetchall()
            monthly=c.execute("SELECT substr(tx_date,1,7) m, SUM(CASE WHEN tx_type='Income' THEN amount ELSE 0 END) inc, SUM(CASE WHEN tx_type='Expense' THEN amount ELSE 0 END) exp FROM transactions GROUP BY m ORDER BY m").fetchall()
            loans=c.execute("SELECT SUM(emi) FROM loans").fetchone()[0] or 0
        income=sum(r["amount"] for r in rows if r["tx_type"]=="Income" and r["tx_date"].startswith(month_key()))
        expense=sum(r["amount"] for r in rows if r["tx_type"]=="Expense" and r["tx_date"].startswith(month_key()))
        net=income-expense
        bycat={}
        for r in rows:
            if r["tx_type"]=="Expense" and r["tx_date"].startswith(month_key()): bycat[r["category"]]=bycat.get(r["category"],0)+r["amount"]
        top=max(bycat,key=bycat.get) if bycat else "No expenses yet"
        avg_exp=sum(x["exp"] or 0 for x in monthly[-3:])/max(1,len(monthly[-3:]))
        projected=avg_exp if len(monthly)<2 else (expense + max(0, expense-(monthly[-2]["exp"] or 0)) * 0.5)
        score=100
        if income<=0: score-=35
        if net<0: score-=35
        if income and expense/income>0.8: score-=20
        if income and loans/income>0.4: score-=15
        score=max(0,min(100,score))
        savings=max(0,net*0.2)
        lines=[
            "AI FINANCIAL REVIEW (offline heuristic model)",
            "="*54,
            f"Financial health score: {score}/100",
            "Score is an educational indicator based on available entries, not a credit score.",
            "",
            f"Current-month income: {money(income)}",
            f"Current-month expenses: {money(expense)}",
            f"Current-month net cash flow: {money(net)}",
            f"Recorded monthly EMI commitments: {money(loans)}",
            f"Highest expense category this month: {top}",
            f"Estimated expense outlook: {money(projected)}",
            "",
            "RECOMMENDATIONS",
            "• " + ("Prioritise essential spending and reduce non-essential expenses." if net<0 else "Move a fixed amount to savings immediately after income arrives."),
            "• " + (f"Review spending in '{top}' and set a monthly category budget." if bycat else "Add transactions to unlock category-level insights."),
            "• " + (f"Your recorded EMI is about {loans/income*100:.1f}% of income; review affordability." if income and loans else "Add your active loans to analyse EMI burden."),
            f"• Suggested starting savings target: {money(savings)} (20% of positive monthly surplus).",
            "",
            "PREDICTION NOTE",
            "The estimate uses recent recorded months and simple trend heuristics. More complete history improves usefulness. It is not a guaranteed forecast."
        ]
        self.insight_text.setPlainText("\n".join(lines))

    def export_data(self):
        path,_=QFileDialog.getSaveFileName(self,"Export transactions","transactions.csv","CSV files (*.csv)")
        if path:
            with connect() as c: rows=c.execute("SELECT tx_date,tx_type,category,amount,account,note FROM transactions ORDER BY tx_date").fetchall()
            with open(path,"w",newline="",encoding="utf-8-sig") as f:
                writer=csv.writer(f); writer.writerow(["Date","Type","Category","Amount","Account","Note"])
                writer.writerows([tuple(r) for r in rows])
            QMessageBox.information(self,"Export complete",f"Transactions exported to:\n{path}")

    def apply_style(self):
        self.setStyleSheet("""
        QMainWindow,QWidget {background:#f3f6fb;color:#17263d;font-family:'Segoe UI';font-size:13px;}
        #sidebar {background:#17263d;}
        #brand {color:white;font-size:20px;font-weight:800;padding:22px 12px 4px;}
        #sideSub {color:#9fb1c9;font-size:10px;letter-spacing:1px;padding:0 16px 12px;}
        QPushButton#nav {background:transparent;color:#dce7f5;text-align:left;padding:12px 16px;border:0;border-radius:8px;font-weight:600;}
        QPushButton#nav:hover {background:#29415f;}
        QLabel#pageTitle {font-size:27px;font-weight:800;color:#17263d;}
        QLabel#muted {color:#718096;}
        QFrame#metric,QLabel#panel {background:white;border:1px solid #e2eaf3;border-radius:13px;padding:15px;}
        QLabel#metricTitle {color:#718096;font-size:11px;font-weight:700;}
        QLabel#metricValue {color:#173b70;font-size:23px;font-weight:800;padding:5px 0;}
        QPushButton {background:#ef852c;color:white;border:0;border-radius:8px;padding:10px 15px;font-weight:700;}
        QPushButton:hover {background:#d96f18;}
        QPushButton#secondary {background:#e6edf6;color:#203653;}
        QPushButton#danger {background:#b93838;}
        QTableWidget {background:white;alternate-background-color:#f7f9fc;border:1px solid #e2eaf3;border-radius:10px;gridline-color:#edf1f6;}
        QHeaderView::section {background:#eaf0f7;color:#203653;padding:10px;border:0;font-weight:700;}
        QLineEdit,QComboBox,QDoubleSpinBox,QSpinBox,QDateEdit,QTextEdit {background:white;border:1px solid #d8e1ec;border-radius:7px;padding:8px;selection-background-color:#2866a8;}
        QTextEdit#insight {font-family:Consolas;font-size:13px;line-height:1.4;}
        QStatusBar {background:#e9eff6;color:#607086;}
        """)

def main():
    init_db()
    app=QApplication(sys.argv)
    app.setFont(QFont("Segoe UI",10))
    win=FinanceApp(); win.show()
    sys.exit(app.exec())

if __name__=="__main__": main()
