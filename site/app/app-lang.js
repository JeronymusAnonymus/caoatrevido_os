// English in the app (Batch C). The account language already
// exists (settings/preferences.language, shared with the site
// and the OS); this module is the PWA's dictionary, following
// the site/lang.js pattern: pt/en key parity, Portuguese by
// default. New Batch C strings use APP_STRINGS keys; the older
// screens were built with Portuguese literals, so their exact
// phrases (and the shapes with numbers/names interpolated) are
// translated through APP_PHRASES / APP_PATTERNS and a DOM pass
// that keeps the Portuguese original of every text node, so
// switching back to Portuguese restores it exactly. User
// content (message bubbles, previews, names, bios, the admin
// terminal log) is never translated.
export const APP_LANGUAGES = ["pt", "en"];
export const APP_DEFAULT_LANGUAGE = "pt";

export function normalizeAppLanguage(value) {
  return APP_LANGUAGES.includes(value) ? value : APP_DEFAULT_LANGUAGE;
}

export const APP_STRINGS = {
  pt: {
    "game.title": "Jogo do galo",
    "game.subtitle": "Multijogador com amigos — ou com quem estiver no terminal do C_A OS.",
    "game.create": "Criar jogo",
    "game.join": "Entrar com código",
    "game.codePlaceholder": "Código do jogo",
    "game.open": "Jogos à espera",
    "game.yourTurn": "A tua vez",
    "game.waiting": "À espera de um adversário…",
    "game.won": "Ganhaste!",
    "game.lost": "Perdeste.",
    "game.draw": "Empate!",
    "game.rematch": "Revanche",
    "game.leave": "Sair do jogo",
    "game.copyCode": "Copiar código",
    "theme.label": "Tema",
    "theme.dark": "Escuro",
    "theme.light": "Claro",
    "theme.auto": "Automático (dispositivo)",
    "language.label": "Idioma",
  },
  en: {
    "game.title": "Tic-tac-toe",
    "game.subtitle": "Multiplayer with friends — or with whoever is in the C_A OS terminal.",
    "game.create": "Create game",
    "game.join": "Join with a code",
    "game.codePlaceholder": "Game code",
    "game.open": "Games waiting",
    "game.yourTurn": "Your turn",
    "game.waiting": "Waiting for an opponent…",
    "game.won": "You won!",
    "game.lost": "You lost.",
    "game.draw": "Draw!",
    "game.rematch": "Rematch",
    "game.leave": "Leave game",
    "game.copyCode": "Copy code",
    "theme.label": "Theme",
    "theme.dark": "Dark",
    "theme.light": "Light",
    "theme.auto": "Automatic (device)",
    "language.label": "Language",
  },
};

export function tApp(key, language) {
  const lang = normalizeAppLanguage(language);
  return APP_STRINGS[lang][key] || APP_STRINGS.pt[key] || key;
}

