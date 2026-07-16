class EventBus:

    def __init__(self):
        self.subscribers = []

    def subscribe(self, handler):
        self.subscribers.append(handler)

    async def publish(self, event_type, payload):
        for handler in self.subscribers:
            await handler(event_type, payload)