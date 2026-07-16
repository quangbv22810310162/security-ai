import sys
from pathlib import Path
from datetime import datetime

sys.path.append(str(Path(__file__).resolve().parents[1]))

from storage.alert_reader import AlertReader


reader = AlertReader()
alerts = reader.get_latest(20)

for alert in alerts:
    alert_id, tracker_id, object_type, risk_level, score, reason, timestamp = alert

    time_text = datetime.fromtimestamp(timestamp).strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    print(
        f"{time_text} | "
        f"ID {tracker_id} | "
        f"{object_type} | "
        f"{risk_level} | "
        f"{score:.1f} | "
        f"{reason}"
    )