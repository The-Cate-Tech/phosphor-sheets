# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Home and money. All original to Sheets; the numbers are examples to type over."""

from .library import YES, template
from .make import Sheet, day

SPENDING = ["Housing", "Utilities", "Groceries", "Eating out", "Transport", "Insurance", "Health", "Children", "Clothes", "Debt", "Savings", "Fun", "Gifts and giving", "Other"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@template("Monthly budget", "money", "Income, planned and actual spending, and what is left over.", "household personal spending plan money", 1)
def monthly_budget():
    s = Sheet("Budget", [26, 13, 13, 13, 11])
    s.title("Monthly budget", "Type what you planned and what you spent.")
    s.put("A3", "Income", "label")
    s.pairs("A4", [("Pay", 3200, "money"), ("Other income", 0, "money"), ("Total income", "=SUM(B4:B5)", "money total")])
    for r in (4, 5):
        s.put(f"A{r}", "Pay" if r == 4 else "Other income")
    rows = [["Rent or mortgage", 1200, 1200], ["Electricity, water, heat", 180, 195], ["Groceries", 450, 480], ["Car and transport", 160, 140], ["Phone and internet", 110, 110],
            ["Insurance", 140, 140], ["Medical", 60, 35], ["Fun", 100, 120], ["Savings", 300, 300], ["Everything else", 50, 65]]
    s.table(8, [("Expense", "text"), ("Planned", "money"), ("Actual", "money"), ("Difference", "money", "=B{r}-C{r}"), ("Used", "percent", '=IF(B{r}=0,"",C{r}/B{r})')], rows, keep=1, total="Total")
    s.put("E19", '=IF(B19=0,"",C19/B19)', "percent total")
    s.pairs("A21", [("Left over this month", "=B6-C19", "money total")])
    s.rule("C9:E18", "=$C9>$B9", "late")
    return [s]


@template("Family budget", "money", "Everyone's income, shared and personal spending, and what each person costs.", "household couple parents kids children joint shared", 2)
def family_budget():
    s = Sheet("Family", [25, 17, 15, 13, 13, 13, 3, 16, 14, 14], wide=True)
    s.title("Family budget", "List the family on the right first, then the month's spending on the left.")
    people = s.table(5, [("Family member", "text"), ("Money in", "money"), ("Spent on them", "money", '=IF(H{r}="","",SUMIF($C$11:$C$60,H{r},$E$11:$E$60))')],
                     [["Everyone"], ["Parent 1", 3100], ["Parent 2", 2400], ["Child 1", None], ["Child 2", None]], n=8, start="H", total="Total")
    s.head_row = 0
    s.pairs("A4", [("Money in", f"=I{people.last + 1}", "money total"), ("Money out", "=SUM($E$11:$E$60)", "money total"), ("Left over", "=B4-B5", "money total"),
                   ("Planned, all of it", "=SUM($D$11:$D$60)", "money calc")])
    rows = [["Rent or mortgage", "Housing", "Everyone", 1650, 1650], ["Power and water", "Utilities", "Everyone", 240, 262], ["Internet and phones", "Utilities", "Everyone", 190, 190],
            ["Groceries", "Groceries", "Everyone", 850, 905], ["Gas and car", "Transport", "Parent 1", 260, 240], ["Commuter pass", "Transport", "Parent 2", 90, 90],
            ["Health insurance", "Insurance", "Everyone", 420, 420], ["Child care", "Children", "Child 2", 600, 600], ["School lunches", "Children", "Child 1", 70, 64],
            ["Sports club", "Children", "Child 1", 45, 45], ["Clothes", "Clothes", "Child 2", 60, 81], ["Eating out", "Eating out", "Everyone", 120, 155], ["Savings", "Savings", "Everyone", 400, 400]]
    t = s.table(10, [("Expense", "text"), ("Kind", "text", SPENDING), ("For", "text", f"$H${people.first}:$H${people.last}"), ("Planned", "money"), ("Actual", "money"),
                     ("Difference", "money", '=IF(AND(D{r}="",E{r}=""),"",D{r}-E{r})')], rows, n=50)
    s.head_row, s.freeze = 10, (10, 0)
    kinds = s.table(17, [("Kind", "text"), ("Actual", "money", f'=SUMIF({t["Kind"]},H{{r}},{t["Actual"]})')], [[k] for k in SPENDING], keep=1, start="H", total="Total")
    s.put(f"I{kinds.last + 3}", f"=B5-I{kinds.last + 1}", "money")
    s.put(f"H{kinds.last + 3}", "Without a kind")
    s.rule("D11:F60", '=AND($E11<>"",$E11>$D11)', "late")
    return [s]


@template("Budget for the whole year", "money", "Twelve months side by side: income, spending, and the balance carried forward.", "annual yearly budget 12 months", 9)
def year_budget():
    s = Sheet("Year", [32] + [11] * 12 + [13, 12], wide=True, freeze=(4, 1))
    s.title("Budget for the whole year", "Fill in a month at a time.")
    s.put("A3", "In the bank when the year starts", "label")
    s.put("B3", 1500, "money", ex=True)
    cols = [chr(66 + i) for i in range(12)]
    s.row("A4", "Money in", look="text head")
    for c, m in zip(cols, MONTHS):
        s.put(f"{c}4", m, "num head")
    s.row("N4", "Year", "Average", look="num head")
    s.head_row = 4

    def block(first, names, amounts, label):
        last = first + len(names) - 1
        for i, (name, amount) in enumerate(zip(names, amounts)):
            r = first + i
            s.put(f"A{r}", name)
            for k, c in enumerate(cols):
                s.put(f"{c}{r}", amount if k < 3 else None, "money", ex=True)
            s.put(f"N{r}", f"=SUM(B{r}:M{r})", "money")
            s.put(f"O{r}", f'=IF(COUNT(B{r}:M{r})=0,0,AVERAGE(B{r}:M{r}))', "money")
        s.put(f"A{last + 1}", label, "text total")
        for c in cols + ["N"]:
            s.put(f"{c}{last + 1}", f"=SUM({c}{first}:{c}{last})", "money total")
        s.put(f"O{last + 1}", f"=SUM(O{first}:O{last})", "money total")
        return last + 1
    got = block(5, ["Pay", "Second pay", "Side work", "Other"], [3200, 0, 250, 0], "Total in")
    s.put(f"A{got + 2}", "Money out", "text head")
    for c in cols + ["N", "O"]:
        s.put(f"{c}{got + 2}", "", "num head")
    names = ["Rent or mortgage", "Utilities", "Groceries", "Transport", "Phone and internet", "Insurance", "Health", "Children", "Clothes", "Eating out and fun", "Gifts and holidays", "Debt payments", "Savings", "Other"]
    out = block(got + 3, names, [1200, 185, 460, 150, 110, 140, 45, 0, 40, 130, 50, 120, 300, 60], "Total out")
    s.put(f"A{out + 2}", "Left over this month", "text total")
    s.put(f"A{out + 3}", "In the bank at the end", "text total")
    for i, c in enumerate(cols):
        s.put(f"{c}{out + 2}", f"={c}{got}-{c}{out}", "money total")
        s.put(f"{c}{out + 3}", f"={'$B$3' if i == 0 else cols[i - 1] + str(out + 3)}+{c}{out + 2}", "money total")
    s.put(f"N{out + 2}", f"=N{got}-N{out}", "money total")
    s.rule(f"B{out + 2}:N{out + 3}", f"=B{out + 2}<0", "late")
    return [s]


@template("Bill tracker", "money", "What is due, when, and what is late. Mark a bill Yes when it's paid.", "bills due dates payments utilities reminder", 6)
def bill_tracker():
    s = Sheet("Bills", [24, 15, 12, 13, 18, 9, 13, 24], wide=True, freeze=(8, 0))
    s.title("Bill tracker", "Pick Yes under Paid when a bill is done.")
    t = s.table(8, [("Bill", "text"), ("Kind", "text", SPENDING), ("Amount", "money"), ("Due", "date"), ("How it's paid", "text", ["Automatic", "Online", "Check", "Cash", "Card"]), ("Paid", "text", YES),
                    ("Status", "text", '=IF(A{r}="","",IF(F{r}="Yes","Paid",IF(D{r}="","No date",IF(D{r}<TODAY(),"Late",IF(D{r}-TODAY()<=7,"Due soon","Coming up")))))'), ("Notes", "text")],
                [["Rent", "Housing", 1200, day(-3), "Check", "Yes"], ["Electric", "Utilities", 96.4, day(-1), "Online", "No"], ["Phone", "Utilities", 60, day(4), "Automatic", "No"],
                 ["Car insurance", "Insurance", 138, day(12), "Automatic", "No"], ["Credit card", "Debt", 120, day(19), "Online", "No", None, "More than the minimum"]], n=60)
    s.pairs("A4", [("Still to pay", f'=SUM({t["Amount"]})-SUMIF({t["Paid"]},"Yes",{t["Amount"]})', "money total"), ("Already paid", f'=SUMIF({t["Paid"]},"Yes",{t["Amount"]})', "money calc"),
                   ("Late now", f'=COUNTIF({t["Status"]},"Late")', "int calc")])
    s.rule("A9:H68", '=$G9="Late"', "late")
    s.rule("A9:H68", '=$G9="Due soon"', "soon")
    s.rule("A9:H68", '=$G9="Paid"', "done")
    return [s]


@template("Debt payoff planner", "money", "How long each debt takes at what you pay now, and which one to attack first.", "credit card snowball avalanche loans pay off", 7)
def debt_payoff():
    s = Sheet("Debts", [22, 13, 11, 13, 13, 13, 14, 14, 12, 12], wide=True, freeze=(9, 0))
    s.title("Debt payoff planner", "Type each debt as it stands today, with the yearly rate from its statement.")
    n = 15
    t = s.table(9, [("Debt", "text"), ("You owe", "money"), ("Yearly rate", "percent1"), ("Minimum a month", "money"), ("Extra a month", "money"),
                    ("You pay", "money", '=IF(B{r}="","",D{r}+E{r})'),
                    ("Months left", "int", '=IF(B{r}="","",IF(F{r}<=B{r}*C{r}/12,"Never",ROUNDUP(NPER(C{r}/12,-F{r},B{r}),0)))'),
                    ("Interest still to pay", "money", '=IF(ISNUMBER(G{r}),MAX(0,NPER(C{r}/12,-F{r},B{r})*F{r}-B{r}),"")'),
                    ("Smallest first", "int", f'=IF(B{{r}}="","",COUNTIF($B$10:$B${9 + n},"<"&B{{r}})+1)'),
                    ("Highest rate first", "int", f'=IF(B{{r}}="","",SUMPRODUCT(($B$10:$B${9 + n}<>"")*($C$10:$C${9 + n}>C{{r}}))+1)')],
                [["Store card", 640, 0.26, 35, 65], ["Credit card", 3850, 0.215, 95, 0], ["Car loan", 8200, 0.069, 265, 0], ["Student loan", 14300, 0.052, 160, 0]], n=n)
    s.pairs("A4", [("Owed in total", f'=SUM({t["You owe"]})', "money total"), ("You pay each month", f'=SUM({t["You pay"]})', "money calc"),
                   ("Interest still to pay", f'=SUM({t["Interest still to pay"]})', "money calc"), ("Months until the last one is gone", f'=MAX({t["Months left"]})', "int calc")])
    s.widths[0] = 32
    s.put("A26", "Smallest first clears a debt soonest. Highest rate first costs the least interest. When one is gone, add its payment to the Extra of the next.", "hint")
    s.put("A27", "\"Never\" means the payment doesn't even cover the interest.", "hint")
    s.rule("A10:J24", '=$G10="Never"', "late")
    s.rule("I10:J24", "=I10=1", "good")
    return [s]


@template("Savings goal", "money", "What to put aside each month to get there in time, and how far you are.", "save up emergency fund vacation down payment")
def savings_goal():
    s = Sheet("Goal", [30, 15, 15, 30], freeze=(13, 0))
    s.title("Savings goal", "Say what you're saving for, then write down each time you add something.")
    t = s.table(13, [("Date", "date"), ("Put aside", "money"), ("Saved by then", "money", '=IF(B{r}="","",$B$6+SUM($B$14:B{r}))'), ("Notes", "text")],
                [[day(-60), 200], [day(-30), 250], [day(-2), 200, None, "Overtime"]], n=100)
    s.pairs("A4", [("Saving for", "Emergency fund", "text"), ("How much", 3000, "money"), ("Already had at the start", 500, "money"), ("Needed by", day(240), "date"),
                   ("Saved so far", f'=B6+SUM({t["Put aside"]})', "money total"), ("Still needed", "=MAX(0,B5-B8)", "money calc"), ("How far along", "=IF(B5=0,0,MIN(1,B8/B5))", "percent calc"),
                   ("To put aside each month", '=IF(B7="","",IF(B7<=TODAY(),B9,B9/MAX(1,(B7-TODAY())/365*12)))', "money total")])
    s.rule("B8:B11", "=AND($B$5>0,$B$8>=$B$5)", "good")
    return [s]


@template("Loan calculator", "money", "The monthly payment, the interest, what paying extra saves, and every payment to the end.", "mortgage car loan amortization schedule interest repayment", 11)
def loan():
    s = Sheet("Loan", [30, 15, 15])
    s.title("Loan calculator", "Change the amount, the rate, the years and the extra.")
    s.pairs("A3", [("Amount borrowed", 20000, "money"), ("Interest rate a year", 0.06, "percent1"), ("Years to pay it back", 5, "int"), ("Extra each month", 0, "money")], ex=False)
    s.pairs("A7", [("Payment each month", "=IF(OR(B3=0,B5=0),0,-PMT(B4/12,B5*12,B3))", "money total"), ("You really pay", "=B7+B6", "money calc"), ("Number of payments", "=COUNT(Payments!A6:A485)", "int calc"),
                   ("Interest in total", "=SUM(Payments!C6:C485)", "money calc"), ("Paid in total", "=B3+B10", "money calc"), ("Interest the extra saves you", "=MAX(0,B7*B5*12-B3-B10)", "money calc")])
    s.put("A14", "Up to 40 years. Lenders round and add fees, so their figures can differ by a little.", "hint")
    p = Sheet("Payments", [10, 14, 14, 14, 15], freeze=(4, 0))
    p.title("Every payment", "All of it follows from the Loan sheet.")
    p.table(4, [("Number", "int", "=IF(ROUND(N(E{p}),2)>0,ROW()-5,\"\")"), ("Payment", "money", '=IF(A{r}="","",MIN(Loan!$B$8,E{p}+C{r}))'),
                ("Interest", "money", '=IF(A{r}="","",E{p}*Loan!$B$4/12)'), ("Off the loan", "money", '=IF(A{r}="","",B{r}-C{r})'),
                ("Still owed", "money", '=IF(A{r}="","",E{p}-D{r})')], [], n=481)
    for (r, c), (v, look, ex) in list(p.cells.items()):
        if isinstance(v, str) and "{p}" in v:
            p.cells[(r, c)] = (v.replace("{p}", str(r)), look, ex)
    for c in "ABCD":
        p.put(f"{c}5", "Borrowed" if c == "A" else None)
    p.put("E5", "=Loan!B3", "money")
    return [s, p]


@template("Checkbook register", "money", "Every payment and deposit with a running balance, and what the bank has seen.", "bank account ledger balance reconcile transactions")
def checkbook():
    s = Sheet("Register", [12, 10, 26, 17, 13, 13, 14, 9], wide=True, freeze=(8, 0))
    s.title("Checkbook register", "Pick Yes under Cleared when it shows on the bank's statement.")
    n = 300
    t = s.table(8, [("Date", "date"), ("Check no.", "general"), ("Paid to or from", "text"), ("Kind", "text", ["Pay"] + SPENDING), ("Money out", "money"), ("Money in", "money"),
                    ("Balance", "money", '=IF(AND(E{r}="",F{r}=""),"",$B$4-SUM($E$9:E{r})+SUM($F$9:F{r}))'), ("Cleared", "text", YES)],
                [[day(-9), None, "Paycheck", "Pay", None, 1600, None, "Yes"], [day(-8), 1041, "Landlord", "Housing", 1200, None, None, "Yes"],
                 [day(-5), None, "Grocery store", "Groceries", 84.15, None, None, "Yes"], [day(-1), None, "Gas station", "Transport", 41.2, None, None, "No"]], n=n)
    s.pairs("A4", [("Start", 850, "money"), ("Balance", f'=B4-SUM({t["Money out"]})+SUM({t["Money in"]})', "money total"),
                   ("At the bank", f'=B4-SUMIF({t["Cleared"]},"Yes",{t["Money out"]})+SUMIF({t["Cleared"]},"Yes",{t["Money in"]})', "money calc")])
    s.widths[0], s.widths[1] = 13, 14
    s.rule(f"G9:G{8 + n}", '=AND($G9<>"",$G9<0)', "late")
    return [s]


@template("Subscriptions", "money", "What everything you pay for again and again really costs in a year.", "streaming memberships recurring cancel")
def subscriptions():
    s = Sheet("Subscriptions", [26, 12, 13, 13, 13, 14, 12], freeze=(8, 0))
    s.title("Subscriptions", "Pick Cancel for the ones you could live without.")
    t = s.table(8, [("What", "text"), ("Price", "money"), ("Every", "text", ["Week", "Month", "3 months", "6 months", "Year"]),
                    ("A month", "money", '=IF(OR(B{r}="",C{r}=""),"",E{r}/12)'),
                    ("A year", "money", '=IF(OR(B{r}="",C{r}=""),"",B{r}*IF(C{r}="Week",52,IF(C{r}="Month",12,IF(C{r}="3 months",4,IF(C{r}="6 months",2,1)))))'),
                    ("Renews on", "date"), ("Keep it?", "text", ["Keep", "Cancel", "Not sure"])],
                [["Music", 11.99, "Month", None, None, day(6), "Keep"], ["Movies", 17.99, "Month", None, None, day(14), "Not sure"], ["Cloud storage", 29.99, "Year", None, None, day(80), "Keep"],
                 ["Gym", 32, "Month", None, None, day(2), "Cancel"]], n=40)
    s.pairs("A4", [("All of it, a month", f'=SUM({t["A month"]})', "money calc"), ("All of it, a year", f'=SUM({t["A year"]})', "money total"),
                   ("Saved a year by cancelling", f'=SUMIF({t["Keep it?"]},"Cancel",{t["A year"]})', "money total")])
    s.rule("A9:G48", '=$G9="Cancel"', "late")
    s.rule("F9:F48", '=AND($F9<>"",$F9>=TODAY(),$F9-TODAY()<=7)', "soon")
    return [s]


@template("Net worth", "money", "What you own, minus what you owe.", "assets liabilities wealth")
def net_worth():
    s = Sheet("Net worth", [28, 15, 4, 28, 15])
    s.title("Net worth", "Use today's values, not what things cost.")
    own = s.table(7, [("What you own", "text"), ("Worth now", "money")], [["Checking account", 1850], ["Savings account", 5200], ["Retirement account", 21400], ["House", 240000], ["Car", 9500], ["Other things of value", 2000]],
                  n=15, keep=1, total="Total")
    owe = s.table(7, [("What you owe", "text"), ("Still to pay", "money")], [["Mortgage", 176000], ["Car loan", 4100], ["Credit cards", 1250], ["Student loans", 0], ["Money borrowed from people", 0]],
                  n=15, keep=1, start="D", total="Total")
    s.pairs("A4", [("Net worth", f"=B{own.last + 1}-E{owe.last + 1}", "money total")])
    s.rule("B4", "=B4<0", "late")
    h = Sheet("Over time", [14, 15, 15, 15, 15], freeze=(4, 0))
    h.title("Over time", "Write down the totals every few months.")
    h.table(4, [("Date", "date"), ("You own", "money"), ("You owe", "money"), ("Net worth", "money", '=IF(AND(B{r}="",C{r}=""),"",B{r}-C{r})'),
                ("Change", "money", '=IF(OR(D{r}="",NOT(ISNUMBER(D{q}))),"",D{r}-D{q})')], [[day(-180), 268000, 184900], [day(-90), 274500, 183000]], n=60)
    for (r, c), (v, look, ex) in list(h.cells.items()):
        if isinstance(v, str) and "{q}" in v:
            h.cells[(r, c)] = (v.replace("{q}", str(r)), look, ex)
    return [s, h]


@template("Savings growth", "money", "What putting money aside every month becomes over the years.", "compound interest calculator retirement investment")
def growth():
    s = Sheet("Growth", [30, 16, 16, 16])
    s.title("Savings growth", "Change the four numbers.")
    s.pairs("A3", [("To start with", 1000, "money"), ("Added each month", 100, "money"), ("Growth a year (your guess)", 0.04, "percent1"), ("Years", 20, "int")], ex=False)
    s.pairs("A8", [("At the end", "=FV(B5/12,B6*12,-B4,-B3)", "money total"), ("Of that, put in by you", "=B3+B4*12*B6", "money calc"), ("Of that, growth", "=B8-B9", "money calc")])
    s.table(13, [("After year", "int", '=IF(ROW()-13<=$B$6,ROW()-13,"")'), ("You put in", "money", '=IF(A{r}="","",$B$3+$B$4*12*A{r})'),
                 ("It is worth", "money", '=IF(A{r}="","",FV($B$5/12,A{r}*12,-$B$4,-$B$3))'), ("Growth", "money", '=IF(A{r}="","",C{r}-B{r})')], [], n=60)
    s.put("A11", "Nobody can promise a rate. Try a low one too. Taxes, fees and rising prices are not counted.", "hint")
    return [s]


@template("Split the costs", "money", "Who paid for what, and who owes money at the end.", "roommates trip friends share expenses settle up")
def split_costs():
    s = Sheet("Costs", [24, 14, 14, 14, 14, 4, 18, 14, 14, 15], wide=True, freeze=(5, 0))
    s.title("Split the costs", "Put the names on the right first. Every cost is shared equally by everyone named.")
    people = s.table(5, [("Name", "text"), ("Paid", "money", '=IF(G{r}="","",SUMIF($C$6:$C$105,G{r},$D$6:$D$105))'), ("Their share", "money", '=IF(G{r}="","",SUM($D$6:$D$105)/COUNTA($G$6:$G$17))'),
                         ("Gets back", "money", '=IF(G{r}="","",ROUND(H{r}-I{r},2))')], [["Sam"], ["Alex"], ["Robin"]], n=12, start="G")
    t = s.table(5, [("What", "text"), ("Date", "date"), ("Paid by", "text", f"$G${people.first}:$G${people.last}"), ("Amount", "money"), ("A head", "money", '=IF(OR(D{r}="",COUNTA($G$6:$G$17)=0),"",D{r}/COUNTA($G$6:$G$17))')],
                [["Cabin", day(-4), "Sam", 300], ["Groceries", day(-3), "Alex", 96], ["Gas", day(-3), "Robin", 54]], n=100)
    s.put("G19", "A minus under Gets back means that person owes that much.", "hint")
    s.pairs("G21", [("All costs", f'=SUM({t["Amount"]})', "money total"), ("Nobody named as payer", f'=SUM({t["Amount"]})-SUM(H6:H17)', "money calc")])
    s.widths[6] = 24
    s.rule("J6:J17", '=AND($J6<>"",$J6<0)', "late")
    s.rule("J6:J17", '=AND($J6<>"",$J6>0)', "good")
    return [s]


@template("Grocery list", "money", "A shopping list that adds itself up against what you want to spend.", "shopping food store supermarket")
def groceries():
    s = Sheet("Groceries", [26, 18, 11, 12, 12, 9], freeze=(8, 0))
    s.title("Grocery list", "")
    t = s.table(8, [("Item", "text"), ("Aisle", "text", ["Fruit and vegetables", "Bread", "Meat and fish", "Dairy and eggs", "Frozen", "Cans and dry goods", "Snacks", "Drinks", "Household", "Other"]), ("How many", "general"),
                    ("Price each", "money"), ("Cost", "money", '=IF(OR(C{r}="",D{r}=""),"",C{r}*D{r})'), ("Got it", "text", YES)],
                [["Milk", "Dairy and eggs", 2, 3.49, None, "Yes"], ["Apples", "Fruit and vegetables", 6, 0.6], ["Bread", "Bread", 1, 2.99], ["Chicken", "Meat and fish", 2, 7.5]], n=80)
    s.pairs("A4", [("Want to spend at most", 60, "money"), ("The list costs", f'=SUM({t["Cost"]})', "money total"), ("Left", "=B4-B5", "money calc")])
    s.rule("B5:B6", "=AND($B$4>0,$B$5>$B$4)", "late")
    s.rule("A9:F88", '=$F9="Yes"', "done")
    return [s]


@template("Gift list", "money", "Christmas, birthdays, any holiday: who, what, how much, and what's wrapped.", "christmas holiday birthday presents shopping")
def gifts():
    s = Sheet("Gifts", [20, 28, 13, 13, 11, 11, 24], wide=True, freeze=(8, 0))
    s.title("Gift list", "")
    t = s.table(8, [("For", "text"), ("Gift", "text"), ("Planned", "money"), ("Spent", "money"), ("Bought", "text", YES), ("Wrapped", "text", YES), ("Notes", "text")],
                [["Mom", "Scarf", 30, 27.5, "Yes", "No"], ["Dad", "Book about trains", 25, None, "No"], ["Jamie", "Board game", 35, None, "No", None, "Ask which one they have"]], n=60)
    s.pairs("A4", [("Budget", 200, "money"), ("Spent so far", f'=SUM({t["Spent"]})', "money total"), ("Left", "=B4-B5", "money calc")])
    s.put("D4", "Still to buy", "label")
    s.put("E4", f'=COUNTA({t["Gift"]})-COUNTIFS({t["Gift"]},"<>",{t["Bought"]},"Yes")', "int")
    s.widths[1] = 24
    s.rule("B5:B6", "=AND($B$4>0,$B$5>$B$4)", "late")
    s.rule("A9:G68", '=AND($E9="Yes",$F9="Yes")', "done")
    return [s]


@template("Home inventory", "money", "What you own, where it is and what it cost, for the insurance.", "insurance belongings possessions household")
def inventory():
    rooms = ["Living room", "Kitchen", "Bedroom", "Child's room", "Bathroom", "Office", "Basement", "Attic", "Garage", "Outside", "Storage"]
    s = Sheet("Inventory", [28, 15, 13, 13, 20, 18, 28, 4, 17, 14], wide=True, freeze=(4, 1))
    s.title("Home inventory", "Keep a copy somewhere other than your home.")
    t = s.table(4, [("Item", "text"), ("Room", "text", rooms), ("Bought", "date"), ("Price", "money"), ("Serial number", "code"), ("Receipt", "text", ["Paper", "Photo", "Email", "None"]), ("Notes", "text")],
                [["Television", "Living room", day(-650), 480, "0042-7781-A", "Paper", "Receipt is in the desk"], ["Laptop", "Office", day(-120), 1150, None, "Email"], ["Washing machine", "Basement", day(-900), 620, None, "None"]], n=300)
    r = s.table(4, [("Room", "text"), ("Worth", "money", f'=SUMIF({t["Room"]},I{{r}},{t["Price"]})')], [[x] for x in rooms], keep=1, start="I")
    s.put(f"I{r.last + 2}", "All of it", "text total")
    s.put(f"J{r.last + 2}", f'=SUM({t["Price"]})', "money total")
    s.put(f"I{r.last + 3}", "Things listed")
    s.put(f"J{r.last + 3}", f'=COUNTA({t["Item"]})', "int")
    return [s]
