# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Business and work. No tax rate, mileage rate or wage is filled in: those are the person's to look up."""

from .library import YES, template
from .make import Sheet, day, this_year


def _lines(s, row, rows, n=12):
    """The lines of an invoice, a quote or an order: what, how many, price, amount."""
    return s.table(row, [("Description", "text"), ("Quantity", "general"), ("Unit price", "money"), ("Amount", "money", '=IF(OR(B{r}="",C{r}=""),"",B{r}*C{r})')], rows, n=n)


def _paper(title, number, ours, theirs, dates, rows):
    """The top of a page that goes to somebody else: who from, who to, number and dates."""
    s = Sheet(title.capitalize(), [38, 20, 16, 16])
    s.title(title)
    del s.cells[(1, 0)]                 # no hint on a page a customer gets
    s.row("A3", ours, look="label")
    for r, text in zip((4, 5, 6), ("Your name or business", "Street and town", "Phone or email")):
        s.put(f"A{r}", text, ex=True)
    s.row("A8", theirs, look="label")
    for r, text in zip((9, 10), ("Customer's name", "Street and town")):
        s.put(f"A{r}", text, ex=True)
    for r, (label, value, look) in enumerate([(number, 1001, "general")] + dates, 3):
        s.put(f"C{r}", label, "label")
        s.put(f"D{r}", value, look, ex=look == "general")
    return s, _lines(s, 12, rows)


@template("Invoice", "business", "Lines with quantity and price, discount, tax, what was paid and what is due.", "bill customer client freelancer", 5)
def invoice():
    s, t = _paper("INVOICE", "Invoice number", "From", "To", [("Date", day(), "date"), ("Due", "=D4+30", "date")], [["Work done", 4, 65], ["Materials", 1, 48.5]])
    s.pairs("C26", [("Subtotal", f'=SUM({t["Amount"]})', "money calc"), ("Discount", 0, "percent"), ("Tax rate", 0, "percent1"), ("Tax", "=ROUND(D26*(1-D27)*D28,2)", "money calc"),
                    ("Total", "=ROUND(D26*(1-D27),2)+D29", "money total"), ("Already paid", 0, "money"), ("Total due", "=D30-D31", "money total")], ex=False)
    s.put("A26", "How to pay", "label")
    s.put("A27", "Bank transfer, check or cash", ex=True)
    s.put("A29", "Thank you!", ex=True)
    return [s]


@template("Quote or estimate", "business", "A price for a job, with the deposit and how long the offer stands.", "proposal bid contractor offer estimate")
def quote():
    s, t = _paper("ESTIMATE", "Estimate number", "From", "For", [("Date", day(), "date"), ("Good until", "=D4+30", "date")], [["Labor, hours", 16, 55], ["Paint and supplies", 1, 210]])
    s.pairs("C26", [("Subtotal", f'=SUM({t["Amount"]})', "money calc"), ("Tax rate", 0, "percent1"), ("Tax", "=ROUND(D26*D27,2)", "money calc"), ("Total", "=D26+D28", "money total"),
                    ("Deposit", 0.25, "percent"), ("Deposit to start", "=ROUND(D29*D30,2)", "money calc"), ("When it's done", "=D29-D31", "money calc")], ex=False)
    s.put("A26", "What is not included", "label")
    s.put("A27", "Repairs found after work starts", ex=True)
    s.put("A30", "Accepted by, date", "label")
    s.put("A32", "______________________________")
    return [s]


@template("Purchase order", "business", "What you order from a supplier, with shipping and tax.", "supplier buy order vendor")
def purchase():
    s, t = _paper("ORDER", "Order number", "Ordered by", "Supplier", [("Date", day(), "date"), ("Needed by", "=D4+14", "date")], [["Boxes, large", 50, 1.15], ["Packing tape", 12, 2.4]])
    s.put("A9", "Supplier's name", ex=True)
    s.pairs("C26", [("Subtotal", f'=SUM({t["Amount"]})', "money calc"), ("Shipping", 0, "money"), ("Tax rate", 0, "percent1"), ("Tax", "=ROUND(D26*D28,2)", "money calc"), ("Total", "=D26+D27+D29", "money total")], ex=False)
    s.put("A26", "Deliver to", "label")
    s.put("A27", "Where it should go", ex=True)
    return [s]


