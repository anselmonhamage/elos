"""Formulários de publicações e comentários da comunidade Dev."""

from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import SelectField, StringField, TextAreaField
from wtforms.validators import DataRequired, Length, Optional


class DevPostForm(FlaskForm):
    post_type = SelectField(
        "Tipo de Publicação",
        choices=[
            ("kudos", "Reconhecimento & Gratidão"),
            ("milestone", "Conquista / Marco"),
            ("snippet", "Dica / Nota"),
            ("discussion", "Discussão / Pergunta"),
            ("release", "Novidade / Projeto"),
        ],
        default="milestone",
    )
    title = StringField(
        "Título",
        validators=[DataRequired(message="Informe o título"), Length(min=3, max=200)],
    )
    body = TextAreaField(
        "Conteúdo",
        validators=[DataRequired(message="Escreva o conteúdo da publicação"), Length(min=3, max=5000)],
    )
    code_snippet = TextAreaField("Texto em Destaque (Opcional)", validators=[Optional(), Length(max=4000)])
    code_language = StringField("Etiqueta do Destaque (ex: citação, resumo)", validators=[Optional(), Length(max=30)])
    tags = StringField("Tags (ex: equipa, parabens, conquista)", validators=[Optional(), Length(max=255)])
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
