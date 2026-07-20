class WebSocketManager:

    def __init__(self):
        self.connections = []

    async def connect(self, websocket, camera_ids):
        await websocket.accept()
        self.connections.append(
            {
                "websocket": websocket,
                "camera_ids": set(camera_ids)
            }
        )

    def disconnect(self, websocket):
        self.connections = [
            connection
            for connection in self.connections
            if connection["websocket"] is not websocket
        ]

    async def broadcast(self, data):
        disconnected = []
        camera_id = data.get("camera_id")

        for connection in self.connections:
            websocket = connection["websocket"]
            camera_ids = connection["camera_ids"]

            if (
                camera_id
                and "*" not in camera_ids
                and camera_id not in camera_ids
            ):
                continue

            try:
                await websocket.send_json(data)
            except Exception:
                disconnected.append(websocket)

        for websocket in disconnected:
            self.disconnect(websocket)
