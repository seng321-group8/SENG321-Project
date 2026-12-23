"""Load the demonstration data (#97, D-28).

    python manage.py seed_demo                      # load or update everything
    python manage.py seed_demo --password Secret123 # choose the demo password

Reads docs/data/advisor-seed.json: 5 departments, 44 interests and 24 advisors (ADV-01 .. ADV-24) with
their interests, years served, quota, online preference and weekly office hours. It also creates one
administrator and six students who are waiting for the first matching run.

The command can be run again: existing rows are updated, nothing is duplicated, and office hours of a seed
advisor are replaced by the ones in the file. Real advisor names and e-mails are never stored (D-28):
advisors get placeholder names such as "Advisor ADV-01" and addresses such as
advisor.adv01@ankarabilim.edu.tr. All demo accounts are verified and share one password.
"""
import json
from datetime import time
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from career_advising.domain import auth_rules
from career_advising.models import AdvisorProfile, Department, Interest, OfficeHour, StudentProfile

DEFAULT_SEED_FILE = Path(settings.BASE_DIR).parent / "docs" / "data" / "advisor-seed.json"
DEFAULT_PASSWORD = "DemoPass123"
DAYS = {"MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6, "SUN": 7}
ADMIN_EMAIL = "admin.demo@ankarabilim.edu.tr"

# Demo students: (student number, name, department, year, GPA, interests). All start unmatched.
DEMO_STUDENTS = [
    ("230000001", "Demo Student One", "Software Engineering", 3, "3.20",
     ["Artificial Intelligence", "Machine Learning"]),
    ("230000002", "Demo Student Two", "Computer Engineering", 2, "2.85",
     ["Web Development", "Cybersecurity"]),
    ("230000003", "Demo Student Three", "Industrial Engineering", 4, "3.60",
     ["Data Science and Analytics"]),
    ("230000004", "Demo Student Four", "Electrical-Electronics Engineering", 1, "3.05",
     ["Embedded Systems and IoT", "Defense Industry"]),
    ("230000005", "Demo Student Five", "Information Systems Engineering", 3, "2.40",
     ["Startups and Entrepreneurship"]),
    ("230000006", "Demo Student Six", "Software Engineering", 4, "3.90",
     ["Software Engineering", "Software Industry", "Mobile App Development"]),
]


def _time(text):
    hour, minute = text.split(":")
    return time(int(hour), int(minute))


def advisor_email(code):
    """ADV-01 -> advisor.adv01@ankarabilim.edu.tr (placeholder, D-28)."""
    return f"advisor.{code.replace('-', '').lower()}@{auth_rules.DOMAIN}"


class Command(BaseCommand):
    help = "Load departments, interests, 24 seed advisors, one administrator and demo students (D-28)."

    def add_arguments(self, parser):
        parser.add_argument("--file", default=str(DEFAULT_SEED_FILE), help="Path to advisor-seed.json")
        parser.add_argument("--password", default=DEFAULT_PASSWORD, help="Password for every demo account")
        parser.add_argument("--no-students", action="store_true", help="Do not create the demo students")
        parser.add_argument("--if-empty", action="store_true", help="Skip when the demo administrator exists")

    def handle(self, *args, **options):
        if options["if_empty"] and get_user_model().objects.filter(email=ADMIN_EMAIL).exists():
            self.stdout.write("Demo seed already present; skipping.")
            return
        path = Path(options["file"])
        if not path.exists():
            raise CommandError(f"Seed file not found: {path}")
        data = json.loads(path.read_text(encoding="utf-8"))
        password = options["password"]
        if len(password) < auth_rules.MIN_PASSWORD:
            raise CommandError(f"The password must be at least {auth_rules.MIN_PASSWORD} characters.")

        with transaction.atomic():
            departments = {name: Department.objects.get_or_create(name=name)[0] for name in data["departments"]}
            interests = self._interests(data["interests"])
            self._advisors(data["advisors"], departments, interests, password)
            self._user(ADMIN_EMAIL, "Demo Administrator", auth_rules.ADMIN, password, is_staff=True)
            if not options["no_students"]:
                self._students(departments, interests, password)

        self.stdout.write(self.style.SUCCESS(
            f"Seed loaded: {len(departments)} departments, {len(interests)} interests, "
            f"{len(data['advisors'])} advisors, 1 administrator"
            f"{'' if options['no_students'] else f', {len(DEMO_STUDENTS)} students'}. "
            f"Log in as {ADMIN_EMAIL} with the demo password."
        ))

    def _interests(self, items):
        result = {}
        for item in items:
            name = item["name"]
            interest = Interest.objects.filter(name__iexact=name).first()
            if interest is None:
                interest = Interest.objects.create(name=name, active=True)
            result[name] = interest
        return result

    def _user(self, email, full_name, role, password, is_staff=False):
        User = get_user_model()
        user, _ = User.objects.get_or_create(email=email, defaults={"username": email})
        user.username = email
        user.full_name = full_name
        user.role = role
        user.email_verified = True
        user.is_active = True
        user.is_staff = is_staff
        user.set_password(password)
        user.save()
        return user

    def _advisors(self, advisors, departments, interests, password):
        codes = [item["code"] for item in advisors]
        if len(set(codes)) != len(codes):
            raise CommandError("Advisor codes in the seed file must be unique.")
        for item in advisors:
            missing = [name for name in item["interests"] if name not in interests]
            if missing:
                raise CommandError(f"{item['code']}: unknown interests {missing}")
            user = self._user(advisor_email(item["code"]), f"Advisor {item['code']}", auth_rules.ADVISOR, password)
            profile, _ = AdvisorProfile.objects.update_or_create(
                user=user,
                defaults={
                    "department": departments[item["department"]],
                    "served_years": sorted(item["years_served"]),
                    "bio": item.get("introduction", ""),
                    "offers_online": bool(item.get("offers_online")),
                    "quota": item.get("quota", 20),
                },
            )
            profile.interests.set(interests[name] for name in item["interests"])
            wanted = {(DAYS[h["day"]], _time(h["start"]), _time(h["end"])) for h in item.get("office_hours", [])}
            for hour in profile.office_hours.all():
                # Keep hours that existing appointments point to (protected foreign key); remove the rest.
                if (hour.day_of_week, hour.start_time, hour.end_time) not in wanted and not hour.appointments.exists():
                    hour.delete()
            for day, start, end in wanted:
                OfficeHour.objects.get_or_create(advisor=profile, day_of_week=day, start_time=start, end_time=end)

    def _students(self, departments, interests, password):
        for number, name, department, year, gpa, picked in DEMO_STUDENTS:
            user = self._user(f"s{number}@{auth_rules.DOMAIN}", name, auth_rules.STUDENT, password)
            profile, _ = StudentProfile.objects.update_or_create(
                user=user,
                defaults={"department": departments[department], "year": year, "gpa": Decimal(gpa)},
            )
            profile.interests.set(interests[item] for item in picked)
