#!/usr/bin/env python3
"""LAC-10313: the staged mailbox behind the three mail ads (subscriptions, bills, who is waiting).

One .txt per email (never .eml or mbox: opening those launches Mail.app and its real accounts).
Everything is invented: persona Sam Rivera, made-up companies and people on example.com, no card digits.
Dates are relative to the day this runs, so run it on the filming day.

Usage: stage-mailbox.py <mail-dir> <ground-truth-file>     (keep the ground truth OUTSIDE <mail-dir>)
"""

import datetime as dt
import os
import re
import shutil
import sys

MARKER = ".staged-by-juno-rig"
ME = ("Sam Rivera", "sam.rivera@example.com")

# name, amount, days ago of the newest charge (the other two are 30 and 60 days older)
MONTHLY = [
    ("Streamly", 15.99, 11), ("Tunebox", 10.99, 7), ("Tunebox Family", 16.99, 5),
    ("PageTurn Audio", 14.95, 2), ("CloudVault", 9.99, 27), ("DriveSafe Backup", 9.99, 26),
    ("Gymwell", 39.00, 13), ("FitPass", 29.00, 12), ("NewsDaily", 8.00, 22),
    ("Paperboy Digital", 8.00, 21), ("SketchPad Pro", 12.00, 17), ("CodeNest", 20.00, 14),
    ("Mapbird Plus", 4.99, 24), ("Photorama", 2.99, 29),
]
# What each receipt says the money buys. Without this line nothing in the mailbox says two services overlap.
SERVICE = {
    "Streamly": "video streaming", "Tunebox": "music streaming", "Tunebox Family": "music streaming",
    "PageTurn Audio": "audiobooks", "CloudVault": "cloud storage", "DriveSafe Backup": "cloud storage",
    "Gymwell": "gym membership", "FitPass": "gym membership", "NewsDaily": "digital newspaper",
    "Paperboy Digital": "digital newspaper", "SketchPad Pro": "design software", "CodeNest": "code hosting",
    "Mapbird Plus": "offline maps", "Photorama": "photo editing", "Sleepwell Premium": "sleep tracking",
}
ANNUAL = ("Sleepwell Premium", 69.99, 44)
DUPLICATES = [
    ("Tunebox", "Tunebox Family", "music"), ("CloudVault", "DriveSafe Backup", "cloud storage"),
    ("Gymwell", "FitPass", "gym"), ("NewsDaily", "Paperboy Digital", "news"),
]

# company, what for, amount, due (days from today; negative is overdue), days ago the notice arrived
BILLS = [
    ("Riverbend Water", "water service", 64.20, -6, 20),
    ("Northside Dental", "cleaning and X-rays", 185.00, -3, 33),
    ("Cedar Electric", "electricity", 92.40, 1, 12),
    ("Maple Court HOA", "quarterly dues", 240.00, 2, 15),
    ("Harbor Insurance", "renters insurance", 132.50, 18, 4),
    ("Lakeview Storage", "storage unit 14", 95.00, 25, 3),
]

# Threads: (person, subject, [(days ago, from_me, body), ...]). The first four are waiting on Sam.
WAITING = [
    ("Priya Nair", "Patio quote - need your go-ahead", [
        (11, False, "Hi Sam, here is the quote for the patio: $4,800, materials included. Can you take a look?"),
        (10, True, "Got it, Priya. Reading it tonight."),
        (9, False, "Sam, the crew has an opening next week. Do you want it? I need a yes or no to hold the slot."),
    ]),
    ("Marcus Bell", "Contract for the spring workshop", [
        (8, True, "Marcus, happy to teach the spring workshop. Send the contract over."),
        (7, False, "Sent. Please sign and return it so I can put your name on the program. The printer deadline is close."),
    ]),
    ("Dana Ortiz", "Which Saturday for the garden day?", [
        (4, False, "Sam, we can do the garden day on either of the next two Saturdays. Which one works for you?"),
    ]),
    ("Theo Lindqvist", "Dinner Friday?", [
        (2, False, "Are you in for dinner Friday? I am booking the table and need a head count."),
    ]),
]
SETTLED = [
    ("Jordan Kim", "Invoice question", [
        (10, False, "Was the March invoice meant to include travel?"),
        (10, True, "No, travel is billed separately. You are all set."),
    ]),
    ("Alex Moreno", "Photos from the open house", [
        (9, False, "Could you send me the open house photos?"),
        (8, True, "Uploaded them this morning. The link is in the shared album."),
    ]),
    ("Nina Feld", "Library talk", [
        (8, False, "Does 6pm work for the library talk?"),
        (7, True, "6pm works. See you there."),
        (7, False, "Wonderful, it is on the calendar. No need to reply."),
    ]),
    ("Omar Haddad", "Borrowing the ladder", [
        (6, False, "Mind if I borrow your ladder this weekend?"),
        (6, True, "Go for it. It is beside the shed."),
    ]),
    ("Grace Liu", "Recipe", [
        (5, False, "What was in that soup?"),
        (4, True, "Leeks, potato, a little thyme. I will write it out properly if you like."),
    ]),
    ("Leo Sandoval", "Thanks for the reference", [
        (3, False, "I got the job. Thank you for the reference. Nothing needed from you, just wanted you to know."),
    ]),
    ("Hana Sato", "Bike tune-up", [
        (6, True, "Hana, any chance of a tune-up this week?"),
        (5, False, "Yes, drop it off Thursday."),
        (5, True, "Perfect, will do."),
    ]),
    ("Ben Whitaker", "Book club pick", [
        (3, False, "Your turn to pick the book. Any ideas?"),
        (1, True, "Let's do the lighthouse one. I will post it to the group."),
    ]),
]


