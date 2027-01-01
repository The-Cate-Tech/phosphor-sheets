# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""School and learning."""

from .. import cells
from .library import template
from .make import Sheet, day

SCALE = [("F", 0, 0), ("D", 0.6, 1), ("C", 0.7, 2), ("B", 0.8, 3), ("A", 0.9, 4)]


def _scale(s, start, row, points=False):
    """The school's own scale, smallest first, as a lookup needs it."""
    cols = [("From", "percent"), ("Letter", "text")] + ([("Points", "general")] if points else [])
    return s.table(row, cols, [[low, letter] + ([p] if points else []) for letter, low, p in SCALE], n=13, keep=3, start=start)


@template("Grade tracker", "school", "Your grade in a class, with homework, tests and the rest each counting its share.", "student college weighted average class marks")
def grades():
    s = Sheet("Grades", [30, 16, 11, 11, 11, 4, 18, 12, 12, 4, 10, 10], wide=True, freeze=(7, 0))
    s.title("Grade tracker", "Set the shares on the right first, from the class handout.")
    t = s.table(7, [("Assignment", "text"), ("Kind", "text", "$G$8:$G$15"), ("Score", "general"), ("Out of", "general"), ("Percent", "percent1", '=IF(OR(C{r}="",D{r}="",D{r}=0),"",C{r}/D{r})')],
                [["Homework 1", "Homework", 18, 20], ["Homework 2", "Homework", 20, 20], ["Quiz 1", "Quizzes", 8, 10], ["Midterm", "Tests", 84, 100], ["Final", "Tests", None, 100]], n=120)
    k = s.table(7, [("Kind", "text"), ("Share", "percent"), ("So far", "percent1", f'=IF(OR(G{{r}}="",COUNTIFS({t["Kind"]},G{{r}},{t["Percent"]},">=0")=0),"",SUMIFS({t["Score"]},{t["Kind"]},G{{r}},{t["Percent"]},">=0")/SUMIFS({t["Out of"]},{t["Kind"]},G{{r}},{t["Percent"]},">=0"))')],
                [["Homework", 0.3], ["Quizzes", 0.2], ["Tests", 0.5]], n=8, start="G")
    s.put("G16", "Adds up to", "text total")
    s.put("H16", "=SUM(H8:H15)", "percent total")
    s.put("I16", None, "text total")
    _scale(s, "K", 7)
    weight = f'SUMPRODUCT(ISNUMBER({k["So far"]})*{k["Share"]})'
    s.pairs("A4", [("Grade so far", f'=IF({weight}=0,"",SUMIF({k["So far"]},">=0",I18:I25)/{weight})', "percent1 total"), ("Letter", '=IF(B4="","",LOOKUP(B4,$K$8:$K$20,$L$8:$L$20))', "text total")])
    s.put("G17", "Worked out for the grade", "hint")
    for i in range(8):
        s.put(f"I{18 + i}", f'=IF(I{8 + i}="",0,H{8 + i}*I{8 + i})', "percent1")
    s.rule("H16", "=AND($H$16>0,ROUND($H$16,4)<>1)", "late")
    return [s]