@template("Expense report", "business", "What you spent for work, by kind, with mileage, the advance, and what you're owed back.", "reimbursement travel work receipts employee", 3)
def expense_report():
    kinds = ["Travel", "Hotel", "Meals", "Ground transport", "Parking and tolls", "Supplies", "Phone and internet", "Training", "Entertainment", "Other"]
    s = Sheet("Expense report", [13, 30, 19, 17, 13, 11, 4, 22, 14], wide=True, freeze=(10, 0))
    s.title("Expense report", "Pick the kind and how it was paid; the totals follow.")
    for r, (a, b, c, d) in enumerate([("Name", "Your name", "From", day(-6)), ("Department", "Sales", "To", day(-2)), ("Reason", "Customer visit", "Approved by", None)], 4):
        s.put(f"A{r}", a, "label")
        s.put(f"B{r}", b, ex=True)
        s.put(f"C{r}", c, "label")
        s.put(f"D{r}", d, "date" if r < 6 else "", ex=True)
    t = s.table(10, [("Date", "date"), ("What for", "text"), ("Kind", "text", kinds), ("Paid with", "text", ["My own money", "Company card"]), ("Amount", "money"), ("Receipt", "text", YES)],
                [[day(-6), "Train to the customer", "Travel", "Company card", 118, "Yes"], [day(-6), "Hotel, two nights", "Hotel", "Company card", 264, "Yes"], [day(-5), "Dinner", "Meals", "My own money", 31.4, "Yes"],
                 [day(-4), "Taxi", "Ground transport", "My own money", 18, "No"]], n=100)
    s.pairs("A8", [("Total", f'=SUM({t["Amount"]})+I26', "money total")])
    s.put("C8", "You are owed", "text total")
    s.put("D8", "=I30", "money total")
    k = s.table(10, [("By kind", "text"), ("Amount", "money", f'=SUMIF({t["Kind"]},H{{r}},{t["Amount"]})')], [[x] for x in kinds], keep=1, start="H", total="Total by kind")
    assert k.last == 20
    s.put("H23", "Driving your own car", "section")
    s.put("I23", "", "section")
    s.pairs("H24", [("Miles", 42, "number")])
    s.pairs("H25", [("Your company's rate a mile", 0, "general"), ("Mileage", "=ROUND(I24*I25,2)", "money calc")], ex=False)
    s.pairs("H28", [("Paid by you, with mileage", f'=SUMIF({t["Paid with"]},"My own money",{t["Amount"]})+I26', "money calc"), ("Advance you were given", 0, "money"), ("You are owed", "=I28-I29", "money total")], ex=False)
    s.pairs("H32", [("Without a receipt", f'=COUNTA({t["What for"]})-COUNTIF({t["Receipt"]},"Yes")', "int calc")])
    s.widths[7] = 28
    s.rule("F11:F110", '=AND($B11<>"",$F11<>"Yes")', "soon")
    return [s]


