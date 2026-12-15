"""Per-account language catalogue for C_A OS.

Portuguese (``pt``) is the default and the language everything
was written in; English (``en``) is the second language. The
setting follows the account — it lives in Firestore at
``users/{uid}/settings/preferences`` (``language`` field) — so
the same user sees the same language on the site, in the
terminal and on the desktop.

One string per key, in both languages — never a bare literal in
the UI code for a covered surface. ``translate()`` never raises:
an unknown key falls back to the Portuguese text, and an
unknown language code falls back to Portuguese. Tests enforce
that every key exists in both languages (see
``tests/test_languages.py``), so a missing translation fails the
suite instead of crashing the UI.

To add a language later: add its code to
``SUPPORTED_LANGUAGES``, add a column to every entry in
``STRINGS``, add the same code to ``site/lang.js`` and to the
Firestore rules (``validPreferences``). The site catalogue and
this one cover different surfaces, so some keys are duplicated
between them — that is expected; each codebase keeps its own
single source of truth.
"""

from typing import Dict

# Languages the OS and the site know, in preference order. The
# first is the default when no setting exists.
SUPPORTED_LANGUAGES = ("pt", "en")
DEFAULT_LANGUAGE = "pt"

# Display name of each language, in that language itself, so the
# selector is understandable no matter which language is active.
LANGUAGE_NAMES = {
    "pt": "Português",
    "en": "English",
}


def is_supported_language(code) -> bool:
    """True for a language code the OS and the site both know."""
    return isinstance(code, str) and code in SUPPORTED_LANGUAGES


def normalize_language(code) -> str:
    """A language code, or the default when it is not supported.

    Anything unknown — a typo, an old code, a non-string from
    Firestore — becomes Portuguese, never an error.
    """
    if is_supported_language(code):
        return code
    return DEFAULT_LANGUAGE