@template("GPA calculator", "school", "Grade point average for a term and for all of them.", "college university grade point average credits transcript")
def gpa():
    s = Sheet("GPA", [32, 16, 10, 10, 11, 4, 16, 10, 11, 4, 10, 10, 10], wide=True, freeze=(6, 0))
    s.title("GPA calculator", "Change the points on the right if your school uses others.")
    s.table(6, [("Letter", "text"), ("Points", "general")], [["A+", 4], ["A", 4], ["A-", 3.7], ["B+", 3.3], ["B", 3], ["B-", 2.7], ["C+", 2.3], ["C", 2], ["C-", 1.7], ["D+", 1.3], ["D", 1], ["D-", 0.7], ["F", 0]], keep=2, n=13, start="K")
    t = s.table(6, [("Class", "text"), ("Term", "text", "$G$7:$G$18"), ("Credits", "general"), ("Grade", "text", "$K$7:$K$19"), ("Points", "number", '=IF(OR(C{r}="",D{r}=""),"",C{r}*IFERROR(INDEX($L$7:$L$19,MATCH(D{r},$K$7:$K$19,0)),0))')],
                [["English", "Fall", 3, "A-"], ["Biology", "Fall", 4, "B+"], ["History", "Spring", 3, "A"], ["Algebra", "Spring", 3]], n=80)
    s.head_row = 6
    some = f'SUMIFS({t["Credits"]},{t["Grade"]},"<>",{t["Points"]},">=0"'
    s.pairs("A4", [("GPA", f'=IF({some})=0,"",SUM({t["Points"]})/{some}))', "number total")])
    s.table(6, [("Term", "text"), ("Credits", "general", f'=IF(G{{r}}="","",{some},{t["Term"]},G{{r}}))'), ("GPA", "number", f'=IF(OR(G{{r}}="",N(H{{r}})=0),"",SUMIF({t["Term"]},G{{r}},{t["Points"]})/H{{r}})')],
            [["Fall"], ["Spring"], ["Summer"]], keep=1, n=12, start="G")
    return [s]


@template("Teacher's grade book", "school", "A class of students and their scores, with averages and letters.", "teacher homeschool students class scores marks")
def gradebook():
    n, work = 40, 15
    s = Sheet("Grade book", [26] + [9.5] * work + [11, 9, 4, 10, 10], wide=True, freeze=(5, 1))
    s.title("Teacher's grade book", "Put what each assignment is worth in row 5. An empty score isn't counted; type 0 for work not handed in.")
    names = ["Homework 1", "Quiz 1", "Essay", "Test 1"]
    a, z = cells.col_name(1), cells.col_name(work)
    avg, letter = cells.col_name(work + 1), cells.col_name(work + 2)
    s.put("A4", "Student", "text head")
    s.put("A5", "Worth", "section")
    for i in range(work):
        c = cells.col_name(1 + i)
        s.put(f"{c}4", names[i] if i < 4 else None, "num head", ex=True)
        s.put(f"{c}5", [20, 10, 50, 100][i] if i < 4 else None, "general section", ex=True)
    s.put(f"{avg}4", "Average", "num head")
    s.put(f"{letter}4", "Letter", "text head")
    s.put(f"{avg}5", None, "section")
    s.put(f"{letter}5", None, "section")
    s.head_row = 4
    kids = [["Ana", 18, 9, 44, 88], ["Ben", 15, 7, None, 71], ["Chloe", 20, 10, 48, 95], ["Dev", 12, 0, 35, 62]]
    x0 = cells.col_name(work + 4)
    x1 = cells.col_name(work + 5)
    for k in range(n):
        r = 6 + k
        given = kids[k] if k < len(kids) else []
        for i in range(work + 1):
            s.put(f"{cells.col_name(i)}{r}", given[i] if i < len(given) else None, "general" if i else "text", ex=True)
        worth = f'SUMPRODUCT(ISNUMBER({a}{r}:{z}{r})*ISNUMBER({a}$5:{z}$5),{a}$5:{z}$5)'
        s.put(f"{avg}{r}", f'=IF(OR(A{r}="",{worth}=0),"",SUMPRODUCT(ISNUMBER({a}$5:{z}$5)*1,{a}{r}:{z}{r})/{worth})', "percent1")
        s.put(f"{letter}{r}", f'=IF({avg}{r}="","",LOOKUP({avg}{r},${x0}$5:${x0}$17,${x1}$5:${x1}$17))', "text")
    end = 5 + n
    s.put(f"A{end + 1}", "Class average", "text total")
    for i in range(work):
        c = cells.col_name(1 + i)
        s.put(f"{c}{end + 1}", f'=IF(OR(COUNT({c}6:{c}{end})=0,N({c}$5)=0),"",AVERAGE({c}6:{c}{end})/{c}$5)', "percent total")
    s.put(f"{avg}{end + 1}", f'=IF(COUNT({avg}6:{avg}{end})=0,"",AVERAGE({avg}6:{avg}{end}))', "percent1 total")
    s.put(f"{letter}{end + 1}", None, "text total")
    _scale(s, x0, 4)
    s.rule(f"{avg}6:{avg}{end}", f'=AND({avg}6<>"",{avg}6<0.6)', "late")
    return [s]


