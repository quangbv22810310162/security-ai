import threading


class RuntimeState:
    current_state = None
    default_camera_id = None
    states = {}
    lock = threading.Lock()

    @classmethod
    def configure_default(cls, camera_id):
        cls.default_camera_id = camera_id

    @classmethod
    def set(cls, camera_id, state):
        with cls.lock:
            cls.states[camera_id] = state

            if camera_id == cls.default_camera_id:
                cls.current_state = state

    @classmethod
    def get(cls, camera_id=None):
        selected_id = camera_id or cls.default_camera_id

        with cls.lock:
            return cls.states.get(selected_id)

    @classmethod
    def clear(cls, camera_id):
        with cls.lock:
            cls.states.pop(camera_id, None)

            if camera_id == cls.default_camera_id:
                cls.current_state = None
