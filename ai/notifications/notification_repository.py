import time

from sqlalchemy import func, insert, or_, select, update

from storage.database import Database


class NotificationRepository:

    risk_order = {
        "low": 1,
        "medium": 2,
        "high": 3,
        "critical": 4
    }

    def __init__(self):
        self.database = Database()

    def list_for_user(self, user_id, camera_id):
        table = self.database.notification_subscriptions
        statement = (
            select(table)
            .where(
                table.c.user_id == user_id,
                table.c.camera_id == camera_id
            )
            .order_by(table.c.channel)
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        return [dict(row) for row in rows]

    def upsert(
        self,
        user_id,
        camera_id,
        channel,
        destination,
        minimum_risk,
        is_active
    ):
        table = self.database.notification_subscriptions
        now = time.time()
        lookup = select(table.c.id).where(
            table.c.user_id == user_id,
            table.c.camera_id == camera_id,
            table.c.channel == channel
        )

        with self.database.engine.begin() as connection:
            subscription_id = connection.execute(lookup).scalar_one_or_none()

            if subscription_id is None:
                result = connection.execute(
                    insert(table).values(
                        user_id=user_id,
                        camera_id=camera_id,
                        channel=channel,
                        destination=destination,
                        minimum_risk=minimum_risk,
                        is_active=is_active,
                        created_at=now,
                        updated_at=now
                    )
                )
                subscription_id = result.inserted_primary_key[0]
            else:
                connection.execute(
                    update(table)
                    .where(table.c.id == subscription_id)
                    .values(
                        destination=destination,
                        minimum_risk=minimum_risk,
                        is_active=is_active,
                        updated_at=now
                    )
                )

        return self.get_subscription(subscription_id)

    def get_subscription(self, subscription_id):
        table = self.database.notification_subscriptions
        statement = select(table).where(table.c.id == subscription_id)

        with self.database.engine.connect() as connection:
            row = connection.execute(statement).mappings().first()

        return dict(row) if row is not None else None

    def subscriptions_for_alert(self, camera_id, risk_level):
        table = self.database.notification_subscriptions
        statement = select(table).where(
            table.c.camera_id == camera_id,
            table.c.is_active.is_(True)
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        alert_rank = self.risk_order.get(risk_level, 0)
        return [
            dict(row)
            for row in rows
            if alert_rank >= self.risk_order.get(row["minimum_risk"], 99)
        ]

    def create_delivery(
        self,
        alert_id,
        subscription,
        message,
        status="pending",
        error=None
    ):
        table = self.database.notification_deliveries
        now = time.time()
        statement = insert(table).values(
            alert_id=alert_id,
            subscription_id=subscription.get("id"),
            user_id=subscription["user_id"],
            camera_id=subscription["camera_id"],
            channel=subscription["channel"],
            destination=subscription["destination"],
            message=message,
            status=status,
            error=error,
            attempt_count=0,
            next_attempt_at=now,
            created_at=now
        )

        with self.database.engine.begin() as connection:
            result = connection.execute(statement)

        return result.inserted_primary_key[0]

    def due_deliveries(self, limit=50, now=None):
        table = self.database.notification_deliveries
        now = time.time() if now is None else now
        statement = (
            select(table)
            .where(
                table.c.status.in_(["pending", "retrying"]),
                or_(
                    table.c.next_attempt_at.is_(None),
                    table.c.next_attempt_at <= now
                ),
                table.c.message != ""
            )
            .order_by(table.c.id)
            .limit(limit)
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        return [dict(row) for row in rows]

    def claim_delivery(self, delivery_id, now=None):
        table = self.database.notification_deliveries
        now = time.time() if now is None else now
        statement = (
            update(table)
            .where(
                table.c.id == delivery_id,
                table.c.status.in_(["pending", "retrying"]),
                or_(
                    table.c.next_attempt_at.is_(None),
                    table.c.next_attempt_at <= now
                )
            )
            .values(
                status="sending",
                last_attempt_at=now
            )
        )

        with self.database.engine.begin() as connection:
            result = connection.execute(statement)

        if result.rowcount == 0:
            return None

        return self.get_delivery(delivery_id)

    def mark_sent(self, delivery_id, attempt_count):
        table = self.database.notification_deliveries

        with self.database.engine.begin() as connection:
            connection.execute(
                update(table)
                .where(table.c.id == delivery_id)
                .values(
                    status="sent",
                    error=None,
                    attempt_count=attempt_count,
                    next_attempt_at=None,
                    sent_at=time.time()
                )
            )

    def schedule_retry(
        self,
        delivery_id,
        attempt_count,
        next_attempt_at,
        error
    ):
        self._mark_attempt(
            delivery_id,
            "retrying",
            attempt_count,
            error,
            next_attempt_at
        )

    def mark_failed(self, delivery_id, attempt_count, error):
        self._mark_attempt(
            delivery_id,
            "failed",
            attempt_count,
            error,
            None
        )

    def recover_stuck_deliveries(self, stale_before, now=None):
        table = self.database.notification_deliveries
        now = time.time() if now is None else now
        statement = (
            update(table)
            .where(
                table.c.status == "sending",
                or_(
                    table.c.last_attempt_at.is_(None),
                    table.c.last_attempt_at < stale_before
                )
            )
            .values(
                status="retrying",
                error="Recovered after interrupted delivery",
                next_attempt_at=now
            )
        )

        with self.database.engine.begin() as connection:
            return connection.execute(statement).rowcount

    def get_delivery(self, delivery_id):
        table = self.database.notification_deliveries
        statement = select(table).where(table.c.id == delivery_id)

        with self.database.engine.connect() as connection:
            row = connection.execute(statement).mappings().first()

        return dict(row) if row is not None else None

    def _mark_attempt(
        self,
        delivery_id,
        status,
        attempt_count,
        error,
        next_attempt_at
    ):
        table = self.database.notification_deliveries
        values = {
            "status": status,
            "error": str(error or "")[:1000] or None,
            "attempt_count": attempt_count,
            "next_attempt_at": next_attempt_at
        }

        with self.database.engine.begin() as connection:
            connection.execute(
                update(table)
                .where(table.c.id == delivery_id)
                .values(**values)
            )

    def latest_deliveries(self, user_id, camera_id, limit=20):
        table = self.database.notification_deliveries
        statement = (
            select(table)
            .where(
                table.c.user_id == user_id,
                table.c.camera_id == camera_id
            )
            .order_by(table.c.id.desc())
            .limit(limit)
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        return [dict(row) for row in rows]

    def metric_counts(self):
        table = self.database.notification_deliveries
        statement = select(
            table.c.camera_id,
            table.c.channel,
            table.c.status,
            func.count().label("count")
        ).group_by(
            table.c.camera_id,
            table.c.channel,
            table.c.status
        ).order_by(
            table.c.camera_id,
            table.c.channel,
            table.c.status
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        return [dict(row) for row in rows]

    def status_summary(self):
        table = self.database.notification_deliveries
        statement = select(
            table.c.status,
            func.count().label("count")
        ).group_by(table.c.status)

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        result = {
            "pending": 0,
            "retrying": 0,
            "sending": 0,
            "sent": 0,
            "failed": 0
        }

        for row in rows:
            result[str(row["status"])] = int(row["count"])

        result["queued"] = (
            result.get("pending", 0)
            + result.get("retrying", 0)
            + result.get("sending", 0)
        )
        return result
