"""Sistema de internacionalização (i18n) do Elos com suporte a Português, Inglês e Espanhol."""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Tuple

from flask import has_request_context, request, session

DEFAULT_LANGUAGE = "pt"
SUPPORTED_LANGUAGES: Tuple[str, ...] = ("pt", "en", "es")
LANG_COOKIE_NAME = "elos_lang"

LANGUAGE_META: Dict[str, Dict[str, str]] = {
    "pt": {"code": "pt", "short": "PT", "label": "Português", "html_lang": "pt-BR"},
    "en": {"code": "en", "short": "EN", "label": "English", "html_lang": "en"},
    "es": {"code": "es", "short": "ES", "label": "Español", "html_lang": "es"},
}

TRANSLATIONS: Dict[str, Dict[str, str]] = {
    "pt": {
        # Meta & títulos
        "meta.site_title": "Elos — Comunidade Dev & Celebrações",
        "meta.home_explore_title": "Elos — Explorar Comunidade Dev",
        "meta.home_feed_title": "Elos — Feed & Celebrações Dev",
        "meta.spaces_title": "Elos — Espaços de Celebração",
        "meta.bookmarks_title": "Publicações Guardadas — Elos",
        "meta.space_suffix": "Elos Celebração",
        "meta.locked_prefix": "Acesso Restrito",
        # Header & navegação
        "nav.home_aria": "Elos — Início",
        "nav.open_menu": "Abrir menu",
        "nav.primary_aria": "Navegação Principal",
        "nav.feed": "Feed",
        "nav.explore": "Explorar",
        "nav.celebrations": "Celebrações",
        "nav.bookmarks": "Guardados",
        "nav.my_profile": "Meu Perfil",
        "header.search_placeholder": "Buscar @devs, celebrações, #tags...",
        "header.search_aria": "Pesquisa global",
        "header.confetti": "Confetes",
        "header.confetti_title": "Soltar Confetes!",
        "header.sound_on": "Som: LIGADO",
        "header.sound_off": "Som: MUDO",
        "header.sound_title": "Alternar Efeitos Sonoros",
        "header.theme_toggle": "Alternar modo claro/escuro",
        "header.theme_dark": "Modo escuro",
        "header.theme_light": "Modo claro",
        "header.lang_label": "Idioma",
        "header.create": "Criar",
        "header.create_post_title": "Nova Partilha Dev",
        "header.create_post_desc": "Kudos, marco, snippet ou release",
        "header.create_space_title": "Nova Celebração",
        "header.create_space_desc": "Galeria, mensagem especial e mural",
        "header.notifications": "Notificações e Pedidos",
        "header.notifications_aria": "Notificações",
        "header.admin": "Admin",
        "header.admin_title": "Painel Administrativo",
        "header.edit_profile_title": "Editar Perfil & Conta",
        "header.logout": "Sair",
        "header.logout_title": "Sair da Conta",
        "header.login": "Entrar",
        "header.register": "Cadastrar",
        "sidebar.menu_section": "Menu",
        "sidebar.current_space": "Espaço Atual",
        "sidebar.close_menu": "Fechar menu",
        "sidebar.quick_tools": "Interações",
        # Roles, ocasiões e visibilidade
        "role.admin": "Admin",
        "role.writer": "Escritor",
        "role.user": "Membro",
        "occasion.all": "Todas Ocasiões",
        "occasion.birthday": "Aniversário Dev",
        "occasion.promotion": "Promoção",
        "occasion.launch": "Lançamento",
        "occasion.milestone": "Conquista",
        "occasion.tribute": "Homenagem",
        "occasion.default": "Celebração",
        "visibility.public": "Público",
        "visibility.followers": "Seguidores",
        "visibility.followers_full": "Apenas Seguidores",
        "visibility.private": "Privado",
        "visibility.private_invite": "Privado por Convite",
        # Hero Home
        "hero.kicker": "comunidade dev · celebrações",
        "hero.title_prefix": "Celebre marcos, compartilhe código e",
        "hero.title_highlight": "crie elos",
        "hero.title_suffix": "na comunidade tech.",
        "hero.subtitle": (
            "Crie espaços interativos de celebração com galeria, mensagem especial e mural de "
            "felicitações — com privacidade por seguidores ou link de convite."
        ),
        "hero.btn_new_space": "Nova Celebração",
        "hero.btn_new_post": "Nova Partilha Dev",
        "hero.btn_create_account": "Criar Conta Dev",
        "hero.btn_login": "Entrar",
        "hero.btn_explore_spaces": "Explorar Celebrações",
        "hero.spotlight_tag": "DESTAQUE DA COMUNIDADE",
        "hero.spotlight_by": "por",
        "hero.spotlight_wishes": "recados",
        "hero.spotlight_open": "Abrir Celebração",
        # Hub / Feed / Composer / Sidebar
        "composer.prompt": "O que você construiu, celebrou ou descobriu hoje, {name}?",
        "composer.space_btn": "Celebração",
        "composer.space_title": "Criar novo espaço de celebração",
        "hub.spaces_heading": "Espaços de Celebração",
        "hub.see_all": "Ver todos",
        "hub.wishes_label": "felicitações",
        "feed.tab_following": "Para Você / Seguindo",
        "feed.tab_explore": "Explorar Público",
        "feed.new_post": "Nova Partilha",
        "feed.filter_all": "Todos",
        "feed.filter_kudos": "Kudos",
        "feed.filter_milestone": "Conquistas",
        "feed.filter_snippet": "Snippets",
        "feed.filter_discussion": "Discussões",
        "feed.filter_release": "Releases",
        "feed.filtering_by": "Filtrando por:",
        "feed.clear_filter": "Limpar filtro",
        "feed.empty_title": "Nenhuma partilha encontrada aqui",
        "feed.empty_following": (
            "Comece seguindo outros devs na barra lateral ou publique sua primeira conquista!"
        ),
        "feed.empty_explore": (
            "Seja a primeira pessoa a publicar um kudos, conquista ou snippet técnico."
        ),
        "feed.create_post_btn": "Criar Partilha",
        "feed.view_explore": "Ver Explorar Público",
        "pagination.prev": "Anterior",
        "pagination.next": "Próxima",
        "pagination.info": "Página {page} de {pages}",
        "sidebar.birthdays_title": "Aniversariantes & Marcos",
        "sidebar.today": "Hoje!",
        "sidebar.tomorrow": "Amanhã",
        "sidebar.in_days": "Em {days}d",
        "sidebar.birthdays_empty": (
            "Siga devs da comunidade ou adicione sua data de aniversário no seu perfil para celebrar juntos!"
        ),
        "sidebar.trending_title": "Tags em Alta",
        "sidebar.trending_empty": "Use tags como python, docker ou carreira nas suas partilhas.",
        "sidebar.devs_title": "Devs para Seguir",
        "sidebar.devs_empty": "Você já está conectado com todos os devs sugeridos!",
        # Social / Follow
        "social.follow": "Seguir",
        "social.following": "Seguindo",
        "social.requested": "Solicitado",
        "social.login_to_follow": "Entrar para Seguir",
        "social.connections": "Conexões",
        "social.followers": "Seguidores",
        "social.loading": "Carregando...",
        # Post Card
        "post.type_kudos": "Kudos",
        "post.type_milestone": "Conquista",
        "post.type_snippet": "Snippet",
        "post.type_discussion": "Discussão",
        "post.type_release": "Release",
        "post.default_headline": "Profissional de Tecnologia",
        "post.pinned": "Fixado",
        "post.copy_code": "Copiar Código",
        "post.linked_space": "Celebração vinculada:",
        "post.open": "Abrir",
        "post.comments": "Comentários",
        "post.save": "Guardar",
        "post.saved": "Guardado",
        "post.save_title": "Guardar publicação",
        "post.unsave_title": "Remover dos guardados",
        "post.delete_title": "Apagar publicação",
        "post.comment_placeholder": "Escreva um comentário...",
        "post.comment_send": "Comentar",
        "post.login_to_comment": "Entre na sua conta para comentar.",
        "post.react_heart": "Curtir",
        "post.react_rocket": "Foguete",
        "post.react_fire": "Incrível",
        "post.react_bulb": "Ideia",
        "post.react_clap": "Parabéns",
        # Diretório /spaces
        "spaces.title": "Espaços de Celebração",
        "spaces.subtitle": (
            "Explore homenagens públicas, celebrações da sua rede de devs ou gerencie "
            "os seus próprios espaços de celebração."
        ),
        "spaces.cta_create": "Criar Espaço de Celebração",
        "spaces.cta_login": "Entrar para Criar Espaço",
        "spaces.scope_explore": "Explorar Públicas",
        "spaces.scope_following": "Da Minha Rede",
        "spaces.scope_mine": "Minhas Celebrações",
        "spaces.search_placeholder": "Pesquisar celebração...",
        "spaces.search_btn": "Buscar",
        "spaces.empty_title": "Nenhum espaço encontrado",
        "spaces.empty_desc": (
            "Ajuste os filtros acima ou crie um novo espaço interativo para celebrar com a sua rede."
        ),
        # Wizard 4 passos (/celebrations/<slug>)
        "space.back_to_spaces": "Celebrações",
        "space.share_link": "Compartilhar Link",
        "space.settings": "Configurar Espaço",
        "wizard.step1": "Boas-vindas",
        "wizard.step2": "Mensagem",
        "wizard.step3": "Terminal",
        "wizard.step4": "Mural",
        "wizard.edit_welcome": "Editar Boas-vindas & Galeria",
        "wizard.empty_gallery_title": "Galeria Pronta para Memórias",
        "wizard.empty_gallery_desc": (
            "Adicione fotos da equipa, prints de deploy ou momentos inesquecíveis "
            "para personalizar este espaço."
        ),
        "wizard.add_photos": "Adicionar Fotos",
        "wizard.next_to_msg": "Avançar para Mensagem",
        "wizard.edit_special": "Editar Mensagem Especial",
        "wizard.copy_msg": "Copiar Mensagem",
        "wizard.send_hug": "Enviar Abraço Virtual",
        "wizard.back": "Voltar",
        "wizard.next": "Avançar",
        "wizard.manage_cmds": "Gerenciar Comandos",
        "wizard.terminal_title": "Terminal Dev Interativo",
        "wizard.terminal_desc": (
            "Explore os comandos desta celebração clicando nos atalhos ou digitando no terminal "
            "(use ↑/↓ para histórico)."
        ),
        "wizard.terminal_welcome": (
            'Elos Dev Terminal v2.0 conectado ao espaço "{title}". Digite \'help\' para listar comandos.'
        ),
        "wizard.terminal_placeholder": "Digite um comando (ex: help, poetry, secret)...",
        "wizard.go_to_mural": "Ir para o Mural",
        "wizard.mural_title": "Mural de Felicitações",
        "wizard.mural_desc": (
            "Deixe um recado memorável, código carinhoso ou reação para eternizar esta celebração."
        ),
        "wizard.wish_name": "Seu Nome",
        "wizard.wish_name_ph": "Seu nome",
        "wizard.wish_role": "Cargo / Relação",
        "wizard.wish_role_ph": "Ex: Backend Dev, Tech Lead, Amigo",
        "wizard.wish_message": "Sua Felicitação",
        "wizard.wish_message_ph": "Escreva seus parabéns, kudos ou homenagem especial...",
        "wizard.wish_add_snippet": "Adicionar Snippet Dev Opcional",
        "wizard.wish_snippet_label": "Snippet Dev (Opcional)",
        "wizard.wish_submit": "Publicar no Mural",
        "wizard.wish_login_fallback": "Faça login para deixar sua felicitação neste mural.",
        "wizard.wish_pin": "Fixar",
        "wizard.wish_unpin": "Desafixar",
        "wizard.wish_delete": "Apagar",
        "wizard.wish_replies": "Respostas",
        "wizard.wish_reply_ph": "Responder ou agradecer esta felicitação...",
        "wizard.wish_reply_send": "Enviar",
        "wizard.mural_empty_title": "Ainda não há felicitações neste mural",
        "wizard.mural_empty_desc": "Seja a primeira pessoa a deixar uma mensagem especial!",
        "wizard.restart": "Rever do Início",
        # Locked Space
        "locked.private_desc": (
            "Este espaço de celebração é privado. Apenas o anfitrião e pessoas que receberem "
            "o link secreto de convite podem visualizá-lo e participar."
        ),
        "locked.followers_desc": (
            "Este espaço de celebração é exclusivo para seguidores aceitos de @{username}. "
            "Siga este perfil para desbloquear o acesso assim que for aprovado!"
        ),
        "locked.following_user": "Seguindo @{username}",
        "locked.pending_request": "Solicitação Pendente",
        "locked.follow_user": "Seguir @{username}",
        "locked.create_account": "Criar Conta",
        "locked.login_account": "Entrar na Minha Conta",
        "locked.back_spaces": "Voltar às Celebrações",
        # Perfil & Guardados
        "profile.private_account": "Conta Privada",
        "profile.birthday": "Aniversário:",
        "profile.member_since": "Na comunidade desde",
        "profile.edit": "Editar Perfil",
        "profile.posts": "Publicações",
        "profile.dev_posts": "Publicações Dev",
        "profile.pending_requests": "{count} pedido(s) de seguimento pendente(s)",
        "profile.private_title": "Esta conta é privada",
        "profile.private_desc": (
            "Siga @{username} e aguarde aprovação para visualizar suas celebrações e "
            "publicações exclusivas para seguidores."
        ),
        "profile.empty_spaces_title": "Nenhuma celebração visível",
        "profile.empty_spaces_own": (
            "Crie o seu primeiro espaço de celebração para compartilhar com sua rede!"
        ),
        "profile.empty_spaces_other": "Este perfil ainda não possui celebrações visíveis para você.",
        "profile.empty_posts_title": "Nenhuma publicação dev visível",
        "profile.empty_posts_own": (
            "Compartilhe um snippet, kudos ou conquista com a comunidade!"
        ),
        "profile.empty_posts_other": "Nenhuma publicação disponível no momento.",
        "bookmarks.title": "Publicações Guardadas",
        "bookmarks.subtitle": (
            "Seus snippets favoritos, discussões técnicas e kudos salvos para consultar quando quiser."
        ),
        "bookmarks.explore_cta": "Explorar Comunidade",
        "bookmarks.empty_title": "Nenhuma publicação guardada ainda",
        "bookmarks.empty_desc": (
            "Clique em Guardar em qualquer partilha do feed para salvá-la aqui."
        ),
        "bookmarks.explore_posts": "Explorar Partilhas",
        # Footer
        "footer.desc": (
            "Plataforma criada para desenvolvedores e profissionais de tecnologia celebrarem marcos, "
            "trocarem conhecimento técnico e cultivarem conexões genuínas."
        ),
        "footer.badge_celebrations": "Celebrações Dev",
        "footer.badge_community": "Comunidade Tech",
        "footer.col_nav": "Navegação",
        "footer.nav_feed": "Feed da Comunidade",
        "footer.nav_explore": "Explorar Público",
        "footer.nav_spaces": "Espaços de Celebração",
        "footer.nav_bookmarks": "Publicações Guardadas",
        "footer.nav_profile": "Meu Perfil Dev",
        "footer.col_support": "Suporte & Legal",
        "footer.support": "Fale Conosco / Suporte",
        "footer.faq": "Perguntas Frequentes (FAQ)",
        "footer.terms": "Termos de Uso",
        "footer.privacy": "Política de Privacidade",
        "footer.col_community": "Comunidade",
        "footer.privacy_badge": "Privacidade por Seguidores & Convite",
        "footer.community_badge": "Comunidade Dev • Conexões Reais",
        "footer.copyright": "Elos © 2026 — Comunidade Dev & Celebrações.",
        # Modais (Auth, Create, Profile, Notifications, Admin, Legal)
        "modal.close": "Fechar",
        "auth.login_title": "Entrar no Elos",
        "auth.login_subtitle": "Acesse seu perfil dev, suas celebrações e sua rede de conexões.",
        "auth.email_or_user": "E-mail ou @username",
        "auth.password": "Senha",
        "auth.remember": "Manter minha sessão conectada",
        "auth.login_btn": "Entrar",
        "auth.no_account": "Ainda não tem conta?",
        "auth.register_link": "Cadastre-se gratuitamente",
        "auth.register_title": "Criar Conta Dev",
        "auth.register_subtitle": (
            "Junte-se à comunidade Elos para celebrar marcos e partilhar conhecimento."
        ),
        "auth.full_name": "Nome Completo",
        "auth.username": "Username (@handle)",
        "auth.username_help": "Opcional: gerado automaticamente se vazio.",
        "auth.email": "E-mail",
        "auth.headline": "Cargo / Especialidade Tech",
        "auth.confirm_password": "Confirmar Senha",
        "auth.register_btn": "Criar Minha Conta",
        "auth.have_account": "Já possui uma conta?",
        "auth.login_link": "Entrar agora",
        "modal.create_space_title": "Criar Espaço de Celebração",
        "modal.create_space_subtitle": (
            "Monte uma celebração completa com galeria de fotos, carta especial e mural de recados."
        ),
        "modal.create_space_btn": "Criar & Abrir Celebração",
        "modal.create_post_title": "Nova Partilha Dev",
        "modal.create_post_subtitle": (
            "Compartilhe kudos, conquistas, snippets de código, discussões técnicas ou novos releases."
        ),
        "modal.create_post_btn": "Publicar na Comunidade",
        "modal.notifications_title": "Notificações & Pedidos",
        "modal.notifications_subtitle": (
            "Acompanhe novos seguidores, solicitações pendentes, felicitações e comentários."
        ),
        "modal.mark_all_read": "Marcar todas como lidas",
        "modal.pending_requests": "Pedidos de Seguimento Pendentes",
        "modal.recent_activity": "Atividade Recente",
        "modal.loading_notifs": "Carregando notificações...",
        "modal.profile_title": "Meu Perfil Dev & Privacidade",
        "modal.profile_subtitle": (
            "Personalize sua identidade na comunidade, sua stack técnica e o controle de seguidores."
        ),
        "modal.profile_tab_info": "Dados do Perfil",
        "modal.profile_tab_security": "Segurança & Conta",
        "modal.profile_save": "Salvar Alterações do Perfil",
        "modal.admin_title": "Painel Administrativo — Elos",
        "modal.terms_title": "Termos de Uso — Elos",
        "modal.privacy_title": "Política de Privacidade",
        "modal.support_title": "Fale Conosco / Suporte",
        "modal.faq_title": "Perguntas Frequentes (FAQ)",
        # Chaves usadas no JS dinâmico
        "js.sound_on": "Som: LIGADO",
        "js.sound_off": "Som: MUDO",
        "js.hug_sent": "Abraço virtual enviado com carinho!",
        "js.copied": "Copiado para a área de transferência!",
        "js.copy_code": "Copiar Código",
        "js.follow": "Seguir",
        "js.following": "Seguindo",
        "js.requested": "Solicitado",
        "js.search_devs": "Devs",
        "js.search_spaces": "Celebrações",
        "js.search_posts": "Publicações Dev",
        "js.search_empty": "Nenhum resultado encontrado.",
        "js.wish_pinned": "Fixado",
        "js.wish_pin": "Fixar",
        "js.wish_unpin": "Desafixar",
        "js.wish_delete": "Apagar",
        "js.wish_replies": "Respostas",
        "js.wish_reply_ph": "Responder ou agradecer esta felicitação...",
        "js.wish_reply_send": "Enviar",
        "js.mark_read": "Marcar como lida",
        "js.theme_dark_on": "Modo escuro ativado",
        "js.theme_light_on": "Modo claro ativado",
    },
    "en": {
        "meta.site_title": "Elos — Dev Community & Celebrations",
        "meta.home_explore_title": "Elos — Explore Dev Community",
        "meta.home_feed_title": "Elos — Dev Feed & Celebrations",
        "meta.spaces_title": "Elos — Celebration Spaces",
        "meta.bookmarks_title": "Saved Posts — Elos",
        "meta.space_suffix": "Elos Celebration",
        "meta.locked_prefix": "Restricted Access",
        "nav.home_aria": "Elos — Home",
        "nav.open_menu": "Open menu",
        "nav.primary_aria": "Main Navigation",
        "nav.feed": "Feed",
        "nav.explore": "Explore",
        "nav.celebrations": "Celebrations",
        "nav.bookmarks": "Saved",
        "nav.my_profile": "My Profile",
        "header.search_placeholder": "Search @devs, celebrations, #tags...",
        "header.search_aria": "Global search",
        "header.confetti": "Confetti",
        "header.confetti_title": "Launch Confetti!",
        "header.sound_on": "Sound: ON",
        "header.sound_off": "Sound: OFF",
        "header.sound_title": "Toggle Sound Effects",
        "header.theme_toggle": "Toggle light/dark mode",
        "header.theme_dark": "Dark mode",
        "header.theme_light": "Light mode",
        "header.lang_label": "Language",
        "header.create": "Create",
        "header.create_post_title": "New Dev Post",
        "header.create_post_desc": "Kudos, milestone, snippet or release",
        "header.create_space_title": "New Celebration",
        "header.create_space_desc": "Gallery, special letter and wishes wall",
        "header.notifications": "Notifications & Requests",
        "header.notifications_aria": "Notifications",
        "header.admin": "Admin",
        "header.admin_title": "Admin Dashboard",
        "header.edit_profile_title": "Edit Profile & Account",
        "header.logout": "Sign out",
        "header.logout_title": "Sign out",
        "header.login": "Sign in",
        "header.register": "Sign up",
        "sidebar.menu_section": "Menu",
        "sidebar.current_space": "Current Space",
        "sidebar.close_menu": "Close menu",
        "sidebar.quick_tools": "Quick Actions",
        "role.admin": "Admin",
        "role.writer": "Writer",
        "role.user": "Member",
        "occasion.all": "All Occasions",
        "occasion.birthday": "Dev Birthday",
        "occasion.promotion": "Promotion",
        "occasion.launch": "Launch",
        "occasion.milestone": "Milestone",
        "occasion.tribute": "Tribute",
        "occasion.default": "Celebration",
        "visibility.public": "Public",
        "visibility.followers": "Followers",
        "visibility.followers_full": "Followers Only",
        "visibility.private": "Private",
        "visibility.private_invite": "Private via Invite",
        "hero.kicker": "dev community · celebrations",
        "hero.title_prefix": "Celebrate milestones, share code and",
        "hero.title_highlight": "build bonds",
        "hero.title_suffix": "in the tech community.",
        "hero.subtitle": (
            "Create interactive celebration spaces with photo galleries, special letters and "
            "a wishes wall — with follower or invite-link privacy."
        ),
        "hero.btn_new_space": "New Celebration",
        "hero.btn_new_post": "New Dev Post",
        "hero.btn_create_account": "Create Dev Account",
        "hero.btn_login": "Sign in",
        "hero.btn_explore_spaces": "Explore Celebrations",
        "hero.spotlight_tag": "COMMUNITY SPOTLIGHT",
        "hero.spotlight_by": "by",
        "hero.spotlight_wishes": "wishes",
        "hero.spotlight_open": "Open Celebration",
        "composer.prompt": "What did you build, celebrate or learn today, {name}?",
        "composer.space_btn": "Celebration",
        "composer.space_title": "Create a new celebration space",
        "hub.spaces_heading": "Celebration Spaces",
        "hub.see_all": "See all",
        "hub.wishes_label": "wishes",
        "feed.tab_following": "For You / Following",
        "feed.tab_explore": "Public Explore",
        "feed.new_post": "New Post",
        "feed.filter_all": "All",
        "feed.filter_kudos": "Kudos",
        "feed.filter_milestone": "Milestones",
        "feed.filter_snippet": "Snippets",
        "feed.filter_discussion": "Discussions",
        "feed.filter_release": "Releases",
        "feed.filtering_by": "Filtering by:",
        "feed.clear_filter": "Clear filter",
        "feed.empty_title": "No posts found here",
        "feed.empty_following": (
            "Start following other devs in the sidebar or share your first milestone!"
        ),
        "feed.empty_explore": (
            "Be the first person to share kudos, a milestone or a code snippet."
        ),
        "feed.create_post_btn": "Create Post",
        "feed.view_explore": "View Public Explore",
        "pagination.prev": "Previous",
        "pagination.next": "Next",
        "pagination.info": "Page {page} of {pages}",
        "sidebar.birthdays_title": "Birthdays & Milestones",
        "sidebar.today": "Today!",
        "sidebar.tomorrow": "Tomorrow",
        "sidebar.in_days": "In {days}d",
        "sidebar.birthdays_empty": (
            "Follow community devs or add your birthday in your profile to celebrate together!"
        ),
        "sidebar.trending_title": "Trending Tags",
        "sidebar.trending_empty": "Use tags like python, docker or career in your posts.",
        "sidebar.devs_title": "Devs to Follow",
        "sidebar.devs_empty": "You are already connected with all suggested devs!",
        "social.follow": "Follow",
        "social.following": "Following",
        "social.requested": "Requested",
        "social.login_to_follow": "Sign in to Follow",
        "social.connections": "Connections",
        "social.followers": "Followers",
        "social.loading": "Loading...",
        "post.type_kudos": "Kudos",
        "post.type_milestone": "Milestone",
        "post.type_snippet": "Snippet",
        "post.type_discussion": "Discussion",
        "post.type_release": "Release",
        "post.default_headline": "Tech Professional",
        "post.pinned": "Pinned",
        "post.copy_code": "Copy Code",
        "post.linked_space": "Linked celebration:",
        "post.open": "Open",
        "post.comments": "Comments",
        "post.save": "Save",
        "post.saved": "Saved",
        "post.save_title": "Save post",
        "post.unsave_title": "Remove from saved",
        "post.delete_title": "Delete post",
        "post.comment_placeholder": "Write a comment...",
        "post.comment_send": "Comment",
        "post.login_to_comment": "Sign in to your account to comment.",
        "post.react_heart": "Like",
        "post.react_rocket": "Rocket",
        "post.react_fire": "Awesome",
        "post.react_bulb": "Insight",
        "post.react_clap": "Congrats",
        "spaces.title": "Celebration Spaces",
        "spaces.subtitle": (
            "Explore public tributes, celebrations from your dev network or manage your own celebration spaces."
        ),
        "spaces.cta_create": "Create Celebration Space",
        "spaces.cta_login": "Sign in to Create Space",
        "spaces.scope_explore": "Public Spaces",
        "spaces.scope_following": "My Network",
        "spaces.scope_mine": "My Celebrations",
        "spaces.search_placeholder": "Search celebrations...",
        "spaces.search_btn": "Search",
        "spaces.empty_title": "No celebration space found",
        "spaces.empty_desc": (
            "Adjust the filters above or create a new interactive space to celebrate with your network."
        ),
        "space.back_to_spaces": "Celebrations",
        "space.share_link": "Share Link",
        "space.settings": "Space Settings",
        "wizard.step1": "Welcome",
        "wizard.step2": "Message",
        "wizard.step3": "Terminal",
        "wizard.step4": "Wall",
        "wizard.edit_welcome": "Edit Welcome & Gallery",
        "wizard.empty_gallery_title": "Gallery Ready for Memories",
        "wizard.empty_gallery_desc": (
            "Add team photos, deploy screenshots or memorable moments to personalize this space."
        ),
        "wizard.add_photos": "Add Photos",
        "wizard.next_to_msg": "Next: Message",
        "wizard.edit_special": "Edit Special Message",
        "wizard.copy_msg": "Copy Message",
        "wizard.send_hug": "Send Virtual Hug",
        "wizard.back": "Back",
        "wizard.next": "Next",
        "wizard.manage_cmds": "Manage Commands",
        "wizard.terminal_title": "Interactive Dev Terminal",
        "wizard.terminal_desc": (
            "Explore commands for this celebration by clicking shortcuts or typing in the terminal "
            "(use ↑/↓ for history)."
        ),
        "wizard.terminal_welcome": (
            'Elos Dev Terminal v2.0 connected to "{title}". Type \'help\' to list commands.'
        ),
        "wizard.terminal_placeholder": "Type a command (e.g. help, poetry, secret)...",
        "wizard.go_to_mural": "Go to Wall",
        "wizard.mural_title": "Wishes Wall",
        "wizard.mural_desc": (
            "Leave a memorable note, a fun snippet or a reaction to mark this celebration."
        ),
        "wizard.wish_name": "Your Name",
        "wizard.wish_name_ph": "Your name",
        "wizard.wish_role": "Role / Relation",
        "wizard.wish_role_ph": "e.g. Backend Dev, Tech Lead, Friend",
        "wizard.wish_message": "Your Wish",
        "wizard.wish_message_ph": "Write your congratulations, kudos or special tribute...",
        "wizard.wish_add_snippet": "Add Optional Dev Snippet",
        "wizard.wish_snippet_label": "Dev Snippet (Optional)",
        "wizard.wish_submit": "Post to Wall",
        "wizard.wish_login_fallback": "Sign in to leave your wish on this wall.",
        "wizard.wish_pin": "Pin",
        "wizard.wish_unpin": "Unpin",
        "wizard.wish_delete": "Delete",
        "wizard.wish_replies": "Replies",
        "wizard.wish_reply_ph": "Reply or thank this wish...",
        "wizard.wish_reply_send": "Send",
        "wizard.mural_empty_title": "No wishes on this wall yet",
        "wizard.mural_empty_desc": "Be the first to leave a special message!",
        "wizard.restart": "Back to Start",
        "locked.private_desc": (
            "This celebration space is private. Only the host and people with the secret invite link "
            "can view and participate."
        ),
        "locked.followers_desc": (
            "This celebration space is exclusive to approved followers of @{username}. "
            "Follow this profile to unlock access once approved!"
        ),
        "locked.following_user": "Following @{username}",
        "locked.pending_request": "Pending Request",
        "locked.follow_user": "Follow @{username}",
        "locked.create_account": "Create Account",
        "locked.login_account": "Sign in to My Account",
        "locked.back_spaces": "Back to Celebrations",
        "profile.private_account": "Private Account",
        "profile.birthday": "Birthday:",
        "profile.member_since": "Member since",
        "profile.edit": "Edit Profile",
        "profile.posts": "Posts",
        "profile.dev_posts": "Dev Posts",
        "profile.pending_requests": "{count} pending follow request(s)",
        "profile.private_title": "This account is private",
        "profile.private_desc": (
            "Follow @{username} and wait for approval to view follower-only celebrations and posts."
        ),
        "profile.empty_spaces_title": "No visible celebrations",
        "profile.empty_spaces_own": (
            "Create your first celebration space to share with your network!"
        ),
        "profile.empty_spaces_other": "This profile has no celebrations visible to you yet.",
        "profile.empty_posts_title": "No visible dev posts",
        "profile.empty_posts_own": "Share a snippet, kudos or milestone with the community!",
        "profile.empty_posts_other": "No posts available at the moment.",
        "bookmarks.title": "Saved Posts",
        "bookmarks.subtitle": (
            "Your favorite snippets, technical discussions and kudos saved for quick access."
        ),
        "bookmarks.explore_cta": "Explore Community",
        "bookmarks.empty_title": "No saved posts yet",
        "bookmarks.empty_desc": "Click Save on any feed post to bookmark it here.",
        "bookmarks.explore_posts": "Explore Posts",
        "footer.desc": (
            "Platform built for developers and tech professionals to celebrate milestones, "
            "share technical knowledge and build genuine connections."
        ),
        "footer.badge_celebrations": "Dev Celebrations",
        "footer.badge_community": "Tech Community",
        "footer.col_nav": "Navigation",
        "footer.nav_feed": "Community Feed",
        "footer.nav_explore": "Public Explore",
        "footer.nav_spaces": "Celebration Spaces",
        "footer.nav_bookmarks": "Saved Posts",
        "footer.nav_profile": "My Dev Profile",
        "footer.col_support": "Support & Legal",
        "footer.support": "Contact / Support",
        "footer.faq": "Frequently Asked Questions (FAQ)",
        "footer.terms": "Terms of Use",
        "footer.privacy": "Privacy Policy",
        "footer.col_community": "Community",
        "footer.privacy_badge": "Follower & Invite Privacy",
        "footer.community_badge": "Dev Community • Real Connections",
        "footer.copyright": "Elos © 2026 — Dev Community & Celebrations.",
        "modal.close": "Close",
        "auth.login_title": "Sign in to Elos",
        "auth.login_subtitle": "Access your dev profile, celebrations and network.",
        "auth.email_or_user": "Email or @username",
        "auth.password": "Password",
        "auth.remember": "Keep me signed in",
        "auth.login_btn": "Sign in",
        "auth.no_account": "Don't have an account yet?",
        "auth.register_link": "Sign up for free",
        "auth.register_title": "Create Dev Account",
        "auth.register_subtitle": "Join the Elos community to celebrate milestones and share knowledge.",
        "auth.full_name": "Full Name",
        "auth.username": "Username (@handle)",
        "auth.username_help": "Optional: auto-generated if left blank.",
        "auth.email": "Email",
        "auth.headline": "Role / Tech Specialty",
        "auth.confirm_password": "Confirm Password",
        "auth.register_btn": "Create My Account",
        "auth.have_account": "Already have an account?",
        "auth.login_link": "Sign in now",
        "modal.create_space_title": "Create Celebration Space",
        "modal.create_space_subtitle": (
            "Build a celebration space with a photo gallery, special letter and wishes wall."
        ),
        "modal.create_space_btn": "Create & Open Celebration",
        "modal.create_post_title": "New Dev Post",
        "modal.create_post_subtitle": (
            "Share kudos, milestones, code snippets, technical discussions or new releases."
        ),
        "modal.create_post_btn": "Publish to Community",
        "modal.notifications_title": "Notifications & Requests",
        "modal.notifications_subtitle": (
            "Track new followers, pending requests, wishes and comments."
        ),
        "modal.mark_all_read": "Mark all as read",
        "modal.pending_requests": "Pending Follow Requests",
        "modal.recent_activity": "Recent Activity",
        "modal.loading_notifs": "Loading notifications...",
        "modal.profile_title": "My Dev Profile & Privacy",
        "modal.profile_subtitle": (
            "Customize your community identity, tech stack and follower controls."
        ),
        "modal.profile_tab_info": "Profile Details",
        "modal.profile_tab_security": "Security & Account",
        "modal.profile_save": "Save Profile Changes",
        "modal.admin_title": "Admin Dashboard — Elos",
        "modal.terms_title": "Terms of Use — Elos",
        "modal.privacy_title": "Privacy Policy",
        "modal.support_title": "Contact / Support",
        "modal.faq_title": "Frequently Asked Questions (FAQ)",
        "js.sound_on": "Sound: ON",
        "js.sound_off": "Sound: OFF",
        "js.hug_sent": "Virtual hug sent with warmth!",
        "js.copied": "Copied to clipboard!",
        "js.copy_code": "Copy Code",
        "js.follow": "Follow",
        "js.following": "Following",
        "js.requested": "Requested",
        "js.search_devs": "Devs",
        "js.search_spaces": "Celebrations",
        "js.search_posts": "Dev Posts",
        "js.search_empty": "No results found.",
        "js.wish_pinned": "Pinned",
        "js.wish_pin": "Pin",
        "js.wish_unpin": "Unpin",
        "js.wish_delete": "Delete",
        "js.wish_replies": "Replies",
        "js.wish_reply_ph": "Reply or thank this wish...",
        "js.wish_reply_send": "Send",
        "js.mark_read": "Mark as read",
        "js.theme_dark_on": "Dark mode enabled",
        "js.theme_light_on": "Light mode enabled",
    },
    "es": {
        "meta.site_title": "Elos — Comunidad Dev y Celebraciones",
        "meta.home_explore_title": "Elos — Explorar Comunidad Dev",
        "meta.home_feed_title": "Elos — Feed y Celebraciones Dev",
        "meta.spaces_title": "Elos — Espacios de Celebración",
        "meta.bookmarks_title": "Publicaciones Guardadas — Elos",
        "meta.space_suffix": "Elos Celebración",
        "meta.locked_prefix": "Acceso Restringido",
        "nav.home_aria": "Elos — Inicio",
        "nav.open_menu": "Abrir menú",
        "nav.primary_aria": "Navegación Principal",
        "nav.feed": "Feed",
        "nav.explore": "Explorar",
        "nav.celebrations": "Celebraciones",
        "nav.bookmarks": "Guardados",
        "nav.my_profile": "Mi Perfil",
        "header.search_placeholder": "Buscar @devs, celebraciones, #tags...",
        "header.search_aria": "Búsqueda global",
        "header.confetti": "Confeti",
        "header.confetti_title": "¡Lanzar Confeti!",
        "header.sound_on": "Sonido: ON",
        "header.sound_off": "Sonido: OFF",
        "header.sound_title": "Alternar Efectos de Sonido",
        "header.theme_toggle": "Cambiar modo claro/oscuro",
        "header.theme_dark": "Modo oscuro",
        "header.theme_light": "Modo claro",
        "header.lang_label": "Idioma",
        "header.create": "Crear",
        "header.create_post_title": "Nueva Publicación Dev",
        "header.create_post_desc": "Kudos, logro, snippet o release",
        "header.create_space_title": "Nueva Celebración",
        "header.create_space_desc": "Galería, mensaje especial y mural",
        "header.notifications": "Notificaciones y Solicitudes",
        "header.notifications_aria": "Notificaciones",
        "header.admin": "Admin",
        "header.admin_title": "Panel Administrativo",
        "header.edit_profile_title": "Editar Perfil y Cuenta",
        "header.logout": "Salir",
        "header.logout_title": "Cerrar Sesión",
        "header.login": "Entrar",
        "header.register": "Registrarse",
        "sidebar.menu_section": "Menú",
        "sidebar.current_space": "Espacio Actual",
        "sidebar.close_menu": "Cerrar menú",
        "sidebar.quick_tools": "Interacciones",
        "role.admin": "Admin",
        "role.writer": "Escritor",
        "role.user": "Miembro",
        "occasion.all": "Todas Ocasiones",
        "occasion.birthday": "Cumpleaños Dev",
        "occasion.promotion": "Ascenso",
        "occasion.launch": "Lanzamiento",
        "occasion.milestone": "Logro",
        "occasion.tribute": "Homenaje",
        "occasion.default": "Celebración",
        "visibility.public": "Público",
        "visibility.followers": "Seguidores",
        "visibility.followers_full": "Solo Seguidores",
        "visibility.private": "Privado",
        "visibility.private_invite": "Privado por Invitación",
        "hero.kicker": "comunidad dev · celebraciones",
        "hero.title_prefix": "Celebra logros, comparte código y",
        "hero.title_highlight": "crea lazos",
        "hero.title_suffix": "en la comunidad tech.",
        "hero.subtitle": (
            "Crea espacios interactivos de celebración con galería, mensaje especial y mural de "
            "felicitaciones — con privacidad por seguidores o enlace de invitación."
        ),
        "hero.btn_new_space": "Nueva Celebración",
        "hero.btn_new_post": "Nueva Publicación",
        "hero.btn_create_account": "Crear Cuenta Dev",
        "hero.btn_login": "Entrar",
        "hero.btn_explore_spaces": "Explorar Celebraciones",
        "hero.spotlight_tag": "DESTACADO DE LA COMUNIDAD",
        "hero.spotlight_by": "por",
        "hero.spotlight_wishes": "mensajes",
        "hero.spotlight_open": "Abrir Celebración",
        "composer.prompt": "¿Qué construiste, celebraste o descubriste hoy, {name}?",
        "composer.space_btn": "Celebración",
        "composer.space_title": "Crear un nuevo espacio de celebración",
        "hub.spaces_heading": "Espacios de Celebración",
        "hub.see_all": "Ver todos",
        "hub.wishes_label": "felicitaciones",
        "feed.tab_following": "Para Ti / Siguiendo",
        "feed.tab_explore": "Explorar Público",
        "feed.new_post": "Nueva Publicación",
        "feed.filter_all": "Todos",
        "feed.filter_kudos": "Kudos",
        "feed.filter_milestone": "Logros",
        "feed.filter_snippet": "Snippets",
        "feed.filter_discussion": "Debates",
        "feed.filter_release": "Releases",
        "feed.filtering_by": "Filtrando por:",
        "feed.clear_filter": "Limpiar filtro",
        "feed.empty_title": "No se encontraron publicaciones",
        "feed.empty_following": (
            "Sigue a otros devs en la barra lateral o publica tu primer logro."
        ),
        "feed.empty_explore": (
            "Sé la primera persona en publicar kudos, un logro o un snippet técnico."
        ),
        "feed.create_post_btn": "Crear Publicación",
        "feed.view_explore": "Ver Explorar Público",
        "pagination.prev": "Anterior",
        "pagination.next": "Siguiente",
        "pagination.info": "Página {page} de {pages}",
        "sidebar.birthdays_title": "Cumpleaños y Logros",
        "sidebar.today": "¡Hoy!",
        "sidebar.tomorrow": "Mañana",
        "sidebar.in_days": "En {days}d",
        "sidebar.birthdays_empty": (
            "Sigue a devs de la comunidad o añade tu cumpleaños en tu perfil para celebrar juntos."
        ),
        "sidebar.trending_title": "Etiquetas Populares",
        "sidebar.trending_empty": "Usa etiquetas como python, docker o carrera en tus publicaciones.",
        "sidebar.devs_title": "Devs para Seguir",
        "sidebar.devs_empty": "¡Ya estás conectado con todos los devs sugeridos!",
        "social.follow": "Seguir",
        "social.following": "Siguiendo",
        "social.requested": "Solicitado",
        "social.login_to_follow": "Entrar para Seguir",
        "social.connections": "Conexiones",
        "social.followers": "Seguidores",
        "social.loading": "Cargando...",
        "post.type_kudos": "Kudos",
        "post.type_milestone": "Logro",
        "post.type_snippet": "Snippet",
        "post.type_discussion": "Debate",
        "post.type_release": "Release",
        "post.default_headline": "Profesional de Tecnología",
        "post.pinned": "Fijado",
        "post.copy_code": "Copiar Código",
        "post.linked_space": "Celebración vinculada:",
        "post.open": "Abrir",
        "post.comments": "Comentarios",
        "post.save": "Guardar",
        "post.saved": "Guardado",
        "post.save_title": "Guardar publicación",
        "post.unsave_title": "Quitar de guardados",
        "post.delete_title": "Eliminar publicación",
        "post.comment_placeholder": "Escribe un comentario...",
        "post.comment_send": "Comentar",
        "post.login_to_comment": "Inicia sesión para comentar.",
        "post.react_heart": "Me gusta",
        "post.react_rocket": "Cohete",
        "post.react_fire": "Genial",
        "post.react_bulb": "Idea",
        "post.react_clap": "Felicidades",
        "spaces.title": "Espacios de Celebración",
        "spaces.subtitle": (
            "Explora homenajes públicos, celebraciones de tu red o gestiona tus espacios de celebración."
        ),
        "spaces.cta_create": "Crear Espacio de Celebración",
        "spaces.cta_login": "Entrar para Crear Espacio",
        "spaces.scope_explore": "Explorar Públicas",
        "spaces.scope_following": "De Mi Red",
        "spaces.scope_mine": "Mis Celebraciones",
        "spaces.search_placeholder": "Buscar celebración...",
        "spaces.search_btn": "Buscar",
        "spaces.empty_title": "No se encontraron espacios",
        "spaces.empty_desc": (
            "Ajusta los filtros o crea un nuevo espacio interactivo para celebrar con tu red."
        ),
        "space.back_to_spaces": "Celebraciones",
        "space.share_link": "Compartir Enlace",
        "space.settings": "Configurar Espacio",
        "wizard.step1": "Bienvenida",
        "wizard.step2": "Mensaje",
        "wizard.step3": "Terminal",
        "wizard.step4": "Mural",
        "wizard.edit_welcome": "Editar Bienvenida y Galería",
        "wizard.empty_gallery_title": "Galería Lista para Recuerdos",
        "wizard.empty_gallery_desc": (
            "Añade fotos del equipo, capturas de deploys o momentos inolvidables."
        ),
        "wizard.add_photos": "Añadir Fotos",
        "wizard.next_to_msg": "Ir al Mensaje",
        "wizard.edit_special": "Editar Mensaje Especial",
        "wizard.copy_msg": "Copiar Mensaje",
        "wizard.send_hug": "Enviar Abrazo Virtual",
        "wizard.back": "Volver",
        "wizard.next": "Siguiente",
        "wizard.manage_cmds": "Gestionar Comandos",
        "wizard.terminal_title": "Terminal Dev Interactivo",
        "wizard.terminal_desc": (
            "Explora los comandos de esta celebración pulsando los atajos o escribiendo en el terminal."
        ),
        "wizard.terminal_welcome": (
            'Elos Dev Terminal v2.0 conectado al espacio "{title}". Escribe \'help\' para ver comandos.'
        ),
        "wizard.terminal_placeholder": "Escribe un comando (ej: help, poetry, secret)...",
        "wizard.go_to_mural": "Ir al Mural",
        "wizard.mural_title": "Mural de Felicitaciones",
        "wizard.mural_desc": (
            "Deja un mensaje memorable, código o reacción para recordar esta celebración."
        ),
        "wizard.wish_name": "Tu Nombre",
        "wizard.wish_name_ph": "Tu nombre",
        "wizard.wish_role": "Cargo / Relación",
        "wizard.wish_role_ph": "Ej: Backend Dev, Tech Lead, Amigo",
        "wizard.wish_message": "Tu Felicitación",
        "wizard.wish_message_ph": "Escribe tus felicitaciones, kudos o dedicatoria especial...",
        "wizard.wish_add_snippet": "Añadir Snippet Dev Opcional",
        "wizard.wish_snippet_label": "Snippet Dev (Opcional)",
        "wizard.wish_submit": "Publicar en el Mural",
        "wizard.wish_login_fallback": "Inicia sesión para dejar tu felicitación en este mural.",
        "wizard.wish_pin": "Fijar",
        "wizard.wish_unpin": "Desfijar",
        "wizard.wish_delete": "Eliminar",
        "wizard.wish_replies": "Respuestas",
        "wizard.wish_reply_ph": "Responder o agradecer esta felicitación...",
        "wizard.wish_reply_send": "Enviar",
        "wizard.mural_empty_title": "Aún no hay felicitaciones en este mural",
        "wizard.mural_empty_desc": "¡Sé la primera persona en dejar un mensaje especial!",
        "wizard.restart": "Ver desde el Inicio",
        "locked.private_desc": (
            "Este espacio de celebración es privado. Solo el anfitrión y quienes tengan el enlace "
            "secreto de invitación pueden verlo."
        ),
        "locked.followers_desc": (
            "Este espacio es exclusivo para seguidores aceptados de @{username}. "
            "¡Sigue este perfil para desbloquear el acceso!"
        ),
        "locked.following_user": "Siguiendo a @{username}",
        "locked.pending_request": "Solicitud Pendiente",
        "locked.follow_user": "Seguir a @{username}",
        "locked.create_account": "Crear Cuenta",
        "locked.login_account": "Entrar a Mi Cuenta",
        "locked.back_spaces": "Volver a Celebraciones",
        "profile.private_account": "Cuenta Privada",
        "profile.birthday": "Cumpleaños:",
        "profile.member_since": "En la comunidad desde",
        "profile.edit": "Editar Perfil",
        "profile.posts": "Publicaciones",
        "profile.dev_posts": "Publicaciones Dev",
        "profile.pending_requests": "{count} solicitud(es) de seguimiento pendiente(s)",
        "profile.private_title": "Esta cuenta es privada",
        "profile.private_desc": (
            "Sigue a @{username} y espera aprobación para ver sus celebraciones y publicaciones exclusivas."
        ),
        "profile.empty_spaces_title": "Ninguna celebración visible",
        "profile.empty_spaces_own": "¡Crea tu primer espacio de celebración para compartir con tu red!",
        "profile.empty_spaces_other": "Este perfil aún no tiene celebraciones visibles para ti.",
        "profile.empty_posts_title": "Ninguna publicación dev visible",
        "profile.empty_posts_own": "¡Comparte un snippet, kudos o logro con la comunidad!",
        "profile.empty_posts_other": "No hay publicaciones disponibles en este momento.",
        "bookmarks.title": "Publicaciones Guardadas",
        "bookmarks.subtitle": (
            "Tus snippets favoritos, debates técnicos y kudos guardados para consultar cuando quieras."
        ),
        "bookmarks.explore_cta": "Explorar Comunidad",
        "bookmarks.empty_title": "Aún no tienes publicaciones guardadas",
        "bookmarks.empty_desc": "Haz clic en Guardar en cualquier publicación del feed.",
        "bookmarks.explore_posts": "Explorar Publicaciones",
        "footer.desc": (
            "Plataforma creada para que desarrolladores y profesionales tech celebren logros, "
            "compartan conocimiento técnico y creen conexiones reales."
        ),
        "footer.badge_celebrations": "Celebraciones Dev",
        "footer.badge_community": "Comunidad Tech",
        "footer.col_nav": "Navegación",
        "footer.nav_feed": "Feed de la Comunidad",
        "footer.nav_explore": "Explorar Público",
        "footer.nav_spaces": "Espacios de Celebración",
        "footer.nav_bookmarks": "Publicaciones Guardadas",
        "footer.nav_profile": "Mi Perfil Dev",
        "footer.col_support": "Soporte y Legal",
        "footer.support": "Contacto / Soporte",
        "footer.faq": "Preguntas Frecuentes (FAQ)",
        "footer.terms": "Términos de Uso",
        "footer.privacy": "Política de Privacidad",
        "footer.col_community": "Comunidad",
        "footer.privacy_badge": "Privacidad por Seguidores e Invitación",
        "footer.community_badge": "Comunidad Dev • Conexiones Reales",
        "footer.copyright": "Elos © 2026 — Comunidad Dev y Celebraciones.",
        "modal.close": "Cerrar",
        "auth.login_title": "Entrar en Elos",
        "auth.login_subtitle": "Accede a tu perfil dev, celebraciones y red de conexiones.",
        "auth.email_or_user": "Correo o @username",
        "auth.password": "Contraseña",
        "auth.remember": "Mantener mi sesión iniciada",
        "auth.login_btn": "Entrar",
        "auth.no_account": "¿Aún no tienes cuenta?",
        "auth.register_link": "Regístrate gratis",
        "auth.register_title": "Crear Cuenta Dev",
        "auth.register_subtitle": "Únete a la comunidad Elos para celebrar logros y compartir conocimiento.",
        "auth.full_name": "Nombre Completo",
        "auth.username": "Usuario (@handle)",
        "auth.username_help": "Opcional: se genera automáticamente si queda vacío.",
        "auth.email": "Correo",
        "auth.headline": "Cargo / Especialidad Tech",
        "auth.confirm_password": "Confirmar Contraseña",
        "auth.register_btn": "Crear Mi Cuenta",
        "auth.have_account": "¿Ya tienes una cuenta?",
        "auth.login_link": "Iniciar sesión",
        "modal.create_space_title": "Crear Espacio de Celebración",
        "modal.create_space_subtitle": (
            "Crea una celebración con galería de fotos, mensaje especial y mural."
        ),
        "modal.create_space_btn": "Crear y Abrir Celebración",
        "modal.create_post_title": "Nueva Publicación Dev",
        "modal.create_post_subtitle": (
            "Comparte kudos, logros, snippets de código, debates técnicos o nuevos releases."
        ),
        "modal.create_post_btn": "Publicar en la Comunidad",
        "modal.notifications_title": "Notificaciones y Solicitudes",
        "modal.notifications_subtitle": (
            "Sigue nuevos seguidores, solicitudes pendientes, felicitaciones y comentarios."
        ),
        "modal.mark_all_read": "Marcar todas como leídas",
        "modal.pending_requests": "Solicitudes de Seguimiento Pendientes",
        "modal.recent_activity": "Actividad Reciente",
        "modal.loading_notifs": "Cargando notificaciones...",
        "modal.profile_title": "Mi Perfil Dev y Privacidad",
        "modal.profile_subtitle": (
            "Personaliza tu identidad, tu stack técnica y el control de seguidores."
        ),
        "modal.profile_tab_info": "Datos del Perfil",
        "modal.profile_tab_security": "Seguridad y Cuenta",
        "modal.profile_save": "Guardar Cambios del Perfil",
        "modal.admin_title": "Panel Administrativo — Elos",
        "modal.terms_title": "Términos de Uso — Elos",
        "modal.privacy_title": "Política de Privacidad",
        "modal.support_title": "Contacto / Soporte",
        "modal.faq_title": "Preguntas Frecuentes (FAQ)",
        "js.sound_on": "Sonido: ON",
        "js.sound_off": "Sonido: OFF",
        "js.hug_sent": "¡Abrazo virtual enviado con cariño!",
        "js.copied": "¡Copiado al portapapeles!",
        "js.copy_code": "Copiar Código",
        "js.follow": "Seguir",
        "js.following": "Siguiendo",
        "js.requested": "Solicitado",
        "js.search_devs": "Devs",
        "js.search_spaces": "Celebraciones",
        "js.search_posts": "Publicaciones Dev",
        "js.search_empty": "No se encontraron resultados.",
        "js.wish_pinned": "Fijado",
        "js.wish_pin": "Fijar",
        "js.wish_unpin": "Desfijar",
        "js.wish_delete": "Eliminar",
        "js.wish_replies": "Respuestas",
        "js.wish_reply_ph": "Responder o agradecer esta felicitación...",
        "js.wish_reply_send": "Enviar",
        "js.mark_read": "Marcar como leída",
        "js.theme_dark_on": "Modo oscuro activado",
        "js.theme_light_on": "Modo claro activado",
    },
}