@template("Business books", "business", "Income and expenses for the year on two lists; profit and loss by month fills itself in.", "bookkeeping accounting ledger profit loss small business self employed freelancer taxes", 4)
def business_books():
    s = Sheet("Summary", [30] + [11.5] * 12 + [13.5], wide=True, freeze=(5, 1))
    s.title("Business books", "Write on the Income and Expenses sheets; this page adds them up. The kinds of expense below are yours to rename.")
    s.put("A3", "Year", "label")
    s.put("B3", day().year, "general")
    cols = [chr(66 + i) for i in range(12)]
    s.put("A5", "Profit and loss", "text head")
    for i, c in enumerate(cols):
        s.put(f"{c}5", f"=DATE($B$3,{i + 1},1)", "month head")
    s.put("N5", "Year", "num head")
    s.head_row = 5
    n = 1000
    kinds = ["Goods and materials", "Advertising", "Car and travel", "Contractors", "Equipment", "Fees and bank charges", "Insurance", "Meals", "Office supplies", "Phone and internet", "Professional services", "Rent", "Repairs",
             "Software and subscriptions", "Taxes and licenses", "Utilities", "Wages", "Other"]
    first, last = 9, 8 + len(kinds)
    when = ',{s}!$A$6:$A${e},">="&{c}$5,{s}!$A$6:$A${e},"<"&EDATE({c}$5,1))'
    for c in cols:
        s.put(f"{c}6", f"=SUMIFS(Income!$E$6:$E${n + 5}" + when.format(s="Income", c=c, e=n + 5), "money total")
        for r in range(first, last + 1):
            s.put(f"{c}{r}", f"=SUMIFS(Expenses!$F$6:$F${n + 5},Expenses!$C$6:$C${n + 5},$A{r}" + when.format(s="Expenses", c=c, e=n + 5), "money")
        s.put(f"{c}{last + 1}", f"=SUM({c}{first}:{c}{last})", "money total")
        s.put(f"{c}{last + 3}", f"={c}6-{c}{last + 1}", "money total")
    s.put("A6", "Income", "text total")
    s.put("A8", "Expenses", "section")
    for c in cols + ["N"]:
        s.put(f"{c}8", "", "section")
    for i, k in enumerate(kinds):
        s.put(f"A{first + i}", k)
    s.put(f"A{last + 1}", "Total expenses", "text total")
    s.put(f"A{last + 3}", "Profit", "text total")
    for r in [6, *range(first, last + 2), last + 3]:
        s.put(f"N{r}", f"=SUM(B{r}:M{r})", "money" if first <= r <= last else "money total")
    b = last + 5
    s.pairs(f"A{b}", [("Share to set aside for tax", 0, "percent")], ex=False)
    s.pairs(f"A{b + 1}", [("Set aside for tax", f"=MAX(0,ROUND(N{last + 3}*B{b},2))", "money calc"), ("Customers still owe you", f'=SUMIF(Income!$F$6:$F${n + 5},"No",Income!$E$6:$E${n + 5})', "money calc"),
                          ("Expenses not counted above", f"=ROUND(SUM(Expenses!$F$6:$F${n + 5})-N{last + 1},2)", "money calc"), ("Income not counted above", f"=ROUND(SUM(Income!$E$6:$E${n + 5})-N6,2)", "money calc")])
    s.put(f"A{b + 6}", "Not counted above: the date is missing or in another year, or the kind isn't on the list. Ask whoever does your taxes which share to set aside.", "hint")
    s.rule(f"B{last + 3}:N{last + 3}", f"=B{last + 3}<0", "late")
    s.rule(f"B{b + 3}:B{b + 4}", f"=B{b + 3}<>0", "late")
    i = Sheet("Income", [13, 26, 32, 14, 14, 12], freeze=(5, 0))
    i.title("Income", "One line for each payment or invoice.")
    i.table(5, [("Date", "date"), ("Customer", "text"), ("What for", "text"), ("Invoice no.", "code"), ("Amount", "money"), ("Paid", "text", YES)],
            [[this_year(20), "Green Street Bakery", "Website update", "1001", 450, "Yes"], [this_year(6), "Oak Hill School", "Computer repair", "1002", 180, "No"]], n=n)
    i.put("D3", "Total", "label")
    i.put("E3", f"=SUM(E6:E{n + 5})", "money total")
    i.rule(f"A6:F{n + 5}", '=$F6="No"', "soon")
    e = Sheet("Expenses", [13, 26, 26, 30, 16, 14, 10], wide=True, freeze=(5, 0))
    e.title("Expenses", "One line for each thing you paid for. The kinds come from the Summary sheet.")
    e.table(5, [("Date", "date"), ("Paid to", "text"), ("Kind", "text", f"Summary!$A${first}:$A${last}"), ("What for", "text"), ("Paid with", "text", ["Bank", "Card", "Cash", "Check"]), ("Amount", "money"), ("Receipt", "text", YES)],
            [[this_year(18), "Parts store", "Goods and materials", "Hard drive", "Card", 89.9, "Yes"], [this_year(10), "Phone company", "Phone and internet", "Work phone", "Bank", 45, "Yes"], [this_year(4), "Print shop", "Advertising", "Flyers", "Card", 62, "No"]], n=n)
    e.put("E3", "Total", "label")
    e.put("F3", f"=SUM(F6:F{n + 5})", "money total")
    return [s, i, e]