// Exact Portuguese UI phrases -> English. Keys are the literals
// the app already renders; values are their translation.
export const APP_PHRASES = [
  ["Início", "Home"],
  ["Mensagens", "Messages"],
  ["Amigos", "Friends"],
  ["Apps", "Apps"],
  ["Perfil", "Profile"],
  ["Shield", "Shield"],
  ["Terminal", "Terminal"],
  ["Separadores", "Tabs"],
  ["A tua conta C_A, no telemóvel.", "Your C_A account, on your phone."],
  ["Olá!", "Hello!"],
  ["Conta", "Account"],
  ["Nome, bio e cor de destaque", "Name, bio and accent colour"],
  ["Ações rápidas", "Quick actions"],
  ["Conversas com amigos e canal geral", "Chats with friends and the general channel"],
  ["Pedidos e lista de amigos", "Requests and friend list"],
  ["Enviar apps da Loja para o teu C_A OS", "Send Store apps to your C_A OS"],
  ["Dispositivos, acessos e aprovações", "Devices, sign-ins and approvals"],
  ["Instala a app", "Install the app"],
  ["Guarda o C_A OS no ecrã principal e abre-o como uma app, em ecrã inteiro.", "Keep C_A OS on your home screen and open it like an app, full screen."],
  ["No Safari: toca em Partilhar e depois em «Adicionar ao ecrã principal».", "In Safari: tap Share, then “Add to Home Screen”."],
  ["Instalar app", "Install app"],
  ["As mesmas conversas do terminal do C_A OS: mensagens diretas só com amigos, grupos com amigos e o canal geral para todos.", "The same conversations as the C_A OS terminal: direct messages with friends only, groups with friends, and the general channel for everyone."],
  ["‹ Voltar", "‹ Back"],
  ["Fechar", "Close"],
  ["Fechar aviso", "Dismiss notice"],
  ["Enviar", "Send"],
  ["Escreve uma mensagem…", "Write a message…"],
  ["Mensagem", "Message"],
  ["Reagir à mensagem", "React to the message"],
  ["Ainda não tens amigos para conversar. Adiciona o primeiro no separador Amigos, pelo @nick — depois a conversa direta e os grupos aparecem aqui.", "You have no friends to chat with yet. Add the first one in the Friends tab, by @nick — then direct chats and groups appear here."],
  ["Novo grupo", "New group"],
  ["Criar grupo", "Create group"],
  ["Nome do grupo", "Group name"],
  ["Ex.: Equipa do servidor", "E.g. Server team"],
  ["Amigos no grupo", "Friends in the group"],
  ["Até 20 membros, contigo incluído.", "Up to 20 members, including you."],
  ["Gerir grupo", "Manage group"],
  ["Membros", "Members"],
  ["Adicionar amigos", "Add friends"],
  ["Adicionar selecionados", "Add selected"],
  ["Renomear", "Rename"],
  ["Sair do grupo", "Leave group"],
  ["Abrir chat oficial", "Open the official chat"],
  ["Iniciar sessão na Puter", "Sign in to Puter"],
  ["Limpar conversa", "Clear conversation"],
  ["A PAixel AI é uma assistente de IA (não é uma pessoa). As mensagens desta conversa são enviadas para a Puter, um serviço de terceiros, que gera as respostas; o histórico fica guardado só neste telemóvel. Não partilhes palavras-passe nem dados sensíveis.", "PAixel AI is an AI assistant (not a person). Messages in this conversation are sent to Puter, a third-party service that generates the replies; the history is kept only on this phone. Do not share passwords or sensitive data."],
  ["Adicionar amigo", "Add friend"],
  ["@nick do amigo", "Friend's @nick"],
  ["Pedir", "Request"],
  ["O teu @nick:", "Your @nick:"],
  ["Copiar", "Copy"],
  ["Descobrir pessoas", "Discover people"],
  ["Só aparece quem ligou «Aparecer na lista pública» no Perfil — é opcional, e desligar remove a pessoa da lista de imediato. Tu nunca apareces na tua lista.", "Only people who turned on “Appear in the public list” in Profile show up — it is optional, and turning it off removes them immediately. You never appear in your own list."],
  ["Procurar pessoas na lista pública", "Search people in the public list"],
  ["Procurar por nome ou @nick…", "Search by name or @nick…"],
  ["Atualizar", "Refresh"],
  ["Pedidos recebidos", "Requests received"],
  ["Os teus amigos", "Your friends"],
  ["Aplicações", "Applications"],
  ["Instalar aplicações", "Install applications"],
  ["Escolhe uma aplicação da Loja e ela é instalada no teu C_A OS quando o sistema arrancar ou sincronizar.", "Choose a Store app and it is installed on your C_A OS when the system starts or syncs."],
  ["Editar perfil", "Edit profile"],
  ["Email", "Email"],
  ["Nome a mostrar", "Display name"],
  ["@nick", "@nick"],
  ["Bio", "Bio"],
  ["Nome Minecraft (foto de perfil)", "Minecraft name (profile photo)"],
  ["Ex.: Cao_Atrevido", "E.g. Cao_Atrevido"],
  ["Com um nome Minecraft, a tua foto passa a ser a cabeça da skin desse nome; sem nome, fica a inicial colorida. Escrever um nome não prova que a conta Minecraft é tua.", "With a Minecraft name, your photo becomes that name's skin head; without one, it stays the coloured initial. Writing a name does not prove the Minecraft account is yours."],
  ["Aparecer na lista pública", "Appear in the public list"],
  ["Ligado, o teu nome, @nick, nível e foto aparecem em «Descobrir pessoas» para quem tem sessão iniciada, e podem pedir-te amizade. Desligado (o predefinido), sais da lista de imediato.", "On, your name, @nick, tier and photo appear in “Discover people” for signed-in users, who can send you a friend request. Off (the default), you leave the list immediately."],
  ["Mostrar quando estou online", "Show when I am online"],
  ["Os teus amigos veem um ponto verde e «visto há…» na lista de amigos e nas conversas. Honesto: qualquer utilizador com sessão iniciada que saiba o teu UID consegue ler a tua presença — mostrá-la só a amigos é a app a filtrar, não uma garantia das regras. Desligar aqui pára de publicar a presença neste telemóvel; o site e o C_A OS têm o seu próprio estado.", "Your friends see a green dot and “seen … ago” in the friend list and chats. Honestly: any signed-in user who knows your UID can read your presence — showing it only to friends is the app filtering, not a guarantee of the rules. Turning it off here stops publishing presence on this phone; the site and C_A OS have their own state."],
  ["Push direto de amigos", "Direct friend push"],
  ["Ligado, uma mensagem de um amigo toca neste telemóvel na hora, mesmo com o teu C_A OS desligado. Para isso, amigos aceites podem ler o teu «cartão de push» e o envio passa por um relay gratuito no Puter (o navegador sozinho é recusado pelo serviço de notificações); o relay só vê a chave na memória do pedido e nunca a guarda. Em teoria, um amigo poderia enviar-te notificações falsas; remover a amizade corta o acesso de imediato. Uma notificação falsa de aprovação não aprova nada: aprovar continua a ser aqui na app, num pedido real. Desligado, as mensagens só tocam com o teu OS a correr ou quando abrires a app.", "On, a friend's message rings this phone straight away, even with your C_A OS off. For that, accepted friends can read your “push card” and sending goes through a free relay on Puter (the browser alone is refused by the notification service); the relay only sees the key in the request’s memory and never stores it. In theory a friend could send you fake notifications; removing the friendship cuts access immediately. A fake approval notification approves nothing: approving still happens here in the app, on a real request. Off, messages only ring while your OS is running or when you open the app."],
  ["Ativa primeiro as notificações no separador Shield. Depois, com o push direto de amigos ligado, uma mensagem de um amigo toca neste telemóvel na hora, mesmo com o teu C_A OS desligado.", "Turn notifications on first in the Shield tab. Then, with direct friend push on, a friend's message rings this phone straight away, even with your C_A OS off."],
  ["Push direto de amigos: ligado — mensagens de amigos tocam mesmo com o C_A OS desligado. Muda-se no Perfil.", "Direct friend push: on — friends' messages ring even with the C_A OS off. Change it in Profile."],
  ["Push direto de amigos: desligado — mensagens de amigos só tocam com o teu C_A OS a correr ou ao abrires a app. Muda-se no Perfil.", "Direct friend push: off — friends' messages only ring while your C_A OS is running or when you open the app. Change it in Profile."],
  ["Push direto de amigos ligado: mensagens de amigos tocam mesmo com o C_A OS desligado.", "Direct friend push on: friends' messages ring even with the C_A OS off."],
  ["Push direto de amigos desligado: amigos já não conseguem ler o teu cartão de push.", "Direct friend push off: friends can no longer read your push card."],
  ["Não foi possível mudar o push direto de amigos. Se as regras novas do Firebase ainda não foram publicadas, é preciso publicá-las primeiro.", "Could not change direct friend push. If the new Firebase rules have not been published yet, they need publishing first."],
  ["Cor de destaque", "Accent colour"],
  ["A cor de destaque e o selo Premium são vantagens Premium: liga as contas USC e Pixlet no site para as desbloqueares.", "The accent colour and Premium badge are Premium perks: link your USC and Pixlet accounts on the site to unlock them."],
  ["Guardar perfil", "Save profile"],
  ["Terminar sessão", "Sign out"],
  ["Aprovação de início de sessão", "Sign-in approval"],
  ["Modo de entrada", "Sign-in mode"],
  ["Como provas que és tu", "How you prove it is you"],
  ["Palavra-passe + aprovação", "Password + approval"],
  ["Só aprovação (dispositivos de confiança)", "Approval only (trusted devices)"],
  ["Em «só aprovação», dispositivos de confiança retomam e desbloqueiam por aprovação. Um dispositivo novo ainda prova a palavra-passe uma vez e precisa de aprovação para passar a de confiança — a aprovação sozinha não cria uma sessão Firebase nova. A palavra-passe continua como recuperação.", "With approval only, trusted devices resume and unlock by approval. A new device still proves the password once and needs approval before it becomes trusted — approval alone cannot create a fresh Firebase session. The password remains as recovery."],
  ["Só aprovação: dispositivos de confiança retomam e desbloqueiam por aprovação; um dispositivo novo prova a palavra-passe uma vez e precisa de aprovação para passar a de confiança.", "Approval only: trusted devices resume and unlock by approval; a new device proves the password once and needs approval before it becomes trusted."],
  ["Palavra-passe + aprovação: cada início de sessão no OS e em navegadores não confiáveis espera pela tua aprovação aqui.", "Password + approval: every OS sign-in and untrusted-browser sign-in waits for your approval here."],
  ["Palavra-passe: o C_A OS entra só com a palavra-passe.", "Password: C_A OS signs in with the password only."],
  ["Sessão bloqueada", "Session locked"],
  ["Aprova o desbloqueio noutra sessão autenticada. Recusar, expirar ou cancelar não desbloqueia.", "Approve the unlock in another authenticated session. Denying, expiring or cancelling does not unlock."],
  ["A pedir aprovação…", "Requesting approval…"],
  ["À espera de aprovação noutra sessão autenticada. O pedido expira ao fim de 5 minutos.", "Waiting for approval in another authenticated session. The request expires after 5 minutes."],
  ["O pedido expirou e não desbloqueou. Pede outra vez ou usa a palavra-passe.", "The request expired and did not unlock. Ask again or use the password."],
  ["Desbloqueio recusado. Pede outra vez ou usa a palavra-passe.", "Unlock denied. Ask again or use the password."],
  ["Não foi possível pedir aprovação. Usa a palavra-passe como recuperação.", "Could not request approval. Use the password as recovery."],
  ["Pedir aprovação outra vez", "Request approval again"],
  ["Usar palavra-passe", "Use password"],
  ["Desbloqueio de sessão", "Session unlock"],
  ["De confiança", "Trusted"],
  ["Notificações no telemóvel", "Notifications on your phone"],
  ["Quando chegar um pedido de aprovação de login, um dispositivo revogado tentar entrar, um amigo te pedir amizade ou te enviar uma mensagem, recebes uma notificação na central de notificações do telemóvel, mesmo com a app fechada. Mensagens de amigos tocam diretamente, mesmo com o teu C_A OS desligado (push direto de amigos, no Perfil); pedidos de amizade esperam pelo teu OS a correr ou pela app. Tocar na notificação abre o separador certo.", "When a sign-in approval request arrives, a revoked device tries to sign in, or a friend sends you a request or a message, you get a notification in your phone's notification centre, even with the app closed. Friends' messages ring directly, even with your C_A OS off (direct friend push, in Profile); friend requests wait for your running OS or the app. Tapping the notification opens the right tab."],
  ["No iPhone, as notificações só funcionam com a app instalada no ecrã principal (iOS 16.4 ou mais recente). No Android, funciona com a app instalada. Sem instalar, os pedidos continuam a aparecer aqui no Shield quando abrires a app.", "On iPhone, notifications only work with the app installed on the home screen (iOS 16.4 or newer). On Android, it works with the app installed. Without installing, requests still appear here in Shield when you open the app."],
  ["Ativar notificações", "Turn on notifications"],
  ["Desativar", "Turn off"],
  ["Enviar notificação de teste", "Send a test notification"],
  ["Notificações de amigos e mensagens", "Friend and message notifications"],
  ["Alertas de segurança", "Security alerts"],
  ["Dispositivos web (navegadores)", "Web devices (browsers)"],
  ["Navegadores onde entraste no site. Um navegador revogado é recusado ao entrar; um de confiança não espera por aprovação. Um navegador novo gera sempre um aviso de entrada.", "Browsers where you signed in to the site. A revoked browser is refused at sign-in; a trusted one does not wait for approval. A new browser always creates an entry warning."],
  ["Dispositivos", "Devices"],
  ["Nenhum dispositivo associado a esta conta. Entra no C_A OS para registar um.", "No device linked to this account. Sign in on C_A OS to register one."],
  ["Registo de acessos", "Sign-in log"],
  ["Terminal de administração", "Admin terminal"],
  ["Terminal de administração do C_A OS — os mesmos comandos do terminal remoto do site, com a tua sessão. Escreve", "C_A OS admin terminal — the same commands as the site's remote terminal, with your session. Type"],
  ["para ver os comandos; as setas ↑ ↓ percorrem o histórico.", "to see the commands; the ↑ ↓ arrows walk the history."],
  ["Comando", "Command"],
  ["Escreve help para ver os comandos…", "Type help to see the commands…"],
  ["Executar", "Run"],
  ["Entrar", "Sign in"],
  ["Palavra-passe", "Password"],
  ["É a mesma conta do site e do sistema C_A OS. Ainda não tens conta? Cria-a no site ou no sistema — depois entra aqui.", "It is the same account as the site and the C_A OS system. No account yet? Create it on the site or in the system — then sign in here."],
  ["A app do C_A OS: conta, mensagens, amigos, aplicações, perfil e C_A Shield no teu telemóvel.", "The C_A OS app: account, messages, friends, applications, profile and C_A Shield on your phone."],
  ["Jogo do galo", "Tic-tac-toe"],
  ["Multijogador com amigos — ou com quem estiver no terminal do C_A OS.", "Multiplayer with friends — or with whoever is in the C_A OS terminal."],
  ["Criar jogo", "Create game"],
  ["Entrar com código", "Join with a code"],
  ["Código do jogo", "Game code"],
  ["Jogos à espera", "Games waiting"],
  ["Tema", "Theme"],
  ["Escuro", "Dark"],
  ["Claro", "Light"],
  ["Automático (dispositivo)", "Automatic (device)"],
  ["Idioma", "Language"],
  ["Português", "Portuguese"],
  ["Inglês", "English"],
  ["O tema e o idioma são da tua conta: mudam aqui, no site e no C_A OS.", "Theme and language belong to your account: they change here, on the site and in C_A OS."],
  // Dynamic phrases (statuses, errors, buttons).
  ["Aceitar", "Accept"],
  ["Recusar", "Decline"],
  ["Aprovar", "Approve"],
  ["Remover", "Remove"],
  ["Cancelar pedido", "Cancel request"],
  ["Descartar", "Discard"],
  ["Dispensar", "Dismiss"],
  ["Tentar novamente", "Try again"],
  ["Revogar", "Revoke"],
  ["Des-revogar", "Un-revoke"],
  ["Confiar", "Trust"],
  ["Deixar de confiar", "Stop trusting"],
  ["Revogado", "Revoked"],
  ["revogado", "revoked"],
  ["de confiança", "trusted"],
  ["Aprovado", "Approved"],
  ["Recusado", "Declined"],
  ["Site (navegador)", "Site (browser)"],
  ["Navegador", "Browser"],
  ["Um dispositivo", "A device"],
  ["Alguém", "Someone"],
  ["Grupo", "Group"],
  ["grupo", "group"],
  ["geral", "general"],
  ["Canal geral", "General channel"],
  ["Conversa com todos os utilizadores", "Chat with every user"],
  ["Conversa direta", "Direct chat"],
  ["Todos os utilizadores com sessão iniciada", "Every signed-in user"],
  ["Assistente de IA via Puter — as conversas são enviadas para a Puter", "AI assistant via Puter — conversations are sent to Puter"],
  ["Mensagens por ler", "Unread messages"],
  ["Abrir conversa", "Open conversation"],
  ["Abrir grupo", "Open group"],
  ["Já são amigos", "Already friends"],
  ["Pedido enviado", "Request sent"],
  ["Pediu-te amizade — responde em cima", "Sent you a friend request — answer above"],
  ["Adiciona o primeiro amigo.", "Add your first friend."],
  ["Ainda não tens amigos aqui. Pede amizade com o UID de um amigo.", "No friends here yet. Send a friend request with a friend's @nick."],
  ["Sem pedidos recebidos.", "No requests received."],
  ["Sem pedidos pendentes.", "No pending requests."],
  ["A enviar pedido…", "Sending request…"],
  ["Pedido enviado.", "Request sent."],
  ["Pedido aceite. Já são amigos!", "Request accepted. You are friends now!"],
  ["Pedido recusado.", "Request declined."],
  ["Amizade removida.", "Friendship removed."],
  ["Esse és tu próprio.", "That is yourself."],
  ["Já existe uma amizade ou um pedido com essa conta.", "A friendship or request with that account already exists."],
  ["Usa o @nick da pessoa (ex.: @maria) ou o UID Firebase da conta.", "Use the person's @nick (e.g. @maria) or the account's Firebase UID."],
  ["Não foi possível enviar o pedido. Tenta novamente.", "Could not send the request. Try again."],
  ["Não foi possível responder ao pedido. Tenta novamente.", "Could not answer the request. Try again."],
  ["Não foi possível remover. Tenta novamente.", "Could not remove. Try again."],
  ["A carregar a lista pública…", "Loading the public list…"],
  ["Ainda ninguém apareceu na lista pública. Sê o primeiro: liga «Aparecer na lista pública» no Perfil.", "Nobody is in the public list yet. Be the first: turn on “Appear in the public list” in Profile."],
  ["Ninguém na lista pública corresponde à procura.", "Nobody in the public list matches your search."],
  ["Não foi possível carregar a lista pública. Tenta novamente.", "Could not load the public list. Try again."],
  ["@nick copiado.", "@nick copied."],
  ["Não foi possível copiar — seleciona o @nick e copia manualmente.", "Could not copy — select the @nick and copy it manually."],
  ["Ainda não tens @nick. Abre o Perfil e guarda-o para o site te atribuir um.", "You have no @nick yet. Open Profile and save it so the site assigns you one."],
  ["Ainda não tens @nick. Guarda o perfil e o site atribui-te um.", "You have no @nick yet. Save your profile and the site assigns you one."],
  ["Sem mensagens ainda — diz olá!", "No messages yet — say hello!"],
  ["Ainda não há mensagens nesta conversa. Diz olá!", "No messages in this conversation yet. Say hello!"],
  ["Ainda não há mensagens neste grupo. Escreve a primeira!", "No messages in this group yet. Write the first one!"],
  ["Ainda não há mensagens no canal geral. Escreve a primeira!", "No messages in the general channel yet. Write the first one!"],
  ["As mensagens diretas são só para amigos: sem uma amizade aceite não há conversa.", "Direct messages are for friends only: without an accepted friendship there is no conversation."],
  ["O canal geral está aberto a todos; as conversas diretas e os grupos são só com amigos.", "The general channel is open to everyone; direct chats and groups are for friends only."],
  ["Não foi possível carregar as mensagens. Verifica a ligação e tenta outra vez.", "Could not load the messages. Check your connection and try again."],
  ["Não foi possível enviar a mensagem. Verifica a ligação e tenta outra vez.", "Could not send the message. Check your connection and try again."],
  ["Não foi possível guardar a reação. As regras da Realtime Database podem ainda não estar publicadas.", "Could not save the reaction. The Realtime Database rules may not be published yet."],
  ["PAixel AI está a escrever…", "PAixel AI is typing…"],
  ["Sem amigos disponíveis. Adiciona amigos pelo @nick no separador Amigos.", "No friends available. Add friends by @nick in the Friends tab."],
  ["Escolhe pelo menos um amigo para o grupo.", "Choose at least one friend for the group."],
  ["Escolhe pelo menos um amigo para adicionar.", "Choose at least one friend to add."],
  ["O nome do grupo precisa de 1 a 40 caracteres.", "The group name needs 1 to 40 characters."],
  ["A criar grupo…", "Creating group…"],
  ["Grupo criado, mas nem todos os membros o vão ver na lista até as regras estarem publicadas.", "Group created, but not every member will see it in the list until the rules are published."],
  ["Não foi possível criar o grupo. Verifica a ligação e se as regras da Realtime Database já foram publicadas.", "Could not create the group. Check your connection and whether the Realtime Database rules are published."],
  ["Grupo renomeado.", "Group renamed."],
  ["Não foi possível renomear o grupo.", "Could not rename the group."],
  ["Amigos adicionados ao grupo.", "Friends added to the group."],
  ["Nem todos os amigos foram adicionados. Tenta novamente.", "Not every friend was added. Try again."],
  ["Membro removido.", "Member removed."],
  ["Não foi possível remover o membro.", "Could not remove the member."],
  ["Saíste do grupo.", "You left the group."],
  ["Não foi possível sair do grupo. Tenta novamente.", "Could not leave the group. Try again."],
  ["Já não fazes parte deste grupo.", "You are no longer in this group."],
  ["Já não fazes parte desse grupo.", "You are no longer in that group."],
  ["Esse grupo ainda não está disponível. Se acabaste de ser adicionado, espera um instante e tenta outra vez.", "That group is not available yet. If you were just added, wait a moment and try again."],
  ["és o criador: podes renomear, adicionar e remover membros.", "you are the creator: you can rename, add and remove members."],
  ["só o criador renomeia, adiciona e remove membros; podes sair quando quiseres.", "only the creator renames, adds and removes members; you can leave whenever you want."],
  ["Instalar em:", "Install on:"],
  ["Instalar no meu C_A OS", "Install on my C_A OS"],
  ["Qualquer dispositivo", "Any device"],
  ["A instalação falhou", "The installation failed"],
  ["A instalar no teu C_A OS… aparece quando o sistema arrancar ou sincronizar.", "Installing on your C_A OS… it appears when the system starts or syncs."],
  ["Entra no C_A OS para registar um.", "Sign in on C_A OS to register one."],
  ["Não foi possível pedir a instalação. Tenta novamente.", "Could not request the installation. Try again."],
  ["Sem Premium", "No Premium"],
  ["Conta do Miguel (admin): Premium Plus, a elevação máxima.", "Miguel's account (admin): Premium Plus, the highest tier."],
  ["Premium Plus: tudo do Premium — cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal.", "Premium Plus: everything in Premium — accent colour of your choice, coloured name with the Premium badge, and the rock-paper-scissors game in the terminal."],
  ["Premium: tudo do Starter, mais cor de destaque à tua escolha, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal.", "Premium: everything in Starter, plus an accent colour of your choice, a coloured name with the Premium badge, and the rock-paper-scissors game in the terminal."],
  ["Premium Starter: perfil com nome e bio. Liga também a outra conta no site para Premium: cor de destaque, nome colorido com selo Premium e o jogo pedra-papel-tesoura.", "Premium Starter: profile with name and bio. Link the other account on the site too for Premium: accent colour, coloured name with the Premium badge, and rock-paper-scissors."],
  ["Liga as tuas contas USC e Pixlet no site: uma conta ligada dá Premium Starter (perfil com nome e bio), as duas dão Premium (cor de destaque, nome colorido com selo Premium e o jogo pedra-papel-tesoura no terminal).", "Link your USC and Pixlet accounts on the site: one linked account gives Premium Starter (profile with name and bio), both give Premium (accent colour, coloured name with the Premium badge, and rock-paper-scissors in the terminal)."],
  ["Sem contas ligadas. Liga a USC e a Pixlet no site para ganhares Premium.", "No linked accounts. Link USC and Pixlet on the site to earn Premium."],
  ["O nome precisa de 1 a 30 caracteres.", "The name needs 1 to 30 characters."],
  ["A bio pode ter no máximo 200 caracteres.", "The bio can have at most 200 characters."],
  ["Esse @nick já está ocupado. Escolhe outro.", "That @nick is taken. Choose another."],
  ["Nick inválido. Usa 3 a 20 caracteres: letras minúsculas, números ou sublinhado.", "Invalid nick. Use 3 to 20 characters: lowercase letters, numbers or underscore."],
  ["Nome Minecraft inválido: 3 a 16 caracteres (letras, números ou sublinhado), ou vazio para a inicial colorida.", "Invalid Minecraft name: 3 to 16 characters (letters, numbers or underscore), or empty for the coloured initial."],
  ["Perfil guardado.", "Profile saved."],
  ["Perfil guardado. Para apareceres na lista pública precisas de um @nick — guarda outra vez daqui a um instante.", "Profile saved. To appear in the public list you need an @nick — save again in a moment."],
  ["Não foi possível guardar o perfil. Tenta novamente.", "Could not save the profile. Try again."],
  ["Presença ligada neste telemóvel: os teus amigos veem quando estás online.", "Presence on for this phone: your friends see when you are online."],
  ["Presença desligada neste telemóvel: deixaste de publicar e o registo foi apagado.", "Presence off for this phone: you stopped publishing and the record was deleted."],
  ["Ativa: o C_A OS pede a tua aprovação aqui antes de entrar.", "On: C_A OS asks for your approval here before signing in."],
  ["Desativada: o C_A OS entra só com a palavra-passe.", "Off: C_A OS signs in with the password only."],
  ["Não foi possível ler esta definição.", "Could not read this setting."],
  ["Não foi possível guardar esta definição.", "Could not save this setting."],
  ["Sem pedidos de aprovação pendentes.", "No pending approval requests."],
  ["Não foi possível registar a decisão. Tenta novamente.", "Could not record the decision. Try again."],
  ["Não foi possível carregar os pedidos de aprovação.", "Could not load the approval requests."],
  ["Pedido de login — C_A Shield", "Sign-in request — C_A Shield"],
  ["Sem alertas. Se um dispositivo revogado tentar entrar, o aviso aparece aqui.", "No alerts. If a revoked device tries to sign in, the warning appears here."],
  ["Alerta de segurança", "Security alert"],
  ["Tentativa de entrada em dispositivo revogado", "Sign-in attempt on a revoked device"],
  ["Sessão terminada — dispositivo revogado", "Session ended — revoked device"],
  ["Novo dispositivo web entrou", "A new web device signed in"],
  ["Tentativa de entrada em navegador revogado", "Sign-in attempt in a revoked browser"],
  ["Não foi possível dispensar o alerta. Tenta novamente.", "Could not dismiss the alert. Try again."],
  ["Não foi possível carregar os alertas de segurança.", "Could not load the security alerts."],
  ["Sem notificações. Pedidos de amizade e mensagens de amigos aparecem aqui.", "No notifications. Friend requests and friends' messages appear here."],
  ["Não foi possível dispensar a notificação. Tenta novamente.", "Could not dismiss the notification. Try again."],
  ["Não foi possível carregar as notificações de amigos e mensagens.", "Could not load friend and message notifications."],
  ["Ainda não há navegadores registados. Entra no site e o navegador aparece aqui.", "No browsers registered yet. Sign in on the site and the browser appears here."],
  ["Não foi possível guardar a alteração. Tenta novamente.", "Could not save the change. Try again."],
  ["Não foi possível remover o navegador. Tenta novamente.", "Could not remove the browser. Try again."],
  ["Não foi possível carregar os dispositivos web.", "Could not load the web devices."],
  ["Todos os dispositivos associados podem iniciar sessão.", "Every linked device can sign in."],
  ["Todos podem iniciar sessão.", "Everyone can sign in."],
  ["Nome do dispositivo", "Device name"],
  ["A carregar o registo de acessos…", "Loading the sign-in log…"],
  ["Ainda não há acessos registados.", "No sign-ins recorded yet."],
  ["Não foi possível carregar o registo de acessos.", "Could not load the sign-in log."],
  ["Terminal de administração — escreve help para ver os comandos.", "Admin terminal — type help to see the commands."],
  ["A entrar…", "Signing in…"],
  ["Esse email não parece válido.", "That email does not look valid."],
  ["Sem ligação. Verifica a internet e tenta outra vez.", "No connection. Check the internet and try again."],
  ["Demasiadas tentativas. Espera um pouco e tenta outra vez.", "Too many attempts. Wait a bit and try again."],
  ["O início de sessão falhou. Tenta novamente.", "Sign-in failed. Try again."],
  ["Tenta outra vez daqui a pouco.", "Try again in a little while."],
  ["A ativar…", "Turning on…"],
  ["Inicia sessão primeiro e depois faz o teste.", "Sign in first, then run the test."],
  ["Ainda não há notificações ativas em nenhum dispositivo. Ativa-as no telemóvel e depois faz o teste.", "Notifications are not on for any device yet. Turn them on on your phone, then run the test."],
  ["Espera uns segundos antes de enviar outro teste.", "Wait a few seconds before sending another test."],
  ["A enviar a notificação de teste…", "Sending the test notification…"],
  ["Notificação de teste — C_A Shield", "Test notification — C_A Shield"],
  ["Se estás a ver isto na central de notificações, está tudo a funcionar.", "If you are seeing this in the notification centre, everything works."],
  ["Teste enviado e aceite pelo serviço de notificações. Fecha a app e confirma na central de notificações do telemóvel — é essa a verificação a sério.", "Test sent and accepted by the notification service. Close the app and check your phone's notification centre — that is the real check."],
  ["Nem o relay nem o envio direto entregaram o teste, por isso mostrei uma notificação local. Isto só prova a permissão, não o push com a app fechada. Para verificares a sério, fecha a app e espera um pedido real, ou vê a central de notificações.", "Neither the relay nor direct sending delivered the test, so I showed a local notification. That only proves the permission, not push with the app closed. To check for real, close the app and wait for a real request, or look at the notification centre."],
  ["Não foi possível enviar o teste. Verifica a permissão de notificações e a ligação, e tenta outra vez.", "Could not send the test. Check the notification permission and your connection, and try again."],
  ["Teste enviado para o telemóvel onde as notificações estão ativas e aceite pelo serviço de notificações. Confirma na central de notificações desse telemóvel — é essa a verificação a sério.", "Test sent to the phone where notifications are on, and accepted by the notification service. Check that phone's notification centre — that is the real check."],
  ["Nem o relay nem o envio direto conseguiram entregar o teste ao telemóvel — e não mostrei nenhuma notificação aqui, porque isso não provaria nada. Testa a partir do próprio telemóvel (Shield → «Enviar notificação de teste») ou pede a um amigo que te envie uma mensagem.", "Neither the relay nor direct sending could deliver the test to your phone — and I did not show any notification here, because that would prove nothing. Test from the phone itself (Shield → “Send a test notification”) or ask a friend to send you a message."],
  ["Não foi possível enviar o teste. Verifica a ligação e tenta outra vez.", "Could not send the test. Check your connection and try again."],
  ["As notificações estão ativas noutro dispositivo (o teu telemóvel), não neste. Podes enviar uma notificação de teste para lá com o botão abaixo, sem ativares nada aqui. Não carregues em «Ativar notificações» neste dispositivo a não ser que queiras mesmo mudar as notificações para aqui — isso substituiria as do telemóvel, que deixaria de as receber.", "Notifications are on for another device (your phone), not this one. You can send a test notification there with the button below, without turning anything on here. Do not tap “Turn on notifications” on this device unless you really want to move notifications here — that would replace your phone's, and it would stop receiving them."],
  ["As notificações estão ativas noutro dispositivo (o teu telemóvel). Este navegador não suporta notificações push, por isso não as podes ativar aqui — mas podes enviar uma notificação de teste para o telemóvel com o botão abaixo.", "Notifications are on for another device (your phone). This browser does not support push notifications, so you cannot turn them on here — but you can send a test notification to your phone with the button below."],
  ["As notificações estão ativas noutro dispositivo (o teu telemóvel). Neste iPhone, só as podes ativar com a app instalada no ecrã principal (Partilhar → «Adicionar ao ecrã principal») — e isso substituiria as do outro dispositivo. Para só testares, envia a notificação de teste abaixo: vai para o telemóvel onde estão ativas.", "Notifications are on for another device (your phone). On this iPhone, you can only turn them on with the app installed on the home screen (Share → “Add to Home Screen”) — and that would replace the other device's. To just test, send the test notification below: it goes to the phone where they are on."],
  ["As notificações estão ativas noutro dispositivo (o teu telemóvel) e bloqueadas neste navegador. Podes enviar uma notificação de teste para o telemóvel com o botão abaixo. Só desbloqueies e atives aqui se quiseres mesmo mudar as notificações para este dispositivo — isso substituiria as do telemóvel.", "Notifications are on for another device (your phone) and blocked in this browser. You can send a test notification to your phone with the button below. Only unblock and turn them on here if you really want to move notifications to this device — that would replace your phone's."],
  ["As notificações estão guardadas para este navegador, mas não estão ativas aqui (a permissão não está concedida). Podes enviar a notificação de teste para a subscrição guardada, ou ativar outra vez aqui.", "Notifications are saved for this browser but are not on here (the permission is not granted). You can send the test notification to the saved subscription, or turn them on again here."],
  ["Ativas neste telemóvel. Vais receber pedidos de aprovação, alertas, pedidos de amizade e mensagens na central de notificações, mesmo com a app fechada. Mensagens de amigos tocam diretamente, mesmo com o teu C_A OS desligado (podes desligar o push direto de amigos no Perfil); pedidos de amizade esperam pelo teu OS ou pela app.", "On for this phone. You will receive approval requests, alerts, friend requests and messages in the notification centre, even with the app closed. Friends' messages ring directly, even with your C_A OS off (you can turn direct friend push off in Profile); friend requests wait for your OS or the app."],
  ["Ainda não estão ativas neste telemóvel. Ativa para receberes aprovações, alertas, pedidos de amizade e mensagens na central de notificações, mesmo com a app fechada.", "Not on for this phone yet. Turn them on to receive approvals, alerts, friend requests and messages in the notification centre, even with the app closed."],
  ["Notificações desativadas neste telemóvel. Os pedidos continuam a aparecer aqui no Shield.", "Notifications turned off on this phone. Requests still appear here in Shield."],
  ["As notificações estão bloqueadas para esta app. Ativa-as nas definições do telemóvel ou do navegador e volta aqui.", "Notifications are blocked for this app. Turn them on in your phone or browser settings and come back."],
  ["Este navegador não suporta notificações push. Os pedidos continuam a aparecer aqui no Shield quando abrires a app.", "This browser does not support push notifications. Requests still appear here in Shield when you open the app."],
  ["No iPhone, instala primeiro a app no ecrã principal (Partilhar → «Adicionar ao ecrã principal») e abre-a de lá para ativares as notificações.", "On iPhone, first install the app on the home screen (Share → “Add to Home Screen”) and open it from there to turn on notifications."],
  ["Sem permissão não há notificações. Os pedidos continuam a aparecer aqui no Shield.", "Without permission there are no notifications. Requests still appear here in Shield."],
  ["Não foi possível ativar as notificações. Tenta novamente — se as regras novas do Firebase ainda não foram publicadas, é preciso publicá-las primeiro.", "Could not turn on notifications. Try again — if the new Firebase rules are not published yet, they need publishing first."],
  ["Não foi possível desativar. Tenta novamente.", "Could not turn them off. Try again."],
  ["Limpar a conversa com a PAixel AI neste telemóvel?", "Clear the conversation with PAixel AI on this phone?"],
  ["Sessão Puter iniciada. Envia a mensagem outra vez.", "Puter session started. Send the message again."],
  ["Tenta outra vez, ou usa o chat oficial.", "Try again, or use the official chat."],
  ["Convidar um amigo", "Invite a friend"],
  ["Copiar código", "Copy code"],
  ["Revanche", "Rematch"],
  ["Sair do jogo", "Leave game"],
  ["Jogos criados na app ou no terminal do C_A OS (multiplayer host) à espera de um segundo jogador. Qualquer pessoa com sessão iniciada consegue ver esta lista — os jogos criados na app não guardam emails.", "Games created in the app or in the C_A OS terminal (multiplayer host) waiting for a second player. Any signed-in user can see this list — games created in the app store no emails."],
  ["A tua vez", "Your turn"],
  ["À espera de um adversário… Partilha o código com um amigo (precisa de outra conta).", "Waiting for an opponent… Share the code with a friend (they need a different account)."],
  ["Este jogo é teu: partilha o código com um amigo. É preciso outra conta para entrar — a mesma conta noutro aparelho não conta como adversário.", "This is your game: share the code with a friend. A different account has to join — the same account on another device does not count as an opponent."],
  ["A criar o jogo…", "Creating the game…"],
  ["À espera que o adversário jogue…", "Waiting for your opponent to play…"],
  ["Ganhaste!", "You won!"],
  ["Perdeste.", "You lost."],
  ["Empate!", "Draw!"],
  ["Jogo terminado.", "Game over."],
  ["Código copiado. Partilha-o com um amigo — ou entra no terminal do C_A OS com multiplayer join.", "Code copied. Share it with a friend — or join from the C_A OS terminal with multiplayer join."],
  ["Não foi possível copiar — seleciona o código e copia manualmente.", "Could not copy — select the code and copy it manually."],
  ["Convite enviado por mensagem direta.", "Invite sent by direct message."],
  ["Não foi possível enviar o convite. Copia o código e partilha-o tu.", "Could not send the invite. Copy the code and share it yourself."],
  ["Escolhe um amigo para convidar.", "Choose a friend to invite."],
  ["Sem amigos para convidar. Adiciona amigos pelo @nick no separador Amigos.", "No friends to invite. Add friends by @nick in the Friends tab."],
  ["Esse código não parece válido.", "That code does not look valid."],
  ["Não encontrei nenhum jogo com esse código.", "I found no game with that code."],
  ["Esse jogo já tem dois jogadores.", "That game already has two players."],
  ["Esse jogo já terminou. Cria um novo ou pede uma revanche.", "That game is over. Create a new one or ask for a rematch."],
  ["Não foi possível entrar no jogo. Verifica a ligação e se as regras da Realtime Database já foram publicadas.", "Could not join the game. Check your connection and whether the Realtime Database rules are published."],
  ["Não foi possível criar o jogo. Verifica a ligação e se as regras da Realtime Database já foram publicadas.", "Could not create the game. Check your connection and whether the Realtime Database rules are published."],
  ["Não foi possível jogar. Verifica a ligação e tenta outra vez.", "Could not play. Check your connection and try again."],
  ["Não foi possível sair do jogo. Tenta novamente.", "Could not leave the game. Try again."],
  ["Saíste do jogo.", "You left the game."],
  ["Sem jogos à espera. Cria o primeiro!", "No games waiting. Create the first one!"],
  ["Não foi possível carregar os jogos à espera.", "Could not load the waiting games."],
  ["Entrar neste jogo", "Join this game"],
  ["Abrir jogo", "Open game"],
  ["O teu jogo", "Your game"],
  ["À espera…", "Waiting…"],
  ["Preferências guardadas.", "Preferences saved."],
  ["Não foi possível guardar as preferências. Tenta novamente.", "Could not save the preferences. Try again."],
  ["Parar", "Stop"],
  ["Tu", "You"],
  ["Olá! Sou a PAixel AI. Pergunta-me o que quiseres — sobre o C_A OS, a USC, a Pixlet ou outra coisa.", "Hello! I am PAixel AI. Ask me anything — about C_A OS, USC, Pixlet or something else."],
  ["A Puter pede início de sessão para responderes. Usa o botão «Iniciar sessão na Puter» acima e envia a mensagem outra vez.", "Puter asks you to sign in before it can answer. Use the “Sign in to Puter” button above and send the message again."],
  ["A Puter recusou por limite de utilização da tua conta Puter. Tenta mais tarde.", "Puter refused because of your Puter account's usage limit. Try again later."],
  ["Não foi possível falar com a Puter. Verifica a ligação (o script da Puter pode estar bloqueado) e tenta outra vez.", "Could not talk to Puter. Check your connection (the Puter script may be blocked) and try again."],
  ["A PAixel AI não conseguiu responder agora. Tenta outra vez daqui a pouco.", "PAixel AI could not answer right now. Try again in a little while."],
  ["Não foi possível carregar a Puter. Verifica a ligação e tenta outra vez.", "Could not load Puter. Check your connection and try again."],
  ["Não foi possível iniciar sessão na Puter. Tenta outra vez, ou usa o chat oficial.", "Could not sign in to Puter. Try again, or use the official chat."],
  ["Calculadora", "Calculator"],
  ["Jogos", "Games"],
  ["Tarefas", "Tasks"],
  ["Temporizador", "Timer"],
  ["Conversor", "Converter"],
  ["Conversor de unidades.", "Unit converter."],
  ["Cores", "Colours"],
  ["Sistema", "System"],
  ["Imagens", "Images"],
  ["Visualizador de imagens.", "Image viewer."],
  ["Assistente de chat PAixel AI, aberto no navegador.", "PAixel AI chat assistant, opened in the browser."],
  ["Encontra os pares de cartas iguais.", "Find the matching pairs of cards."],
  ["Ver", "View"],
  // Store catalogue (names/descriptions shown in Apps).
  ["Editor de texto e código do espaço de trabalho C_A. Edita ficheiros, não executa código.", "Text and code editor for the C_A workspace. Edits files, does not run code."],
  ["Calculadora com sintaxe aritmética restrita.", "Calculator with restricted arithmetic syntax."],
  ["Jogos offline incluídos no C_A OS.", "Offline games included in C_A OS."],
  ["Calendário", "Calendar"],
  ["Calendário para veres os teus dias.", "Calendar to see your days."],
  ["Lista de tarefas guardada localmente.", "Task list kept locally."],
  ["Temporizador simples com contagem decrescente.", "Simple countdown timer."],
  ["Cronómetro", "Stopwatch"],
  ["Cronómetro para medires o tempo.", "Stopwatch to measure time."],
  ["Aleatório", "Random"],
  ["Gera números aleatórios.", "Generates random numbers."],
  ["Informações sobre o sistema onde o C_A OS corre.", "Information about the system C_A OS runs on."],
  ["Estatísticas de texto", "Text statistics"],
  ["Conta palavras, caracteres e linhas de um texto.", "Counts words, characters and lines in a text."],
  ["Jogo da memória", "Memory game"],
  ["Palavras-passe", "Passwords"],
  ["Gera palavras-passe fortes e mede a força delas.", "Generates strong passwords and measures their strength."],
  ["Código Morse", "Morse code"],
  ["Traduz texto para código Morse e vice-versa.", "Translates text to Morse code and back."],
  ["Cobra", "Snake"],
  ["O clássico jogo da cobra no ambiente de trabalho.", "The classic snake game on the desktop."],
  ["Paleta de cores para explorares e copiares.", "Colour palette to explore and copy."],
  ["Temporizador Pomodoro para sessões de foco.", "Pomodoro timer for focus sessions."],
  ["agora mesmo", "just now"],
  ["há 1 minuto", "1 minute ago"],
  ["há 1 hora", "1 hour ago"],
  ["há 1 dia", "1 day ago"],
  ["online agora", "online now"],
  ["visto agora mesmo", "seen just now"],
  ["visto há 1 minuto", "seen 1 minute ago"],
  ["visto há 1 hora", "seen 1 hour ago"],
  ["visto há 1 dia", "seen 1 day ago"],
];

