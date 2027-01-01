# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""For people who make things, and people who look after computers."""

from .library import YES, template
from .make import Sheet, day


@template("Content calendar", "making", "Videos and posts from idea to published, with what's due next.", "youtube social media posts video blog podcast schedule")
def content():
    s = Sheet("Calendar", [13, 34, 15, 15, 13, 12, 32], wide=True, freeze=(6, 0))
    s.title("Content calendar", "")
    t = s.table(6, [("Goes out", "date"), ("Title", "text"), ("Where", "text", ["Video", "Short", "Post", "Blog", "Podcast", "Newsletter", "Stream"]), ("Status", "text", ["Idea", "Writing", "Recording", "Editing", "Ready", "Published"]), ("Who", "text"),
                    ("Days left", "int", '=IF(OR(A{r}="",D{r}="Published"),"",A{r}-TODAY())'), ("Link or notes", "text")],
                [[day(-5), "How I built my own server", "Video", "Published"], [day(3), "Three mistakes with backups", "Short", "Editing"], [day(10), "Budget in a spreadsheet, from zero", "Video", "Writing"], [None, "Questions from viewers", "Stream", "Idea"]], n=200)
    s.pairs("A4", [("Under way", f'=COUNTA({t["Title"]})-COUNTIF({t["Status"]},"Published")-COUNTIF({t["Status"]},"Idea")', "int total")])
    s.rule("A7:G206", '=$D7="Published"', "done")
    s.rule("A7:G206", '=AND($F7<>"",$F7<0)', "late")
    s.rule("A7:G206", '=AND($F7<>"",$F7<=3)', "soon")
    return [s]


@template("Film budget and shot list", "making", "Crew, gear, places and food for a shoot, with the shots to get.", "movie video production photography shoot screenplay")
def film():
    s = Sheet("Budget", [30, 19, 10, 13, 13, 13, 13], wide=True, freeze=(8, 0))
    s.title("Film budget", "")
    t = s.table(8, [("What", "text"), ("Kind", "text", ["Crew", "Cast", "Camera", "Light and grip", "Sound", "Places", "Costume and props", "Food", "Travel", "Editing", "Music", "Insurance", "Other"]), ("Days or how many", "general"), ("Price each", "money"),
                    ("Planned", "money", '=IF(OR(C{r}="",D{r}=""),"",C{r}*D{r})'), ("Actual", "money"), ("Difference", "money", '=IF(OR(E{r}="",F{r}=""),"",E{r}-F{r})')],
                [["Camera operator", "Crew", 2, 200, None, 400], ["Lens rental", "Camera", 2, 45], ["Lunch for six", "Food", 2, 60, None, 131]], n=100)
    s.pairs("A4", [("Planned", f'=SUM({t["Planned"]})', "money total"), ("Just in case", 0.1, "percent")], ex=False)
    s.pairs("A6", [("Planned with that", "=B4*(1+B5)", "money total")])
    s.pairs("D4", [("Spent", f'=SUM({t["Actual"]})', "money total"), ("Left", "=B6-E4", "money calc")])
    s.rule("E9:G108", '=AND($G9<>"",$G9<0)', "late")
    h = Sheet("Shots", [8, 9, 34, 15, 15, 12, 18, 9, 28], wide=True, freeze=(4, 0))
    h.title("Shot list", "", shaded=False)
    h.table(4, [("Scene", "code"), ("Shot", "code"), ("What we see", "wrap"), ("Size", "text", ["Wide", "Full", "Medium", "Close", "Very close", "Insert"]), ("Movement", "text", ["Still", "Pan", "Tilt", "Dolly", "Handheld", "Gimbal", "Drone"]), ("Lens", "text"), ("Place", "text"), ("Got it", "text", YES), ("Notes", "wrap")],
            [["1", "A", "The empty street at dawn", "Wide", "Still", "24 mm", "Main Street"], ["1", "B", "Her hand on the door", "Close", "Handheld", "85 mm", "Main Street"]], n=200)
    h.rule("A5:I204", '=$H5="Yes"', "done")
    return [s, h]


