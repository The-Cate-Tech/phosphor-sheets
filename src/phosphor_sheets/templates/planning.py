# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Planning and everyday life."""

from .. import cells
from .library import YES, template
from .make import Sheet, day

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@template("To-do list", "planning", "Tasks with a due date and how much each matters, and a count of what's left.", "tasks checklist todo reminders", 8)
def todo():
    s = Sheet("To do", [38, 13, 12, 9, 13, 32], wide=True, freeze=(7, 0))
    s.title("To-do list", "Pick Yes under Done when a task is finished.")
    t = s.table(7, [("Task", "text"), ("Due", "date"), ("Matters", "text", ["High", "Normal", "Low"]), ("Done", "text", YES),
                    ("Status", "text", '=IF(A{r}="","",IF(D{r}="Yes","Done",IF(B{r}="","Open",IF(B{r}<TODAY(),"Late",IF(B{r}=TODAY(),"Today","Open")))))'), ("Notes", "text")],
                [["Renew the car registration", day(9), "High", "No", None, "Needs the inspection first"], ["Call the dentist", day(), "Normal"], ["Return library books", day(-2), "Low"], ["Order printer paper", day(-4), "Normal", "Yes"]], n=200)
    s.pairs("A4", [("Still to do", f'=COUNTA({t["Task"]})-COUNTIF({t["Done"]},"Yes")', "int total"), ("Late", f'=COUNTIF({t["Status"]},"Late")', "int calc")])
    s.rule("A8:F207", '=$E8="Late"', "late")
    s.rule("A8:F207", '=$E8="Today"', "soon")
    s.rule("A8:F207", '=$E8="Done"', "done")
    return [s]


