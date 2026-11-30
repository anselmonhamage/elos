"""Formulários de perfil técnico e alteração de senha."""

from __future__ import annotations

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import BooleanField, IntegerField, PasswordField, StringField, TextAreaField
from wtforms.validators import DataRequired, EqualTo, Length, NumberRange, Optional


class ProfileForm(FlaskForm):
    name = StringField(
        "Nome Completo",
        validators=[DataRequired(message="Informe seu nome"), Length(min=2, max=100)],
    )
    username = StringField(
        "Username (@handle)",
        validators=[Optional(), Length(min=3, max=32)],
    )
    headline = StringField("Cargo / Especialidade", validators=[Optional(), Length(max=140)])
    bio = TextAreaField("Sobre você", validators=[Optional(), Length(max=600)])
    tech_stack = StringField(
        "Áreas de Interesse / Competências (separadas por vírgula)",
        validators=[Optional(), Length(max=300)],
    )
    location = StringField("Localização", validators=[Optional(), Length(max=100)])
    github_url = StringField("Outro Link Profissional", validators=[Optional(), Length(max=255)])
    linkedin_url = StringField("LinkedIn", validators=[Optional(), Length(max=255)])
    website_url = StringField("Portfolio / Website", validators=[Optional(), Length(max=255)])
    birthday_day = IntegerField("Dia do Aniversário", validators=[Optional(), NumberRange(min=1, max=31)])
    birthday_month = IntegerField("Mês do Aniversário", validators=[Optional(), NumberRange(min=1, max=12)])
    is_private_account = BooleanField("Conta privada (exigir aprovação para novos seguidores)")
    profile_image = FileField(
        "Foto de Perfil",
        validators=[
            Optional(),
            FileAllowed(
                ["jpg", "jpeg", "png", "webp", "gif"],
                "Apenas imagens (JPG, PNG, WEBP, GIF) são permitidas!",
            ),
        ],
    )


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField("Senha Atual", validators=[DataRequired(message="Informe a senha atual")])
    new_password = PasswordField(
        "Nova Senha",
        validators=[DataRequired(message="Informe a nova senha"), Length(min=6, max=128)],
    )
    confirm_password = PasswordField(
        "Confirmar Nova Senha",
        validators=[
            DataRequired(message="Confirme a nova senha"),
            EqualTo("new_password", message="As senhas não coincidem"),
        ],
    )