@template("Time sheet", "business", "Start, end and break for each day; hours, overtime and pay work themselves out.", "hours worked payroll clock in out work week", 12)
def time_sheet():
    s = Sheet("Time sheet", [14, 13, 12, 12, 15, 11, 28], freeze=(8, 0))
    s.title("Time sheet", "Night shifts past midnight work too.")
    s.pairs("A4", [("Name", "Your name", "text"), ("Week from", day(-day().weekday()), "date")])
    s.pairs("D4", [("Pay an hour", 20, "money"), ("Overtime after, hours", 40, "general"), ("Overtime pays", 1.5, "general")], ex=False)
    s.widths[3] = 22
    t = s.table(8, [("Date", "date"), ("Day", "text", '=IF(A{r}="","",TEXT(A{r},"dddd"))'), ("Start", "time"), ("End", "time"), ("Break, minutes", "int"),
                    ("Hours", "number", '=IF(OR(C{r}="",D{r}=""),"",MOD(D{r}-C{r},1)*24-E{r}/60)'), ("What I did", "text")],
                [[None, None, (8, 30), (17, 0), 30], [None, None, (8, 30), (17, 15), 30], [None, None, (9, 0), (17, 0), 30], [None, None, (8, 30), (18, 0), 45], [None, None, (8, 30), (16, 30), 30], [None], [None]], n=7)
    for r in range(9, 16):
        s.put(f"A{r}", f'=IF($B$5="","",$B$5+{r - 9})', "date")
    s.pairs("E17", [("Hours in all", f'=SUM({t["Hours"]})', "number total"), ("Normal hours", "=MIN(F17,E5)", "number calc"), ("Overtime hours", "=MAX(0,F17-E5)", "number calc"), ("Pay before tax", "=ROUND(F18*E4+F19*E4*E6,2)", "money total")])
    s.put("A22", "Overtime here is counted by the week. Some places also count it by the day: check your own rules.", "hint")
    return [s]


@template("Mileage log", "business", "Trips with odometer readings; miles and the amount add themselves up.", "car miles driving tax deduction travel")
def mileage():
    s = Sheet("Mileage", [13, 20, 22, 24, 12, 12, 11, 12], wide=True, freeze=(8, 0))
    s.title("Mileage log", "Type your own rate per mile in B4.")
    t = s.table(8, [("Date", "date"), ("From", "text"), ("To", "text"), ("Reason", "text"), ("Start", "int"), ("End", "int"), ("Miles", "int", '=IF(OR(E{r}="",F{r}=""),"",F{r}-E{r})'), ("Kind", "text", ["Work", "Medical", "Charity", "Private"])],
                [[day(-3), "Home", "Customer's office", "Meeting", 41250, 41282, None, "Work"], [day(-1), "Home", "Food bank", "Volunteer shift", 41301, 41313, None, "Charity"]], n=400)
    s.pairs("A4", [("Work rate", 0, "general")], ex=False)
    s.pairs("A5", [("Work miles", f'=SUMIF({t["Kind"]},"Work",{t["Miles"]})', "int calc"), ("Amount", "=ROUND(B4*B5,2)", "money total")])
    s.pairs("D4", [("All miles", f'=SUM({t["Miles"]})', "int total"), ("Medical miles", f'=SUMIF({t["Kind"]},"Medical",{t["Miles"]})', "int calc"), ("Charity miles", f'=SUMIF({t["Kind"]},"Charity",{t["Miles"]})', "int calc")])
    s.rule("G9:G408", '=AND($G9<>"",$G9<0)', "late")
    return [s]


@template("Stock list", "business", "What you have, what it's worth, and what to order again.", "inventory warehouse products store reorder")
def stock():
    s = Sheet("Stock", [26, 13, 20, 11, 11, 12, 12, 14, 14, 12], wide=True, freeze=(8, 1))
    s.title("Stock list", "An item turns red when it reaches its order-again number.")
    t = s.table(8, [("Item", "text"), ("Code", "code"), ("Supplier", "text"), ("In stock", "int"), ("Order again at", "int"), ("You pay", "money"), ("You ask", "money"), ("Worth", "money", '=IF(OR(D{r}="",F{r}=""),"",D{r}*F{r})'),
                    ("Profit on each", "percent", '=IF(OR(G{r}="",G{r}=0,F{r}=""),"",(G{r}-F{r})/G{r})'), ("Status", "text", '=IF(OR(A{r}="",D{r}=""),"",IF(D{r}<=0,"Out",IF(D{r}<=E{r},"Order","Fine")))')],
                [["Candle, small", "C-001", "Wax and Wick", 42, 20, 2.1, 6], ["Candle, large", "C-002", "Wax and Wick", 8, 10, 4.4, 12], ["Gift box", "B-010", "Box Supply", 0, 25, 0.8, 2.5]], n=300)
    s.pairs("A4", [("Worth in all", f'=SUM({t["Worth"]})', "money total"), ("To order", f'=COUNTIF({t["Status"]},"Order")+COUNTIF({t["Status"]},"Out")', "int calc")])
    s.rule("A9:J308", '=OR($J9="Order",$J9="Out")', "late")
    return [s]