@template("Class schedule", "school", "The week's classes by hour, for a wall or a binder.", "timetable student school week lessons")
def timetable():
    s = Sheet("Schedule", [12] + [19] * 5, wide=True)
    s.title("Class schedule", "", shaded=False)
    s.table(4, [("Time", "time"), ("Monday", "wrap"), ("Tuesday", "wrap"), ("Wednesday", "wrap"), ("Thursday", "wrap"), ("Friday", "wrap")],
            [[(8 + i, 0)] + ({0: ["English\nRoom 12", "Algebra", "English\nRoom 12", "Algebra", "English\nRoom 12"], 2: ["Biology", None, "Biology", "Lab"], 4: ["Lunch"] * 5}.get(i, [])) for i in range(11)], n=11, keep=1)
    return [s]


@template("Assignments", "school", "Homework, papers and tests by due date, with days left.", "homework student due dates study planner college")
def assignments():
    s = Sheet("Assignments", [18, 34, 14, 13, 10, 16, 28], wide=True, freeze=(6, 0))
    s.title("Assignments", "")
    t = s.table(6, [("Class", "text"), ("What", "text"), ("Kind", "text", ["Homework", "Reading", "Paper", "Project", "Quiz", "Test"]), ("Due", "date"), ("Days left", "int", '=IF(OR(D{r}="",F{r}="Handed in"),"",D{r}-TODAY())'), ("Status", "text", ["Not started", "Working on it", "Handed in"]), ("Notes", "text")],
                [["Biology", "Lab report", "Paper", day(2), None, "Working on it"], ["English", "Read chapters 4 to 6", "Reading", day(5), None, "Not started"], ["Algebra", "Problems, page 88", "Homework", day(-1), None, "Handed in"], ["History", "Test, unit 3", "Test", day(9), None, "Not started"]], n=200)
    s.pairs("A4", [("Still to do", f'=COUNTA({t["What"]})-COUNTIF({t["Status"]},"Handed in")', "int total")])
    s.rule("A7:G206", '=$F7="Handed in"', "done")
    s.rule("A7:G206", '=AND($E7<>"",$E7<0)', "late")
    s.rule("A7:G206", '=AND($E7<>"",$E7<=3)', "soon")
    return [s]


@template("Reading log", "school", "Books with pages, dates and stars, and the year's total.", "books library kids novels bible")
def reading():
    s = Sheet("Books", [34, 24, 9, 13, 13, 9, 9, 32], wide=True, freeze=(6, 0))
    s.title("Reading log", "")
    t = s.table(6, [("Title", "text"), ("Author", "text"), ("Pages", "int"), ("Started", "date"), ("Finished", "date"), ("Days", "int", '=IF(OR(D{r}="",E{r}=""),"",E{r}-D{r}+1)'), ("Stars", "general", ["1", "2", "3", "4", "5"]), ("What I thought", "wrap")],
                [["Pride and Prejudice", "Jane Austen", 432, day(-40), day(-18), None, 5, "Funnier than I expected"], ["Treasure Island", "Robert Louis Stevenson", 292, day(-10)]], n=200)
    s.pairs("A4", [("Books finished", f'=COUNT({t["Finished"]})', "int total")])
    s.put("D4", "Pages read", "label")
    s.put("E4", f'=SUMIF({t["Finished"]},">0",{t["Pages"]})', "int total")
    return [s]
