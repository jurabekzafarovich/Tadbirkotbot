class TadbirBotError(Exception):
    pass


class AccessDeniedError(TadbirBotError):
    def __init__(self, user_id: int, unit_id: int | None = None) -> None:
        self.user_id = user_id
        self.unit_id = unit_id
        super().__init__(f"User {user_id} has no access to unit {unit_id}")


class UserNotFoundError(TadbirBotError):
    pass


class UserBlockedError(TadbirBotError):
    pass


class InviteTokenError(TadbirBotError):
    pass


class InviteTokenExpiredError(InviteTokenError):
    pass


class InviteTokenUsedError(InviteTokenError):
    pass


class BusinessUnitNotFoundError(TadbirBotError):
    pass


class DuplicateAccessError(TadbirBotError):
    pass
