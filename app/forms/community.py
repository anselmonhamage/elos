"""Formulários de publicações e comentários da comunidade Dev."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class DevPostForm(FlaskForm):
    post_type = SelectField(
        "Tipo de Partilha",
        choices=[
            ("kudos", "Kudos & Reconhecimento"),
            ("milestone", "Conquista / Marco"),
            ("snippet", "Snippet & Dica Técnica"),
            ("discussion", "Discussão / Pergunta"),
            ("release", "Release / Projeto"),
        ],
        default="milestone",
    )
    title = StringField(
        "Título",
        validators=[DataRequired(message="Informe o título"), Length(min=3, max=200)],
    )
    body = TextAreaField(
        "Conteúdo",
        validators=[DataRequired(message="Escreva o conteúdo da partilha"), Length(min=3, max=5000)],
    )
    code_snippet = TextAreaField("Bloco de Código (Opcional)", validators=[Optional(), Length(max=4000)])
    code_language = StringField("Linguagem (ex: python, ts, bash)", validators=[Optional(), Length(max=30)])
    tags = StringField("Tags (ex: python, docker, carreira)", validators=[Optional(), Length(max=255)])
    visibility = SelectField(
        "Visibilidade",
        choices=[
            ("public", "Público — comunidade geral"),
            ("followers", "Apenas Seguidores — rede privada"),
        ],
        default="public",
    )
    celebration_space_slug = StringField("Espaço de Celebração Relacionado", validators=[Optional(), Length(max=100)])


class CommentForm(FlaskForm):
    content = TextAreaField(
        "Comentário",
        validators=[DataRequired(message="Escreva um comentário"), Length(min=1, max=1500)],
    )
