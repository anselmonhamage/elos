"""Exportação centralizada dos formulários WTForms do Elos."""

from app.forms.auth import LoginForm, RegisterForm
from app.forms.celebration import (
    CelebrationSpaceForm,
    SpecialMessageSectionForm,
    WelcomeSectionForm,
    WishForm,
)
from app.forms.community import CommentForm, DevPostForm
from app.forms.profile import ChangePasswordForm, ProfileForm

__all__ = [
    "LoginForm",
    "RegisterForm",
    "ProfileForm",
    "ChangePasswordForm",
    "CelebrationSpaceForm",
    "WelcomeSectionForm",
    "SpecialMessageSectionForm",
    "WishForm",
    "DevPostForm",
    "CommentForm",
]
