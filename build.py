"""
Vercel build script for ISHONCH.

1. Always collects static assets for the Vercel CDN.
2. When DATABASE_URL / POSTGRES_URL is configured, automatically runs Django
   migrations and idempotent multilingual MVP seeding so the deployment is
   immediately live and populated.
"""
import os
import subprocess
import sys


def run(cmd: list[str]):
    print(f"[ISHONCH build] Running: {' '.join(cmd)}", flush=True)
    subprocess.run(cmd, check=True)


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
        seed_cmd = [py, "manage.py", "seed_ishonch"]
        if os.environ.get("ISHONCH_SEED_DEMO_USERS", "").lower() in {"1", "true", "yes"}:
            seed_cmd.append("--with-demo-users")
        run(seed_cmd)
    else:
        print("[ISHONCH build] DATABASE_URL not set; skipping migrate & seed.", flush=True)


if __name__ == "__main__":
    main()
