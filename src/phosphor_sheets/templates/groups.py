# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Clubs, churches and community groups."""

from .library import YES, template
from .make import Sheet, day, this_year


@template("Treasurer's books", "groups", "Money in and out for a club or church, kept apart by fund.", "church parish club nonprofit pta treasurer funds accounting")
def treasurer():
    s = Sheet("Funds", [26, 15, 15, 15, 15])
    s.title("Treasurer's books", "List the funds here, then write every payment and gift on the Money sheet.")
    f = s.table(4, [("Fund", "text"), ("At the start", "money"), ("Came in", "money", '=IF(A{r}="","",SUMIF(Money!$C$6:$C$805,A{r},Money!$E$6:$E$805))'), ("Went out", "money", '=IF(A{r}="","",SUMIF(Money!$C$6:$C$805,A{r},Money!$F$6:$F$805))'),
                    ("In the fund now", "money", '=IF(A{r}="","",B{r}+C{r}-D{r})')], [["General", 1840], ["Building", 5200], ["Food pantry", 310], ["Youth", 150]], n=15, total="All funds")
    s.pairs(f"A{f.last + 3}", [("Lines without a fund", '=SUMPRODUCT((Money!$E$6:$E$805<>"")+(Money!$F$6:$F$805<>""))-SUMPRODUCT(((Money!$E$6:$E$805<>"")+(Money!$F$6:$F$805<>""))*(Money!$C$6:$C$805<>""))', "int calc")])
    s.rule("E5:E19", '=AND($E5<>"",$E5<0)', "late")
    s.rule(f"B{f.last + 3}", f"=B{f.last + 3}>0", "late")
    m = Sheet("Money", [13, 32, 17, 13, 14, 14, 18], wide=True, freeze=(5, 0))
    m.title("Money", "")
    m.table(5, [("Date", "date"), ("What, from or to whom", "text"), ("Fund", "text", "Funds!$A$5:$A$19"), ("Check no.", "general"), ("In", "money"), ("Out", "money"), ("Approved by", "text")],
            [[day(-12), "Sunday collection", "General", None, 920], [day(-10), "Roofing company", "Building", 2204, None, 1350, "Board"], [day(-6), "Bake sale", "Youth", None, 212.5], [day(-3), "Grocery store", "Food pantry", 2205, None, 96.3, "Maria"]], n=800)
    m.put("D3", "Total", "label")
    m.put("E3", "=SUM(E6:E805)", "money total")
    m.put("F3", "=SUM(F6:F805)", "money total")
    return [s, m]


@template("Gifts and donations", "groups", "Who gave what and when, with a total for each person for the year.", "giving donors tithe offering charity contributions statement")
def donations():
    s = Sheet("Gifts", [13, 26, 14, 16, 20, 24], freeze=(5, 0))
    s.title("Gifts and donations", "")
    s.table(5, [("Date", "date"), ("From", "text", "People!$A$6:$A$205"), ("Amount", "money"), ("How", "text", ["Cash", "Check", "Card", "Online", "Goods"]), ("For", "text"), ("Notes", "text")],
            [[this_year(20), "Maria Example", 50, "Check", "General"], [this_year(13), "Joe Example", 25, "Cash", "Food pantry"], [this_year(6), "Maria Example", 50, "Check", "General"]], n=800)
    s.put("B3", "Total", "label")
    s.put("C3", "=SUM(C6:C805)", "money total")
    p = Sheet("People", [26, 15, 15, 28, 14], freeze=(5, 0))
    p.title("People", "")
    p.pairs("A3", [("Year", day().year, "general")], ex=False)
    p.table(5, [("Name", "text"), ("This year", "money", '=IF(A{r}="","",SUMIFS(Gifts!$C$6:$C$805,Gifts!$B$6:$B$805,A{r},Gifts!$A$6:$A$805,">="&DATE($B$3,1,1),Gifts!$A$6:$A$805,"<="&DATE($B$3,12,31)))'),
                ("Gifts", "int", '=IF(A{r}="","",COUNTIFS(Gifts!$B$6:$B$805,A{r},Gifts!$A$6:$A$805,">="&DATE($B$3,1,1),Gifts!$A$6:$A$805,"<="&DATE($B$3,12,31)))'), ("Address", "text"), ("Letter sent", "text", YES)],
            [["Maria Example"], ["Joe Example"]], n=200)
    return [s, p]


@template("Volunteer sign-up", "groups", "Jobs, how many people each needs, and which still have room.", "sign up helpers event church school roster")
def volunteers():
    s = Sheet("Jobs", [28, 14, 11, 11, 10, 11, 12], freeze=(5, 0))
    s.title("Volunteer sign-up", "Write the jobs here and the people on the People sheet.")
    s.table(5, [("Job", "text"), ("Date", "date"), ("From", "time"), ("To", "time"), ("Needed", "int"), ("Have", "int", '=IF(A{r}="","",COUNTIF(People!$C$5:$C$304,A{r}))'), ("Still needed", "int", '=IF(A{r}="","",MAX(0,E{r}-F{r}))')],
            [["Set up tables", day(12), (8, 0), (10, 0), 4], ["Front desk", day(12), (10, 0), (13, 0), 2], ["Clean up", day(12), (15, 0), (17, 0), 5]], n=40, total="Total")
    del s.cells[(45, 1)], s.cells[(45, 2)], s.cells[(45, 3)]
    s.rule("A6:G45", '=AND($G6<>"",$G6>0)', "soon")
    s.rule("A6:G45", '=AND($A6<>"",$G6=0)', "good")
    p = Sheet("People", [26, 17, 28, 28], freeze=(4, 0))
    p.title("People", "Somebody doing two jobs gets two lines.", shaded=False)
    p.table(4, [("Name", "text"), ("Phone", "code"), ("Job", "text", "Jobs!$A$6:$A$45"), ("Notes", "text")], [["Kim", "555-0103", "Set up tables"], ["Lee", "555-0104", "Front desk"], ["Pat", "555-0105", "Front desk"]], n=300)
    return [s, p]


