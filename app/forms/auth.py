"""Formulários WTForms de autenticação do Elos."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, StringField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, Regexp


class LoginForm(FlaskForm):
    email = StringField(
        "E-mail ou @username",
        validators=[DataRequired(message="Informe seu e-mail ou @username")],
    )
    password = PasswordField(
        "Senha",
        validators=[DataRequired(message="Informe sua senha")],
    )
    remember_me = BooleanField("Lembrar da minha sessão")


class RegisterForm(FlaskForm):
    name = StringField(
        "Nome Completo",
        validators=[
            DataRequired(message="Informe seu nome"),
            Length(min=2, max=100, message="O nome deve ter entre 2 e 100 caracteres"),
        ],
    )
    username = StringField(
        "Username (@handle)",
        validators=[
            Optional(),
            Length(min=3, max=32, message="O username deve ter entre 3 e 32 caracteres"),
            Regexp(
                r"^@?[a-zA-Z0-9_-]+$",
                message="Use apenas letras, números, hífen ou underscore no username",
            ),
        ],
    )
    email = StringField(
        "E-mail",
        validators=[
            DataRequired(message="Informe seu e-mail"),
            Email(message="E-mail inválido"),
        ],
    )
    headline = StringField(
        "Cargo / Especialidade Tech",
        validators=[Optional(), Length(max=140)],
    )
    password = PasswordField(
        "Senha",
        validators=[
            DataRequired(message="Informe sua senha"),
            Length(min=6, max=128, message="A senha deve ter no mínimo 6 caracteres"),
        ],
    )
    confirm_password = PasswordField(
        "Confirmar Senha",
        validators=[
            DataRequired(message="Confirme sua senha"),
            EqualTo("password", message="As senhas não coincidem"),
        ],
    )
