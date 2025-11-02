import subprocess
import sys
from pathlib import Path


COMPOSE_FILE = Path("kafka_streaming") / "docker-compose.yml"
SERVICE = "kafka"
BOOTSTRAP = "localhost:9092"


TOPICS = [
    {
        "name": "transactions",
        "partitions": 6,
        "replication": 1,
        "configs": {
            "compression.type": "lz4",
            "retention.ms": "604800000",  # 7 days
        },
    },
    {
        "name": "fraud-predictions",
        "partitions": 3,
        "replication": 1,
        "configs": {
            "compression.type": "lz4",
            "retention.ms": "604800000",
        },
    },
]


def run(cmd: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True)


def ensure_compose_running():
    # Basic check: list services; if fails, docker or compose may not be available
    res = run(["docker", "compose", "-f", str(COMPOSE_FILE), "ps"])
    if res.returncode != 0:
        print("[ERROR] Docker Compose not available or compose file invalid.")
        print(res.stderr.strip())
        sys.exit(1)
    # Optional: ensure kafka service is up
    if SERVICE not in res.stdout:
        print("[WARN] Kafka service not listed in compose ps output.")


def create_topic(topic: dict):
    name = topic["name"]
    partitions = str(topic["partitions"])
    replication = str(topic["replication"])
    config_args = []
    for k, v in topic["configs"].items():
        config_args.extend(["--config", f"{k}={v}"])

    cmd = [
        "docker", "compose", "-f", str(COMPOSE_FILE),
        "exec", "-T", SERVICE,
        "bash", "-lc",
        " ".join([
            "kafka-topics",
            f"--bootstrap-server {BOOTSTRAP}",
            "--create",
            "--if-not-exists",
            f"--topic {name}",
            f"--partitions {partitions}",
            f"--replication-factor {replication}",
            *config_args,
        ])
    ]

    res = run(cmd)
    if res.returncode == 0:
        print(f"[OK] Topic '{name}' ensured.")
    else:
        print(f"[ERROR] Failed to create topic '{name}'.")
        print(res.stderr.strip())


def main():
    ensure_compose_running()
    for t in TOPICS:
        create_topic(t)


if __name__ == "__main__":
    main()