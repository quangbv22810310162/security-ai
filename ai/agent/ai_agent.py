class AIAgent:

    def analyze(self, context):

        print("\n========== AI CONTEXT ==========\n")

        print(f"Objects : {len(context.behavior_states)}")
        print(f"Events  : {len(context.events)}")
        print(f"Risks   : {len(context.risk_states)}")
        print(f"Alerts  : {len(context.alerts)}")

        print()

        for risk in context.risk_states:

            print(
                f"ID {risk.tracker_id} | "
                f"{risk.object_type.value} | "
                f"{risk.risk_level.value}"
            )

        print("\n===============================\n")