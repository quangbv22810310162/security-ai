from llm.llm_response import LLMResponse


class SecurityOfficer:

    def analyze(self, behavior_states, risk_states, alerts, decisions):
        persons = [x for x in behavior_states if x.object_type.value == "person"]
        animals = [x for x in behavior_states if x.object_type.value in ["cat", "dog", "animal"]]

        critical_risks = [
            x for x in risk_states
            if x.risk_level.value == "critical"
        ]
        high_risks = [x for x in risk_states if x.risk_level.value == "high"]
        medium_risks = [x for x in risk_states if x.risk_level.value == "medium"]

        falls = [
            x for x in persons
            if getattr(x, "action", "normal") == "fall_detected"
        ]
        lying = [
            x for x in persons
            if getattr(x, "action", "normal") == "lying_still"
        ]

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

        if critical_risks:
            risk_level = "CRITICAL"
        elif high_risks:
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

        if falls:
            ids = ", ".join(str(x.tracker_id) for x in falls)
            summary_lines.append(f"Fall detected for person ID(s): {ids}.")

        if lying:
            longest = max(
                lying,
                key=lambda x: getattr(x, "action_duration", 0.0)
            )
            summary_lines.append(
                f"Person ID {longest.tracker_id} has been lying still for "
                f"approximately "
                f"{getattr(longest, 'action_duration', 0.0):.1f} seconds."
            )

        if alerts:
            latest = alerts[-1]
            summary_lines.append(
                f"The latest alert was: {latest.reason}."
            )

        if risk_level == "CRITICAL":
            recommendation = (
                "Verify a possible medical emergency immediately. "
                "Contact on-site security or emergency support and keep "
                "the camera view under continuous observation."
            )
        elif risk_level == "HIGH":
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