@template("Computers and network", "making", "Every machine with its address, where it is, its warranty and its last backup.", "homelab server ip address inventory it devices wifi router assets")
def devices():
    s = Sheet("Machines", [20, 15, 24, 16, 17, 20, 16, 13, 13, 13, 26], wide=True, freeze=(4, 1))
    s.title("Computers and network", "Don't write passwords here: a password manager is the place for them.")
    s.table(4, [("Name", "text"), ("Kind", "text", ["Desktop", "Laptop", "Server", "NAS", "Router", "Switch", "Wi-Fi point", "Phone", "Tablet", "Printer", "Camera", "Virtual machine", "Other"]), ("Make and model", "text"), ("System", "text"), ("IP address", "code"), ("MAC address", "code"), ("Where", "text"),
                ("Bought", "date"), ("Warranty ends", "date"), ("Last backup", "date"), ("Notes", "text")],
            [["workstation", "Desktop", "Built at home", "Rocky Linux 10", "192.168.1.10", "02:00:00:00:00:0A", "Office", day(-400), day(330), day(-2)], ["files", "NAS", "Built at home", "Rocky Linux 10", "192.168.1.20", "02:00:00:00:00:14", "Closet", day(-700), day(20), day(-45)]], n=150)
    s.rule("I5:I154", '=AND($I5<>"",$I5<TODAY())', "late")
    s.rule("I5:I154", '=AND($I5<>"",$I5-TODAY()<=60)', "soon")
    s.rule("J5:J154", '=AND($J5<>"",TODAY()-$J5>30)', "late")
    p = Sheet("Renewals", [28, 20, 13, 13, 14, 28], freeze=(6, 0))
    p.title("Domains, licenses and services", "")
    p.table(6, [("What", "text"), ("With", "text"), ("Price a year", "money"), ("Renews", "date"), ("Days left", "int", '=IF(D{r}="","",D{r}-TODAY())'), ("Notes", "text")], [["example.com", "Registrar", 12, day(25)], ["Backup storage", "Provider", 60, day(140)]], n=80)
    p.pairs("A4", [("A year", "=SUM(C7:C86)", "money total")])
    p.rule("A7:F86", '=AND($E7<>"",$E7<0)', "late")
    p.rule("A7:F86", '=AND($E7<>"",$E7<=30)', "soon")
    return [s, p]


@template("Collection", "making", "Movies, records, cards, coins: what you have, what it's worth, who borrowed it.", "collector catalog vinyl dvd blu-ray comics trading cards books games")
def collection():
    s = Sheet("Collection", [34, 16, 22, 9, 14, 12, 12, 18, 26], wide=True, freeze=(7, 1))
    s.title("Collection", "")
    t = s.table(7, [("Title or name", "text"), ("Kind", "text"), ("By or from", "text"), ("Year", "general"), ("Condition", "text", ["New", "Like new", "Good", "Fair", "Poor"]), ("Paid", "money"), ("Worth now", "money"), ("Lent to", "text"), ("Notes", "text")],
                [["Metropolis", "Blu-ray", "Fritz Lang", 1927, "Like new", 24, 22], ["Nosferatu", "DVD", "F. W. Murnau", 1922, "Good", 8, 6, "Jo"]], n=1000)
    s.pairs("A4", [("How many", f'=COUNTA({t["Title or name"]})', "int total"), ("Worth in all", f'=SUM({t["Worth now"]})', "money total")])
    s.pairs("E4", [("Paid in all", f'=SUM({t["Paid"]})', "money calc"), ("Lent out", f'=COUNTA({t["Lent to"]})', "int calc")])
    s.rule("A8:I1007", '=$H8<>""', "soon")
    return [s]


@template("Recipe cost", "making", "What a recipe costs to make, for each serving, and what to sell it for.", "baking cooking food business cottage bakery ingredients price")
def recipe():
    s = Sheet("Recipe", [26, 13, 12, 13, 13, 13], freeze=(9, 0))
    s.title("Recipe cost", "Use the same unit for the package and for what you use: both in ounces, for example.")
    t = s.table(9, [("Ingredient", "text"), ("Package costs", "money"), ("Package holds", "general"), ("Unit", "text", ["ounces", "pounds", "grams", "cups", "tablespoons", "teaspoons", "pieces"]), ("You use", "general"), ("Cost", "money", '=IF(OR(B{r}="",C{r}="",C{r}=0,E{r}=""),"",B{r}/C{r}*E{r})')],
                [["Flour", 3.49, 80, "ounces", 15], ["Sugar", 2.99, 64, "ounces", 8], ["Eggs", 3.6, 12, "pieces", 3], ["Butter", 4.79, 16, "ounces", 8]], n=40)
    s.pairs("A4", [("Makes, servings", 24, "int"), ("Other costs: box, label", 1.5, "money"), ("The whole recipe", f'=SUM({t["Cost"]})+B5', "money total"), ("Each serving", '=IF(N(B4)=0,"",B6/B4)', "money total")])
    s.pairs("D4", [("Cost, share of the price", 0.3, "percent")], ex=False)
    s.pairs("D5", [("Ask for each serving", '=IF(OR(B7="",N(E4)=0),"",B7/E4)', "money calc")])
    s.widths[3] = 24
    return [s]
