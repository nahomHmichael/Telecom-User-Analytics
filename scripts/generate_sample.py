"""Generate synthetic session rows without drawing from the original extract."""

import csv
from pathlib import Path

COLUMNS = (
    "user_id",
    "duration_ms",
    "traffic_bytes",
    "rtt_ms",
    "retransmit_bytes",
    "throughput_kbps",
    "handset",
)


def generate(target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(COLUMNS)
        phones = ("Aster One", "Birch Two", "Cedar Three")
        for user in range(12):
            group = user // 4
            for session in range(2 + group):
                writer.writerow(
                    (
                        f"demo-{user + 1:02}",
                        45000 + group * 60000 + session * 1000,
                        120000 + group * 240000 + session * 2000 + user * 500,
                        100 - group * 25 + session + user % 4,
                        600 - group * 200 + user * 3,
                        1200 + group * 2200 + session * 70,
                        phones[group],
                    )
                )


if __name__ == "__main__":
    generate(Path("data/sample/sessions.csv"))