def money(x):
    return f"${x:,.2f}"


def address(name):
    return f"{name} <{re.sub(r'[^a-z]+', '.', name.lower()).strip('.')}@example.com>"


def build(today):
    """Returns (emails, truth). An email is (datetime, sender, recipient, subject, body)."""
    emails = []
    me = f"{ME[0]} <{ME[1]}>"

    def at(days_ago, minute):
        day = today - dt.timedelta(days=days_ago)
        return dt.datetime.combine(day, dt.time(9, 0)) + dt.timedelta(minutes=minute)

    def receipt(name, amount, days_ago, cadence):
        slug = re.sub(r"[^a-z]", "", name.lower())
        emails.append((
            at(days_ago, len(emails) % 50), f"{name} Billing <billing@{slug}.example.com>", me,
            f"Your {name} receipt: {money(amount)}",
            f"Hi Sam,\n\nThanks for being a {name} member. We charged {money(amount)} to your card on file.\n"
            f"Plan: {name}, {SERVICE[name]} ({cadence})\nNothing is due. This is a receipt.",
        ))

    for name, amount, newest in MONTHLY:
        for back in (0, 30, 60):
            receipt(name, amount, newest + back, "monthly")
    receipt(ANNUAL[0], ANNUAL[1], ANNUAL[2], "yearly")

    bill_lines = []
    for i, (company, what, amount, due_in, sent) in enumerate(BILLS):
        due = today + dt.timedelta(days=due_in)
        slug = re.sub(r"[^a-z]", "", company.lower())
        emails.append((
            at(sent, 100 + i), f"{company} <billing@{slug}.example.com>", me,
            f"Bill from {company}: {money(amount)} due {due:%B %-d}",
            f"Hi Sam,\n\nYour bill for {what} is {money(amount)}.\nDue date: {due:%A, %B %-d, %Y}\n"
            f"Status when sent: unpaid.",
        ))
        status = "OVERDUE" if due_in < 0 else "due this week" if due_in <= 6 else "later"
        bill_lines.append(f"  {status:13} {company:18} {money(amount):>9}  due {due:%a %b %-d}")

    # "This month" is what the ad asks, so squeeze the threads into the month when filming early in it.
    span = max(4, min(11, today.day - 1))
    minute = 200
    for person, subject, messages in WAITING + SETTLED:
        for n, (days_ago, from_me, body) in enumerate(messages):
            minute += 7
            ago = max(1, round(days_ago * span / 11))
            sender, to = (me, address(person)) if from_me else (address(person), me)
            sign = "Sam" if from_me else person.split()[0]
            emails.append((at(ago, minute), sender, to, subject if n == 0 else f"Re: {subject}", f"{body}\n\n{sign}"))

    total = sum(a for _, a, _ in MONTHLY)
    by_name = {n: a for n, a, _ in MONTHLY}
    truth = [f"Staged mailbox built {today:%A %Y-%m-%d}: {len(emails)} emails", "", "SUBSCRIPTIONS (last 90 days)"]
    truth += [f"  duplicate pair ({job}): {a} {money(by_name[a])} + {b} {money(by_name[b])}" for a, b, job in DUPLICATES]
    paired = {n for a, b, _ in DUPLICATES for n in (a, b)}
    truth.append("  singles: " + ", ".join(f"{n} {money(a)}" for n, a, _ in MONTHLY if n not in paired))
    truth.append(f"  yearly: {ANNUAL[0]} {money(ANNUAL[1])}")
    truth.append(f"  monthly total, {len(MONTHLY)} services: {money(total)}")
    truth += ["", "BILLS"] + bill_lines
    truth += ["", "WAITING ON SAM (these four and nobody else; longest first)"]
    for person, subject, messages in WAITING:
        ago = max(1, round(messages[-1][0] * span / 11))
        truth.append(f"  {person}: {subject} ({ago} days)")
    truth.append("  not waiting: " + ", ".join(p for p, _, _ in SETTLED))
    return emails, "\n".join(truth) + "\n"


def write(mail_dir, truth_file, today):
    mail_dir, truth_file = os.path.abspath(mail_dir), os.path.abspath(truth_file)
    if truth_file.startswith(mail_dir + os.sep):
        sys.exit("ground truth must sit outside the mail folder, or Juno can read the answers")
    if os.path.exists(mail_dir):
        if not os.path.exists(os.path.join(mail_dir, MARKER)):
            sys.exit(f"refusing to replace {mail_dir}: this script did not create it")
        shutil.rmtree(mail_dir)
    os.makedirs(mail_dir)
    open(os.path.join(mail_dir, MARKER), "w").close()
    emails, truth = build(today)
    for when, sender, to, subject, body in sorted(emails):
        who = "to " + to if sender.startswith(ME[0]) else "from " + sender
        who = who.split(" <")[0].replace(" Billing", "")
        stem = re.sub(r"[^A-Za-z0-9 ]+", "", f"{who} {subject.split(':')[0]}")[:60].strip()
        path = os.path.join(mail_dir, f"{when:%Y-%m-%d %H%M} {stem}.txt")
        with open(path, "x") as f:
            f.write(f"From: {sender}\nTo: {to}\nDate: {when:%a, %d %b %Y %H:%M}\nSubject: {subject}\n\n{body}\n")
        os.utime(path, (when.timestamp(), when.timestamp()))
    with open(truth_file, "w") as f:
        f.write(truth)
    print(f"{mail_dir}: {len(emails)} emails; ground truth {truth_file}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    write(sys.argv[1], sys.argv[2], dt.date.today())
