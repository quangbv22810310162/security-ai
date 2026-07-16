import math


class StateUpdater:

    def update_position(self, tracked_object, center, current_time):
        tracked_object.center = center
        tracked_object.last_seen = current_time

        tracked_object.history.append(center)

        if len(tracked_object.history) > 50:
            tracked_object.history.pop(0)

    def update_motion(self, tracked_object, current_time):
        tracked_object.duration = (
            current_time - tracked_object.first_seen
        )

        speed = 0.0

        if len(tracked_object.history) >= 2:
            prev_x, prev_y = tracked_object.history[-2]
            curr_x, curr_y = tracked_object.history[-1]

            distance = math.sqrt(
                (curr_x - prev_x) ** 2 +
                (curr_y - prev_y) ** 2
            )

            delta_time = current_time - tracked_object.last_seen

            if delta_time > 0:
                speed = distance / delta_time

        tracked_object.speed = speed

        tracked_object.speed_history.append(speed)

        if len(tracked_object.speed_history) > 10:
            tracked_object.speed_history.pop(0)

        tracked_object.avg_speed = (
            sum(tracked_object.speed_history)
            / len(tracked_object.speed_history)
        )