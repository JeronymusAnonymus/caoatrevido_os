// Language catalogue for the C_A OS site.
//
// Portuguese ("pt") is the language everything was written in;
// English ("en") is the second language. Which one a visitor sees
// is decided by cao-lang.js before first paint: manual PT/EN
// choice (shared localStorage key) > account preference
// (Firestore users/{uid}/settings/preferences "language", applied
// by app.js only with no manual choice) > browser locale (pt*
// browsers get PT, everyone else EN). This file only holds the
// keyed strings and applies them to [data-i18n] elements.
//
// One string per key, in both languages. Static text is applied
// with data-i18n attributes (and data-i18n-placeholder for input
// placeholders); dynamic text in app.js uses t(). applyLanguage()
// never throws: an unknown key keeps the element's current text,
// and an unknown language code falls back to Portuguese. Tests
// enforce that every key exists in both languages and that every
// data-i18n key used in the pages exists here (see
// cao_atrevido_os/tests/test_site.py), so a missing translation
// fails the suite instead of breaking the page.
//
// To add a language later: add its code to SUPPORTED_LANGUAGES,
// add a column to every entry in STRINGS, add the same code to
// cao_atrevido_os/caoatrevido_os/languages.py and to the Firestore
// rules (validPreferences). The OS catalogue and this one cover
// different surfaces, so some keys are duplicated between them —
// that is expected; each codebase keeps its own single source of
// truth.
//
// This file has no web addresses and no Firebase imports: it is
// pure strings and DOM application.

export const SUPPORTED_LANGUAGES = ["pt", "en"];
export const DEFAULT_LANGUAGE = "pt";

// Display name of each language, in that language itself, so the
// selector is understandable no matter which language is active.
export const LANGUAGE_NAMES = {
  pt: "Português",
  en: "English",
};