def normalize_language(raw: Optional[str]) -> Optional[str]:
    """Normaliza códigos de idioma como 'pt-BR', 'en-US', 'es' para o catálogo suportado."""
    if not raw:
        return None
    cleaned = str(raw).strip().lower().replace("_", "-")
    primary = cleaned.split("-", 1)[0]
    if primary in SUPPORTED_LANGUAGES:
        return primary
    return None


def resolve_language() -> str:
    """Resolve o idioma ativo da requisição atual (query -> session -> cookie -> pt)."""
    if not has_request_context():
        return DEFAULT_LANGUAGE

    query_lang = normalize_language(request.args.get("lang"))
    if query_lang:
        return query_lang

    session_lang = normalize_language(session.get("lang"))
    if session_lang:
        return session_lang

    cookie_lang = normalize_language(request.cookies.get(LANG_COOKIE_NAME))
    if cookie_lang:
        return cookie_lang

    return DEFAULT_LANGUAGE


def translate(key: str, lang: Optional[str] = None, **kwargs: Any) -> str:
    """Traduz uma chave de catálogo com fallback seguro para Português e formatação opcional."""
    resolved_lang = normalize_language(lang) or resolve_language()
    catalog: Mapping[str, str] = TRANSLATIONS.get(resolved_lang, TRANSLATIONS[DEFAULT_LANGUAGE])
    template = catalog.get(key) or TRANSLATIONS[DEFAULT_LANGUAGE].get(key) or key
    if kwargs:
        try:
            return template.format(**kwargs)
        except (KeyError, ValueError, IndexError):
            return template
    return template


def get_js_translations(lang: Optional[str] = None) -> Dict[str, str]:
    """Retorna o subconjunto de traduções consumido pelos módulos JavaScript."""
    resolved_lang = normalize_language(lang) or resolve_language()
    base = TRANSLATIONS[DEFAULT_LANGUAGE]
    current = TRANSLATIONS.get(resolved_lang, base)
    return {
        k: current.get(k, v)
        for k, v in base.items()
        if k.startswith("js.")
    }
