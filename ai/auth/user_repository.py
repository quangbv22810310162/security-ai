import time

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError

from storage.database import Database


class UserRepository:

    def __init__(self):
        database = Database()
        self.engine = database.engine
        self.users = database.users
        self.user_camera_access = database.user_camera_access

    def count(self):
        statement = select(func.count()).select_from(self.users)

        with self.engine.connect() as connection:
            return int(connection.execute(statement).scalar_one())

    def count_active_admins(self):
        statement = select(func.count()).select_from(
            self.users
        ).where(
            self.users.c.role == "admin",
            self.users.c.is_active.is_(True)
        )

        with self.engine.connect() as connection:
            return int(connection.execute(statement).scalar_one())

    def list_users(self):
        statement = select(self.users).order_by(
            self.users.c.created_at.asc()
        )

        with self.engine.connect() as connection:
            rows = connection.execute(statement).mappings().all()

        return [self._with_camera_ids(dict(row)) for row in rows]

    def get_by_id(self, user_id):
        return self._get_one(
            self.users.c.id == user_id
        )

    def get_by_username(self, username):
        return self._get_one(
            self.users.c.username == username
        )

    def get_by_display_name(self, display_name):
        return self._get_one(
            func.lower(self.users.c.display_name)
            == str(display_name).lower()
        )

    def get_by_firebase_uid(self, firebase_uid):
        return self._get_one(
            self.users.c.firebase_uid == firebase_uid
        )

    def create(
        self,
        username,
        password_hash,
        role,
        display_name=None,
        email=None,
        phone_number=None,
        firebase_uid=None,
        auth_provider="password",
        must_change_password=False
    ):
        statement = insert(self.users).values(
            username=username,
            display_name=display_name or username,
            password_hash=password_hash,
            email=email,
            phone_number=phone_number,
            firebase_uid=firebase_uid,
            auth_provider=auth_provider,
            role=role,
            is_active=True,
            must_change_password=must_change_password,
            created_at=time.time()
        )

        try:
            with self.engine.begin() as connection:
                result = connection.execute(statement)
                user_id = result.inserted_primary_key[0]
        except IntegrityError:
            return None

        return self.get_by_id(user_id)

    def update_user(self, user_id, display_name, role, is_active):
        statement = (
            update(self.users)
            .where(self.users.c.id == user_id)
            .values(
                display_name=display_name,
                role=role,
                is_active=is_active
            )
        )

        try:
            with self.engine.begin() as connection:
                result = connection.execute(statement)
        except IntegrityError:
            return False

        return result.rowcount > 0

    def update_password(
        self,
        user_id,
        password_hash,
        must_change_password=False
    ):
        statement = (
            update(self.users)
            .where(self.users.c.id == user_id)
            .values(
                password_hash=password_hash,
                must_change_password=must_change_password,
                session_version=self.users.c.session_version + 1
            )
        )

        with self.engine.begin() as connection:
            result = connection.execute(statement)

        return result.rowcount > 0

    def update_firebase_profile(
        self,
        user_id,
        email,
        phone_number,
        auth_provider
    ):
        statement = (
            update(self.users)
            .where(self.users.c.id == user_id)
            .values(
                email=email,
                phone_number=phone_number,
                auth_provider=auth_provider
            )
        )

        with self.engine.begin() as connection:
            connection.execute(statement)

    def set_camera_access(self, user_id, camera_ids):
        camera_ids = sorted(
            {
                str(camera_id).strip().lower()
                for camera_id in camera_ids
                if str(camera_id).strip()
            }
        )

        with self.engine.begin() as connection:
            connection.execute(
                delete(self.user_camera_access).where(
                    self.user_camera_access.c.user_id == user_id
                )
            )

            if camera_ids:
                connection.execute(
                    insert(self.user_camera_access),
                    [
                        {
                            "user_id": user_id,
                            "camera_id": camera_id
                        }
                        for camera_id in camera_ids
                    ]
                )

    def get_camera_ids(self, user_id):
        statement = select(
            self.user_camera_access.c.camera_id
        ).where(
            self.user_camera_access.c.user_id == user_id
        )

        with self.engine.connect() as connection:
            return list(connection.execute(statement).scalars())

    def _get_one(self, condition):
        statement = select(self.users).where(condition)

        with self.engine.connect() as connection:
            row = connection.execute(statement).mappings().first()

        return dict(row) if row is not None else None

    def _with_camera_ids(self, user):
        user["camera_ids"] = self.get_camera_ids(user["id"])
        return user
