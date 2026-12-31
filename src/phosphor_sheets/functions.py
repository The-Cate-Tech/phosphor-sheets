# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""The functions people actually use, in plain words.

The engine knows about 500 functions. This is the list the Functions window shows first: what
each one is for, how it is written, and one example to copy. The words are Sheets' own. Any
other function still works when typed; this list is help, not a limit.

(name, group, how it is written, what it does, example)
"""

from __future__ import annotations

FUNCTIONS: list[tuple[str, str, str, str, str]] = [
    # Adding up and counting
    ("SUM", "Add and count", "SUM(range)", "Adds up the numbers.", "=SUM(B2:B20)"),
    ("AVERAGE", "Add and count", "AVERAGE(range)", "The average: the sum divided by how many numbers there are.", "=AVERAGE(B2:B20)"),
    ("COUNT", "Add and count", "COUNT(range)", "How many cells hold a number.", "=COUNT(B2:B20)"),
    ("COUNTA", "Add and count", "COUNTA(range)", "How many cells hold anything at all.", "=COUNTA(A2:A20)"),
    ("COUNTBLANK", "Add and count", "COUNTBLANK(range)", "How many cells are empty.", "=COUNTBLANK(C2:C20)"),
    ("MAX", "Add and count", "MAX(range)", "The largest number.", "=MAX(B2:B20)"),
    ("MIN", "Add and count", "MIN(range)", "The smallest number.", "=MIN(B2:B20)"),
    ("MEDIAN", "Add and count", "MEDIAN(range)", "The middle number when they are put in order. One huge value doesn't pull it the way it pulls an average.", "=MEDIAN(B2:B20)"),
    ("PRODUCT", "Add and count", "PRODUCT(range)", "Multiplies the numbers together.", "=PRODUCT(B2:B4)"),
    ("SUMIF", "Add and count", "SUMIF(where to look, what to look for, what to add)", "Adds up only the rows that match.", '=SUMIF(A2:A20,"Rent",B2:B20)'),
    ("SUMIFS", "Add and count", "SUMIFS(what to add, where 1, what 1, where 2, what 2, …)", "Adds up the rows that match every condition.", '=SUMIFS(C2:C20,A2:A20,"Rent",B2:B20,">100")'),
    ("COUNTIF", "Add and count", "COUNTIF(range, what to look for)", "How many cells match.", '=COUNTIF(A2:A20,"Paid")'),
    ("COUNTIFS", "Add and count", "COUNTIFS(where 1, what 1, where 2, what 2, …)", "How many rows match every condition.", '=COUNTIFS(A2:A20,"Paid",B2:B20,">100")'),
    ("AVERAGEIF", "Add and count", "AVERAGEIF(where to look, what to look for, what to average)", "The average of only the rows that match.", '=AVERAGEIF(A2:A20,"Food",B2:B20)'),
    ("SUBTOTAL", "Add and count", "SUBTOTAL(9, range)", "Adds up only the rows a filter is showing. 9 is sum, 1 average, 2 count, 4 largest, 5 smallest.", "=SUBTOTAL(9,B2:B200)"),
    ("SUMPRODUCT", "Add and count", "SUMPRODUCT(range 1, range 2)", "Multiplies the ranges row by row and adds up the results: quantity times price, all the way down.", "=SUMPRODUCT(B2:B20,C2:C20)"),
    # Rounding and arithmetic
    ("ROUND", "Numbers", "ROUND(number, decimal places)", "Rounds to that many decimal places. 0 gives a whole number.", "=ROUND(B2*0.0725,2)"),
    ("ROUNDUP", "Numbers", "ROUNDUP(number, decimal places)", "Always rounds away from zero.", "=ROUNDUP(B2/12,0)"),
    ("ROUNDDOWN", "Numbers", "ROUNDDOWN(number, decimal places)", "Always rounds towards zero.", "=ROUNDDOWN(B2,0)"),
    ("INT", "Numbers", "INT(number)", "The whole number below it.", "=INT(7.8)"),
    ("ABS", "Numbers", "ABS(number)", "The number without its minus sign.", "=ABS(B2-C2)"),
    ("MOD", "Numbers", "MOD(number, divisor)", "What is left over after dividing.", "=MOD(17,5)"),
    ("POWER", "Numbers", "POWER(number, power)", "The number raised to a power. The ^ sign does the same.", "=POWER(1.05,10)"),
    ("SQRT", "Numbers", "SQRT(number)", "The square root.", "=SQRT(144)"),
    ("RAND", "Numbers", "RAND()", "A random number between 0 and 1, new every time the sheet recalculates.", "=RAND()"),
    ("RANDBETWEEN", "Numbers", "RANDBETWEEN(lowest, highest)", "A random whole number between the two.", "=RANDBETWEEN(1,6)"),
    ("CEILING", "Numbers", "CEILING(number, step)", "Rounds up to the next step, such as the next 5 or the next 0.25.", "=CEILING(B2,0.25)"),
    ("FLOOR", "Numbers", "FLOOR(number, step)", "Rounds down to the step below.", "=FLOOR(B2,5)"),
    # Deciding
    ("IF", "Decide", "IF(test, value if true, value if false)", "One thing if the test is true, another if it isn't.", '=IF(B2>100,"Over","OK")'),
    ("IFS", "Decide", "IFS(test 1, value 1, test 2, value 2, …)", "The value that goes with the first test that is true.", '=IFS(B2>=90,"A",B2>=80,"B",B2>=70,"C",TRUE,"F")'),
    ("AND", "Decide", "AND(test 1, test 2, …)", "True only when every test is true.", "=AND(B2>0,C2>0)"),
    ("OR", "Decide", "OR(test 1, test 2, …)", "True when at least one test is true.", '=OR(A2="Rent",A2="Mortgage")'),
    ("NOT", "Decide", "NOT(test)", "Turns true into false and false into true.", "=NOT(ISBLANK(A2))"),
    ("IFERROR", "Decide", "IFERROR(formula, value if it fails)", "Shows something of your choosing in place of an error such as #DIV/0!.", "=IFERROR(B2/C2,0)"),
    ("IFNA", "Decide", "IFNA(formula, value if not found)", "Shows something of your choosing when a lookup finds nothing.", '=IFNA(VLOOKUP(A2,Prices!A:B,2,FALSE),"Not listed")'),
    ("ISBLANK", "Decide", "ISBLANK(cell)", "True when the cell is empty.", "=ISBLANK(A2)"),
    ("ISNUMBER", "Decide", "ISNUMBER(cell)", "True when the cell holds a number.", "=ISNUMBER(B2)"),
    ("ISTEXT", "Decide", "ISTEXT(cell)", "True when the cell holds text.", "=ISTEXT(B2)"),
    ("SWITCH", "Decide", "SWITCH(value, case 1, result 1, case 2, result 2, …, otherwise)", "Picks the result that goes with the matching case.", '=SWITCH(A2,"S","Small","M","Medium","L","Large","?")'),
    # Looking things up
    ("VLOOKUP", "Look up", "VLOOKUP(what to find, table, column number, FALSE)", "Finds a value in the first column of a table and gives back what is in another column of that row. FALSE means an exact match.", "=VLOOKUP(A2,Prices!A:C,3,FALSE)"),
    ("XLOOKUP", "Look up", "XLOOKUP(what to find, where to look, what to give back, if not found)", "Finds a value in one range and gives back what sits beside it in another. Easier than VLOOKUP: no counting of columns.", '=XLOOKUP(A2,Prices!A:A,Prices!C:C,"Not listed")'),
    ("HLOOKUP", "Look up", "HLOOKUP(what to find, table, row number, FALSE)", "Like VLOOKUP for a table that runs across.", "=HLOOKUP(B1,A5:M7,3,FALSE)"),
    ("INDEX", "Look up", "INDEX(range, row, column)", "What is at that row and column of the range.", "=INDEX(B2:D20,3,2)"),
    ("MATCH", "Look up", "MATCH(what to find, range, 0)", "The position of a value in a range. 0 means an exact match.", '=MATCH("Rent",A2:A20,0)'),
    ("CHOOSE", "Look up", "CHOOSE(number, value 1, value 2, …)", "The value at that place in the list.", '=CHOOSE(B2,"Low","Medium","High")'),
    ("INDIRECT", "Look up", "INDIRECT(text)", "Uses text as a cell address.", '=INDIRECT("B"&A1)'),
    ("OFFSET", "Look up", "OFFSET(start, rows down, columns across)", "The cell that many rows and columns away from the start.", "=OFFSET(A1,2,1)"),
    ("UNIQUE", "Look up", "UNIQUE(range)", "Each different value once.", "=UNIQUE(A2:A200)"),
    ("FILTER", "Look up", "FILTER(range, condition)", "Only the rows that meet the condition.", '=FILTER(A2:C200,B2:B200="Paid")'),
    ("SORT", "Look up", "SORT(range, column number, 1 or -1)", "The range in order, without changing the original. 1 is smallest first, -1 largest first.", "=SORT(A2:C200,2,-1)"),
    # Text
    ("CONCAT", "Text", "CONCAT(text 1, text 2, …)", "Joins texts into one. The & sign does the same.", '=CONCAT(A2," ",B2)'),
    ("TEXTJOIN", "Text", "TEXTJOIN(separator, TRUE, range)", "Joins texts with something between them, skipping empty cells.", '=TEXTJOIN(", ",TRUE,A2:A10)'),
    ("LEFT", "Text", "LEFT(text, how many)", "The first characters.", "=LEFT(A2,3)"),
    ("RIGHT", "Text", "RIGHT(text, how many)", "The last characters.", "=RIGHT(A2,4)"),
    ("MID", "Text", "MID(text, start, how many)", "Characters from the middle.", "=MID(A2,5,2)"),
    ("LEN", "Text", "LEN(text)", "How many characters.", "=LEN(A2)"),
    ("TRIM", "Text", "TRIM(text)", "Removes spaces from the ends and doubles in between.", "=TRIM(A2)"),
    ("UPPER", "Text", "UPPER(text)", "ALL CAPITALS.", "=UPPER(A2)"),
    ("LOWER", "Text", "LOWER(text)", "all small letters.", "=LOWER(A2)"),
    ("PROPER", "Text", "PROPER(text)", "A Capital At The Start Of Each Word.", "=PROPER(A2)"),
    ("FIND", "Text", "FIND(what, text)", "Where one text starts inside another. Capital letters matter.", '=FIND("@",A2)'),
    ("SEARCH", "Text", "SEARCH(what, text)", "Like FIND, but capital letters don't matter.", '=SEARCH("inc",A2)'),
    ("SUBSTITUTE", "Text", "SUBSTITUTE(text, old, new)", "Swaps one piece of text for another.", '=SUBSTITUTE(A2,"-","")'),
    ("REPLACE", "Text", "REPLACE(text, start, how many, new)", "Swaps characters at a position.", '=REPLACE(A2,1,3,"XXX")'),
    ("TEXT", "Text", "TEXT(number, format)", "A number or date as text in the form you give.", '=TEXT(B2,"$#,##0.00")'),
    ("VALUE", "Text", "VALUE(text)", "Turns text that looks like a number into a number.", "=VALUE(A2)"),
    ("EXACT", "Text", "EXACT(text 1, text 2)", "True when two texts are the same, capitals included.", "=EXACT(A2,B2)"),
    ("REPT", "Text", "REPT(text, times)", "Repeats a text.", '=REPT("*",B2)'),
    # Dates and times
    ("TODAY", "Dates and times", "TODAY()", "Today's date, new each day.", "=TODAY()"),
    ("NOW", "Dates and times", "NOW()", "The date and time right now.", "=NOW()"),
    ("DATE", "Dates and times", "DATE(year, month, day)", "A date from its three parts.", "=DATE(2027,1,15)"),
    ("YEAR", "Dates and times", "YEAR(date)", "The year of a date.", "=YEAR(A2)"),
    ("MONTH", "Dates and times", "MONTH(date)", "The month of a date, 1 to 12.", "=MONTH(A2)"),
    ("DAY", "Dates and times", "DAY(date)", "The day of the month.", "=DAY(A2)"),
    ("WEEKDAY", "Dates and times", "WEEKDAY(date)", "The day of the week as a number: 1 is Sunday.", "=WEEKDAY(A2)"),
    ("WEEKNUM", "Dates and times", "WEEKNUM(date)", "The week of the year.", "=WEEKNUM(A2)"),
    ("DAYS", "Dates and times", "DAYS(end date, start date)", "How many days lie between two dates.", "=DAYS(B2,A2)"),
    ("DATEDIF", "Dates and times", 'DATEDIF(start, end, "y")', 'Whole years ("y"), months ("m") or days ("d") between two dates. Good for ages.', '=DATEDIF(A2,TODAY(),"y")'),
    ("EDATE", "Dates and times", "EDATE(date, months)", "The same day that many months later (or earlier, with a minus).", "=EDATE(A2,3)"),
    ("EOMONTH", "Dates and times", "EOMONTH(date, months)", "The last day of the month, that many months on.", "=EOMONTH(A2,0)"),
    ("NETWORKDAYS", "Dates and times", "NETWORKDAYS(start, end)", "Working days between two dates, without weekends.", "=NETWORKDAYS(A2,B2)"),
    ("WORKDAY", "Dates and times", "WORKDAY(start, days)", "The date that many working days later.", "=WORKDAY(A2,10)"),
    ("HOUR", "Dates and times", "HOUR(time)", "The hour of a time.", "=HOUR(A2)"),
    ("MINUTE", "Dates and times", "MINUTE(time)", "The minutes of a time.", "=MINUTE(A2)"),
    ("TIME", "Dates and times", "TIME(hour, minute, second)", "A time from its three parts.", "=TIME(14,30,0)"),
    # Money
    ("PMT", "Money", "PMT(rate per period, number of payments, amount borrowed)", "The payment on a loan. For monthly payments divide the yearly rate by 12. The result is negative because it is money going out.", "=PMT(0.06/12,60,20000)"),
    ("FV", "Money", "FV(rate per period, number of payments, payment)", "What regular savings grow to.", "=FV(0.04/12,120,-200)"),
    ("PV", "Money", "PV(rate per period, number of payments, payment)", "What a run of future payments is worth today.", "=PV(0.05/12,36,-300)"),
    ("NPER", "Money", "NPER(rate per period, payment, amount borrowed)", "How many payments it takes to pay off a loan.", "=NPER(0.06/12,-400,20000)"),
    ("RATE", "Money", "RATE(number of payments, payment, amount borrowed)", "The interest rate per period of a loan.", "=RATE(60,-386.66,20000)*12"),
    ("IPMT", "Money", "IPMT(rate, which payment, number of payments, amount)", "The interest part of one loan payment.", "=IPMT(0.06/12,1,60,20000)"),
    ("PPMT", "Money", "PPMT(rate, which payment, number of payments, amount)", "The part of one loan payment that pays the loan down.", "=PPMT(0.06/12,1,60,20000)"),
    ("NPV", "Money", "NPV(rate, range of cash flows)", "What a series of future amounts is worth today.", "=NPV(0.08,B2:B6)"),
    ("IRR", "Money", "IRR(range of cash flows)", "The yearly return of a series of amounts, the first one usually negative.", "=IRR(B2:B7)"),
    # Statistics
    ("STDEV", "Statistics", "STDEV(range)", "How spread out the numbers are, from a sample.", "=STDEV(B2:B50)"),
    ("VAR", "Statistics", "VAR(range)", "The variance of a sample.", "=VAR(B2:B50)"),
    ("MODE", "Statistics", "MODE(range)", "The number that turns up most often.", "=MODE(B2:B50)"),
    ("LARGE", "Statistics", "LARGE(range, which)", "The second largest, third largest and so on.", "=LARGE(B2:B50,2)"),
    ("SMALL", "Statistics", "SMALL(range, which)", "The second smallest, third smallest and so on.", "=SMALL(B2:B50,2)"),
    ("RANK", "Statistics", "RANK(number, range)", "Where a number stands among the others; 1 is the largest.", "=RANK(B2,B$2:B$50)"),
    ("PERCENTILE", "Statistics", "PERCENTILE(range, fraction)", "The value below which that share of the numbers falls. 0.9 is the 90th percentile.", "=PERCENTILE(B2:B50,0.9)"),
    ("CORREL", "Statistics", "CORREL(range 1, range 2)", "How closely two sets of numbers move together, from -1 to 1.", "=CORREL(A2:A50,B2:B50)"),
    ("FORECAST", "Statistics", "FORECAST(new x, known ys, known xs)", "Extends a straight-line trend to a new point.", "=FORECAST(13,B2:B13,A2:A13)"),
]

GROUPS = ["Add and count", "Numbers", "Decide", "Look up", "Text", "Dates and times", "Money", "Statistics"]

# What other programs and everyday speech call these, for the search box.
WORDS = {
    "SUM": "total add plus", "AVERAGE": "mean", "COUNTIF": "how many tally", "VLOOKUP": "find match lookup table", "XLOOKUP": "find match lookup",
    "IF": "condition when then else", "IFERROR": "hide error div/0", "CONCAT": "join combine merge text concatenate", "TEXTJOIN": "join combine list",
    "TRIM": "spaces clean", "PMT": "loan mortgage payment car", "FV": "savings interest grow", "TODAY": "date now current", "DATEDIF": "age difference between dates",
    "ROUND": "decimals cents", "SUMIF": "total by category conditional", "UNIQUE": "duplicates distinct", "SUBTOTAL": "filtered visible", "MEDIAN": "middle typical",
    "NETWORKDAYS": "business days", "MAX": "highest biggest top", "MIN": "lowest smallest", "LEFT": "first characters split", "RIGHT": "last characters",
    "SUBSTITUTE": "replace remove characters", "PROPER": "capitalize title case names", "RANDBETWEEN": "dice random pick", "EOMONTH": "end of month",
}


def search(words: str) -> list[tuple[str, str, str, str, str]]:
    """Functions whose name, purpose or everyday words match, best first."""
    asked = [w for w in words.lower().replace(",", " ").split() if w]
    if not asked:
        return list(FUNCTIONS)
    scored = []
    for f in FUNCTIONS:
        name, everyday, about = f[0].lower(), WORDS.get(f[0], "").lower().split(), f"{f[3]} {f[1]}".lower()
        # The everyday word for a function counts for more than a word that happens to be in a name:
        # "total" should find SUM before SUBTOTAL.
        score = sum(6 if name == w else 5 if w in everyday else 4 if name.startswith(w) else 2 if w in name or w in about else -4 for w in asked)
        if score > 0:
            scored.append((score, f))
    scored.sort(key=lambda t: -t[0])
    return [f for _, f in scored]
