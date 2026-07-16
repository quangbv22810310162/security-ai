class NotificationAgent:

    def notify(self, decisions):
        for decision in decisions:
            if decision["action"] == "send_alert":
                print(
                    f"[NOTIFICATION] "
                    f"ID:{decision['tracker_id']} | "
                    f"{decision['risk_level']} | "
                    f"{decision['reason']}"
                )