export const STRINGS = {
  pt: {
    // Navigation (every page) and the sign-in button.
    nav_home: "Início",
    nav_apps: "Aplicações",
    nav_wiki: "Wiki",
    nav_download: "Descarregar",
    nav_account: "Conta",
    nav_app: "App",
    nav_signin: "Entrar",
    nav_admin: "Terminal admin",
    // Sign-in section (conta.html).
    auth_title: "Início de sessão",
    auth_lead:
      "Entra com a tua conta Firebase para gerires a conta, os dispositivos, o C_A Shield e as contas ligadas.",
    auth_email: "Email",
    auth_password: "Palavra-passe",
    auth_signin: "Entrar",
    auth_create_summary: "Criar conta (palavra-passe com pelo menos 12 caracteres)",
    auth_create_password: "Palavra-passe (mínimo 12 caracteres)",
    auth_confirm_password: "Confirmar palavra-passe",
    auth_create_button: "Criar conta",
    // Account tabs (conta.html).
    tab_account: "Conta",
    tab_devices: "Dispositivos",
    tab_shield: "C_A Shield",
    tab_signout: "Sair",
    // Account tab.
    account_title: "Conta",
    account_email: "Email",
    account_uid: "UID",
    account_created: "Conta criada",
    account_last_signin: "Último início de sessão",
    premium_title: "Premium",
    premium_detail_none: "Liga as tuas contas USC e Pixlet em baixo: uma conta ligada dá Premium Starter (perfil com nome e bio), as duas dão Premium (cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal).",
    profile_title: "Perfil",
    profile_text: "O teu nome, @nick, bio e cor aparecem aos teus amigos no chat e na lista de amigos. O @nick é dado pelo site — é assim que as pessoas te encontram.",
    profile_tier_label: "Nível:",
    profile_name_label: "Nome a mostrar",
    profile_bio_label: "Bio",
    profile_color_label: "Cor de destaque",
    profile_color_premium_only: "A cor é só para Premium e Premium Plus.",
    profile_save: "Guardar perfil",
    profile_saved: "Perfil guardado.",
    profile_save_failed: "Não foi possível guardar o perfil.",
    profile_name_required: "Escreve um nome (1 a 30 caracteres).",
    profile_nick_label: "@nick",
    profile_nick_text: "É assim que as pessoas te encontram: friends add @{nick}. Podes mudar o @nick aqui.",
    profile_nick_none: "Ainda não tens @nick. Guarda o perfil e o site atribui-te um.",
    profile_nick_invalid: "Nick inválido. Usa 3 a 20 caracteres: letras minúsculas, números ou sublinhado.",
    profile_nick_taken: "Esse @nick já está ocupado. Escolhe outro.",
    profile_minecraft_label: "Nome Minecraft (foto de perfil)",
    profile_minecraft_text: "Com um nome Minecraft, a tua foto passa a ser a cabeça da skin desse nome; sem nome, fica a inicial colorida. Escrever um nome não prova que a conta Minecraft é tua.",
    profile_minecraft_invalid: "Nome Minecraft inválido: 3 a 16 caracteres (letras, números ou sublinhado), ou vazio.",
    profile_listed_label: "Aparecer na lista pública",
    profile_listed_text: "Ligado, o teu nome, @nick, nível e foto aparecem em «Descobrir pessoas» na app para quem tem sessão iniciada. Desligado (o predefinido), sais da lista de imediato.",
    profile_presence_label: "Mostrar quando estou online",
    profile_presence_text: "Os teus amigos veem um ponto verde e «visto há…». Honesto: qualquer utilizador com sessão iniciada que saiba o teu UID consegue ler a tua presença — mostrá-la só a amigos é o site e a app a filtrar, não uma garantia das regras. Desligar aqui pára de publicar a presença neste navegador.",
    profile_friend_push_label: "Push direto de amigos",
    profile_friend_push_text: "Ligado, uma mensagem de um amigo toca no teu telemóvel na hora, mesmo com o teu C_A OS desligado. Para isso, amigos aceites podem ler o teu «cartão de push» e o envio passa por um relay gratuito no Puter (o navegador sozinho é recusado pelo serviço de notificações); o relay só vê a chave na memória do pedido e nunca a guarda. Em teoria, um amigo poderia enviar-te notificações falsas; remover a amizade corta o acesso de imediato. Uma notificação falsa de aprovação não aprova nada: aprovar continua a ser na app, num pedido real. Desligado, as mensagens só tocam com o teu OS a correr ou quando abrires a app. Precisa das notificações ativas na app.",
    profile_friend_push_on: "Push direto de amigos ligado: mensagens de amigos tocam mesmo com o C_A OS desligado.",
    profile_friend_push_off: "Push direto de amigos desligado: amigos já não conseguem ler o teu cartão de push.",
    profile_friend_push_failed: "Não foi possível mudar o push direto de amigos. Ativa primeiro as notificações na app e confirma que as regras novas do Firebase foram publicadas.",
    linked_title: "Contas ligadas",
    linked_text:
      "Liga a tua conta USC (Uma Simples Casa) e a tua conta Pixlet. Cada conta ligada vale premium: uma conta dá Premium Starter, as duas dão Premium. A ligação é verificada — entras com a conta aqui dentro, o que prova que ela é tua. O teu nome Minecraft vem do perfil USC; uma conta ligada nunca prova, sozinha, que o nome Minecraft é teu — isso só se prova dentro do jogo, no servidor USC.",
    link_usc_title: "USC — Uma Simples Casa",
    link_usc_text: "Conta do servidor Minecraft USC, em",
    link_pixlet_title: "Pixlet",
    link_pixlet_text: "Conta Pixlet, em",
    link_status_not_linked: "Não ligado",
    link_status_linked: "Ligado — verificado",
    link_usc_email: "Email USC",
    link_usc_password: "Palavra-passe USC",
    link_usc_button: "Ligar conta USC",
    link_usc_unlink: "Desligar conta USC",
    link_pixlet_email: "Email Pixlet",
    link_pixlet_password: "Palavra-passe Pixlet",
    link_pixlet_button: "Ligar conta Pixlet",
    link_pixlet_unlink: "Desligar conta Pixlet",
    honest_passwords:
      "As tuas palavras-passe USC e Pixlet são enviadas diretamente para os projetos Firebase da USC e da Pixlet, para o início de sessão — nunca são guardadas aqui nem enviadas para o projeto C_A. Depois da ligação, a sessão USC / Pixlet é fechada nesta página.",
    // Store search/categories + ecosystem (27.12.51).
    store_search_label: "Procurar na Loja",
    store_search_placeholder: "Procurar aplicações… (sem acentos também funciona)",
    store_sort_label: "Ordenar",
    store_sort_relevance: "Relevância",
    store_sort_az: "Nome A–Z",
    store_sort_za: "Nome Z–A",
    store_count: "{count} de {total} aplicações",
    store_count_one: "1 de {total} aplicações",
    store_empty: "Nenhuma aplicação corresponde à procura. Tenta outra palavra ou outra categoria.",
    store_clear: "Limpar procura e categoria",
    store_free: "Grátis",
    store_cat_todas: "Todas",
    store_cat_produtividade: "Produtividade",
    store_cat_jogos: "Jogos",
    store_cat_educacao: "Educação",
    store_cat_matematica: "Matemática",
    store_cat_financas: "Finanças",
    store_cat_criatividade: "Criatividade",
    store_cat_programacao: "Programação",
    store_cat_utilitarios: "Utilitários",
    store_cat_minecraft: "Minecraft",
    store_cat_saude: "Saúde",
    eco_title: "Uma conta Pixel — ecossistema",
    eco_lead: "A tua conta C_A é a mesma no C_A OS, neste site, na app, no Pixpixelgram e na PixelCloud: entras com o mesmo email e a mesma palavra-passe. A Pixlet e a USC são contas próprias — ligas-as em cima, de forma verificada, e cada uma vale premium.",
    eco_store_title: "Loja de aplicações",
    eco_store_text: "89 aplicações grátis para o C_A OS, com pesquisa e categorias. Com sessão iniciada, instala remotamente no teu C_A OS a partir do site — a aplicação aparece quando ele arrancar ou sincronizar.",
    eco_store_button: "Abrir a Loja",
    eco_pixlet_title: "Pixlet",
    eco_pixlet_text: "A pesquisa e a loja do ecossistema. A conta Pixlet é própria: liga-a em cima para valer premium e veres os teus pontos.",
    eco_pixlet_button: "Abrir a Pixlet",
    eco_pix_title: "Pixpixelgram",
    eco_pix_text: "Fotos, stories e mensagens com a mesma conta C_A. Cria lá o teu perfil (o nome pode ser diferente do @nick) e associa-o no Perfil da app: as conversas diretas são as mesmas aqui e lá.",
    eco_pix_button: "Abrir o Pixpixelgram",
    eco_cloud_title: "PixelCloud",
    eco_cloud_text: "Os teus ficheiros na nuvem, com a mesma conta C_A: 5 MB por ficheiro, 25 MB no total. No C_A OS está na dock e no Explorador; a pasta local PixelCloud funciona offline e sincroniza em segundo plano se ligares a sincronização (opcional).",
    eco_cloud_button: "Abrir a PixelCloud",
    eco_corp_title: "Pixel Corporation",
    eco_corp_text: "A empresa-mãe da C_A Studios e da família Pixlet/Pixel: produtos, história e contactos.",
    eco_corp_button: "Conhecer a Pixel Corporation",
    eco_honest: "Honesto: «mesma conta» quer dizer o mesmo início de sessão Firebase no C_A OS, site, app, Pixpixelgram e PixelCloud. Pixlet e USC continuam a ser contas separadas, ligadas e verificadas em cima — ninguém entra nelas com a palavra-passe do C_A.",
    eco_adv_title: "Vantagens reais da mesma conta",
    eco_adv_one_login: "Um só início de sessão no C_A OS, no site, na app, no Pixpixelgram e na PixelCloud.",
    eco_adv_messages: "Conversas diretas unificadas: as mesmas DMs na app (Mensagens) e no Pixpixelgram; associar os perfis é opcional.",
    eco_adv_cloud: "PixelCloud com esta conta: 5 MB por ficheiro, 25 MB no total, pasta local offline e sincronização opcional.",
    eco_adv_install: "Instalação remota: pede aplicações na Loja do site e elas instalam no teu C_A OS quando ele arrancar ou sincronizar.",
    eco_adv_premium: "Pontos Pixlet visíveis na conta e no chip do site; ligar Pixlet e/ou USC dá Premium Starter ou Premium — os pontos, sozinhos, não compram Premium.",
    eco_adv_shield: "C_A Shield e aprovação de início de sessão protegem a entrada no C_A OS, site e app; mudar a palavra-passe aqui muda-a para todos os serviços da mesma conta.",
    eco_ca_title: "C_A OS, site e app",
    eco_ca_text: "A conta onde estás: perfil e @nick, dispositivos, C_A Shield, amigos e mensagens. O estado ao vivo de cada serviço está na Gestão de conta, em cima.",
    eco_ca_button: "Abrir a app C_A OS",
    eco_usc_title: "USC — Uma Simples Casa",
    eco_usc_text: "A conta do servidor Minecraft USC é própria: liga-a em cima, de forma verificada, para valer Premium e mostrar o teu nome Minecraft.",
    eco_link_button: "Ligar / desligar em cima",
    eco_usc_button: "Abrir a USC",
    eco_cloud_inactive: "A página web da PixelCloud ainda não está ativa — sem botão para uma página que não abre. No C_A OS, abre a PixelCloud na dock ou no Explorador com esta conta.",
    premium_tier_free: "Sem Premium",
    premium_tier_starter: "Premium Starter",
    premium_tier_premium: "Premium",
    premium_tier_plus: "Premium Plus",
    premium_detail_starter: "Premium Starter: perfil com nome e bio. Liga também a outra conta para Premium: cor de destaque, nome colorido com selo Premium e o jogo pedra-papel-tesoura.",
    premium_detail_premium: "Premium: tudo do Starter, mais cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal.",
    premium_detail_plus: "Premium Plus: tudo do Premium — cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal.",
    premium_detail_admin: "Conta do Miguel (admin): Premium Plus, a elevação máxima.",
    link_meta_linked: "{email} · ligado {date}",
    link_no_minecraft: "(sem nome Minecraft no perfil USC)",
    link_pixlet_meta: "{points} pontos · {premium} · ligado {date}",
    link_pixlet_premium_until: "Premium Pixlet ativo até {date}",
    link_pixlet_no_premium: "Sem premium Pixlet ativo",
    change_password_title: "Mudar palavra-passe",
    change_password_current: "Palavra-passe atual",
    change_password_new: "Nova palavra-passe (mínimo 12 caracteres)",
    change_password_confirm: "Confirmar nova palavra-passe",
    change_password_button: "Mudar palavra-passe",
    // Punishment notice (account tab).
    punishment_title: "Aviso da administração",
    punishment_help:
      "Se achas que a punição foi um engano, envia um aviso de hack no separador C_A Shield — é o canal para falar com o admin. Só o admin pode levantar uma punição.",
    // Access log (account tab).
    accesslog_title: "Registo de acessos",
    accesslog_text:
      "Os teus inícios de sessão no C_A OS, os mais recentes primeiro. Cada entrada mostra quando foi, de que dispositivo e com que método. As tentativas falhadas não aparecem aqui: ficam só no computador onde aconteceram, e só o admin as vê.",
    accesslog_loading: "A carregar…",
    accesslog_empty: "Ainda não há inícios de sessão registados.",
    accesslog_count: "{count} início(s) de sessão registado(s).",
    accesslog_error:
      "Não foi possível carregar o registo de acessos. Se as regras Firestore ainda não foram publicadas, publica-as no Console do Firebase.",
    // Notification centre — login approval (account tab).
    approvals_title: "Centro de notificações — aprovação de início de sessão",
    approvals_text:
      "Escolhe como provas que és tu. Em «só aprovação», dispositivos de confiança retomam e desbloqueiam por aprovação; um dispositivo novo ainda prova a palavra-passe uma vez e precisa de aprovação para passar a de confiança. O pedido expira ao fim de 5 minutos sem resposta.",
    approvals_toggle: "Exigir aprovação no site para cada início de sessão",
    auth_mode_label: "Modo de entrada",
    auth_mode_password: "Palavra-passe",
    auth_mode_password_approval: "Palavra-passe + aprovação",
    auth_mode_approval_only: "Só aprovação (dispositivos de confiança)",
    auth_mode_password_status: "Palavra-passe: entras como antes, sem aprovação.",
    auth_mode_password_approval_status: "Palavra-passe + aprovação: cada início de sessão no OS e em navegadores não confiáveis espera pela tua aprovação.",
    auth_mode_approval_only_status: "Só aprovação: dispositivos de confiança retomam e desbloqueiam por aprovação. Um dispositivo novo ainda prova a palavra-passe uma vez e precisa de aprovação para passar a de confiança — a aprovação sozinha não cria uma sessão Firebase nova.",
    auth_mode_honest: "A palavra-passe continua a existir como recuperação. Sem um servidor de confiança a guardar credenciais de administrador, não há entrada verdadeiramente sem palavra-passe num dispositivo novo.",
    approvals_pending: "Pedidos pendentes",
    approvals_history: "Decisões recentes",
    approvals_honest:
      "Só tu vês os teus pedidos — nem o admin os pode aprovar ou desligar por ti. Se perderes o acesso à tua sessão no site, desliga a aprovação a partir de outra sessão com início de sessão, ou apaga o documento",
    approvals_honest_tail: " no Console do Firebase. A aprovação só funciona com ligação ao site.",
    approvals_none: "Nenhum pedido pendente.",
    approvals_pending_count: "{count} pedido(s) pendente(s).",
    approvals_on: "Aprovação ligada: cada início de sessão precisa da tua aprovação aqui.",
    approvals_off: "Aprovação desligada: o início de sessão funciona como antes.",
    approvals_approve: "Aprovar",
    approvals_deny: "Recusar",
    approvals_approved: "Aprovado",
    approvals_denied: "Recusado",
    approvals_load_error:
      "Não foi possível ler a definição de aprovação. Se as regras Firestore ainda não foram publicadas, publica-as no Console do Firebase.",
    approvals_save_error: "Não foi possível guardar a definição. Tenta novamente.",
    approvals_requests_error:
      "Não foi possível carregar os pedidos. Se as regras Firestore ainda não foram publicadas, publica-as no Console do Firebase.",
    approvals_decision_error: "Não foi possível registar a decisão. Tenta novamente.",
    // Security alerts (Shield tab): revoked-device attempts.
    alerts_title: "Alertas de segurança",
    alerts_text:
      "Se um dispositivo revogado tentar entrar no C_A OS, o aviso aparece aqui e — com as notificações ativas na app — na central de notificações do telemóvel. Fica registado o dispositivo e a hora, nunca um endereço IP nem nenhuma credencial.",
    alerts_none: "Sem alertas.",
    alerts_count: "{count} alerta(s) por ver.",
    alerts_revoked_login: "Tentativa de entrada em dispositivo revogado",
    alerts_revoked_session: "Sessão terminada — dispositivo revogado",
    alerts_dismiss: "Dispensar",
    alerts_error:
      "Não foi possível carregar os alertas. Se as regras Firestore ainda não foram publicadas, publica-as no Console do Firebase.",
    alerts_dismiss_error: "Não foi possível dispensar o alerta. Tenta novamente.",
    // Friend/message notifications (notification centre).
    notifications_title: "Notificações de amigos e mensagens",
    notifications_text:
      "Pedidos de amizade e mensagens diretas de amigos aparecem aqui e na app. Com as notificações ativas na app, também chegam à central de notificações do telemóvel — mensagens de amigos tocam diretamente, mesmo com o teu C_A OS desligado (push direto de amigos, no Perfil); pedidos de amizade esperam pelo teu OS a correr ou pela app.",
    notifications_none: "Sem notificações.",
    notifications_count: "{count} notificação(ões) por ver.",
    notifications_friend_request: "Pedido de amizade de {who}",
    notifications_message: "Mensagem de {who}",
    notifications_group_message: "Mensagem em {group} de {who}",
    notifications_someone: "Alguém",
    notifications_dismiss: "Dispensar",
    notifications_error:
      "Não foi possível carregar as notificações. Se as regras Firestore ainda não foram publicadas, publica-as no Console do Firebase.",
    notifications_dismiss_error: "Não foi possível dispensar a notificação. Tenta novamente.",
    approvals_source_os: "C_A OS",
    approvals_source_site: "Site (navegador)",
    approvals_source_unlock: "Desbloqueio de sessão",
    alerts_new_web_device: "Novo dispositivo web entrou",
    alerts_revoked_web_login: "Tentativa de entrada em navegador revogado",
    // Web devices + site sign-in gate.
    webdevices_title: "Dispositivos web (navegadores)",
    webdevices_text:
      "Cada navegador onde entras no site fica registado aqui. Um navegador revogado é recusado ao entrar; um navegador de confiança não espera por aprovação. Um navegador novo gera sempre um aviso de entrada, mesmo com a aprovação desligada. Nunca guardamos endereços IP.",
    webdevices_none: "Ainda não há navegadores registados.",
    webdevices_count: "{count} navegador(es) registado(s).",
    webdevices_this: "este navegador",
    webdevices_trusted: "de confiança",
    webdevices_revoked: "revogado",
    webdevices_last_seen: "visto pela última vez",
    webdevices_revoke: "Revogar",
    webdevices_unrevoke: "Des-revogar",
    webdevices_trust: "Confiar",
    webdevices_untrust: "Deixar de confiar",
    webdevices_rename: "Renomear",
    webdevices_remove: "Remover",
    webdevices_name_prompt: "Nome deste navegador:",
    webdevices_error:
      "Não foi possível carregar os dispositivos web. Se as regras Firestore ainda não foram publicadas, publica-as no Console do Firebase.",
    webdevices_action_error: "Não foi possível guardar a alteração. Tenta novamente.",
    gate_title: "A aguardar aprovação",
    gate_text:
      "A aprovação de início de sessão está ligada e este navegador ainda não é de confiança. Aprova este pedido na app C_A OS (separador Shield) ou noutra sessão do site já aprovada. O pedido expira ao fim de 5 minutos.",
    gate_honest:
      "Isto é uma barreira na interface: a sessão Firebase existe, mas a conta fica bloqueada até aprovares. As regras Firestore continuam a ser só do dono da conta.",
    gate_cancel: "Cancelar e sair",
    gate_denied: "Início de sessão recusado. Se não foste tu, muda a tua palavra-passe.",
    gate_timeout: "O pedido de aprovação expirou. Entra outra vez para tentar de novo.",
    gate_revoked: "Este navegador foi revogado e não pode entrar. Des-revoga-o noutra sessão ou na app.",
    // Language (account tab, next to the notification centre).
    language_title: "Idioma",
    language_text:
      "O idioma segue a tua conta: muda aqui e o terminal e o ambiente de trabalho seguem. Sem escolha manual, o site segue o idioma do browser (português para browsers pt, inglês para os outros); o seletor PT/EN no topo manda neste browser.",
    language_label: "Idioma da conta",
    language_saved: "Idioma guardado.",
    language_not_saved: "Não foi possível guardar o idioma. Tenta novamente.",
    theme_title: "Tema",
    theme_text:
      "O tema segue a tua conta: muda aqui e a app segue. Automático segue o dispositivo.",
    theme_label: "Tema da conta",
    theme_auto: "Automático (dispositivo)",
    theme_dark: "Escuro",
    theme_light: "Claro",
    theme_saved: "Tema guardado.",
    theme_not_saved: "Não foi possível guardar o tema. Tenta novamente.",
    // Friends (account tab).
    friends_title: "Amigos",
    friends_text:
      "Os teus amigos do C_A OS. Envia um pedido com o @nick da outra pessoa (vês o teu @nick no perfil, em cima) — a pessoa aceita ou recusa, e só depois de aceitar é que aparecem um ao outro. Os amigos podem conversar no terminal e jogar juntos em multijogador.",
    friends_add_label: "@nick do amigo",
    friends_add_button: "Enviar pedido de amizade",
    friends_requests: "Pedidos recebidos",
    friends_list: "Os meus amigos",
    friends_request_sent: "Pedido de amizade enviado.",
    friends_request_exists: "Já existe um pedido ou uma amizade com essa conta.",
    friends_request_self: "Não podes enviar um pedido de amizade a ti próprio.",
    friends_invalid_uid: "Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.",
    friends_nick_not_found: "Não encontrei ninguém com o @nick {nick}.",
    friends_accepted: "Pedido aceite. São amigos agora.",
    friends_declined: "Pedido recusado.",
    friends_removed: "Amigo removido.",
    friends_error: "Não foi possível guardar. Tenta novamente.",
    friends_loading: "A carregar…",
    friends_none: "Ainda não tens amigos.",
    friends_no_requests: "Não há pedidos de amizade pendentes.",
    friends_pending: "pedido pendente",
    friends_accept: "Aceitar",
    friends_decline: "Recusar",
    friends_remove: "Remover",
    // Devices tab.
    devices_title: "Dispositivos",
    devices_text:
      "Dispositivos registados por esta conta no C_A OS. Um dispositivo revogado não consegue iniciar sessão até ser des-revogado aqui.",
    devices_search: "Procurar dispositivo",
    devices_search_placeholder: "Escreve um nome ou identificador…",
    devices_empty: "Ainda não há dispositivos.",
    devices_empty_text:
      "Entra no C_A OS com esta conta num computador e ele aparece aqui automaticamente.",
    devices_no_match: "Nenhum dispositivo corresponde à procura.",
    // C_A Shield tab.
    shield_title: "C_A Shield — estado de segurança",
    shield_bound: "Dispositivo associado",
    shield_count: "Número de dispositivos",
    shield_revoked: "Dispositivos revogados",
    shield_checklist: "Lista de verificação",
    shield_warning_title: "Aviso de hack",
    shield_warning_text:
      "Se a tua conta foi atacada, ou se viste uma conta a comportar-se mal, envia um aviso ao admin. O aviso fica guardado na tua área e só o admin o vê.",
    shield_warning_label: "O que aconteceu (10 a 1000 caracteres)",
    shield_warning_target: "Conta do aviso (UID, opcional — vazio significa a tua conta)",
    shield_warning_button: "Enviar aviso de hack",
    shield_honest:
      "O C_A Shield protege o início de sessão por dispositivo, mas nenhum sistema é inviolável. O que está protegido — e os limites — estão no",
    shield_honest_tail: " do repositório.",
    // Admin sections (account page).
    admin_reports_title: "Reports da wiki",
    admin_reports_text:
      "Só visível para o admin. Reports enviados por utilizadores com sessão iniciada, a partir das páginas da wiki.",
    admin_warnings_title: "Avisos de hack",
    admin_warnings_text:
      "Só visível para o admin. Avisos enviados por utilizadores com sessão iniciada, a partir do separador C_A Shield.",
    // Footer (every page).
    footer_note:
      "As palavras-passe nunca são mostradas neste site. Tudo fica atrás do início de sessão Firebase.",
    // Live GitHub statistics (index.html).
    stats_github_title: "Do GitHub — ao vivo",
    stats_github_text:
      "Números lidos agora mesmo do repositório público no GitHub. Se a leitura falhar, ficam só os números em cima.",
    stats_commits: "Publicações (commits)",
    stats_latest: "Última publicação",
    stats_issues: "Issues abertas",
    stats_forks: "Forks",
    stats_contributors: "Contribuidores",
    // Dynamic status messages (app.js).
    session_signed_in: "Sessão iniciada como {email}.",
    stats_loading: "A ler os números do GitHub…",
    stats_failed:
      "Não foi possível ler os números do GitHub agora. Os números em cima continuam válidos.",
  },
  en: {
    // Navigation (every page) and the sign-in button.
    nav_home: "Home",
    nav_apps: "Apps",
    nav_wiki: "Wiki",
    nav_download: "Download",
    nav_account: "Account",
    nav_app: "App",
    nav_signin: "Sign in",
    nav_admin: "Admin terminal",
    // Sign-in section (conta.html).
    auth_title: "Sign in",
    auth_lead:
      "Sign in with your Firebase account to manage your account, devices, C_A Shield and linked accounts.",
    auth_email: "Email",
    auth_password: "Password",
    auth_signin: "Sign in",
    auth_create_summary: "Create account (password with at least 12 characters)",
    auth_create_password: "Password (at least 12 characters)",
    auth_confirm_password: "Confirm password",
    auth_create_button: "Create account",
    // Account tabs (conta.html).
    tab_account: "Account",
    tab_devices: "Devices",
    tab_shield: "C_A Shield",
    tab_signout: "Sign out",
    // Account tab.
    account_title: "Account",
    account_email: "Email",
    account_uid: "UID",
    account_created: "Account created",
    account_last_signin: "Last sign-in",
    premium_title: "Premium",
    premium_detail_none: "Link your USC and Pixlet accounts below: one linked account gives Premium Starter (a profile with name and bio), both give Premium (an accent color of your choice, a colored name with a Premium badge, and rock-paper-scissors in the terminal).",
    profile_title: "Profile",
    profile_text: "Your name, @nick, bio and color are shown to your friends in chat and in the friends list. The @nick is given by the site — it is how people find you.",
    profile_tier_label: "Tier:",
    profile_name_label: "Display name",
    profile_bio_label: "Bio",
    profile_color_label: "Accent color",
    profile_color_premium_only: "Color is only for Premium and Premium Plus.",
    profile_save: "Save profile",
    profile_saved: "Profile saved.",
    profile_save_failed: "Could not save the profile.",
    profile_name_required: "Write a name (1 to 30 characters).",
    profile_nick_label: "@nick",
    profile_nick_text: "This is how people find you: friends add @{nick}. You can change your @nick here.",
    profile_nick_none: "You don't have an @nick yet. Save your profile and the site assigns you one.",
    profile_nick_invalid: "Invalid nick. Use 3 to 20 characters: lowercase letters, digits or underscore.",
    profile_nick_taken: "That @nick is already taken. Pick another one.",
    profile_minecraft_label: "Minecraft name (profile photo)",
    profile_minecraft_text: "With a Minecraft name, your photo becomes that name's skin head; without one, it stays a colored initial. Writing a name does not prove the Minecraft account is yours.",
    profile_minecraft_invalid: "Invalid Minecraft name: 3 to 16 characters (letters, digits or underscore), or empty.",
    profile_listed_label: "Appear in the public list",
    profile_listed_text: "On, your name, @nick, tier and photo appear in \u201cDiscover people\u201d in the app for signed-in users. Off (the default), you leave the list immediately.",
    profile_presence_label: "Show when I am online",
    profile_presence_text: "Your friends see a green dot and \u201clast seen\u2026\u201d. Honest limit: any signed-in user who knows your UID can read your presence \u2014 showing it only to friends is the site and app filtering, not a rules guarantee. Turning it off here stops publishing presence from this browser.",
    profile_friend_push_label: "Direct friend push",
    profile_friend_push_text: "On, a friend's message rings your phone straight away, even with your C_A OS off. For that, accepted friends can read your \u201cpush card\u201d and sending goes through a free relay on Puter (the browser alone is refused by the notification service); the relay only sees the key in the request\u2019s memory and never stores it. In theory a friend could send you fake notifications; removing the friendship cuts access immediately. A fake approval notification approves nothing: approving still happens in the app, on a real request. Off, messages only ring while your OS is running or when you open the app. Needs notifications active in the app.",
    profile_friend_push_on: "Direct friend push on: friends' messages ring even with the C_A OS off.",
    profile_friend_push_off: "Direct friend push off: friends can no longer read your push card.",
    profile_friend_push_failed: "Could not change direct friend push. Enable notifications in the app first and check the new Firebase rules were published.",
    linked_title: "Linked accounts",
    linked_text:
      "Link your USC (Uma Simples Casa) account and your Pixlet account. Each linked account earns premium: one account gives Premium Starter, both give Premium. The link is verified — you sign in with the account here, which proves it is yours. Your Minecraft name comes from the USC profile; a linked account alone never proves the Minecraft name is yours — that is only proven in-game, on the USC server.",
    link_usc_title: "USC — Uma Simples Casa",
    link_usc_text: "Minecraft server account for USC, at",
    link_pixlet_title: "Pixlet",
    link_pixlet_text: "Pixlet account, at",
    link_status_not_linked: "Not linked",
    link_status_linked: "Linked — verified",
    link_usc_email: "USC email",
    link_usc_password: "USC password",
    link_usc_button: "Link USC account",
    link_usc_unlink: "Unlink USC account",
    link_pixlet_email: "Pixlet email",
    link_pixlet_password: "Pixlet password",
    link_pixlet_button: "Link Pixlet account",
    link_pixlet_unlink: "Unlink Pixlet account",
    honest_passwords:
      "Your USC and Pixlet passwords are sent directly to the USC and Pixlet Firebase projects, to sign in — they are never stored here or sent to the C_A project. After the link, the USC / Pixlet session is closed on this page.",
    // Store search/categories + ecosystem (27.12.51).
    store_search_label: "Search the Store",
    store_search_placeholder: "Search apps… (works without accents too)",
    store_sort_label: "Sort",
    store_sort_relevance: "Relevance",
    store_sort_az: "Name A–Z",
    store_sort_za: "Name Z–A",
    store_count: "{count} of {total} apps",
    store_count_one: "1 of {total} apps",
    store_empty: "No app matches your search. Try another word or another category.",
    store_clear: "Clear search and category",
    store_free: "Free",
    store_cat_todas: "All",
    store_cat_produtividade: "Productivity",
    store_cat_jogos: "Games",
    store_cat_educacao: "Education",
    store_cat_matematica: "Maths",
    store_cat_financas: "Finance",
    store_cat_criatividade: "Creativity",
    store_cat_programacao: "Programming",
    store_cat_utilitarios: "Utilities",
    store_cat_minecraft: "Minecraft",
    store_cat_saude: "Health",
    eco_title: "One Pixel account — ecosystem",
    eco_lead: "Your C_A account is the same one in C_A OS, on this site, in the app, on Pixpixelgram and on PixelCloud: same email, same password. Pixlet and USC are their own accounts — link them above, verified, and each one earns premium.",
    eco_store_title: "App Store",
    eco_store_text: "89 free apps for C_A OS, with search and categories. Signed in, install remotely to your C_A OS from the site — the app appears when it starts or syncs.",
    eco_store_button: "Open the Store",
    eco_pixlet_title: "Pixlet",
    eco_pixlet_text: "The ecosystem search and store. The Pixlet account is its own: link it above to earn premium and see your points.",
    eco_pixlet_button: "Open Pixlet",
    eco_pix_title: "Pixpixelgram",
    eco_pix_text: "Photos, stories and messages with the same C_A account. Create your profile there (the name can differ from your @nick) and link it in the app Profile: direct conversations are the same here and there.",
    eco_pix_button: "Open Pixpixelgram",
    eco_cloud_title: "PixelCloud",
    eco_cloud_text: "Your files in the cloud, with the same C_A account: 5 MB per file, 25 MB in total. In C_A OS it sits in the dock and the Explorer; the local PixelCloud folder works offline and syncs in the background if you turn sync on (optional).",
    eco_cloud_button: "Open PixelCloud",
    eco_corp_title: "Pixel Corporation",
    eco_corp_text: "The parent company of C_A Studios and the Pixlet/Pixel family: products, history and contacts.",
    eco_corp_button: "Meet Pixel Corporation",
    eco_honest: "Honest note: “same account” means the same Firebase sign-in in C_A OS, the site, the app, Pixpixelgram and PixelCloud. Pixlet and USC stay separate accounts, linked and verified above — nobody signs in to them with the C_A password.",
    eco_adv_title: "Real advantages of the same account",
    eco_adv_one_login: "One sign-in across C_A OS, the site, the app, Pixpixelgram and PixelCloud.",
    eco_adv_messages: "Unified direct conversations: the same DMs in the app (Messages) and on Pixpixelgram; linking the profiles is optional.",
    eco_adv_cloud: "PixelCloud with this account: 5 MB per file, 25 MB in total, offline local folder and optional sync.",
    eco_adv_install: "Remote install: request apps in the site Store and they install on your C_A OS when it starts or syncs.",
    eco_adv_premium: "Pixlet points shown in your account and the site chip; linking Pixlet and/or USC gives Premium Starter or Premium — points alone do not buy Premium.",
    eco_adv_shield: "C_A Shield and sign-in approval protect entry to C_A OS, the site and the app; changing your password here changes it for every same-account service.",
    eco_ca_title: "C_A OS, site and app",
    eco_ca_text: "The account you are in: profile and @nick, devices, C_A Shield, friends and messages. Live status for each service is in Account management, above.",
    eco_ca_button: "Open the C_A OS app",
    eco_usc_title: "USC — Uma Simples Casa",
    eco_usc_text: "The USC Minecraft server account is its own: link it above, verified, to earn Premium and show your Minecraft name.",
    eco_link_button: "Link / unlink above",
    eco_usc_button: "Open USC",
    eco_cloud_inactive: "The PixelCloud web page is not active yet — no button to a page that does not open. In C_A OS, open PixelCloud from the dock or Explorer with this account.",
    premium_tier_free: "No Premium",
    premium_tier_starter: "Premium Starter",
    premium_tier_premium: "Premium",
    premium_tier_plus: "Premium Plus",
    premium_detail_starter: "Premium Starter: a profile with name and bio. Link the other account too for Premium: accent color, colored name with a Premium badge, and rock-paper-scissors.",
    premium_detail_premium: "Premium: everything in Starter, plus an accent color of your choice, a colored name with a Premium badge, and rock-paper-scissors in the terminal.",
    premium_detail_plus: "Premium Plus: everything in Premium — an accent color of your choice, a colored name with a Premium badge, and rock-paper-scissors in the terminal.",
    premium_detail_admin: "Miguel's account (admin): Premium Plus, the highest elevation.",
    link_meta_linked: "{email} · linked {date}",
    link_no_minecraft: "(no Minecraft name in the USC profile)",
    link_pixlet_meta: "{points} points · {premium} · linked {date}",
    link_pixlet_premium_until: "Pixlet Premium active until {date}",
    link_pixlet_no_premium: "No active Pixlet Premium",
    change_password_title: "Change password",
    change_password_current: "Current password",
    change_password_new: "New password (at least 12 characters)",
    change_password_confirm: "Confirm new password",
    change_password_button: "Change password",
    // Punishment notice (account tab).
    punishment_title: "Administrator notice",
    punishment_help:
      "If you think the punishment was a mistake, send a hack warning in the C_A Shield tab — that is the channel to the admin. Only the admin can lift a punishment.",
    // Access log (account tab).
    accesslog_title: "Access log",
    accesslog_text:
      "Your C_A OS sign-ins, newest first. Each entry shows when, from which device and with which method. Failed attempts do not appear here: they stay on the computer where they happened, and only the admin sees them.",
    accesslog_loading: "Loading…",
    accesslog_empty: "There are no recorded sign-ins yet.",
    accesslog_count: "{count} sign-in(s) recorded.",
    accesslog_error:
      "Could not load the access log. If the Firestore rules have not been published yet, publish them in the Firebase Console.",
    // Notification centre — login approval (account tab).
    approvals_title: "Notification centre — sign-in approval",
    approvals_text:
      "Choose how you prove it is you. With approval only, trusted devices resume and unlock by approval; a new device still proves the password once and needs approval before it becomes trusted. The request expires after 5 minutes without an answer.",
    approvals_toggle: "Require approval on the site for every sign-in",
    auth_mode_label: "Sign-in mode",
    auth_mode_password: "Password",
    auth_mode_password_approval: "Password + approval",
    auth_mode_approval_only: "Approval only (trusted devices)",
    auth_mode_password_status: "Password: sign in as before, without approval.",
    auth_mode_password_approval_status: "Password + approval: every OS sign-in and untrusted-browser sign-in waits for your approval.",
    auth_mode_approval_only_status: "Approval only: trusted devices resume and unlock by approval. A new device still proves the password once and needs approval before it becomes trusted — approval alone cannot create a fresh Firebase session.",
    auth_mode_honest: "The password remains as recovery. Without a trusted server holding administrator credentials, there is no truly passwordless sign-in on a new device.",
    approvals_pending: "Pending requests",
    approvals_history: "Recent decisions",
    approvals_honest:
      "Only you see your requests — not even the admin can approve or turn them off for you. If you lose access to your site session, turn approval off from another signed-in session, or delete the document",
    approvals_honest_tail: " in the Firebase Console. Approval only works with a connection to the site.",
    approvals_none: "No pending requests.",
    approvals_pending_count: "{count} pending request(s).",
    approvals_on: "Approval on: every sign-in needs your approval here.",
    approvals_off: "Approval off: sign-in works as before.",
    approvals_approve: "Approve",
    approvals_deny: "Deny",
    approvals_approved: "Approved",
    approvals_denied: "Denied",
    approvals_load_error:
      "Could not read the approval setting. If the Firestore rules have not been published yet, publish them in the Firebase Console.",
    approvals_save_error: "Could not save the setting. Try again.",
    approvals_requests_error:
      "Could not load the requests. If the Firestore rules have not been published yet, publish them in the Firebase Console.",
    approvals_decision_error: "Could not record the decision. Try again.",
    // Security alerts (Shield tab): revoked-device attempts.
    alerts_title: "Security alerts",
    alerts_text:
      "If a revoked device tries to sign in to C_A OS, the warning appears here and — with notifications enabled in the app — in the phone's notification centre. The device and the time are recorded, never an IP address or any credential.",
    alerts_none: "No alerts.",
    alerts_count: "{count} alert(s) to review.",
    alerts_revoked_login: "Sign-in attempt on a revoked device",
    alerts_revoked_session: "Session ended — revoked device",
    alerts_dismiss: "Dismiss",
    alerts_error:
      "Could not load the alerts. If the Firestore rules have not been published yet, publish them in the Firebase Console.",
    alerts_dismiss_error: "Could not dismiss the alert. Try again.",
    // Friend/message notifications (notification centre).
    notifications_title: "Friend and message notifications",
    notifications_text:
      "Friend requests and direct messages from friends appear here and in the app. With notifications enabled in the app, they also reach the phone's notification centre — friends' messages ring directly, even with your C_A OS off (direct friend push, in the profile); friend requests wait for your running OS or the app.",
    notifications_none: "No notifications.",
    notifications_count: "{count} notification(s) to review.",
    notifications_friend_request: "Friend request from {who}",
    notifications_message: "Message from {who}",
    notifications_group_message: "Message in {group} from {who}",
    notifications_someone: "Someone",
    notifications_dismiss: "Dismiss",
    notifications_error:
      "Could not load the notifications. If the Firestore rules have not been published yet, publish them in the Firebase Console.",
    notifications_dismiss_error: "Could not dismiss the notification. Try again.",
    approvals_source_os: "C_A OS",
    approvals_source_site: "Site (browser)",
    approvals_source_unlock: "Session unlock",
    alerts_new_web_device: "New web device signed in",
    alerts_revoked_web_login: "Sign-in attempt from a revoked browser",
    // Web devices + site sign-in gate.
    webdevices_title: "Web devices (browsers)",
    webdevices_text:
      "Every browser you sign in from is registered here. A revoked browser is refused at sign-in; a trusted browser skips the approval wait. A new browser always raises an entry warning, even with approval off. We never store IP addresses.",
    webdevices_none: "No browsers registered yet.",
    webdevices_count: "{count} browser(s) registered.",
    webdevices_this: "this browser",
    webdevices_trusted: "trusted",
    webdevices_revoked: "revoked",
    webdevices_last_seen: "last seen",
    webdevices_revoke: "Revoke",
    webdevices_unrevoke: "Un-revoke",
    webdevices_trust: "Trust",
    webdevices_untrust: "Stop trusting",
    webdevices_rename: "Rename",
    webdevices_remove: "Remove",
    webdevices_name_prompt: "Name for this browser:",
    webdevices_error:
      "Could not load web devices. If the Firestore rules are not published yet, publish them in the Firebase Console.",
    webdevices_action_error: "Could not save the change. Try again.",
    gate_title: "Waiting for approval",
    gate_text:
      "Sign-in approval is on and this browser is not trusted yet. Approve this request in the C_A OS app (Shield tab) or in another already-approved site session. The request expires after 5 minutes.",
    gate_honest:
      "This is an interface gate: the Firebase session exists, but the account stays blocked until you approve. The Firestore rules remain owner-only.",
    gate_cancel: "Cancel and sign out",
    gate_denied: "Sign-in denied. If this was not you, change your password.",
    gate_timeout: "The approval request expired. Sign in again to retry.",
    gate_revoked: "This browser has been revoked and cannot sign in. Un-revoke it from another session or the app.",
    // Language (account tab, next to the notification centre).
    language_title: "Language",
    language_text:
      "The language follows your account: change it here and the terminal and desktop follow. With no manual choice, the site follows the browser language (Portuguese for pt browsers, English for others); the PT/EN selector at the top wins in this browser.",
    language_label: "Account language",
    language_saved: "Language saved.",
    language_not_saved: "Could not save the language. Try again.",
    theme_title: "Theme",
    theme_text:
      "The theme follows your account: change it here and the app follows. Automatic follows the device.",
    theme_label: "Account theme",
    theme_auto: "Automatic (device)",
    theme_dark: "Dark",
    theme_light: "Light",
    theme_saved: "Theme saved.",
    theme_not_saved: "Could not save the theme. Try again.",
    // Friends (account tab).
    friends_title: "Friends",
    friends_text:
      "Your C_A OS friends. Send a request with the other person's @nick (you see your own @nick in your profile, above) — the person accepts or declines, and only after they accept do you appear to each other. Friends can chat in the terminal and play multiplayer together.",
    friends_add_label: "Friend's @nick",
    friends_add_button: "Send friend request",
    friends_requests: "Incoming requests",
    friends_list: "My friends",
    friends_request_sent: "Friend request sent.",
    friends_request_exists: "There is already a request or a friendship with that account.",
    friends_request_self: "You cannot send a friend request to yourself.",
    friends_invalid_uid: "Use the person's @nick (e.g. @maria) or the account's Firebase UID.",
    friends_nick_not_found: "Nobody found with the @nick {nick}.",
    friends_accepted: "Request accepted. You are friends now.",
    friends_declined: "Request declined.",
    friends_removed: "Friend removed.",
    friends_error: "Could not save. Try again.",
    friends_loading: "Loading…",
    friends_none: "You have no friends yet.",
    friends_no_requests: "There are no pending friend requests.",
    friends_pending: "pending request",
    friends_accept: "Accept",
    friends_decline: "Decline",
    friends_remove: "Remove",
    // Devices tab.
    devices_title: "Devices",
    devices_text:
      "Devices registered for this account in C_A OS. A revoked device cannot sign in until it is un-revoked here.",
    devices_search: "Search device",
    devices_search_placeholder: "Type a name or identifier…",
    devices_empty: "There are no devices yet.",
    devices_empty_text:
      "Sign in to C_A OS with this account on a computer and it appears here automatically.",
    devices_no_match: "No device matches the search.",
    // C_A Shield tab.
    shield_title: "C_A Shield — security status",
    shield_bound: "Bound device",
    shield_count: "Number of devices",
    shield_revoked: "Revoked devices",
    shield_checklist: "Checklist",
    shield_warning_title: "Hack warning",
    shield_warning_text:
      "If your account was attacked, or you saw an account misbehaving, send a warning to the admin. The warning stays in your area and only the admin sees it.",
    shield_warning_label: "What happened (10 to 1000 characters)",
    shield_warning_target: "Warning account (UID, optional — empty means your account)",
    shield_warning_button: "Send hack warning",
    shield_honest:
      "C_A Shield protects sign-in per device, but no system is inviolable. What is protected — and the limits — are in the repository's",
    shield_honest_tail: ".",
    // Admin sections (account page).
    admin_reports_title: "Wiki reports",
    admin_reports_text:
      "Only visible to the admin. Reports sent by signed-in users, from the wiki pages.",
    admin_warnings_title: "Hack warnings",
    admin_warnings_text:
      "Only visible to the admin. Warnings sent by signed-in users, from the C_A Shield tab.",
    // Footer (every page).
    footer_note:
      "Passwords are never shown on this site. Everything sits behind Firebase sign-in.",
    // Live GitHub statistics (index.html).
    stats_github_title: "From GitHub — live",
    stats_github_text:
      "Numbers read right now from the public repository on GitHub. If the read fails, only the numbers above stay.",
    stats_commits: "Commits",
    stats_latest: "Latest commit",
    stats_issues: "Open issues",
    stats_forks: "Forks",
    stats_contributors: "Contributors",
    // Dynamic status messages (app.js).
    session_signed_in: "Signed in as {email}.",
    stats_loading: "Reading the numbers from GitHub…",
    stats_failed:
      "Could not read the GitHub numbers right now. The numbers above are still valid.",
  },
};