@template("League table", "groups", "Type the scores; points, goal difference and places follow.", "sports tournament standings soccer football games results season")
def league():
    s = Sheet("Table", [8, 24, 9, 9, 9, 9, 9, 9, 12, 9, 4, 20, 10], wide=True, freeze=(4, 0))
    s.title("League table", "Teams go here, results on the Games sheet.")
    g = {c: f"Games!${c}$5:${c}$304" for c in "BCDEF"}
    played = "ISNUMBER({h})*ISNUMBER({a})".format(h=g["C"], a=g["D"])

    def won(mine, theirs, side, sign):
        return f"SUMPRODUCT({played}*({g[side]}=$B{{r}})*({g[mine]}{sign}{g[theirs]}))"
    s.table(4, [("Place", "int", '=IF(B{r}="","",SUMPRODUCT(($B$5:$B$28<>"")*(N(+$M{r})<$M$5:$M$28))+1)'), ("Team", "text"),
                ("Played", "int", '=IF(B{r}="","",D{r}+E{r}+F{r})'),
                ("Won", "int", '=IF(B{r}="","",' + won("C", "D", "B", ">") + "+" + won("D", "C", "E", ">") + ")"),
                ("Drawn", "int", '=IF(B{r}="","",' + won("C", "D", "B", "=") + "+" + won("D", "C", "E", "=") + ")"),
                ("Lost", "int", '=IF(B{r}="","",' + won("C", "D", "B", "<") + "+" + won("D", "C", "E", "<") + ")"),
                ("For", "int", '=IF(B{r}="","",SUMIF(' + g["B"] + ",B{r}," + g["C"] + ")+SUMIF(" + g["E"] + ",B{r}," + g["D"] + "))"),
                ("Against", "int", '=IF(B{r}="","",SUMIF(' + g["B"] + ",B{r}," + g["D"] + ")+SUMIF(" + g["E"] + ",B{r}," + g["C"] + "))"),
                ("Difference", "int", '=IF(B{r}="","",G{r}-H{r})'), ("Points", "int", '=IF(B{r}="","",D{r}*$M$2+E{r}*$M$3)')],
            [[None, "Reds"], [None, "Blues"], [None, "Greens"], [None, "Golds"]], n=24)
    s.put("L2", "Points for a win", "label")
    s.put("M2", 3, "int")
    s.put("L3", "Points for a draw", "label")
    s.put("M3", 1, "int")
    s.put("M4", "For the order", "num head")
    s.widths[12] = 14
    for r in range(5, 29):
        s.put(f"M{r}", f'=IF(B{r}="","",J{r}+I{r}/1000+G{r}/1000/1000)', "general")
    s.rule("A5:J28", "=$A5=1", "good")
    m = Sheet("Games", [13, 22, 12, 12, 22, 20], freeze=(4, 0))
    m.title("Games", "", shaded=False)
    m.table(4, [("Date", "date"), ("Home", "text", "Table!$B$5:$B$28"), ("Home goals", "int"), ("Away goals", "int"), ("Away", "text", "Table!$B$5:$B$28"), ("Where", "text")],
            [[day(-14), "Reds", 2, 1, "Blues"], [day(-14), "Greens", 0, 0, "Golds"], [day(-7), "Blues", 3, 1, "Greens"], [day(-7), "Golds", 1, 2, "Reds"], [day(7), "Reds", None, None, "Greens"]], n=300)
    return [s, m]


@template("Fundraiser", "groups", "The goal, what came in, what it cost, and what's really been raised.", "charity donations event goal bake sale")
def fundraiser():
    s = Sheet("Fundraiser", [28, 15, 15, 4, 28, 15], freeze=(9, 0))
    s.title("Fundraiser", "")
    a = s.table(9, [("Came in from", "text"), ("Promised", "money"), ("Received", "money")], [["Bake sale", None, 212.5], ["Hardware store", 250, 250], ["Maria Example", 50, 0], ["Online gifts", None, 430]], n=150)
    b = s.table(9, [("Costs", "text"), ("Amount", "money")], [["Flyers", 38], ["Hall rental", 75]], n=150, start="E")
    s.pairs("A4", [("Goal", 1500, "money"), ("Received", f'=SUM({a["Received"]})', "money calc"), ("Costs", f'=SUM({b["Amount"]})', "money calc"), ("Raised after costs", "=B5-B6", "money total")])
    s.pairs("E4", [("How far along", "=IF(B4=0,0,B7/B4)", "percent total"), ("Still to go", "=MAX(0,B4-B7)", "money calc"), ("Promised, not received yet", f'=SUMPRODUCT(({a["Promised"]}>{a["Received"]})*1,{a["Promised"]})-SUMPRODUCT(({a["Promised"]}>{a["Received"]})*1,{a["Received"]})', "money calc")])
    s.rule("B7", "=AND($B$4>0,$B$7>=$B$4)", "good")
    return [s]