# One entry per UI string, keyed by a stable id. Placeholders use
# str.format names ({email}, {count}, ...) and are filled by the
# caller through translate().
STRINGS: Dict[str, Dict[str, str]] = {
    # --- Terminal banner and sign-in (cli.py) ---
    "banner": {
        "pt": "C_A OS 0.1 | terminal local | biblioteca padrão do Python",
        "en": "C_A OS 0.1 | local terminal | Python standard library",
    },
    "login_prompt": {
        "pt": "Firebase: [1] entrar  [2] criar conta  [wiki]: ",
        "en": "Firebase: [1] sign in  [2] create account  [wiki]: ",
    },
    "offline_prompt": {
        "pt": "Usar C_A OS offline? [s/N] (ou wiki): ",
        "en": "Use C_A OS offline? [y/N] (or wiki): ",
    },
    "offline_started": {
        "pt": "Sessão offline iniciada. Firebase e sincronização estão indisponíveis.",
        "en": "Offline session started. Firebase and sync are unavailable.",
    },
    "offline_answer": {
        "pt": "Responde s para usar offline ou n para sair.",
        "en": "Answer y to use offline or n to exit.",
    },
    "email_prompt": {
        "pt": "Email: ",
        "en": "Email: ",
    },
    "password_prompt": {
        "pt": "Palavra-passe Firebase: ",
        "en": "Firebase password: ",
    },
    "confirm_password_prompt": {
        "pt": "Confirma a palavra-passe: ",
        "en": "Confirm password: ",
    },
    "passwords_do_not_match": {
        "pt": "As palavras-passe não coincidem.",
        "en": "The passwords do not match.",
    },
    "password_too_short": {
        "pt": "A palavra-passe Firebase precisa de ter pelo menos {min} caracteres.",
        "en": "The Firebase password needs at least {min} characters.",
    },
    "choose_1_or_2": {
        "pt": "Escolhe 1 para entrar ou 2 para criar uma conta.",
        "en": "Choose 1 to sign in or 2 to create an account.",
    },
    "too_many_attempts": {
        "pt": "Demasiadas tentativas falhadas de início de sessão ({max}). Aguarda um pouco e tenta novamente mais tarde.",
        "en": "Too many failed sign-in attempts ({max}). Wait a while and try again later.",
    },
    "session_started": {
        "pt": "Sessão Firebase iniciada para {email}.",
        "en": "Firebase session started for {email}.",
    },
    "session_ended": {
        "pt": "Sessão encerrada.",
        "en": "Session ended.",
    },
    "firebase_session_ended": {
        "pt": "Sessão Firebase encerrada.",
        "en": "Firebase session ended.",
    },
    "device_revoked": {
        "pt": "Este dispositivo foi revogado no site C_A Shield. Desfaz a revogação no site para voltares a entrar.",
        "en": "This device was revoked on the C_A Shield site. Undo the revocation on the site to sign in again.",
    },
    "account_blocked": {
        "pt": "Esta conta está {word}{suffix} Fala com o administrador para resolver.",
        "en": "This account is {word}{suffix} Talk to the administrator to resolve it.",
    },
    "word_suspended": {
        "pt": "suspensa",
        "en": "suspended",
    },
    "word_banned": {
        "pt": "banida",
        "en": "banned",
    },
    "admin_only_entry": {
        "pt": "Esta entrada é só para o administrador do C_A OS.",
        "en": "This entry is only for the C_A OS administrator.",
    },
    "admin_warning": {
        "pt": "Aviso do administrador: {warning}",
        "en": "Administrator warning: {warning}",
    },
    # --- Login approval (cli.py) ---
    "approval_unreadable": {
        "pt": "Aviso: não foi possível ler a definição de aprovação de início de sessão; a entrar sem aprovação.",
        "en": "Warning: could not read the sign-in approval setting; signing in without approval.",
    },
    "approval_request_failed": {
        "pt": "Não foi possível pedir a aprovação de início de sessão: {error}",
        "en": "Could not request sign-in approval: {error}",
    },
    "approval_waiting": {
        "pt": "À espera de aprovação no site... Aprova ou recusa o início de sessão no Centro de notificações da tua conta (Ctrl+C cancela).",
        "en": "Waiting for approval on the site... Approve or deny the sign-in in the notification centre on your account page (Ctrl+C cancels).",
    },
    "approval_expired": {
        "pt": "A aprovação expirou (5 minutos sem resposta). O início de sessão foi recusado.",
        "en": "The approval expired (5 minutes without an answer). The sign-in was refused.",
    },
    "approval_denied": {
        "pt": "O início de sessão foi recusado no site. A sessão foi encerrada.",
        "en": "The sign-in was denied on the site. The session was ended.",
    },
    "approval_cancelled": {
        "pt": "Aprovação cancelada. O início de sessão foi recusado.",
        "en": "Approval cancelled. The sign-in was refused.",
    },
    # --- Auto-lock (cli.py, tk_terminal.py) ---
    "lock_no_local_user": {
        "pt": "Não há utilizador local para desbloquear a sessão.",
        "en": "There is no local user to unlock the session.",
    },
    "lock_starting": {
        "pt": "A bloquear a sessão...",
        "en": "Locking the session...",
    },
    "lock_locked": {
        "pt": "Sessão bloqueada. Escreve a palavra-passe local para continuar.",
        "en": "Session locked. Enter the local password to continue.",
    },
    "lock_password_prompt": {
        "pt": "Palavra-passe local para desbloquear: ",
        "en": "Local password to unlock: ",
    },
    "lock_wrong_password": {
        "pt": "Palavra-passe incorreta. Tenta novamente.",
        "en": "Wrong password. Try again.",
    },
    "lock_unlocked": {
        "pt": "Sessão desbloqueada.",
        "en": "Session unlocked.",
    },
    "lock_overlay_title": {
        "pt": "C_A OS — Sessão bloqueada",
        "en": "C_A OS — Session locked",
    },
    "lock_overlay_heading": {
        "pt": "Sessão bloqueada",
        "en": "Session locked",
    },
    "lock_overlay_text": {
        "pt": "Escreve a palavra-passe local de {username} para continuar.",
        "en": "Enter the local password for {username} to continue.",
    },
    "lock_unlock_button": {
        "pt": "Desbloquear",
        "en": "Unlock",
    },
    "lock_approval_waiting": {
        "pt": "Sessão bloqueada. Aprova o desbloqueio na app ou noutra sessão (Ctrl+C usa a palavra-passe local).",
        "en": "Session locked. Approve the unlock in the app or another session (Ctrl+C uses the local password).",
    },
    "lock_approval_fallback": {
        "pt": "A aprovação não desbloqueou a sessão. Usa a palavra-passe local como recuperação.",
        "en": "Approval did not unlock the session. Use the local password as recovery.",
    },
    "lock_unlocked_approval": {
        "pt": "Sessão desbloqueada por aprovação.",
        "en": "Session unlocked by approval.",
    },
    "lock_overlay_approval_text": {
        "pt": "Aprova o desbloqueio na app ou noutra sessão, ou escreve a palavra-passe local de {username} como recuperação.",
        "en": "Approve the unlock in the app or another session, or enter the local password for {username} as recovery.",
    },
    # --- language command (commands.py, cli.py) ---
    "language_loading": {
        "pt": "A consultar o idioma...",
        "en": "Loading the language...",
    },
    "language_saving": {
        "pt": "A guardar o idioma...",
        "en": "Saving the language...",
    },
    "language_current": {
        "pt": "Idioma atual: {language}.",
        "en": "Current language: {language}.",
    },
    "language_changed": {
        "pt": "Idioma alterado para {language}.",
        "en": "Language changed to {language}.",
    },
    "language_not_saved": {
        "pt": "Não foi possível guardar o idioma. Tenta novamente.",
        "en": "Could not save the language. Try again.",
    },
    "language_invalid": {
        "pt": "Idioma inválido. Usa pt ou en.",
        "en": "Invalid language. Use pt or en.",
    },
    "language_usage": {
        "pt": "Uso: language [pt|en]",
        "en": "Usage: language [pt|en]",
    },
    "language_needs_signin": {
        "pt": "É preciso ter sessão iniciada no Firebase para mudar o idioma.",
        "en": "You need to be signed in to Firebase to change the language.",
    },
    # --- Desktop chrome (desktop.py) ---
    "desktop_start": {
        "pt": "CA  Iniciar",
        "en": "CA  Start",
    },
    "desktop_search_apps": {
        "pt": "Pesquisar apps",
        "en": "Search apps",
    },
    "desktop_search_apps_long": {
        "pt": "Pesquisar aplicações...",
        "en": "Search apps...",
    },
    "desktop_notifications": {
        "pt": "Notificações ({count})",
        "en": "Notifications ({count})",
    },
    "desktop_settings": {
        "pt": "Definições",
        "en": "Settings",
    },
    "desktop_offline": {
        "pt": "Modo offline",
        "en": "Offline mode",
    },
    "desktop_firebase_on": {
        "pt": "Firebase ligado",
        "en": "Firebase connected",
    },
    "desktop_welcome": {
        "pt": "Abre uma aplicação no ambiente de trabalho ou no menu Iniciar.",
        "en": "Open an app from the desktop or the Start menu.",
    },
    "desktop_run_program": {
        "pt": "Executar programa...",
        "en": "Run program...",
    },
    "desktop_shutdown": {
        "pt": "Desligar",
        "en": "Shut down",
    },
    "desktop_notification_centre": {
        "pt": "Centro de notificações",
        "en": "Notification centre",
    },
    "desktop_update_restart": {
        "pt": "Atualizar e reiniciar no terminal",
        "en": "Update and restart in the terminal",
    },
    "desktop_close": {
        "pt": "Fechar",
        "en": "Close",
    },
    # Built-in app names and desktop labels.
    "app_files_name": {
        "pt": "Ficheiros",
        "en": "Files",
    },
    "app_files_label": {
        "pt": "Ficheiros\nExplorador",
        "en": "Files\nExplorer",
    },
    "app_notes_name": {
        "pt": "Notas",
        "en": "Notes",
    },
    "app_notes_label": {
        "pt": "Notas\nbbEditor",
        "en": "Notes\nbbEditor",
    },
    "app_terminal_name": {
        "pt": "Terminal C_A OS",
        "en": "C_A OS Terminal",
    },
    "app_settings_name": {
        "pt": "Definições",
        "en": "Settings",
    },
    "app_settings_label": {
        "pt": "Definições\nSistema",
        "en": "Settings\nSystem",
    },
    "app_publisher_name": {
        "pt": "Publicar aplicação",
        "en": "Publish app",
    },
    "app_publisher_label": {
        "pt": "Publicar\naplicação",
        "en": "Publish\napp",
    },
    "app_files_title": {
        "pt": "Explorador de ficheiros",
        "en": "File explorer",
    },
    "app_store_label": {
        "pt": "App Store\nAplicações",
        "en": "App Store\nApps",
    },
    # --- Notification hub / update (desktop.py) ---
    "update_available_safety": {
        "pt": "Está disponível uma atualização da C_A OS ({commit}), mas o modo de segurança bloqueia atualizações. Desativa-o com osaccess normal para continuar.",
        "en": "A C_A OS update is available ({commit}), but safety mode blocks updates. Turn it off with osaccess normal to continue.",
    },
    "update_available": {
        "pt": "Está disponível uma atualização da C_A OS ({commit}). Ao continuar, o gestor fecha a instância atual e as apps C_A OS controladas, atualiza os ficheiros e reinicia o terminal.",
        "en": "A C_A OS update is available ({commit}). If you continue, the manager closes the current instance and the managed C_A OS apps, updates the files and restarts the terminal.",
    },
    "update_check_failed": {
        "pt": "Não foi possível verificar atualizações: {error}",
        "en": "Could not check for updates: {error}",
    },
    "update_none": {
        "pt": "Não há atualizações da C_A OS pendentes.",
        "en": "There are no pending C_A OS updates.",
    },
    "update_checking": {
        "pt": "A verificar atualizações da C_A OS...",
        "en": "Checking for C_A OS updates...",
    },
    "update_safety_title": {
        "pt": "Modo de segurança",
        "en": "Safety mode",
    },
    "update_safety_text": {
        "pt": "Desativa o modo de segurança com osaccess normal antes de atualizar.",
        "en": "Turn off safety mode with osaccess normal before updating.",
    },
    "update_title": {
        "pt": "Atualizar C_A OS",
        "en": "Update C_A OS",
    },
    "update_confirm": {
        "pt": "A atualização fecha esta sessão e as apps C_A OS controladas. No final, será iniciado o terminal. Continuar?",
        "en": "The update closes this session and the managed C_A OS apps. At the end, the terminal will start. Continue?",
    },
    "update_no_manager": {
        "pt": "Não existe um gestor de atualização disponível.",
        "en": "There is no update manager available.",
    },
    # --- Settings app (desktop.py) ---
    "settings_system": {
        "pt": "Sistema",
        "en": "System",
    },
    "settings_user": {
        "pt": "Utilizador",
        "en": "User",
    },
    "settings_files": {
        "pt": "Ficheiros",
        "en": "Files",
    },
    "settings_sync": {
        "pt": "Sincronização",
        "en": "Sync",
    },
    "settings_sync_hint": {
        "pt": "Usa implode true no terminal para enviar um snapshot.",
        "en": "Use implode true in the terminal to send a snapshot.",
    },
    "settings_advanced": {
        "pt": "Personalização avançada",
        "en": "Advanced customization",
    },
    "settings_theme": {
        "pt": "Tema",
        "en": "Theme",
    },
    "settings_taskbar": {
        "pt": "Barra",
        "en": "Taskbar",
    },
    "settings_taskbar_size": {
        "pt": "Tamanho da barra",
        "en": "Taskbar size",
    },
    "settings_taskbar_shortcuts": {
        "pt": "Atalhos da barra",
        "en": "Taskbar shortcuts",
    },
    "settings_desktop_icons": {
        "pt": "Ícones do ambiente",
        "en": "Desktop icons",
    },
    "settings_accent": {
        "pt": "Cor de destaque",
        "en": "Accent color",
    },
    "settings_language": {
        "pt": "Idioma",
        "en": "Language",
    },
    "settings_language_hint": {
        "pt": "O idioma segue a tua conta: muda aqui, no terminal com language, ou no site.",
        "en": "The language follows your account: change it here, in the terminal with language, or on the site.",
    },
    "settings_default_visual": {
        "pt": "A usar o visual predefinido.",
        "en": "Using the default look.",
    },
    "settings_wallpaper": {
        "pt": "Wallpaper: {name}",
        "en": "Wallpaper: {name}",
    },
    "settings_wallpaper_default": {
        "pt": "Wallpaper predefinido.",
        "en": "Default wallpaper.",
    },
    "settings_explorer_icon": {
        "pt": "Ícone do Explorador: {name}",
        "en": "Explorer icon: {name}",
    },
    "settings_connected": {
        "pt": "Ligado",
        "en": "Connected",
    },
    "settings_choose_wallpaper": {
        "pt": "Escolher wallpaper",
        "en": "Choose wallpaper",
    },
    "settings_remove_wallpaper": {
        "pt": "Remover wallpaper",
        "en": "Remove wallpaper",
    },
    "settings_change_explorer_icon": {
        "pt": "Mudar ícone Explorer",
        "en": "Change Explorer icon",
    },
    "settings_reset_icon": {
        "pt": "Repor ícone",
        "en": "Reset icon",
    },
    "settings_reset_customization": {
        "pt": "Repor personalização",
        "en": "Reset customization",
    },
    "theme_dark": {
        "pt": "Escuro",
        "en": "Dark",
    },
    "theme_light": {
        "pt": "Claro",
        "en": "Light",
    },
    "taskbar_bottom": {
        "pt": "Em baixo",
        "en": "Bottom",
    },
    "taskbar_top": {
        "pt": "Em cima",
        "en": "Top",
    },
    "taskbar_compact": {
        "pt": "Compacta",
        "en": "Compact",
    },
    "taskbar_standard": {
        "pt": "Normal",
        "en": "Standard",
    },
    "taskbar_large": {
        "pt": "Grande",
        "en": "Large",
    },
    "taskbar_left": {
        "pt": "À esquerda",
        "en": "Left",
    },
    "taskbar_center": {
        "pt": "Centrados",
        "en": "Centered",
    },
    "icons_small": {
        "pt": "Pequenos",
        "en": "Small",
    },
    "icons_medium": {
        "pt": "Normais",
        "en": "Medium",
    },
    "icons_large": {
        "pt": "Grandes",
        "en": "Large",
    },
    # --- Multiplayer (commands.py, cli.py, multiplayer.py) ---
    "multiplayer_usage": {
        "pt": "Uso: multiplayer host | open | join <código> | board <código> | play <código> <1-9> | leave <código>",
        "en": "Usage: multiplayer host | open | join <code> | board <code> | play <code> <1-9> | leave <code>",
    },
    "multiplayer_help": {
        "pt": "Multijogador — jogo do galo com um amigo:\n  multiplayer host — cria uma sessão e mostra o código\n  multiplayer open — lista as sessões à espera de adversário\n  multiplayer join <código> — entra numa sessão\n  multiplayer board <código> — mostra o tabuleiro\n  multiplayer play <código> <1-9> — joga numa casa\n  multiplayer leave <código> — sai da sessão",
        "en": "Multiplayer — tic-tac-toe with a friend:\n  multiplayer host — creates a session and shows the code\n  multiplayer open — lists sessions waiting for an opponent\n  multiplayer join <code> — joins a session\n  multiplayer board <code> — shows the board\n  multiplayer play <code> <1-9> — plays in a cell\n  multiplayer leave <code> — leaves the session",
    },
    "multiplayer_needs_signin": {
        "pt": "É preciso ter sessão iniciada no Firebase para jogar em multijogador.",
        "en": "You need to be signed in to Firebase to play multiplayer.",
    },
    "multiplayer_not_configured": {
        "pt": "A Realtime Database ainda não está configurada: ativa-a no Console do Firebase e escreve o endereço (databaseURL) em firebase_config.json.",
        "en": "The Realtime Database is not configured yet: enable it in the Firebase Console and write its address (databaseURL) in firebase_config.json.",
    },
    "multiplayer_error": {
        "pt": "Não foi possível falar com a Realtime Database: {error}",
        "en": "Could not reach the Realtime Database: {error}",
    },
    "multiplayer_hosted": {
        "pt": "Sessão criada! Código: {session_code}. Partilha-o com um amigo — ele entra com: multiplayer join {session_code}",
        "en": "Session created! Code: {session_code}. Share it with a friend — they join with: multiplayer join {session_code}",
    },
    "multiplayer_no_open": {
        "pt": "Não há sessões à espera de adversário. Cria uma com: multiplayer host",
        "en": "There are no sessions waiting for an opponent. Create one with: multiplayer host",
    },
    "multiplayer_open_list": {
        "pt": "Sessões à espera de adversário:",
        "en": "Sessions waiting for an opponent:",
    },
    "multiplayer_joined": {
        "pt": "Entraste na sessão {session_code}! És o O — o X (anfitrião) joga primeiro.",
        "en": "You joined session {session_code}! You are O — X (the host) plays first.",
    },
    "multiplayer_not_found": {
        "pt": "Não há nenhuma sessão com o código {session_code}. Confirma o código ou vê as sessões abertas com: multiplayer open",
        "en": "There is no session with the code {session_code}. Check the code or list open sessions with: multiplayer open",
    },
    "multiplayer_full": {
        "pt": "Essa sessão já tem adversário.",
        "en": "That session already has an opponent.",
    },
    "multiplayer_already_in": {
        "pt": "Já estás nessa sessão.",
        "en": "You are already in that session.",
    },
    "multiplayer_not_in": {
        "pt": "Não estás nessa sessão.",
        "en": "You are not in that session.",
    },
    "multiplayer_not_your_turn": {
        "pt": "Ainda não é a tua vez.",
        "en": "It is not your turn yet.",
    },
    "multiplayer_waiting": {
        "pt": "A sessão ainda está à espera de um adversário.",
        "en": "The session is still waiting for an opponent.",
    },
    "multiplayer_left": {
        "pt": "Saíste da sessão {session_code}.",
        "en": "You left session {session_code}.",
    },
    "multiplayer_moved": {
        "pt": "Jogaste na casa {cell}.",
        "en": "You played in cell {cell}.",
    },
    # --- Friends (commands.py, cli.py) ---
    "friends_usage": {
        "pt": "Uso: friends | friends requests | friends add <@nick|uid> | friends accept <@nick|uid> | friends decline <@nick|uid> | friends remove <@nick|uid>",
        "en": "Usage: friends | friends requests | friends add <@nick|uid> | friends accept <@nick|uid> | friends decline <@nick|uid> | friends remove <@nick|uid>",
    },
    "friends_needs_signin": {
        "pt": "É preciso ter sessão iniciada no Firebase para gerir os amigos.",
        "en": "You need to be signed in to Firebase to manage friends.",
    },
    "friends_error": {
        "pt": "Não foi possível falar com o Firebase: {error}",
        "en": "Could not reach Firebase: {error}",
    },
    "friends_none": {
        "pt": "Ainda não tens amigos. Envia um pedido com: friends add <@nick>",
        "en": "You have no friends yet. Send a request with: friends add <@nick>",
    },
    "friends_list_title": {
        "pt": "Os meus amigos:",
        "en": "My friends:",
    },
    "friends_no_requests": {
        "pt": "Não há pedidos de amizade pendentes.",
        "en": "There are no pending friend requests.",
    },
    "friends_requests_title": {
        "pt": "Pedidos de amizade recebidos:",
        "en": "Incoming friend requests:",
    },
    "friends_request_sent": {
        "pt": "Pedido de amizade enviado. Quando a pessoa aceitar, aparece na tua lista de amigos.",
        "en": "Friend request sent. When the person accepts, they appear in your friends list.",
    },
    "friends_request_exists": {
        "pt": "Já existe um pedido ou uma amizade com essa conta.",
        "en": "There is already a request or a friendship with that account.",
    },
    "friends_accepted": {
        "pt": "Pedido aceite. São amigos agora.",
        "en": "Request accepted. You are friends now.",
    },
    "friends_declined": {
        "pt": "Pedido recusado.",
        "en": "Request declined.",
    },
    "friends_removed": {
        "pt": "Amigo removido.",
        "en": "Friend removed.",
    },
    "friends_invalid_uid": {
        "pt": "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.",
        "en": "Use the person's @nick (e.g. @maria) or the account's Firebase UID.",
    },
    "nick_not_found": {
        "pt": "Não encontrei ninguém com o @nick {nick}.",
        "en": "Nobody found with the @nick {nick}.",
    },
    "friends_cannot_add_self": {
        "pt": "Não podes enviar um pedido de amizade a ti próprio.",
        "en": "You cannot send a friend request to yourself.",
    },
    "friends_no_such_request": {
        "pt": "Não há nenhum pedido de amizade pendente dessa conta.",
        "en": "There is no pending friend request from that account.",
    },
    "friends_no_such_friend": {
        "pt": "Essa conta não está na tua lista de amigos.",
        "en": "That account is not in your friends list.",
    },
    # --- Chat (commands.py, cli.py) ---
    "chat_usage": {
        "pt": "Uso: chat geral [mensagem] | chat <@nick|uid> [mensagem] — sem mensagem, mostra as últimas 20 mensagens; com mensagem, envia-a (1 a 500 caracteres).",
        "en": "Usage: chat geral [message] | chat <@nick|uid> [message] — without a message, shows the last 20 messages; with one, sends it (1 to 500 characters).",
    },
    "chat_needs_signin": {
        "pt": "É preciso ter sessão iniciada no Firebase para conversar.",
        "en": "You need to be signed in to Firebase to chat.",
    },
    "chat_not_configured": {
        "pt": "A Realtime Database ainda não está configurada: ativa-a no Console do Firebase e escreve o endereço (databaseURL) em firebase_config.json.",
        "en": "The Realtime Database is not configured yet: enable it in the Firebase Console and write its address (databaseURL) in firebase_config.json.",
    },
    "chat_error": {
        "pt": "Não foi possível falar com a Realtime Database: {error}",
        "en": "Could not reach the Realtime Database: {error}",
    },
    "chat_friends_only": {
        "pt": "Só podes conversar com amigos. Envia primeiro um pedido com: friends add <@nick>",
        "en": "You can only chat with friends. Send a request first with: friends add <@nick>",
    },
    "chat_empty": {
        "pt": "Ainda não há mensagens. Escreve a primeira!",
        "en": "There are no messages yet. Write the first one!",
    },
    "chat_sent": {
        "pt": "Mensagem enviada.",
        "en": "Message sent.",
    },
    "chat_invalid_message": {
        "pt": "A mensagem tem de ter 1 a 500 caracteres.",
        "en": "The message must be 1 to 500 characters.",
    },
    "chat_dm_title": {
        "pt": "Conversa com {name}:",
        "en": "Conversation with {name}:",
    },
    "chat_general_title": {
        "pt": "Canal geral:",
        "en": "General channel:",
    },
    "perfil_usage": {
        "pt": "Uso: perfil [nome <nome> | bio <texto> | cor <cor> | nick <nick> | minecraft <nome|->]",
        "en": "Usage: perfil [nome <name> | bio <text> | cor <color> | nick <nick> | minecraft <name|->]",
    },
    "perfil_no_session": {
        "pt": "Precisas de sessão iniciada no Firebase para veres ou editares o perfil.",
        "en": "You need a Firebase session to view or edit your profile.",
    },
    "perfil_no_profile": {
        "pt": "Ainda não tens perfil. Usa «perfil nome <nome>» para criar um.",
        "en": "You don't have a profile yet. Use «perfil nome <name>» to create one.",
    },
    "perfil_name": {
        "pt": "Nome: {name}",
        "en": "Name: {name}",
    },
    "perfil_bio": {
        "pt": "Bio: {bio}",
        "en": "Bio: {bio}",
    },
    "perfil_bio_empty": {
        "pt": "Bio: (vazia)",
        "en": "Bio: (empty)",
    },
    "perfil_tier": {
        "pt": "Nível: {tier}",
        "en": "Tier: {tier}",
    },
    "perfil_tier_free": {
        "pt": "Sem Premium",
        "en": "No Premium",
    },
    "perfil_color": {
        "pt": "Cor: {color}",
        "en": "Color: {color}",
    },
    "perfil_color_default": {
        "pt": "Cor: predefinida (a cor de destaque é só para Premium e Premium Plus)",
        "en": "Color: default (accent colors are only for Premium and Premium Plus)",
    },
    "ppt_usage": {
        "pt": "Uso: ppt <pedra|papel|tesoura>",
        "en": "Usage: ppt <pedra|papel|tesoura>",
    },
    "ppt_needs_premium": {
        "pt": "O pedra-papel-tesoura é só para Premium e Premium Plus. Liga as tuas contas USC e Pixlet para ganhares Premium.",
        "en": "Rock-paper-scissors is only for Premium and Premium Plus. Link your USC and Pixlet accounts to earn Premium.",
    },
    "ppt_win": {
        "pt": "Ganhaste!",
        "en": "You win!",
    },
    "ppt_lose": {
        "pt": "Perdeste!",
        "en": "You lose!",
    },
    "ppt_draw": {
        "pt": "Empate!",
        "en": "Draw!",
    },
    "ppt_round": {
        "pt": "Tu: {player} · Computador: {computer} — {result} (Placar: {wins} vitórias, {losses} derrotas, {draws} empates)",
        "en": "You: {player} · Computer: {computer} — {result} (Score: {wins} wins, {losses} losses, {draws} draws)",
    },
    "ppt_score": {
        "pt": "Placar: {wins} vitórias, {losses} derrotas, {draws} empates",
        "en": "Score: {wins} wins, {losses} losses, {draws} draws",
    },
    "ppt_score_empty": {
        "pt": "Ainda não jogaste. Usa: ppt <pedra|papel|tesoura>",
        "en": "You haven't played yet. Use: ppt <pedra|papel|tesoura>",
    },
    "perfil_name_saved": {
        "pt": "Nome guardado: {name}",
        "en": "Name saved: {name}",
    },
    "perfil_bio_saved": {
        "pt": "Bio guardada.",
        "en": "Bio saved.",
    },
    "perfil_color_saved": {
        "pt": "Cor guardada: {color}",
        "en": "Color saved: {color}",
    },
    "perfil_color_needs_premium": {
        "pt": "A cor de destaque é só para Premium e Premium Plus. Liga as tuas contas USC e Pixlet para ganhares Premium.",
        "en": "Accent colors are only for Premium and Premium Plus. Link your USC and Pixlet accounts to earn Premium.",
    },
    "perfil_save_failed": {
        "pt": "Não foi possível guardar o perfil.",
        "en": "Could not save the profile.",
    },
    "perfil_invalid_name": {
        "pt": "O nome tem de ter 1 a 30 caracteres.",
        "en": "The name must be 1 to 30 characters.",
    },
    "perfil_invalid_bio": {
        "pt": "A bio pode ter no máximo 200 caracteres.",
        "en": "The bio can be at most 200 characters.",
    },
    "perfil_invalid_color": {
        "pt": "Cor inválida. Cores: {colors}",
        "en": "Invalid color. Colors: {colors}",
    },
    "perfil_nick": {
        "pt": "@nick: @{nick} — é assim que as pessoas te encontram (friends add @{nick}).",
        "en": "@nick: @{nick} — this is how people find you (friends add @{nick}).",
    },
    "perfil_nick_none": {
        "pt": "@nick: ainda não tens um. O site atribui-te um quando abrires a página da conta, ou usa «perfil nick <nick>».",
        "en": "@nick: you don't have one yet. The site assigns you one when you open the account page, or use «perfil nick <nick>».",
    },
    "perfil_nick_saved": {
        "pt": "@nick guardado: @{nick}",
        "en": "@nick saved: @{nick}",
    },
    "perfil_nick_taken": {
        "pt": "O @nick {nick} já está ocupado. Escolhe outro.",
        "en": "The @nick {nick} is already taken. Pick another one.",
    },
    "perfil_invalid_nick": {
        "pt": "Nick inválido. Usa 3 a 20 caracteres: letras minúsculas, números ou sublinhado (ex.: perfil nick maria_2).",
        "en": "Invalid nick. Use 3 to 20 characters: lowercase letters, digits or underscore (e.g. perfil nick maria_2).",
    },
    "perfil_minecraft": {
        "pt": "Minecraft: {name} (a foto de perfil é a cabeça desta skin)",
        "en": "Minecraft: {name} (your profile photo is this skin's head)",
    },
    "perfil_minecraft_none": {
        "pt": "Minecraft: (sem nome — a foto é a inicial colorida; usa «perfil minecraft <nome>»)",
        "en": "Minecraft: (no name — your photo is the colored initial; use «perfil minecraft <name>»)",
    },
    "perfil_minecraft_saved": {
        "pt": "Nome Minecraft guardado: {name}. A foto de perfil passa a ser a cabeça desta skin (o nome é só uma indicação, não prova que a conta é tua).",
        "en": "Minecraft name saved: {name}. Your profile photo is now this skin's head (the name is only a claim, it does not prove the account is yours).",
    },
    "perfil_minecraft_cleared": {
        "pt": "Nome Minecraft removido. A foto de perfil volta à inicial colorida.",
        "en": "Minecraft name removed. Your profile photo is the colored initial again.",
    },
    "perfil_invalid_minecraft": {
        "pt": "Nome Minecraft inválido. Usa 3 a 16 caracteres (letras, números ou sublinhado), ou «perfil minecraft -» para remover.",
        "en": "Invalid Minecraft name. Use 3 to 16 characters (letters, digits or underscore), or «perfil minecraft -» to remove it.",
    },
    "perfil_listed_on": {
        "pt": "Lista pública: apareces em «Descobrir pessoas» na app (desliga no Perfil da app ou do site).",
        "en": "Public list: you appear in «Discover people» in the app (turn it off in the app or site profile).",
    },
    "perfil_listed_off": {
        "pt": "Lista pública: não apareces (liga «Aparecer na lista pública» no Perfil da app ou do site).",
        "en": "Public list: you do not appear (turn on «Appear in the public list» in the app or site profile).",
    },
    "settings_accent_premium_only": {
        "pt": "Cor de destaque (só Premium e Premium Plus)",
        "en": "Accent color (Premium and Premium Plus only)",
    },
}


def translate(key: str, code=None, **values) -> str:
    """One UI string in the given language.

    Falls back to Portuguese for an unknown language code, and to
    the Portuguese text (then to the key itself) for an unknown
    key. A bad placeholder never raises: the unformatted text is
    returned instead. The parameter is named ``code`` (not
    ``language``) so a placeholder called {language} can still be
    passed as a format value.
    """
    code = normalize_language(code)
    entry = STRINGS.get(key)
    if not isinstance(entry, dict):
        return key
    text = entry.get(code) or entry.get(DEFAULT_LANGUAGE) or key
    if not values:
        return text
    try:
        return text.format(**values)
    except (KeyError, IndexError, ValueError):
        return text