export function isSupportedLanguage(code) {
  return typeof code === "string" && SUPPORTED_LANGUAGES.includes(code);
}

export function normalizeLanguage(code) {
  return isSupportedLanguage(code) ? code : DEFAULT_LANGUAGE;
}

// One UI string in the given language. Falls back to Portuguese
// for an unknown language code, and to the Portuguese text (then
// to the key itself) for an unknown key. A bad placeholder never
// throws: the unformatted text is returned instead.
export function t(key, language, values) {
  const code = normalizeLanguage(language);
  const entry = STRINGS[code] || {};
  let text = entry[key];
  if (typeof text !== "string") {
    text = STRINGS[DEFAULT_LANGUAGE][key];
  }
  if (typeof text !== "string") {
    return key;
  }
  if (!values) {
    return text;
  }
  try {
    return text.replace(/\{(\w+)\}/g, (match, name) =>
      values[name] !== undefined ? String(values[name]) : match
    );
  } catch (error) {
    return text;
  }
}

// Apply a language to the current page: the <html lang>
// attribute, every [data-i18n] element's text, every
// [data-i18n-placeholder] input's placeholder, and the language
// selector (when present). Unknown keys keep the element's
// current text — the page never blanks out.
export function applyLanguage(code) {
  const language = normalizeLanguage(code);
  document.documentElement.lang = language;
  for (const element of document.querySelectorAll("[data-i18n]")) {
    const key = element.dataset.i18n;
    if (!key) continue;
    const text = t(key, language);
    if (text !== key) element.textContent = text;
  }
  for (const element of document.querySelectorAll("[data-i18n-placeholder]")) {
    const key = element.dataset.i18nPlaceholder;
    if (!key) continue;
    const text = t(key, language);
    if (text !== key) element.setAttribute("placeholder", text);
  }
  const select = document.getElementById("language-select");
  if (select) select.value = language;
  return language;
}