@template("Monthly calendar", "planning", "Any month of any year: type the two numbers and the days fall into place.", "month planner schedule dates print", 10)
def calendar():
    s = Sheet("Calendar", [19] * 7, wide=True)
    s.put("A1", "=DATE(B2,B3,1)", "monthyear title")
    s.heights[0] = 0.85
    s.pairs("A2", [("Year", day().year, "general"), ("Month, 1 to 12", day().month, "general")], ex=False)
    s.lists.append(("B3", [str(i) for i in range(1, 13)]))
    s.put("D2", "Write under the number of the day. For another month, copy the sheet first: Sheet, Duplicate.", "hint")
    s.row("A5", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", look="text head")
    for week in range(6):
        r = 6 + week * 4
        for d in range(7):
            c = cells.col_name(d)
            when = f"DATE($B$2,$B$3,1)-WEEKDAY(DATE($B$2,$B$3,1))+{week * 7 + d + 1}"
            s.put(f"{c}{r}", f'=IF(MONTH({when})=$B$3,{when},"")', "day section")
            for k in (1, 2, 3):
                s.put(f"{c}{r + k}", None, "wrap")
        s.rule(f"A{r}:G{r}", f'=AND(A{r}<>"",A{r}=TODAY())', "today")
    return [s]


@template("Weekly planner", "planning", "Seven days, morning to evening, with room for the week's three big things.", "week schedule hours organizer")
def weekly():
    s = Sheet("Week", [12] + [17] * 7, wide=True, freeze=(8, 1))
    s.title("Weekly planner", "Type the Monday; the dates follow.")
    s.pairs("A3", [("Monday", day(-day().weekday()), "date")], ex=False)
    s.put("A4", "Big things", "label")
    for r, x in zip((4, 5, 6), ("Finish the report", "Mom's birthday call", None)):
        s.put(f"B{r}", x, ex=True)
    s.put("A7", "", "text head")
    s.put("A8", "", "num head")
    for i, d in enumerate(DAYS):
        c = cells.col_name(1 + i)
        s.put(f"{c}7", d, "text head")
        s.put(f"{c}8", f"=$B$3+{i}", "date head")
    for k, h in enumerate(range(7, 22), 9):
        s.put(f"A{k}", (h, 0), "time section")
        for c in "BCDEFGH":
            s.put(f"{c}{k}", {("B", 9): "Team meeting", ("D", 17): "Dentist", ("F", 18): "Dinner with Jo"}.get((c, h)), "wrap", ex=True)
    s.rule("B7:H8", "=B$8=TODAY()", "today")
    return [s]


@template("Project plan", "planning", "Tasks with start, length and progress, drawn as bars on a timeline.", "gantt chart timeline schedule milestones")
def project():
    span = 56
    s = Sheet("Plan", [30, 14, 12, 8, 12, 9, 12] + [2.7] * span, wide=True, freeze=(7, 1))
    s.title("Project plan", "Type a start and a number of days; the bars draw themselves. Lighter means still to do.")
    at = [cells.col_name(7 + i) for i in range(span)]
    t = s.table(7, [("Task", "text"), ("Who", "text"), ("Start", "date"), ("Days", "int"), ("End", "date", '=IF(OR(C{r}="",D{r}=""),"",C{r}+D{r}-1)'), ("Ready", "percent"),
                    ("Status", "text", '=IF(A{r}="","",IF(F{r}>=1,"Done",IF(E{r}="","No dates",IF(E{r}<TODAY(),"Late",IF(C{r}<=TODAY(),"Now","Later")))))')],
                [["Decide what we need", "Everyone", day(-8), 5, None, 1], ["Get three quotes", "Sam", day(-3), 7, None, 0.5], ["Order materials", "Alex", day(5), 3, None, 0], ["Build", "Sam and Alex", day(9), 14, None, 0], ["Check and clean up", "Robin", day(23), 2, None, 0]], n=40)
    s.pairs("A3", [("Timeline starts", f'=IF(COUNT({t["Start"]})=0,TODAY(),MIN({t["Start"]}))', "date calc"), ("Finished", f'=IF(SUM({t["Days"]})=0,0,SUMPRODUCT({t["Days"]},{t["Ready"]})/SUM({t["Days"]}))', "percent total"),
                   ("Ends", f'=IF(COUNT({t["End"]})=0,"",MAX({t["End"]}))', "date calc")])
    for i, c in enumerate(at):
        s.put(f"{c}7", f"=$B$3+{i}", "day head")
        if i % 7 == 0:
            s.put(f"{c}6", f'=TEXT({c}7,"mmm d")', "hint")
    a, z = at[0], at[-1]
    bar = f"$C8<>\"\",$D8<>\"\",{a}$7>=$C8,{a}$7<$C8+$D8"
    s.rule(f"{a}8:{z}47", f"=AND({bar},{a}$7<$C8+$D8*$F8)", "bar")
    s.rule(f"{a}8:{z}47", f"=AND({bar})", "barless")
    s.rule(f"{a}7:{z}7", f"={a}7=TODAY()", "today")
    s.rule("G8:G47", '=$G8="Late"', "late")
    return [s]


@template("Trip planner", "planning", "The days, the bookings and the budget of a trip, each on its own sheet.", "travel vacation itinerary holiday budget flights hotel")
def trip():
    s = Sheet("Budget", [28, 14, 14, 14, 26])
    s.title("Trip planner", "")
    t = s.table(9, [("Cost", "text"), ("Planned", "money"), ("Actual", "money"), ("Difference", "money", '=IF(AND(B{r}="",C{r}=""),"",B{r}-C{r})'), ("Notes", "text")],
                [["Getting there and back", 480, 455], ["Places to stay", 600, 600], ["Food", 350], ["Getting around", 120], ["Tickets and tours", 150], ["Souvenirs", 60], ["Insurance", 45, 45], ["Just in case", 150]], n=20, keep=1, total="Total")
    s.pairs("A4", [("Where", "Lake cabin", "text"), ("Leaving", day(40), "date"), ("Coming back", day(47), "date"), ("People", 3, "int")])
    s.pairs("D4", [("Nights", '=IF(OR(B5="",B6=""),"",B6-B5)', "int calc"), ("Days to go", '=IF(B5="","",MAX(0,B5-TODAY()))', "int calc"), ("Planned for each", f'=IF(N(B7)=0,"",B{t.last + 1}/B7)', "money total")])
    s.widths[3] = 18
    s.rule("B10:D29", '=AND($C10<>"",$C10>$B10)', "late")
    d = Sheet("Days", [13, 13, 11, 34, 26, 30], wide=True, freeze=(4, 0))
    d.title("Day by day", "")
    d.table(4, [("Date", "date"), ("Day", "text", '=IF(A{r}="","",TEXT(A{r},"dddd"))'), ("Time", "time"), ("What", "text"), ("Where", "text"), ("Booking number, notes", "code")],
            [[day(40), None, (9, 0), "Drive up", "Meet at Sam's"], [day(41), None, (10, 0), "Boat rental", "North dock", "Booking 7731"]], n=80)
    p = Sheet("Packing", [30, 16, 10, 10], freeze=(4, 0))
    p.title("Packing list", "")
    p.table(4, [("Thing", "text"), ("Kind", "text", ["Clothes", "Bathroom", "Papers", "Electronics", "Medicine", "Food", "Other"]), ("How many", "int"), ("Packed", "text", YES)],
            [["Passport or ID", "Papers", 3], ["Phone chargers", "Electronics", 3], ["Medicine", "Medicine"], ["Rain jackets", "Clothes", 3], ["Toothbrushes", "Bathroom", 3]], n=60)
    p.rule("A5:D64", '=$D5="Yes"', "done")
    return [s, d, p]


@template("Party and guest list", "planning", "Who's coming, how many plates, and what the party costs.", "event guests rsvp birthday reunion wedding")
def party():
    s = Sheet("Guests", [26, 14, 9, 9, 26, 22], freeze=(9, 0))
    s.title("Party and guest list", "")
    t = s.table(9, [("Guest", "text"), ("Answer", "text", ["Coming", "Can't come", "Maybe", "No answer yet"]), ("Adults", "int"), ("Children", "int"), ("Food to avoid", "text"), ("Notes", "text")],
                [["The Garcias", "Coming", 2, 2, "No nuts"], ["Jo", "Coming", 1, 0], ["Aunt May", "No answer yet", 1, 0, "Vegetarian"], ["Chris", "Can't come", 1, 0]], n=150)
    s.pairs("A4", [("Adults coming", f'=SUMIF({t["Answer"]},"Coming",{t["Adults"]})', "int calc"), ("Children coming", f'=SUMIF({t["Answer"]},"Coming",{t["Children"]})', "int calc"), ("Plates", "=B4+B5", "int total"),
                   ("No answer yet", f'=COUNTIF({t["Answer"]},"No answer yet")', "int calc")])
    s.rule("A10:F159", '=$B10="Can\'t come"', "done")
    s.rule("A10:F159", '=$B10="No answer yet"', "soon")
    b = Sheet("Costs", [28, 14, 14, 14])
    b.title("What it costs", "")
    c = b.table(6, [("Cost", "text"), ("Planned", "money"), ("Actual", "money"), ("Difference", "money", '=IF(AND(B{r}="",C{r}=""),"",B{r}-C{r})')],
                [["Place", 150, 150], ["Food", 220], ["Drinks", 80], ["Cake", 45], ["Decorations", 30], ["Music", 0], ["Invitations", 15]], n=20, keep=1, total="Total")
    b.pairs("A4", [("Planned for each plate", f"=IF(Guests!B6=0,0,B{c.last + 1}/Guests!B6)", "money calc")])
    return [s, b]


@template("Wedding budget", "planning", "Every cost with its estimate, what's been paid and what is still owed, by due date.", "bride groom marriage event vendor")
def wedding():
    s = Sheet("Wedding", [30, 20, 13, 13, 13, 13, 13, 24], wide=True, freeze=(9, 0))
    s.title("Wedding budget", "")
    names = ["Ceremony place", "Reception place", "Food and cake", "Drinks", "Dress and suit", "Rings", "Photos and video", "Flowers", "Music", "Invitations", "Hair and makeup", "Transport", "Gifts for helpers", "Officiant or church", "Honeymoon", "Just in case"]
    given = [[300, 300, 100], [2500, 2600, 800], [3200, None, 0], [900], [1400, 1250, 1250], [800], [1500, 1500, 500]]
    rows = [[n, None] + (given[i] if i < len(given) else []) for i, n in enumerate(names)]
    for i, d in ((0, 60), (1, 30), (6, 45)):
        rows[i] += [None] * (6 - len(rows[i])) + [day(d)]
    t = s.table(9, [("Cost", "text"), ("Who does it", "text"), ("Estimate", "money"), ("Real price", "money"), ("Paid", "money"), ("Still owed", "money", '=IF(AND(C{r}="",D{r}=""),"",MAX(0,IF(D{r}="",C{r},D{r})-E{r}))'), ("Due", "date"), ("Notes", "text")],
                rows, n=35, keep=1, total="Total")
    s.pairs("A4", [("Budget", 15000, "money"), ("Expected in the end", f'=SUMPRODUCT(({t["Real price"]}="")*1,{t["Estimate"]})+SUM({t["Real price"]})', "money total"), ("Left in the budget", "=B4-B5", "money total"), ("Still to pay", f"=F{t.last + 1}", "money calc")])
    s.rule("B6", "=B6<0", "late")
    s.rule("A10:H44", '=AND($F10<>"",$F10>0,$G10<>"",$G10-TODAY()<=14)', "soon")
    return [s]


@template("Meal plan", "planning", "A week of meals, and the shopping list next to it.", "menu food dinner recipes cooking")
def meals():
    s = Sheet("Meals", [14, 24, 24, 24, 20], wide=True)
    s.title("Meal plan", "", shaded=False)
    s.table(4, [("Day", "text"), ("Breakfast", "wrap"), ("Lunch", "wrap"), ("Dinner", "wrap"), ("Who cooks", "text")],
            [["Monday", "Oatmeal", "Soup and bread", "Pasta and salad", "Alex"], ["Tuesday", "Eggs and toast", "Leftover pasta", "Chicken and rice", "Sam"], ["Wednesday"], ["Thursday"], ["Friday", None, None, "Pizza night", "Everyone"], ["Saturday"], ["Sunday"]], n=7, keep=1)
    s.put("A14", "To buy", "text head")
    s.put("B14", "Item", "text head")
    s.put("C14", "How much", "text head")
    s.put("D14", "Got it", "text head")
    for i in range(30):
        x = [("Pasta", "1 box"), ("Chicken", "2 pounds"), ("Rice", "1 bag")][i] if i < 3 else (None, None)
        s.put(f"B{15 + i}", x[0], ex=True)
        s.put(f"C{15 + i}", x[1], ex=True)
        s.put(f"D{15 + i}", None)
    s.choose("D15:D44", YES)
    s.rule("B15:D44", '=$D15="Yes"', "done")
    return [s]


@template("Chore chart", "planning", "Who does what on which day, and whether it's shared fairly.", "kids family housework cleaning roommates")
def chores():
    s = Sheet("Chores", [26] + [13] * 7 + [3, 16, 10], wide=True, freeze=(4, 1))
    s.title("Chore chart", "Names go on the right; then pick one for each chore and day.")
    who = s.table(4, [("Name", "text"), ("Chores", "int", '=IF(J{r}="","",COUNTIF($B$5:$H$29,J{r}))')], [["Sam"], ["Alex"], ["Robin"]], n=10, start="J")
    s.table(4, [("Chore", "text")] + [(d, "text", f"$J${who.first}:$J${who.last}") for d in DAYS],
            [["Dishes", "Sam", "Alex", "Robin", "Sam", "Alex", "Robin", "Sam"], ["Trash", None, "Robin", None, None, "Sam"], ["Feed the cat", *["Alex"] * 7], ["Vacuum", None, None, None, None, None, "Sam"], ["Laundry", "Robin", None, None, "Robin"]], n=25, keep=1)
    return [s]


@template("Habit tracker", "planning", "Put an x on each day you did it; the month's score counts itself.", "daily goals routine streak")
def habits():
    s = Sheet("Habits", [26] + [3.2] * 31 + [9, 9, 10], wide=True, freeze=(6, 1))
    s.title("Habit tracker", "Type an x. One sheet a month: Sheet, Duplicate.")
    s.pairs("A3", [("Month starts", day().replace(day=1), "date")], ex=False)
    s.widths[1] = 11
    last = cells.col_name(31)
    s.put("A6", "Habit", "text head")
    for i in range(31):
        c = cells.col_name(1 + i)
        s.put(f"{c}6", f'=IF(MONTH($B$3+{i})=MONTH($B$3),$B$3+{i},"")', "day head")
    a, b, c3 = (cells.col_name(32 + i) for i in range(3))
    s.row(f"{a}6", "Done", "Goal", "Reached", look="num head")
    s.head_row = 6
    rows = [("Walk 20 minutes", 20, 9), ("Read", 15, 6), ("Practice guitar", 12, 3), ("Call someone", 8, 2)]
    for k in range(20):
        r = 7 + k
        name, goal, did = rows[k] if k < len(rows) else (None, None, 0)
        s.put(f"A{r}", name, ex=True)
        for i in range(31):
            s.put(f"{cells.col_name(1 + i)}{r}", "x" if i < did else None, "day", ex=True)
        s.put(f"{a}{r}", f'=IF(A{r}="","",COUNTIF(B{r}:{last}{r},"x"))', "int")
        s.put(f"{b}{r}", goal, "int", ex=True)
        s.put(f"{c3}{r}", f'=IF(N({b}{r})=0,"",{a}{r}/{b}{r})', "percent")
    s.rule(f"B7:{last}26", '=B7="x"', "good")
    s.rule(f"{c3}7:{c3}26", f'=AND({c3}7<>"",{c3}7>=1)', "good")
    return [s]


@template("Moving checklist", "planning", "What to do before, on and after moving day, with dates counted back from it.", "move house apartment address change boxes")
def moving():
    s = Sheet("Moving", [52, 14, 13, 16, 9, 26], wide=True, freeze=(6, 0))
    s.title("Moving checklist", "Set the moving day; the dates follow.")
    s.pairs("A3", [("Moving day", day(45), "date")], ex=False)
    jobs = [("Tell your landlord in writing", 42), ("Get prices from movers or book a truck", 42), ("Sort: keep, give away, throw out", 35), ("Collect boxes and tape", 30), ("Arrange internet at the new place", 28), ("Have mail forwarded", 21),
            ("Tell bank, insurance, work, school, doctors", 21), ("Change the address on your license and voter registration", 14), ("Pack what you rarely use", 14), ("Power, water and gas: stop here, start there", 10), ("Empty the freezer", 3),
            ("Pack a first-night bag", 2), ("Take photos of both empty places", 0), ("Read the meters", 0), ("Hand back the keys", 0), ("Check smoke alarms in the new place", -1), ("Get the deposit back", -21)]
    s.table(6, [("What", "text"), ("Days before", "int"), ("By", "date", '=IF(OR(A{r}="",B{r}="",$B$3=""),"",$B$3-B{r})'), ("Who", "text"), ("Done", "text", YES), ("Notes", "text")],
            [[a, b] for a, b in jobs], n=50, keep=2)
    s.pairs("D3", [("Still to do", '=COUNTA(A7:A56)-COUNTIF(E7:E56,"Yes")', "int total")])
    s.rule("A7:F56", '=$E7="Yes"', "done")
    s.rule("A7:F56", '=AND($C7<>"",$C7<TODAY())', "late")
    return [s]


@template("Home project budget", "planning", "A renovation or repair, room by room: planned, spent and left.", "renovation remodel repair diy contractor house")
def renovation():
    s = Sheet("Project", [32, 17, 18, 13, 13, 13, 14], wide=True, freeze=(8, 0))
    s.title("Home project budget", "")
    t = s.table(8, [("What", "text"), ("Room", "text"), ("Kind", "text", ["Materials", "Labor", "Tools", "Permits", "Furniture", "Other"]), ("Planned", "money"), ("Spent", "money"), ("Difference", "money", '=IF(AND(D{r}="",E{r}=""),"",D{r}-E{r})'), ("Status", "text", ["To do", "Ordered", "Working on it", "Done"])],
                [["Cabinets", "Kitchen", "Furniture", 2400, 2380, None, "Done"], ["Countertop", "Kitchen", "Materials", 900, None, None, "Ordered"], ["Electrician", "Kitchen", "Labor", 650, 720, None, "Done"]], n=100)
    s.pairs("A4", [("Budget", 5000, "money"), ("Planned", f'=SUM({t["Planned"]})', "money calc"), ("Spent", f'=SUM({t["Spent"]})', "money total")])
    s.pairs("C4", [("Left to spend", "=B4-B6", "money total"), ("Plan fits the budget", '=IF(B5<=B4,"Yes","No")', "text calc")])
    s.rule("D9:F108", '=AND($E9<>"",$E9>$D9)', "late")
    s.rule("D4", "=D4<0", "late")
    return [s]


@template("Car log", "planning", "Fuel and miles per gallon, and when each service is due again.", "vehicle maintenance oil change gas mileage mpg truck")
def car():
    s = Sheet("Fuel", [13, 13, 11, 13, 12, 11, 13, 22], freeze=(7, 0))
    s.title("Car log: fuel", "Miles per gallon is right when you fill the tank each time.")
    t = s.table(7, [("Date", "date"), ("Odometer", "int"), ("Gallons", "number"), ("Price a gallon", "money"), ("Cost", "money", '=IF(OR(C{r}="",D{r}=""),"",C{r}*D{r})'), ("Miles", "int", '=IF(OR(B{r}="",NOT(ISNUMBER(B{q}))),"",B{r}-B{q})'),
                    ("Miles a gallon", "number", '=IF(OR(F{r}="",C{r}="",C{r}=0),"",F{r}/C{r})'), ("Notes", "text")],
                [[day(-34), 61250, 11.2, 3.09], [day(-20), 61582, 11.8, 3.15], [day(-6), 61901, 11.1, 3.05]], n=200)
    for (r, c), (v, look, ex) in list(s.cells.items()):
        if isinstance(v, str) and "{q}" in v:
            s.cells[(r, c)] = (v.replace("{q}", str(r)), look, ex)
    s.pairs("A4", [("Spent", f'=SUM({t["Cost"]})', "money total"), ("Average", f'=IF(SUM({t["Miles"]})=0,0,AVERAGE({t["Miles a gallon"]}))', "number calc")])
    m = Sheet("Service", [28, 13, 13, 13, 13, 13, 13, 12, 24], wide=True, freeze=(6, 0))
    m.title("Car log: service", "How often is in your car's manual.")
    m.pairs("A4", [("Odometer now", "=MAX(Fuel!B8:B207)", "int calc")])
    m.table(6, [("Service", "text"), ("Last done", "date"), ("At miles", "int"), ("Cost", "money"), ("Every, miles", "int"), ("Every, months", "int"), ("Due at miles", "int", '=IF(OR(C{r}="",E{r}=""),"",C{r}+E{r})'), ("Due by", "date", '=IF(OR(B{r}="",F{r}=""),"",EDATE(B{r},F{r}))'),
                ("Status", "text", '=IF(AND(G{r}="",H{r}=""),"",IF(OR(AND(G{r}<>"",$B$4>=N(G{r})),AND(H{r}<>"",TODAY()>=N(H{r}))),"Due","Fine"))')],
            [["Oil change", day(-150), 57900, 52, 5000, 6], ["Tires turned", day(-150), 57900, 25, 6000], ["Inspection", day(-380), 52100, 30, None, 12], ["Brakes looked at"], ["Air filter"], ["Battery"]], n=40, keep=1)
    m.widths[7] = 13
    m.rule("A7:I46", '=$I7="Due"', "late")
    return [s, m]


@template("Important information", "planning", "People to call, accounts, papers and where they are, for the person who may need to step in.", "emergency contacts family in case of documents if something happens")
def important():
    s = Sheet("People", [26, 24, 17, 28, 30], wide=True, freeze=(4, 0))
    s.title("Important information", "Don't put passwords or full account numbers here: say where they are kept.", shaded=False)
    s.table(4, [("Who", "text"), ("Name", "text"), ("Phone", "code"), ("Email or address", "text"), ("Notes", "text")],
            [["Call first"], ["Family doctor"], ["Dentist"], ["Child's school"], ["Neighbor with a key"], ["Lawyer"], ["Insurance agent"], ["Church or community"], ["Vet"], ["Poison Control (US)", None, "1-800-222-1222"]], n=30, keep=3)
    p = Sheet("Papers and accounts", [32, 26, 34, 15, 28], wide=True, freeze=(4, 0))
    p.title("Papers and accounts", "", shaded=False)
    p.table(4, [("What", "text"), ("With whom", "text"), ("Where it is kept", "text"), ("Runs out", "date"), ("Notes", "text")],
            [["Will"], ["Power of attorney"], ["Birth certificates"], ["Passports"], ["House deed or lease"], ["Car title"], ["Health insurance"], ["Life insurance"], ["Home insurance"], ["Bank"], ["Retirement"], ["Loans"], ["Tax returns"], ["Utilities"], ["Phone and email accounts"]], n=40, keep=1)
    p.rule("A5:E44", '=AND($D5<>"",$D5-TODAY()<=60)', "soon")
    return [s, p]


@template("Care notes", "planning", "Appointments, medicines as the label says, and questions for the doctor, for you or someone you look after.", "caregiver health medical appointments medication elderly parent")
def care():
    s = Sheet("Appointments", [13, 11, 24, 26, 34, 34], wide=True, freeze=(4, 0))
    s.title("Care notes", "A notebook, not advice. Ask the doctor or pharmacist about anything that isn't clear.", shaded=False)
    s.table(4, [("Date", "date"), ("Time", "time"), ("With", "text"), ("About", "text"), ("To ask", "wrap"), ("What they said", "wrap")],
            [[day(8), (10, 30), "Family doctor", "Yearly checkup", "Bring the medicine list"]], n=80)
    s.rule("A5:F84", "=$A5=TODAY()", "today")
    m = Sheet("Medicines", [26, 26, 26, 24, 14, 15, 28], wide=True, freeze=(4, 0))
    m.title("Medicines", "Copy the words from the label exactly.", shaded=False)
    m.table(4, [("Medicine", "text"), ("What the label says", "wrap"), ("What it's for", "text"), ("Who prescribed it", "text"), ("Started", "date"), ("Refill by", "date"), ("Notes", "wrap")], [], n=40)
    m.rule("F5:F44", '=AND($F5<>"",$F5-TODAY()<=7)', "soon")
    return [s, m]


@template("Workout log", "planning", "Sets, repetitions and weight, with your best for each exercise.", "gym exercise fitness training strength")
def workout():
    s = Sheet("Workouts", [13, 24, 9, 13, 13, 14, 28, 4, 24, 12, 13], wide=True, freeze=(4, 0))
    s.title("Workout log", "")
    t = s.table(4, [("Date", "date"), ("Exercise", "text", "$I$5:$I$34"), ("Sets", "int"), ("Times each", "int"), ("Weight", "general"), ("Lifted in all", "int", '=IF(OR(C{r}="",D{r}="",E{r}=""),"",C{r}*D{r}*E{r})'), ("Notes", "text")],
                [[day(-7), "Squat", 3, 8, 95], [day(-7), "Row", 3, 10, 60], [day(-3), "Squat", 3, 8, 100, None, "Felt good"]], n=400)
    s.table(4, [("Exercise", "text"), ("Best weight", "general", f'=IF(I{{r}}="","",SUMPRODUCT(MAX(({t["Exercise"]}=I{{r}})*{t["Weight"]})))'), ("Days done", "int", f'=IF(I{{r}}="","",COUNTIF({t["Exercise"]},I{{r}}))')],
            [["Squat"], ["Row"], ["Bench press"], ["Shoulder press"]], n=30, keep=1, start="I")
    return [s]
