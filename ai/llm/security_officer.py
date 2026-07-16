from llm.llm_response import LLMResponse


class SecurityOfficer:

    def analyze(self, behavior_states, risk_states, alerts, decisions):
        persons = [x for x in behavior_states if x.object_type.value == "person"]
        animals = [x for x in behavior_states if x.object_type.value in ["cat", "dog", "animal"]]

        high_risks = [x for x in risk_states if x.risk_level.value == "high"]
        medium_risks = [x for x in risk_states if x.risk_level.value == "medium"]

        restricted = [
            x for x in behavior_states
            if x.object_type.value == "person" and x.in_restricted_zone
        ]

        running = [
            x for x in behavior_states
            if x.object_type.value == "person" and x.status == "running"
        ]

        loitering = [
            x for x in behavior_states
            if x.object_type.value == "person" and x.is_loitering
        ]

        if high_risks:
            risk_level = "HIGH"
        elif medium_risks:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        summary_lines = []

        if persons:
            summary_lines.append(f"{len(persons)} person(s) are currently visible.")
        else:
            summary_lines.append("No person is currently visible.")

        if animals:
            summary_lines.append(f"{len(animals)} animal(s) are visible and currently treated as non-threatening.")

        if restricted:
            longest = max(restricted, key=lambda x: x.duration)
            summary_lines.append(
                f"Person ID {longest.tracker_id} is inside the restricted zone "
                f"for approximately {longest.duration:.1f} seconds."
            )

        if running:
            ids = ", ".join(str(x.tracker_id) for x in running)
            summary_lines.append(f"Running behavior detected for ID(s): {ids}.")

        if loitering:
            ids = ", ".join(str(x.tracker_id) for x in loitering)
            summary_lines.append(f"Loitering behavior detected for ID(s): {ids}.")

        if alerts:
            latest = alerts[-1]
            summary_lines.append(
                f"The latest alert was: {latest.reason}."
            )

        if risk_level == "HIGH":
            recommendation = (
                "Immediate verification is recommended. "
                "Security personnel should check the restricted area and confirm whether the access is authorized."
            )
        elif risk_level == "MEDIUM":
            recommendation = (
                "Continue monitoring the subject. "
                "Escalate if the behavior continues or if the person enters a protected zone."
            )
        else:
            recommendation = (
                "No immediate intervention is required. "
                "Continue passive monitoring."
            )

        return LLMResponse(
            risk_level=risk_level,
            summary=" ".join(summary_lines),
            recommendation=recommendation
        )