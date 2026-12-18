"""
Vercel build script for ISHONCH.

1. Always collects static assets for the Vercel CDN.
2. When DATABASE_URL / POSTGRES_URL is configured, runs Django migrations and
   seeds MVP content if not already present (or when ISHONCH_FORCE_SEED=true).
"""
import os
import subprocess
import sys


def run(cmd: list[str]):
    print(f"[ISHONCH build] Running: {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, check=True)


def needs_seed(py: str) -> bool:
    if os.environ.get("ISHONCH_FORCE_SEED", "").lower() in {"1", "true", "yes"}:
        return True
    check_code = (
        "import os, django; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); "
        "django.setup(); from apps.learning.models import Course; "
        "from apps.simulations.models import Simulation; "
        "print('SEEDED' if Course.objects.count() >= 5 and Simulation.objects.count() >= 14 else 'EMPTY')"
    )
    res = subprocess.run([py, "-c", check_code], capture_output=True, text=True)
    return "SEEDED" not in (res.stdout or "")


def main():
    py = sys.executable
    run([py, "manage.py", "collectstatic", "--noinput"])

    has_db = bool(
        os.environ.get("DATABASE_URL")
        or os.environ.get("POSTGRES_URL")
        or os.environ.get("POSTGRES_PRISMA_URL")
    )
    if has_db:
        run([py, "manage.py", "migrate", "--noinput"])
        if needs_seed(py):
            seed_cmd = [py, "manage.py", "seed_ishonch"]
            if os.environ.get("ISHONCH_SEED_DEMO_USERS", "").lower() in {"1", "true", "yes"}:
                seed_cmd.append("--with-demo-users")
            run(seed_cmd)
        else:
            print("[ISHONCH build] Content already seeded; skipping seed_ishonch.", flush=True)
    else:
        print("[ISHONCH build] DATABASE_URL not set; skipping migrate & seed.", flush=True)


if __name__ == "__main__":
    main()