@template("Sales log", "business", "Every sale with its cost and profit, and totals for each product and month.", "sell orders revenue products craft fair etsy")
def sales():
    s = Sheet("Sales", [13, 22, 22, 11, 12, 12, 13, 13], wide=True, freeze=(5, 0))
    s.title("Sales log", "Put your products on the Products sheet first; prices are filled in from there.")
    n = 600
    find = 'IFERROR(INDEX(Products!${c}$6:${c}$105,MATCH($C{{r}},Products!$A$6:$A$105,0)),"")'
    s.table(5, [("Date", "date"), ("Customer", "text"), ("Product", "text", "Products!$A$6:$A$105"), ("How many", "int"), ("Price", "money", '=IF(C{r}="","",' + find.format(c="B").replace("{{", "{").replace("}}", "}") + ")"),
                ("Cost", "money", '=IF(C{r}="","",' + find.format(c="C").replace("{{", "{").replace("}}", "}") + ")"), ("Sale", "money", '=IF(OR(D{r}="",E{r}=""),"",D{r}*E{r})'), ("Profit", "money", '=IF(OR(G{r}="",F{r}=""),"",G{r}-D{r}*F{r})')],
            [[this_year(9), "Market stall", "Candle, small", 14], [this_year(4), "Anna B.", "Candle, large", 2], [this_year(1), "Gift shop", "Candle, small", 30]], n=n)
    s.put("F3", "Total", "label")
    s.put("G3", f"=SUM(G6:G{n + 5})", "money total")
    s.put("H3", f"=SUM(H6:H{n + 5})", "money total")
    p = Sheet("Products", [26, 13, 13, 13, 14, 14], freeze=(5, 0))
    p.title("Products", "You can type over a price on the Sales sheet for a one-time deal.")
    p.table(5, [("Product", "text"), ("Price", "money"), ("Cost to you", "money"), ("Sold", "int", f'=IF(A{{r}}="","",SUMIF(Sales!$C$6:$C${n + 5},A{{r}},Sales!$D$6:$D${n + 5}))'),
                ("Sales", "money", f'=IF(A{{r}}="","",SUMIF(Sales!$C$6:$C${n + 5},A{{r}},Sales!$G$6:$G${n + 5}))'), ("Profit", "money", f'=IF(A{{r}}="","",SUMIF(Sales!$C$6:$C${n + 5},A{{r}},Sales!$H$6:$H${n + 5}))')],
            [["Candle, small", 6, 2.1], ["Candle, large", 12, 4.4]], n=100)
    m = Sheet("Months", [14, 14, 14])
    m.title("By month", "")
    m.pairs("A4", [("Year", day().year, "general")], ex=False)
    m.table(6, [("Month", "month", "=DATE($B$4,ROW()-6,1)"), ("Sales", "money", f'=SUMIFS(Sales!$G$6:$G${n + 5},Sales!$A$6:$A${n + 5},">="&A{{r}},Sales!$A$6:$A${n + 5},"<"&EDATE(A{{r}},1))'),
                ("Profit", "money", f'=SUMIFS(Sales!$H$6:$H${n + 5},Sales!$A$6:$A${n + 5},">="&A{{r}},Sales!$A$6:$A${n + 5},"<"&EDATE(A{{r}},1))')], [], n=12)
    m.put("A19", "Year", "text total")
    for c in "BC":
        m.put(f"{c}19", f"=SUM({c}7:{c}18)", "money total")
    return [s, p, m]


