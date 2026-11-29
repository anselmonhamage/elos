"""Formulários de Espaços de Celebração, Secções e Felicitações."""

from __future__ import annotations

from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed
from wtforms import (
    BooleanField,
    DateField,
    MultipleFileField,
    SelectField,
    StringField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length, Optional


class CelebrationSpaceForm(FlaskForm):
    title = StringField(
        "Título da Celebração",
        validators=[DataRequired(message="Informe o título da celebração"), Length(min=3, max=180)],
    )
    subtitle = StringField(
        "Subtítulo / Resumo",
        validators=[Optional(), Length(max=280)],
    )
    occasion_type = SelectField(
        "Ocasião",
        choices=[
            ("birthday", "Aniversário Dev"),
            ("promotion", "Promoção / Novo Cargo"),
            ("launch", "Lançamento / Deploy"),
            ("milestone", "Conquista / Certificação"),
            ("tribute", "Homenagem de Equipa"),
        ],
        default="birthday",
    )
    event_date = DateField("Data do Marco", validators=[Optional()], format="%Y-%m-%d")
    visibility = SelectField(
        "Visibilidade",
        choices=[
            ("public", "Público — visível para toda a comunidade"),
            ("followers", "Apenas Seguidores — visível para quem te segue"),
            ("private", "Privado — apenas você e quem tiver o link de convite"),
        ],
        default="public",
    )
    who_can_wish = SelectField(
        "Quem pode enviar felicitações",
        choices=[
            ("authenticated", "Qualquer membro com acesso ao espaço"),
            ("followers", "Apenas seguidores aceitos"),
            ("writers_only", "Apenas Escritores autorizados e Dono"),
        ],
        default="authenticated",
    )
    welcome_title = StringField("Título de Boas-vindas", validators=[Optional(), Length(max=200)])
    welcome_content = TextAreaField("Mensagem de Boas-vindas", validators=[Optional(), Length(max=2000)])
    special_title = StringField("Título da Mensagem Especial", validators=[Optional(), Length(max=200)])
    special_content = TextAreaField("Mensagem Especial", validators=[Optional(), Length(max=5000)])
    terminal_enabled = BooleanField("Ativar Terminal Interativo Dev", default=True)


class WelcomeSectionForm(FlaskForm):
    title = StringField(
        "Título de Boas-vindas",
        validators=[DataRequired(message="Informe o título"), Length(max=200)],
    )
    content = TextAreaField(
        "Mensagem de Boas-vindas",
        validators=[DataRequired(message="Informe a mensagem de boas-vindas"), Length(max=2000)],
    )
    images = MultipleFileField(
        "Upload de Imagens",
        validators=[
            Optional(),
            FileAllowed(
                ["jpg", "jpeg", "png", "webp", "gif"],
                "Apenas imagens (JPG, PNG, WEBP, GIF) são permitidas!",
            ),
        ],
    )
    append_images = BooleanField(
        "Adicionar novas fotos ao carrossel existente (em vez de substituir)",
        default=True,
    )
    image_fit = SelectField(
        "Ajuste Visual da Imagem",
        choices=[
            ("contain", "Ajustar sem Recortes - Tamanho Natural (Contain)"),
            ("cover", "Preencher e Recortar (Cover)"),
            ("scale-down", "Tamanho Proporcional Reduzido (Scale-down)"),
        ],
        default="contain",
    )


class SpecialMessageSectionForm(FlaskForm):
    title = StringField(
        "Título da Mensagem Especial",
        validators=[DataRequired(message="Informe o título"), Length(max=200)],
    )
    content = TextAreaField(
        "Conteúdo da Mensagem",
        validators=[DataRequired(message="Informe o conteúdo da mensagem"), Length(max=5000)],
    )


class WishForm(FlaskForm):
    author = StringField("Seu Nome", validators=[Optional(), Length(max=100)])
    role = StringField("Seu Cargo ou Relação (ex: Backend Dev)", validators=[Optional(), Length(max=100)])
    message = TextAreaField(
        "Sua Felicitação",
        validators=[
            DataRequired(message="A mensagem não pode estar vazia"),
            Length(min=2, max=2000),
        ],
    )
    code_snippet = TextAreaField("Snippet Dev Opcional", validators=[Optional(), Length(max=1000)])
