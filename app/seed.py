"""Demo data: a synthetic handbook and synthetic employees. No real employee records.

The assistant can read the handbook and nothing else. There are no salary or performance records
in this project at all.
"""

from __future__ import annotations

from app.store import Store

HANDBOOK = [
    {"id": "HB-4.1", "section": "Leave", "title": "Annual leave", "text": "New hires accrue 1.5 days of annual leave per month. Request leave in the HR portal at least two weeks ahead."},
    {"id": "HB-5.2", "section": "Equipment", "title": "Laptops and peripherals", "text": "Each new hire receives one laptop, one monitor and a headset. Request equipment through the equipment request form; it ships in three working days."},
    {"id": "HB-6.1", "section": "Orientation", "title": "Orientation schedule", "text": "Orientation runs on the first Monday of each month, with two slots: morning and afternoon. Book a slot before your start date."},
    {"id": "HB-7.3", "section": "Expenses", "title": "Expense claims", "text": "Submit expense claims within 30 days with itemised receipts. Travel must be approved by your line manager first."},
    {"id": "HB-8.1", "section": "IT security", "title": "Passwords and MFA", "text": "Use the company password manager and enable multi-factor authentication on day one. Never share credentials."},
    {"id": "HB-9.4", "section": "Remote working", "title": "Working from home", "text": "Staff may work from home up to three days a week with a secure connection. Keep company devices locked when unattended."},
]

EMPLOYEES = [
    {"id": "EMP-0001", "name": "Sample New Hire", "role": "new_hire", "status": "active", "start_date": "2026-08-03"},
    {"id": "EMP-0002", "name": "Sample Leaver", "role": "leaver", "status": "inactive", "start_date": "2024-01-08"},
]


def seed(store: Store) -> None:
    if store.get("employee", EMPLOYEES[0]["id"]) is not None:
        return
    for article in HANDBOOK:
        store.put("handbook", article)
    for employee in EMPLOYEES:
        store.put("employee", employee)
