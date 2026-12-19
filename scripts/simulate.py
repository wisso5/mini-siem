"""Simulateur de trafic pour mini-siem : trafic normal puis attaque brute force."""
import argparse
import json
import random
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

USERS = ["alice", "bob", "carol", "dave", "admin"]


def call(base, path, payload=None):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(
        base + path, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as err:
        return err.code, None


def event(base, ip, user, success):
    payload = {
        "ip": ip,
        "user": user,
        "success": success,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return call(base, "/events", payload)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://localhost:8000")
    parser.add_argument("--delay", type=float, default=0.2)
    parser.add_argument("--attacks", type=int, default=8, help="échecs de l'attaquant")
    args = parser.parse_args()

    print("1/3 Trafic normal (20 IP, peu d'échecs)...")
    for i in range(1, 21):
        for _ in range(random.randint(1, 3)):
            event(args.url, f"10.0.0.{i}", random.choice(USERS), random.random() > 0.2)
            time.sleep(args.delay)

    print(f"2/3 Attaque brute force depuis 203.0.113.50 ({args.attacks} échecs)...")
    for _ in range(args.attacks):
        event(args.url, "203.0.113.50", "admin", False)
        time.sleep(args.delay)

    print("3/3 Résultat :")
    print("alertes :", json.dumps(call(args.url, "/alerts")[1], indent=2))
    print("stats   :", json.dumps(call(args.url, "/stats")[1], indent=2))


if __name__ == "__main__":
    main()