@template("Customer list", "business", "Who they are, how to reach them, and who to call next.", "contacts crm clients leads follow up")
def customers():
    s = Sheet("Customers", [24, 24, 17, 28, 15, 14, 14, 13, 30], wide=True, freeze=(6, 1))
    s.title("Customer list", "")
    s.table(6, [("Name", "text"), ("Company", "text"), ("Phone", "code"), ("Email", "text"), ("Stage", "text", ["New", "Talking", "Quoted", "Customer", "Past customer", "Not now"]), ("Last contact", "date"), ("Contact again", "date"),
                ("Status", "text", '=IF(G{r}="","",IF(G{r}<TODAY(),"Overdue",IF(G{r}-TODAY()<=7,"This week","Later")))'), ("Notes", "text")],
            [["Anna Example", "Green Street Bakery", "555-0101", "anna@example.com", "Customer", day(-20), day(3), None, "Likes a call in the morning"], ["Ben Example", "Oak Hill School", "555-0102", "ben@example.com", "Quoted", day(-12), day(-2)]], n=300)
    s.pairs("A4", [("To contact now", '=COUNTIF($H$7:$H$306,"Overdue")+COUNTIF($H$7:$H$306,"This week")', "int total")])
    s.rule("A7:I306", '=$H7="Overdue"', "late")
    s.rule("A7:I306", '=$H7="This week"', "soon")
    return [s]


@template("Price and profit calculator", "business", "What to charge, what you keep, and how many you must sell to break even.", "pricing margin markup break even cost")
def pricing():
    s = Sheet("Price", [34, 14, 4, 34, 14])
    s.title("Price and profit calculator", "")
    s.table(4, [("What one costs you", "text"), ("Amount", "money")], [["Materials", 2.1], ["Packaging", 0.35], ["Your time", 1.5], ["Shipping", 0], ["Other", 0]], n=8, keep=1, total="One costs")
    s.pairs("A15", [("Profit you want, share of the price", 0.4, "percent"), ("Fees, share of the price", 0.05, "percent1")], ex=False)
    s.pairs("A17", [("Price to ask", '=IF(B15+B16>=1,"Too high",B13/(1-B15-B16))', "money total")])
    s.pairs("D4", [("Or type a price", 6, "money")], ex=False)
    s.pairs("D5", [("Fees on it", "=E4*B16", "money calc"), ("You keep on each", "=E4-E5-B13", "money total"), ("Share of the price", "=IF(E4=0,0,E6/E4)", "percent1 calc")])
    s.pairs("D9", [("Costs each month, sales or not", 300, "money")], ex=False)
    s.pairs("D10", [("Sell this many to break even", '=IF(E6<=0,"Never",ROUNDUP(E9/E6,0))', "int total"), ("That is sales of", '=IF(ISNUMBER(E10),E10*E4,"")', "money calc")])
    s.pairs("D13", [("If you sell", 150, "int")], ex=False)
    s.pairs("D14", [("Profit for the month", "=E13*E6-E9", "money total")])
    s.rule("E6:E14", "=AND(OR(ROW()=6,ROW()=14),$E6<0)", "late")
    return [s]


@template("Cash flow forecast", "business", "Twelve months ahead, to see whether there will be enough in the bank.", "cashflow projection plan startup")
def cash_flow():
    s = Sheet("Cash flow", [28] + [11.5] * 12 + [13], wide=True, freeze=(5, 1))
    s.title("Cash flow forecast", "Put money in the month it really arrives or leaves.")
    s.pairs("A3", [("First month", day().replace(day=1), "date")], ex=False)
    cols = [chr(66 + i) for i in range(12)]
    s.put("A5", "Month", "text head")
    for i, c in enumerate(cols):
        s.put(f"{c}5", f"=EDATE($B$3,{i})", "month head")
    s.put("N5", "All", "num head")
    s.head_row = 5
    s.put("A6", "In the bank at the start", "label")
    s.put("B6", 4000, "money", ex=True)

    def block(top, label, names, amounts, total):
        s.put(f"A{top}", label, "section")
        for c in cols + ["N"]:
            s.put(f"{c}{top}", "", "section")
        last = top + len(names)
        for r, (name, amount) in enumerate(zip(names, amounts), top + 1):
            s.put(f"A{r}", name)
            for c in cols:
                s.put(f"{c}{r}", amount, "money", ex=True)
            s.put(f"N{r}", f"=SUM(B{r}:M{r})", "money")
        s.put(f"A{last + 1}", total, "text total")
        for c in cols + ["N"]:
            s.put(f"{c}{last + 1}", f"=SUM({c}{top + 1}:{c}{last})", "money total")
        return last + 1
    got = block(7, "Money in", ["Sales", "Money owed to you", "Loans or your own money", "Other"], [2600, 0, 0, 0], "Total in")
    out = block(got + 1, "Money out", ["Goods and materials", "Wages", "Rent", "Utilities and phone", "Insurance", "Advertising", "Equipment", "Loan payments", "Taxes", "Paid to yourself", "Other"],
                [700, 0, 650, 120, 80, 60, 0, 150, 0, 900, 40], "Total out")
    s.put(f"A{out + 2}", "In the bank at the end", "text total")
    for i, c in enumerate(cols):
        if i:
            s.put(f"{c}6", f"={cols[i - 1]}{out + 2}", "money")
        s.put(f"{c}{out + 2}", f"={c}6+{c}{got}-{c}{out}", "money total")
    s.pairs(f"A{out + 4}", [("Lowest it gets", f"=MIN(B{out + 2}:M{out + 2})", "money total")])
    s.rule(f"B{out + 2}:M{out + 2}", f"=B{out + 2}<0", "late")
    s.rule(f"B{out + 4}", f"=B{out + 4}<0", "late")
    return [s]


