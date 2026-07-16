from agent.security_context import SecurityContext


class ContextBuilder:

    def build(
        self,
        behavior_states,
        events,
        risk_states,
        alerts
    ):

        return SecurityContext(
            behavior_states=behavior_states,
            events=events,
            risk_states=risk_states,
            alerts=alerts
        )