const PHRASE_MAP = new Map(APP_PHRASES);

// Shapes with interpolated numbers/names. Order matters: the
// most specific shapes first.
export const APP_PATTERNS = [
  [/^Olá, (.+)!$/, "Hello, $1!"],
  [/^(\d+) pedido\(s\) por responder$/, "$1 request(s) to answer"],
  [/^(\d+) pedido\(s\) à espera da tua decisão\.$/, "$1 request(s) waiting for your decision."],
  [/^(\d+) alerta\(s\) por ver\.$/, "$1 alert(s) to see."],
  [/^(\d+) notificação\(ões\) por ver\.$/, "$1 notification(s) to see."],
  [/^(\d+) pessoa\(s\) na lista pública\.$/, "$1 person(s) in the public list."],
  [/^(\d+) navegador\(es\) registado\(s\)\.$/, "$1 browser(s) registered."],
  [/^(\d+) acesso\(s\) recentes\.$/, "$1 recent sign-in(s)."],
  [/^(\d+) dispositivo\(s\) revogado\(s\): não conseguem iniciar sessão no C_A OS até serem des-revogados\.$/, "$1 revoked device(s): they cannot sign in to C_A OS until un-revoked."],
  [/^(\d+) revogado\(s\)$/, "$1 revoked"],
  [/^(\d+) membros · Sem mensagens ainda$/, "$1 members · No messages yet"],
  [/^Grupo · (\d+) membros$/, "Group · $1 members"],
  [/^(\d+) membros online$/, "$1 members online"],
  [/^1 membro online$/, "1 member online"],
  [/^(.+) e (.+) estão a escrever…$/, "$1 and $2 are typing…"],
  [/^(.+), (.+) e mais (\d+) estão a escrever…$/, "$1, $2 and $3 more are typing…"],
  [/^(.+) está a escrever…$/, "$1 is typing…"],
  [/^(\d+) reação\(ões\) (.+)$/, "$1 reaction(s) $2"],
  [/^Reagir com (.+)$/, "React with $1"],
  [/^Mensagem em (.+) de (.+)$/, "Message in $1 from $2"],
  [/^Mensagem em (.+)$/, "Message in $1"],
  [/^Mensagem de (.+)$/, "Message from $1"],
  [/^Pedido de amizade de (.+)$/, "Friend request from $1"],
  [/^Pedido de amizade — (.+)$/, "Friend request — $1"],
  [/^(.+) enviou-te um pedido de amizade\.$/, "$1 sent you a friend request."],
  [/^Contas ligadas: (.+)\.$/, "Linked accounts: $1."],
  [/^Já adicionada em: (.+)\.$/, "Already added on: $1."],
  [/^Não encontrei ninguém com o @nick @(.+)\.$/, "I found nobody with the @nick @$1."],
  [/^O teu @nick é @(.+) — é assim que as pessoas te encontram\.$/, "Your @nick is @$1 — that is how people find you."],
  [/^Remover (.+) do grupo\?$/, "Remove $1 from the group?"],
  [/^Sair do grupo (.+)\?$/, "Leave the group $1?"],
  [/^Um grupo pode ter no máximo (\d+) membros\.$/, "A group can have at most $1 members."],
  [/^Última atividade: (.+) · Ativado: sim · Versão do SO: (.+)$/, "Last activity: $1 · Activated: yes · OS version: $2"],
  [/^Última atividade: (.+) · Ativado: não · Versão do SO: (.+)$/, "Last activity: $1 · Activated: no · OS version: $2"],
  [/^Navegador · visto pela última vez (.+)$/, "Browser · last seen $1"],
  [/^Nome deste navegador:$/, "Name of this browser:"],
  [/^Remover o dispositivo "(.+)"\?$/, "Remove the device “$1”?"],
  [/^Não foi possível ler os dispositivos: (.+)$/, "Could not read the devices: $1"],
  [/^Não foi possível renomear: (.+)$/, "Could not rename: $1"],
  [/^Não foi possível mudar a revogação: (.+)$/, "Could not change the revocation: $1"],
  [/^Não foi possível remover: (.+)$/, "Could not remove: $1"],
  [/^(.+) quer entrar no site\.$/, "$1 wants to sign in on the site."],
  [/^(.+) quer entrar no C_A OS\.$/, "$1 wants to sign in to C_A OS."],
  [/^há (\d+) minutos$/, "$1 minutes ago"],
  [/^há (\d+) horas$/, "$1 hours ago"],
  [/^há (\d+) dias$/, "$1 days ago"],
  [/^visto há (\d+) minutos$/, "seen $1 minutes ago"],
  [/^visto há (\d+) horas$/, "seen $1 hours ago"],
  [/^visto há (\d+) dias$/, "seen $1 days ago"],
  [/^(.+) · pedido pendente$/, "$1 · request pending"],
  [/^(.+) · pedido enviado$/, "$1 · request sent"],
  [/^ · (\d+) online$/, " · $1 online"],
  [/^ · pedido pendente$/, " · request pending"],
  [/^ · pedido enviado$/, " · request sent"],
  [/^, incluindo a tua$/, ", including yours"],
  [/^Conversa direta · (.+)$/, "Direct chat · $1"],
  [/^O teu jogo · (.+)$/, "Your game · $1"],
  [/^A mensagem tem de ter 1 a (\d+) caracteres\.$/, "The message must have 1 to $1 characters."],
  [/^Grupo · (\d+) membros · (\d+) online$/, "Group · $1 members · $2 online"],
];

