"""Exportação centralizada da camada de serviços de domínio OOP do Elos."""

from app.services.admin_service import AdminService, admin_service
from app.services.auth_service import AuthService, auth_service
from app.services.celebration_service import CelebrationService, celebration_service
from app.services.community_service import CommunityService, community_service
from app.services.follow_service import FollowService, follow_service
from app.services.notification_service import NotificationService, notification_service
from app.services.storage_service import (
    BaseStorageBackend,
    LocalStorageService,
    StorageError,
    storage_service,
)
from app.services.terminal_service import TerminalService, terminal_service
from app.services.user_service import UserService, user_service
from app.services.wish_service import WishService, wish_service

__all__ = [
    "AdminService",
    "admin_service",
    "AuthService",
    "auth_service",
    "CelebrationService",
    "celebration_service",
    "CommunityService",
    "community_service",
    "FollowService",
    "follow_service",
    "NotificationService",
    "notification_service",
    "BaseStorageBackend",
    "LocalStorageService",
    "StorageError",
    "storage_service",
    "TerminalService",
    "terminal_service",
    "UserService",
    "user_service",
    "WishService",
    "wish_service",
]
