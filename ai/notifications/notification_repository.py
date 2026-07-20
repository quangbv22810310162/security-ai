import hashlib
import time

from sqlalchemy import delete, func, insert, or_, select, update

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

    def deactivate_unsupported_channels(self, supported_channels):
        table = self.database.notification_subscriptions
        supported_channels = tuple(sorted(set(supported_channels)))

        if not supported_channels:
            return 0

        statement = (
            update(table)
            .where(
                table.c.is_active.is_(True),
                ~table.c.channel.in_(supported_channels)
            )
            .values(
                is_active=False,
                updated_at=time.time()
            )
        )

        with self.database.engine.begin() as connection:
            return connection.execute(statement).rowcount

    def subscriptions_for_alert(self, camera_id, risk_level):
        table = self.database.notification_subscriptions
        statement = select(table).where(
            table.c.camera_id == camera_id,
            table.c.is_active.is_(True)
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        alert_rank = self.risk_order.get(risk_level, 0)
        subscriptions = [
            dict(row)
            for row in rows
            if alert_rank >= self.risk_order.get(row["minimum_risk"], 99)
        ]
        subscriptions.extend(
            self.push_subscriptions_for_alert(camera_id, risk_level)
        )
        return subscriptions

    def list_push_for_user(self, user_id, camera_id):
        table = self.database.push_subscriptions
        statement = (
            select(table)
            .where(
                table.c.user_id == user_id,
                table.c.camera_id == camera_id
            )
            .order_by(table.c.updated_at.desc())
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        return [self._public_push_subscription(row) for row in rows]

    def get_push_subscription(self, user_id, camera_id, device_id):
        table = self.database.push_subscriptions
        statement = select(table).where(
            table.c.user_id == user_id,
            table.c.camera_id == camera_id,
            table.c.device_id == device_id
        )

        with self.database.engine.connect() as connection:
            row = connection.execute(statement).mappings().first()

        return dict(row) if row is not None else None

    def upsert_push(
        self,
        user_id,
        camera_id,
        device_id,
        registration_target,
        device_name,
        platform,
        minimum_risk,
        is_active=True
    ):
        table = self.database.push_subscriptions
        now = time.time()
        token_hash = self._token_hash(registration_target)
        lookup = select(table.c.id, table.c.device_id).where(
            table.c.user_id == user_id,
            table.c.camera_id == camera_id,
            or_(
                table.c.device_id == device_id,
                table.c.token_hash == token_hash
            )
        ).order_by(table.c.id)

        with self.database.engine.begin() as connection:
            matches = connection.execute(lookup).mappings().all()
            matching_device = next(
                (
                    row
                    for row in matches
                    if row["device_id"] == device_id
                ),
                None
            )
            selected_match = matching_device or (matches[0] if matches else None)
            subscription_id = (
                selected_match["id"]
                if selected_match is not None
                else None
            )

            duplicate_ids = [
                row["id"]
                for row in matches
                if row["id"] != subscription_id
            ]

            if duplicate_ids:
                connection.execute(
                    delete(table).where(table.c.id.in_(duplicate_ids))
                )

            if subscription_id is None:
                result = connection.execute(
                    insert(table).values(
                        user_id=user_id,
                        camera_id=camera_id,
                        device_id=device_id,
                        registration_target=registration_target,
                        token_hash=token_hash,
                        device_name=device_name,
                        platform=platform,
                        minimum_risk=minimum_risk,
                        is_active=bool(is_active),
                        last_error=None,
                        created_at=now,
                        updated_at=now,
                        last_seen_at=now,
                        invalidated_at=None
                    )
                )
                subscription_id = result.inserted_primary_key[0]
            else:
                connection.execute(
                    update(table)
                    .where(table.c.id == subscription_id)
                    .values(
                        device_id=device_id,
                        registration_target=registration_target,
                        token_hash=token_hash,
                        device_name=device_name,
                        platform=platform,
                        minimum_risk=minimum_risk,
                        is_active=bool(is_active),
                        last_error=None,
                        updated_at=now,
                        last_seen_at=now,
                        invalidated_at=None
                    )
                )

        saved = self.get_push_subscription(
            user_id,
            camera_id,
            device_id
        )
        return self._public_push_subscription(saved)

    def delete_push(self, user_id, camera_id, device_id):
        table = self.database.push_subscriptions
        statement = delete(table).where(
            table.c.user_id == user_id,
            table.c.camera_id == camera_id,
            table.c.device_id == device_id
        )

        with self.database.engine.begin() as connection:
            return connection.execute(statement).rowcount > 0

    def deactivate_push_target(self, registration_target, error):
        table = self.database.push_subscriptions
        now = time.time()
        statement = (
            update(table)
            .where(
                table.c.token_hash == self._token_hash(registration_target),
                table.c.is_active.is_(True)
            )
            .values(
                is_active=False,
                last_error=str(error or "")[:1000] or None,
                updated_at=now,
                invalidated_at=now
            )
        )

        with self.database.engine.begin() as connection:
            return connection.execute(statement).rowcount

    def deactivate_stale_push(self, stale_before):
        table = self.database.push_subscriptions
        now = time.time()
        statement = (
            update(table)
            .where(
                table.c.is_active.is_(True),
                table.c.last_seen_at < stale_before
            )
            .values(
                is_active=False,
                last_error="Registration expired because the device was inactive.",
                updated_at=now,
                invalidated_at=now
            )
        )

        with self.database.engine.begin() as connection:
            return connection.execute(statement).rowcount

    def push_subscriptions_for_alert(self, camera_id, risk_level):
        table = self.database.push_subscriptions
        statement = select(table).where(
            table.c.camera_id == camera_id,
            table.c.is_active.is_(True)
        )

        with self.database.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        alert_rank = self.risk_order.get(risk_level, 0)
        return [
            {
                **dict(row),
                "channel": "push",
                "destination": row["registration_target"]
            }
            for row in rows
            if alert_rank >= self.risk_order.get(row["minimum_risk"], 99)
        ]

    @staticmethod
    def _token_hash(registration_target):
        return hashlib.sha256(
            str(registration_target).encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _public_push_subscription(subscription):
        if subscription is None:
            return None

        result = dict(subscription)
        result.pop("registration_target", None)
        token_hash = result.pop("token_hash", "")
        result["token_suffix"] = token_hash[-8:] if token_hash else ""
        return result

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