export function translateAppText(text, language) {
  if (normalizeAppLanguage(language) === "pt") return text;
  const exact = PHRASE_MAP.get(text);
  if (exact) return exact;
  for (const [pattern, replacement] of APP_PATTERNS) {
    if (pattern.test(text)) return text.replace(pattern, replacement);
  }
  return text;
}

// --- DOM pass -------------------------------------------------
const originalText = new WeakMap();
const originalAttrs = new WeakMap();
const SKIP_SELECTOR =
  ".msg-bubble, .conversation-preview, .profile-card-name, " +
  ".row-name, .thread-title, .conversation-name, " +
  ".app-terminal-log, code, script, style";
let currentLanguage = APP_DEFAULT_LANGUAGE;
let observer = null;
let applying = false;

function translateNode(node) {
  if (node.nodeType === 3) {
    const parent = node.parentElement;
    if (!parent || parent.closest(SKIP_SELECTOR)) return;
    if (!originalText.has(node)) originalText.set(node, node.nodeValue);
    const original = originalText.get(node);
    const trimmed = original.trim();
    if (!trimmed) return;
    const normalized = trimmed.replace(/\s+/g, " ");
    const translated =
      currentLanguage === "pt"
        ? original
        : original.replace(trimmed, translateAppText(normalized, "en"));
    if (node.nodeValue !== translated) node.nodeValue = translated;
    return;
  }
  if (node.nodeType !== 1) return;
  if (node.closest && node.closest(SKIP_SELECTOR)) return;
  for (const attr of ["placeholder", "title", "aria-label"]) {
    if (!node.hasAttribute || !node.hasAttribute(attr)) continue;
    let stored = originalAttrs.get(node);
    if (!stored) {
      stored = {};
      originalAttrs.set(node, stored);
    }
    if (!(attr in stored)) stored[attr] = node.getAttribute(attr);
    const value =
      currentLanguage === "pt"
        ? stored[attr]
        : translateAppText(stored[attr], "en");
    if (node.getAttribute(attr) !== value) node.setAttribute(attr, value);
  }
  for (const child of node.childNodes) translateNode(child);
}

