"""Smoke test: ingest sample onboarding doc and generate an employee checklist
using the Llama 8B model configured in TxtBot/config.py."""
import io
import sys
import contextlib

# Ensure repo root on path
import os
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from TxtBot.txtbot import TxtBot

DOC = os.path.join(os.path.dirname(__file__), "guides", "sample_onboarding.md")
OUT = os.path.join(os.path.dirname(__file__), "guides", "sample_employee_checklist.md")

bot = TxtBot(model="llama3.1:8b")
print("Configured model:", bot.model)

status = bot.ingest_path(DOC)
print("Ingest result:", status)
print("Store status:", bot.status())

checklist = bot.build_checklist("new hire equipment setup")
print("\n===== CHECKLIST =====\n")
print(checklist)

with open(OUT, "w", encoding="utf-8") as f:
    f.write("# New Hire Equipment Setup — Employee Checklist\n\n")
    f.write(checklist + "\n")
print("\nSaved checklist to:", OUT)