@template("Job costs", "business", "What a job was quoted at, what it really cost, and what you made.", "contractor project budget construction renovation profit")
def job_costs():
    s = Sheet("Job", [30, 19, 14, 14, 14, 26], freeze=(11, 0))
    s.title("Job costs", "")
    t = s.table(11, [("Cost", "text"), ("Kind", "text", ["Labor", "Materials", "Equipment", "Subcontractor", "Permits", "Travel", "Other"]), ("Planned", "money"), ("Actual", "money"), ("Difference", "money", '=IF(AND(C{r}="",D{r}=""),"",C{r}-D{r})'), ("Notes", "text")],
                [["Two people, three days", "Labor", 1200, 1350], ["Lumber", "Materials", 640, 615], ["Dumpster", "Equipment", 280, 280]], n=80)
    s.pairs("A4", [("Job", "Deck for the Millers", "text"), ("Price to the customer", 3200, "money"), ("Planned cost", f'=SUM({t["Planned"]})', "money calc"), ("Actual cost", f'=SUM({t["Actual"]})', "money total"),
                   ("Profit so far", "=B5-B7", "money total"), ("Share of the price", "=IF(B5=0,0,B8/B5)", "percent1 calc")])
    s.rule("C12:E91", '=AND($D12<>"",$D12>$C12)', "late")
    s.rule("B8:B9", "=$B$8<0", "late")
    return [s]


@template("Staff schedule", "business", "Hours for each person and day, the week's hours, and what it costs.", "employees shifts rota roster team")
def staff():
    days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    s = Sheet("Schedule", [22, 12] + [12] * 7 + [11, 13], wide=True, freeze=(5, 1))
    s.title("Staff schedule", "Type the hours each person works. Red means over the limit in B3.")
    s.pairs("A3", [("Most hours a week", 40, "int")], ex=False)
    s.table(5, [("Name", "text"), ("Pay an hour", "money")] + [(d, "general") for d in days] + [("Hours", "number", '=IF(A{r}="","",SUM(C{r}:I{r}))'), ("Cost", "money", '=IF(A{r}="","",B{r}*J{r})')],
            [["Kim", 18, 8, 8, None, 8, 8], ["Lee", 16.5, None, 6, 8, 8, None, 8], ["Pat", 16.5, 6, None, 6, None, 8, 8, 6]], n=25)
    s.put("A31", "Hours in all", "text total")
    s.put("A32", "People working", "text total")
    s.put("B31", None, "text total")
    s.put("B32", None, "text total")
    for c in "CDEFGHI":
        s.put(f"{c}31", f"=SUM({c}6:{c}30)", "number total")
        s.put(f"{c}32", f"=COUNT({c}6:{c}30)", "int total")
    s.put("J31", "=SUM(J6:J30)", "number total")
    s.put("K31", "=SUM(K6:K30)", "money total")
    s.rule("J6:J30", '=AND($J6<>"",$J6>$B$3)', "late")
    return [s]