export function applyAppLanguage(language) {
  currentLanguage = normalizeAppLanguage(language);
  if (typeof document === "undefined") return currentLanguage;
  document.documentElement.lang = currentLanguage === "en" ? "en" : "pt-PT";
  applying = true;
  translateNode(document.body);
  const meta = document.querySelector('meta[name="description"]');
  if (meta) {
    if (!originalAttrs.has(meta)) {
      originalAttrs.set(meta, { content: meta.getAttribute("content") });
    }
    const original = originalAttrs.get(meta).content;
    meta.setAttribute(
      "content",
      currentLanguage === "pt" ? original : translateAppText(original, "en")
    );
  }
  applying = false;
  if (!observer && typeof MutationObserver !== "undefined") {
    observer = new MutationObserver((mutations) => {
      if (applying) return;
      applying = true;
      for (const mutation of mutations) {
        if (mutation.type === "characterData") {
          // A fresh Portuguese literal replaced the node text:
          // forget the old original and translate the new one.
          originalText.delete(mutation.target);
          translateNode(mutation.target);
        }
        for (const added of mutation.addedNodes || []) {
          translateNode(added);
        }
      }
      applying = false;
    });
    observer.observe(document.body, {
      childList: true,
      subtree: true,
      characterData: true,
    });
  }
  return currentLanguage;
}

export function appLanguage() {
  return currentLanguage;
}
