"""C_A OS error references and the interactive wiki index.

The bundled pages below are the offline fallback for the shared wiki:
the same content lives in site/wiki.json, which the OS can fetch from
the site (see wiki_sync.py). The site and the OS show the same pages;
when the fetch works, the fetched pages replace these bundled ones.
The JSON in site/wiki.json is generated from bundled_wiki_payload()
below, so the two never drift apart.
"""

from dataclasses import dataclass
from typing import Dict, List, Optional

# Date the shared wiki was seeded (site/wiki.json and this fallback).
WIKI_SEED_DATE = "2026-12-23"

ERROR_FIRESTORE_PERMISSION_DENIED = "CAO26x00002"
ERROR_FIREBASE_CONFIG = "CAO26x00007"
ERROR_WIKI_PAGE_NOT_FOUND = "CAO26x00008"

GUIDE_PAGES = {
    "inicio": (
        "Primeiros passos",
        "Inicia sessão com Firebase ou escolhe o modo offline quando a configuração "
        "Firebase não estiver disponível. Escreve help para consultar os comandos. "
        "Depois do início de sessão, o ambiente de trabalho abre automaticamente "
        "e off fecha C_A OS.",
    ),
    "instalar": (
        "Instalar o C_A OS",
        "Descarrega só a pasta do sistema com o git: "
        "git clone --depth 1 --filter=blob:none --sparse "
        "https://github.com/JeronymusAnonymus/caoatrevido_os.git, entra com "
        "cd caoatrevido_os e corre git sparse-checkout set cao_atrevido_os. "
        "Se ainda não tens o git, instala-o primeiro (no Windows, com "
        "winget install --id Git.Git). O download traz só a pasta do "
        "sistema — o código do site não vem incluído. Depois entra na pasta "
        "do sistema com cd cao_atrevido_os. No Windows, corre o "
        "RUN_THIS_FIRST.bat: verifica o Python 3.9 ou superior, o pip e o "
        "Tkinter, atualiza o pip e instala o Pillow e o cryptography. "
        "Noutros sistemas, instala as dependências com "
        "python -m pip install -r requirements.txt. Depois arranca com "
        "python main.py, ou python main.py --terminal para o modo de terminal. "
        "No Windows 64 bits há também um instalador .exe "
        "(C_A-OS-Setup-0.1.exe, na página Descarregar do site): traz tudo "
        "incluído, instala só para o teu utilizador sem permissões de "
        "administrador e cria atalhos — não precisas de Python, pip nem git. "
        "Está assinado pela C_A Studios (certificado self-signed), por isso o "
        "SmartScreen pode avisar na primeira execução: Mais informações, "
        "Executar mesmo assim. Ainda não foi testado num Windows real; se "
        "alguma coisa correr mal, usa a instalação manual. Desinstalar "
        "mantém os dados locais.",
    ),
    "terminal": (
        "Terminal e comandos",
        "Usa help [comando] para ver a sintaxe, history [1-100] para consultar "
        "comandos anteriores e clear (ou cls) para limpar o ecrã. browse aceita "
        "apenas endereços http:// e https://. winaccess executa comandos Windows "
        "com as permissões do utilizador atual e fica bloqueado no modo de segurança.",
    ),
    "modo-seguro": (
        "Modo de segurança",
        "Ativa com osaccess safety-mode. Este modo bloqueia comandos operacionais, "
        "incluindo execução de comandos, ficheiros, browser, jogos, sincronização, "
        "consultas de rede e atualizações. help, wiki, SOS, logout, off e osaccess "
        "continuam disponíveis. Usa osaccess para confirmar o estado e "
        "osaccess normal para desativar.",
    ),
    "pixlet-go": (
        "Browser Pixlet-Go",
        "O Pixlet-Go é o browser criado em Python pelo Miguel (não é um site). "
        "É instalado separadamente em data/apps/pixlet_go, com um "
        "ambiente Python isolado. O primeiro uso pode descarregar dependências "
        "grandes. Usa pixlet-go para abrir, pixlet-go update para atualizar apenas "
        "o browser, ou update_check para atualizar C_A OS e o Pixlet-Go. As "
        "atualizações da OS aparecem no Centro de notificações do desktop. Ao "
        "confirmar, o gestor separado aguarda o fecho da sessão e das apps C_A OS "
        "controladas, atualiza os ficheiros e inicia novamente o terminal com um "
        "resumo do processo. O browser continua a ser atualizado ao abri-lo ou "
        "com pixlet-go update. O código é obtido da branch "
        "main pública do MCAI14/Pixlet-Go e validado pelos hashes Git do GitHub.",
    ),
    "sincronizacao": (
        "Backups e sincronização",
        "implode false cria um backup local. implode true envia o snapshot para "
        "Firestore. cloud.refresh restaura o snapshot remoto. A sincronização "
        "requer uma sessão Firebase e as regras Firestore configuradas; no modo "
        "offline, só os recursos locais funcionam.",
    ),
    "terminal-admin": (
        "Terminal de admin",
        "O terminal de administração é só para o Miguel, o admin do C_A OS: "
        "a conta é reconhecida pelo UID Firebase, não pelo email. No OS, "
        "escreve admin para ver o estado (conta, dispositivo e premium), "
        "admin help para os comandos, admin premium grant <uid> "
        "<starter|premium|plus> para atribuir premium, admin premium revoke "
        "<uid> para remover e admin premium show <uid> para consultar; "
        "admin reports lista os reports da wiki, os mais recentes primeiro. "
        "admin accesslog <uid> lista os inícios de sessão de uma conta, e "
        "accesslog lista os inícios de sessão falhados neste computador. "
        "admin warnings lista os avisos de hack, e admin punish <uid> "
        "<warn|suspend|ban> <motivo>, admin unpunish <uid> e "
        "admin punishments [uid] gerem e listam as punições — vê a página "
        "«Avisos de hack e punições» para o que cada nível faz. "
        "Para entrares direto no terminal de admin no PC, corre "
        "python main.py --admin: abre o terminal sem janela, pedes o "
        "início de sessão com a tua conta e só o UID do admin entra — "
        "qualquer outra conta é desligada logo e recusada com a "
        "mensagem «Esta entrada é só para o administrador do C_A OS.». "
        "A ordem à entrada é: dispositivo revogado recusa primeiro, "
        "depois uma suspensão ou banimento, e só depois a verificação "
        "do UID — uma conta de admin suspensa também é recusada. O "
        "modo de segurança continua a bloquear os comandos de admin: "
        "se o ligares durante a sessão, os comandos de admin ficam "
        "bloqueados até o desligares com osaccess normal. "
        "No site, o terminal remoto está na página Terminal admin e usa a "
        "mesma linguagem de comandos com a sessão iniciada como admin. "
        "Na app do C_A OS também há um separador Terminal, só para o "
        "admin: aparece apenas com a sessão do admin iniciada (os outros "
        "utilizadores nunca o veem) e corre exatamente os mesmos "
        "comandos do terminal remoto do site — premium, reports, "
        "warnings, accesslog, punish/unpunish/punishments, com @nick "
        "onde um UID é aceite. Esconder o separador é só apresentação: "
        "quem impõe é a verificação do UID em cada comando e as regras "
        "Firestore/RTDB. Os "
        "comandos de admin nunca correm comandos do sistema nem avaliam "
        "texto como código, e ficam bloqueados no modo de segurança. A "
        "aplicação do premium continua imposta pelas regras Firestore, "
        "e a leitura dos reports e dos avisos de hack continua imposta "
        "pelas regras da Realtime Database — o terminal não contorna "
        "nada.",
    ),
    "revogacao-imediata": (
        "Revogação imediata",
        "Quando um dispositivo é revogado no site C_A Shield, a revogação "
        "já não espera pelo próximo início de sessão: o SO volta a verificar "
        "o registo do seu dispositivo a cada 5 minutos e em cada "
        "sincronização na nuvem, e se o servidor disser que o dispositivo "
        "está revogado, a sessão termina logo e volta ao ecrã de início de "
        "sessão. Se o servidor não puder ser contactado, a sessão continua "
        "— só uma revogação explícita do servidor termina a sessão. "
        "Limite honesto: a credencial Firebase em si continua válida até "
        "expirar; o que termina é a sessão do SO, que se desliga sozinha. "
        "Alertas de tentativa: se um dispositivo revogado tentar entrar, "
        "ou se uma sessão a correr for terminada por uma revogação, o SO "
        "regista um alerta na tua área (users/{uid}/securityAlerts: o "
        "tipo de alerta, o dispositivo e a hora — nunca um endereço IP "
        "nem nenhuma credencial) e, com as notificações ativas na app, "
        "envia-te uma notificação para a central de notificações do "
        "telemóvel. Os alertas veem-se e dispensam-se no separador "
        "Shield da app e do site; só tu os vês, nem o admin. A recusa "
        "não muda: o dispositivo revogado continua sem entrar, e o "
        "alerta é só um aviso — se o SO estiver sem ligação, o alerta "
        "pode não chegar.",
    ),
    "registo-acessos": (
        "Registo de acessos",
        "Cada início de sessão com sucesso no C_A OS fica registado no "
        "Firestore, na tua área (users/{uid}/accessLog): quando foi, de que "
        "dispositivo e com que método — nunca a palavra-passe nem nenhuma "
        "credencial. Vês o teu registo no separador Conta do site, os mais "
        "recentes primeiro, e o admin vê o de qualquer conta com "
        "admin accesslog <uid>, no OS ou no terminal remoto do site. As "
        "tentativas falhadas não vão para a nuvem (ainda não há sessão): "
        "ficam num registo local neste computador, com o email tentado e o "
        "motivo (palavra-passe errada, bloqueio ou falha de ligação), e só "
        "o admin as vê, com o comando accesslog. As regras Firestore "
        "impõem quem pode ler e escrever cada registo — publica-as no "
        "Console do Firebase para isto valer.",
    ),
    "bloqueio-automatico": (
        "Bloqueio automático",
        "Depois de 15 minutos sem escreveres nada no terminal, a sessão "
        "bloqueia-se sozinha e pede a palavra-passe local para continuar "
        "— a palavra-passe do utilizador local deste computador, nunca a "
        "do Firebase. Escreve lock para bloquear logo, e lock timeout "
        "<minutos> para mudar o tempo (0 a 480 minutos; 0 desativa o "
        "bloqueio). O temporizador não corre enquanto uma operação que "
        "começaste está a correr — uma instalação, uma atualização ou "
        "uma sincronização nunca é interrompida pelo bloqueio — e o "
        "relógio recomeça sempre que um comando termina. No ambiente "
        "de trabalho aparece um ecrã de bloqueio por cima de tudo; no "
        "modo de terminal o pedido aparece no próprio terminal. O "
        "bloqueio não termina a sessão Firebase nem desliga nada: só "
        "pede a palavra-passe local para continuar. Exceção: no modo "
        "de entrada «só aprovação», um dispositivo do OS de confiança "
        "pode desbloquear por aprovação noutra sessão autenticada; "
        "recusar, expirar ou cancelar não desbloqueia, e a "
        "palavra-passe local continua como recuperação. A app também "
        "bloqueia após 15 minutos de inatividade nesse modo e pede "
        "aprovação a outra sessão, com a palavra-passe como "
        "recuperação através de um novo início de sessão.",
    ),
    "aprovacao-inicio-sessao": (
        "Aprovação de início de sessão",
        "Há três modos de entrada: palavra-passe; palavra-passe + "
        "aprovação; e só aprovação em dispositivos de confiança. "
        "O modo escolhe-se no Shield da app ou no Centro de "
        "notificações do separador Conta do site — só tu mudas a "
        "tua definição, nem o admin a pode mudar por ti. A "
        "aprovação não usa "
        "códigos nem aplicações de autenticação. Limite honesto: a "
        "aprovação sozinha não cria uma sessão Firebase nova — isso "
        "exigiria um servidor de confiança a guardar credenciais de "
        "administrador, que não temos nem devemos pôr num worker "
        "público. Por isso, em «só aprovação», um dispositivo novo "
        "ou ainda não confiável prova a palavra-passe uma vez e "
        "precisa de aprovação para passar a de confiança; depois, "
        "dispositivos de confiança retomam a sessão e desbloqueiam "
        "por aprovação, sem voltar a pedir a palavra-passe. Revogar "
        "um dispositivo retira-lhe a confiança de imediato. A "
        "palavra-passe continua a existir como recuperação: "
        "desligá-la deixaria a conta sem saída se perdesses o "
        "telemóvel ou todas as sessões aprovadoras. Quando a "
        "aprovação é pedida, o OS espera até 5 minutos; aprova ou "
        "recusa no "
        "Centro de notificações ou no Shield da app, onde vês a "
        "origem (C_A OS, site ou desbloqueio de sessão), o nome do "
        "dispositivo e a hora do "
        "pedido. Se recusares, ou se o pedido expirar, o "
        "início de sessão é recusado e a sessão termina logo. "
        "Aprovação no site e dispositivos web: cada navegador onde "
        "entras fica registado como dispositivo web "
        "(users/{uid}/webDevices, com nome editável) e aparece no "
        "separador Dispositivos do site e no Shield da app, ao lado "
        "dos dispositivos do OS. Com a aprovação ligada, um navegador "
        "ainda não confiável espera no ecrã de aprovação até "
        "aprovares na app ou noutra sessão já aprovada; ao aprovar, "
        "esse navegador passa a de confiança e não espera outra vez; "
        "aprovar um dispositivo do OS também o marca de confiança. "
        "Um navegador revogado é recusado logo ao entrar. Um "
        "navegador novo gera sempre um aviso de entrada (alerta no "
        "Shield e, com notificações ativas, aviso no telemóvel), "
        "mesmo com a aprovação desligada — uma entrada num sítio "
        "novo nunca é silenciosa. Não usamos endereços IP: um IP "
        "muda com a rede, é partilhado por casas e operadoras e não "
        "identifica um navegador, por isso a revogação é por "
        "dispositivo web, nunca por IP, e nenhum IP fica guardado. "
        "Limite honesto da barreira no site: é uma barreira na "
        "interface — a sessão Firebase existe, mas a conta fica "
        "bloqueada até aprovares, e as regras Firestore continuam "
        "só do dono da conta. Se "
        "perderes o acesso à tua sessão no site e não conseguires "
        "aprovar, aprova na app, desliga a aprovação a partir de "
        "outra sessão com início de sessão ou da app, ou apaga o "
        "documento users/{uid}/settings/security no Console do "
        "Firebase. "
        "Limite honesto: a aprovação precisa do site ao alcance — "
        "sem ligação ao site, o pedido expira e o início de sessão "
        "falha; e se as regras Firestore ainda não foram publicadas, "
        "o OS não consegue ler a definição e entra sem aprovação. "
        "Notificações no telemóvel: na app do C_A OS, no separador "
        "Shield, podes ativar as notificações de aprovação de login. "
        "Quando um pedido chegar, recebes uma notificação na central "
        "de notificações do telemóvel, mesmo com a app fechada; tocar "
        "nela abre o Shield na app, onde aprovas ou recusas (a "
        "notificação em si nunca aprova nada). Não há nenhum servidor "
        "de notificações pago: a app gera um par de chaves próprio da "
        "tua conta, guarda a subscrição na tua área do Firestore "
        "(users/{uid}/settings/push) e o próprio C_A OS "
        "envia a notificação quando cria o pedido. No iPhone, isto só "
        "funciona com a app instalada no ecrã principal (iOS 16.4 ou "
        "mais recente); no Android, com a app instalada. As mesmas "
        "notificações servem para mensagens de amigos: quem envia "
        "deixa uma entrada na tua caixa "
        "(users/{uid}/notifications) e, com o push direto de "
        "amigos ligado (Perfil, ligado por predefinição), toca "
        "no telemóvel na hora, mesmo com o teu C_A OS desligado. "
        "Para isso, amigos aceites podem ler o teu cartão de "
        "push (settings/push) e o envio passa por um relay "
        "gratuito no Puter: o navegador sozinho é recusado pelo "
        "serviço de notificações (CORS), por isso o relay faz "
        "esse envio no servidor. Quem envia apresenta o seu "
        "credencial de sessão Firebase e as regras decidem "
        "antes — dono, ou amigo aceite com o push direto "
        "ligado; se as regras recusarem, o relay não envia "
        "nada. A chave privada só existe na memória desse "
        "pedido no relay, nunca é guardada nem registada. Se "
        "o relay falhar, tenta-se o envio direto do navegador "
        "e, em último caso, o aviso espera na caixa pelo teu "
        "OS. Em teoria, um amigo poderia "
        "enviar-te notificações falsas; remover a amizade corta "
        "o acesso de imediato, e uma notificação falsa de "
        "aprovação não aprova nada, porque aprovar é aqui na "
        "app, num pedido real. Desligado o push direto, quem "
        "envia o aviso é o teu C_A OS a correr. Pedidos de "
        "amizade nunca tocam diretamente (ainda não são amigos): "
        "esperam pelo teu OS ou pela app. Sem "
        "notificações ativas, os pedidos continuam a aparecer no "
        "Shield da app e no Centro de notificações do site. "
        "Queres verificar se está tudo a funcionar? Com as "
        "notificações ativas, o cartão no Shield tem um botão "
        "«Enviar notificação de teste»: envia uma notificação "
        "a sério para o teu telemóvel. Fecha a app e confirma "
        "na central de notificações — é essa a verificação. "
        "O teste tenta primeiro o relay e depois o envio "
        "direto; se nenhum entregar e o teste for no próprio "
        "telemóvel, a app mostra uma notificação local e "
        "diz-te que isso só prova a permissão, não o aviso "
        "com a app fechada.",
    ),
    "avisos-punicoes": (
        "Avisos de hack e punições",
        "Se a tua conta foi atacada, ou se viste uma conta a comportar-se "
        "mal, envia um aviso de hack no separador C_A Shield do site: "
        "escreve o que aconteceu (10 a 1000 caracteres) e, se souberes, "
        "o UID da conta de que se trata — vazio significa a tua conta. "
        "O aviso fica guardado na Realtime Database e só o admin o vê, "
        "na secção de admin da página Conta ou com admin warnings no "
        "terminal. "
        "O admin pode punir uma conta com admin punish <uid> "
        "<warn|suspend|ban> <motivo>, e o motivo (3 a 500 caracteres) "
        "é sempre mostrado à conta punida — uma punição nunca é secreta "
        "para quem a recebe. Há três níveis: warn é só um aviso formal "
        "que vês ao entrar e na página Conta, sem bloquear nada; suspend "
        "impede o início de sessão no C_A OS até o admin levantar a "
        "punição, mostrando o motivo; ban é uma suspensão mais a "
        "revogação de todos os dispositivos da conta e a remoção do "
        "premium. As punições não expiram: só o admin as levanta, com "
        "admin unpunish <uid>. Uma suspensão aplicada no meio de uma "
        "sessão termina-a no próximo controlo (a cada 5 minutos ou em "
        "cada sincronização). Se achas que a punição foi um engano, envia "
        "um aviso de hack — é o canal para falar com o admin — e o "
        "admin levanta-a. Limite honesto: o site mostra o aviso de "
        "suspensão, mas não consegue bloquear o início de sessão no "
        "site em si — o que bloqueia a entrada é o SO; e se as regras "
        "Firestore ainda não foram publicadas, o SO não consegue ler "
        "a punição e a entrada não é bloqueada.",
    ),
    "fake-os": (
        "Fake OS — ecrã principal na app (só admin)",
        "Na app, a sessão do administrador tem um botão OS na barra "
        "de navegação que abre um ecrã principal fingido por cima da "
        "app: papel de parede, barra de estado com relógio e bateria, "
        "ícones, widgets (relógio, notificações por ver, amigos "
        "online), dock, gaveta de apps e janelas arrastáveis com "
        "minimizar, maximizar e fechar. As janelas controlam coisas "
        "reais: Terminal e Relatórios usam os comandos de "
        "administração, Utilizadores atribui e retira premium, pune e "
        "levanta punições e vê registos de acessos pelo @nick, "
        "Shield mostra modo de entrada e dispositivos e envia a "
        "notificação de teste, Mensagens e Amigos mostram dados ao "
        "vivo, Estatísticas lê o GitHub, e Definições muda tema, "
        "idioma e push direto de amigos. Premir e segurar no "
        "ambiente de trabalho muda o papel de parede e os widgets. "
        "O botão de bloquear mostra um ecrã de bloqueio apenas "
        "visual — a sessão continua iniciada, não é segurança. Só o "
        "admin vê o botão; esconder é apresentação e quem impõe "
        "continuam a ser as regras do Firebase.",
    ),
    "multijogador": (
        "Multijogador — jogo do galo",
        "Joga ao galo com um amigo, na app ou no terminal — são as "
        "mesmas sessões: um jogo criado na app entra-se pelo terminal "
        "e um jogo do terminal entra-se pela app. Na app, abre Jogo "
        "do galo (Ações rápidas no Início, ou o cartão em Apps): "
        "Criar jogo dá-te um código para partilhar (copiar, ou "
        "convidar um amigo por mensagem direta), Entrar com código "
        "junta-te a um jogo, e Jogos à espera lista as sessões à "
        "espera de um segundo jogador. O tabuleiro atualiza ao vivo, "
        "vês o nome, o @nick e a foto do adversário, e no fim podes "
        "pedir Revanche — que cria um jogo novo com um código novo, "
        "porque uma sessão terminada não recomeça — ou Sair do jogo. "
        "Os jogos criados na app não guardam emails; qualquer pessoa "
        "com sessão iniciada consegue ver a lista de jogos à espera. "
        "No terminal, escreve multiplayer host para criar uma sessão e "
        "vê o código; partilha o código com o amigo, que entra com "
        "multiplayer join <código>. O anfitrião joga com X e começa; "
        "o convidado joga com O. Vê o tabuleiro com multiplayer "
        "board <código> e joga com multiplayer play <código> <1-9>, "
        "onde 1 a 9 são as casas, da esquerda para a direita e de "
        "cima para baixo. multiplayer open lista as sessões à espera "
        "de adversário, e multiplayer leave <código> sai da sessão. "
        "O jogo usa a Realtime Database do Firebase — uma base de "
        "dados diferente do Firestore — para guardar o tabuleiro e "
        "as jogadas. O código é o convite: quem souber o código "
        "pode entrar na sessão, por isso partilha-o só com quem "
        "queres jogar. Limite honesto: a base de dados tem de estar "
        "ativa no Console do Firebase, com o endereço (databaseURL) "
        "em firebase_config.json e as regras de "
        "site/realtime-database.rules.json publicadas — sem isso, "
        "o multijogador diz que a base de dados não está configurada "
        "e nada bloqueia; e o terminal não atualiza o tabuleiro "
        "sozinho: cada jogador vê a jogada do outro quando corre "
        "multiplayer board ou joga.",
    ),
    "amigos": (
        "Amigos — pedidos e lista",
        "Os amigos do C_A OS são pedidos pelo @nick: o @nick é dado "
        "pelo site (vês o teu na secção Perfil da página Conta, na "
        "app ou com perfil no terminal) e é assim que as pessoas te "
        "encontram — já não precisas do UID. No site, no separador "
        "Conta, escreve o @nick do amigo (ex.: @maria) e carrega em "
        "«Enviar pedido de amizade»; no terminal, escreve "
        "friends add @maria. A outra pessoa vê o pedido — no site, "
        "na mesma secção, com Aceitar e Recusar, ou no terminal com "
        "friends requests e friends accept @nick ou "
        "friends decline @nick. Só depois de aceitar é que os dois "
        "aparecem um ao outro: friends mostra a tua lista (com o "
        "@nick de cada amigo), e friends remove @nick apaga a "
        "amizade. Um UID Firebase continua a funcionar em vez do "
        "@nick, mas ninguém precisa de o partilhar. Os amigos podem "
        "conversar no terminal (chat) e jogar juntos em multijogador. "
        "A amizade vive no Firestore, na coleção friendships, num "
        "só documento partilhado pelos dois (userA_userB): o pedido "
        "é pending até ser aceite e depois fica accepted; só os dois "
        "utilizadores do registo o leem ou escrevem — nem o admin "
        "lê as tuas amizades. O @nick vive no registo nicks do "
        "Firestore: cada @nick é único, só o dono o pode libertar, "
        "e ninguém pode ficar com o @nick de outra pessoa. "
        "Notificações: quando alguém te envia um pedido de "
        "amizade, fica uma entrada na tua caixa de notificações "
        "(users/{uid}/notifications) e és avisado na app (banner, "
        "selo em Amigos e lista no Shield), no Centro de "
        "notificações do site e — com as notificações ativas na "
        "app — na central de notificações do telemóvel. Quem "
        "envia esse aviso é o teu C_A OS a correr: um pedido de "
        "amizade nunca toca diretamente, porque quem o envia "
        "ainda não é teu amigo e não pode ler o teu cartão de "
        "push. Com o OS desligado e a app fechada, o pedido fica "
        "à espera na caixa e aparece quando abrires a app ou o "
        "OS. Já as mensagens de amigos aceites tocam na hora, "
        "mesmo com o OS desligado, com o push direto de amigos "
        "ligado no Perfil (predefinido). "
        "Presença online: com sessão iniciada na app, no site ou "
        "no C_A OS, os teus amigos veem um ponto verde e «online "
        "agora» — ou «visto há 2 horas» — na lista de amigos, "
        "nas conversas e nos grupos; no terminal, friends mostra "
        "o mesmo em texto, com o nome Minecraft de cada amigo. "
        "A presença vive em presence/{uid} na Realtime Database "
        "(só o dono escreve; um registo por conta, partilhado "
        "pela app, site e OS — a última superfície a escrever é "
        "a que conta). Limite honesto de privacidade: qualquer "
        "utilizador com sessão iniciada que saiba o teu UID "
        "consegue ler a tua presença — mostrá-la só a amigos é a "
        "app e o site a filtrar, não uma garantia das regras. "
        "No Perfil da app e do site podes desligar «Mostrar "
        "quando estou online» nesse telemóvel ou navegador: "
        "deixas de publicar e o registo é apagado. "
        "Foto de perfil: no Perfil (app, site ou perfil "
        "minecraft <nome> no terminal) escreves o teu nome "
        "Minecraft e a foto passa a ser a cabeça dessa skin na "
        "lista de amigos, nas conversas, nos grupos e no cartão "
        "do Início; sem nome, fica a inicial colorida. Escrever "
        "um nome não prova que a conta Minecraft é tua. "
        "Descobrir pessoas: no separador Amigos da app há uma "
        "lista pública de quem ligou «Aparecer na lista "
        "pública» no Perfil — nome, @nick, nível e foto, com "
        "procura e botão para pedir amizade. É opcional e está "
        "desligado por predefinição; desligar remove-te da "
        "lista de imediato, e nunca apareces na tua própria "
        "lista. Limite "
        "honesto: as regras Firestore precisam de estar publicadas "
        "no Console do Firebase — até lá, os pedidos são recusados "
        "com erro de permissões e nada bloqueia.",
    ),
    "conversas": (
        "Conversas na app e no terminal",
        "Conversa com os teus amigos na app do C_A OS "
        "(separador Mensagens) ou no terminal — as conversas "
        "diretas e o canal geral são os mesmos nos dois, "
        "guardados na Realtime Database do Firebase, não no "
        "Firestore. Na app vês a lista de conversas (o canal "
        "geral e a PAixel AI fixos no topo, depois grupos e "
        "conversas diretas por atividade), com a última "
        "mensagem, selo de não lidas e atualização ao vivo; "
        "abrir uma conversa mostra as últimas 50 mensagens e "
        "limpa a notificação dessa conversa. No terminal, "
        "chat geral mostra as últimas 20 mensagens do canal "
        "geral, e chat geral <mensagem> escreve lá; chat "
        "@nick mostra a conversa direta com esse amigo, e "
        "chat @nick <mensagem> envia-lhe uma mensagem. As "
        "mensagens diretas são só para amigos: sem uma "
        "amizade aceite não há conversa — envia primeiro um "
        "pedido com friends add @nick. "
        "Grupos (só na app, por agora): em Mensagens, toca "
        "em «Novo grupo», dá um nome de 1 a 40 caracteres e "
        "escolhe amigos aceites — no máximo 20 membros no "
        "total, incluindo quem cria (limite da app: as regras "
        "da base de dados não conseguem contar membros). Só "
        "quem criou o grupo "
        "pode renomeá-lo, adicionar amigos e remover "
        "membros; qualquer outro membro pode sair quando "
        "quiser, e quem criou não sai (não há transferência "
        "nem apagar o grupo). Só os membros veem o grupo e "
        "as suas mensagens, e cada mensagem de grupo deixa "
        "uma notificação na caixa dos outros membros com o "
        "nome do grupo e os primeiros 80 caracteres. "
        "Reações e escrita (só na app): prime e segura uma "
        "mensagem — ou toca no botão ☺ — para reagires com "
        "❤️, 😂, 👍, 😮, 😢 ou 🙏; tocar outra vez na mesma "
        "reação retira-a, e as contagens aparecem por baixo "
        "da mensagem. Enquanto alguém escreve numa conversa "
        "direta, grupo ou canal geral, a app mostra «nome "
        "está a escrever…» durante alguns segundos. As "
        "reações e o indicador de escrita vivem ao lado das "
        "mensagens, não dentro delas, por isso o terminal "
        "continua a ler as mesmas conversas sem alterações "
        "(não mostra reações nem quem está a escrever, e os "
        "grupos ainda não aparecem no terminal). "
        "Cada mensagem tem 1 a 500 caracteres e guarda só "
        "quem a escreveu, o texto e a hora — nenhum email "
        "fica guardado na base de dados; o nome que vês vem "
        "do perfil (@nick, nome e distintivo quando existem). "
        "Notificações: quando um amigo te envia uma mensagem "
        "direta ou de grupo, fica uma entrada na tua caixa "
        "de notificações (users/{uid}/notifications) com os "
        "primeiros 80 caracteres, e és avisado na app "
        "(banner, selo em Mensagens e lista no Shield), no "
        "Centro de notificações do site e — com as "
        "notificações ativas na app — na central de "
        "notificações do telemóvel. Essa pré-visualização "
        "fica guardada só na tua caixa, que só tu lês; "
        "mensagens novas do mesmo amigo ou grupo substituem "
        "a entrada anterior em vez de empilharem. Com o push "
        "direto de amigos ligado (Perfil, ligado por "
        "predefinição), quem envia a mensagem toca no teu "
        "telemóvel na hora, mesmo com o teu C_A OS desligado: "
        "amigos aceites podem ler o teu cartão de push "
        "(settings/push) só para isso, e o envio passa por um "
        "relay gratuito no Puter (o navegador sozinho é "
        "recusado pelo serviço de notificações); a chave só "
        "existe na memória do pedido no relay e nunca é "
        "guardada. O compromisso honesto: "
        "em teoria, um amigo poderia enviar-te notificações "
        "falsas — remover a amizade corta o acesso de imediato, "
        "e uma notificação falsa de aprovação não aprova nada. "
        "Com o push direto desligado, quem envia o aviso é o "
        "teu C_A OS a correr; com o OS desligado e a app "
        "fechada, a notificação fica à espera e aparece quando "
        "abrires a app ou o OS. O canal geral não notifica. "
        "Na lista de conversas da app há ainda a PAixel AI "
        "fixa a seguir ao canal geral: é uma conversa a sério "
        "dentro da app, com respostas geradas pela Puter "
        "(puter.ai.chat) — um serviço de terceiros. As "
        "mensagens dessa conversa são enviadas para a Puter, "
        "que pode pedir início de sessão na conta Puter de "
        "quem usa (modelo user-pays: cada pessoa cobre a sua "
        "utilização; não há chaves nem servidor nosso). O "
        "histórico da PAixel fica guardado só no telemóvel, "
        "por conta, e pode ser limpo na própria conversa; "
        "nada dela é escrito no Firebase. A PAixel é uma IA, "
        "não uma pessoa, e pode enganar-se — não partilhes "
        "palavras-passe nem dados sensíveis com ela. O botão "
        "«Abrir chat oficial» continua a abrir o chat da "
        "PAixel no site da Pixlet. "
        "Na app as mensagens novas aparecem sozinhas; o "
        "terminal não atualiza sozinho: corre chat outra vez "
        "para veres as mensagens novas. Não há editar nem "
        "apagar mensagens, nem anexos — nem na app nem no "
        "terminal. Limite honesto: a base de dados tem de "
        "estar ativa no Console do Firebase, com o endereço "
        "(databaseURL) em firebase_config.json e as regras "
        "de site/realtime-database.rules.json e "
        "site/firestore.rules republicadas — sem as regras "
        "novas, grupos, reações, escrita e notificações de "
        "grupo são recusados, mas as conversas diretas e o "
        "canal geral continuam a funcionar. Nas conversas "
        "diretas vês ainda a foto do amigo (cabeça da skin "
        "Minecraft ou inicial colorida) e a presença dele — "
        "ponto verde e «online agora» ou «visto há…»; nos "
        "grupos, quantos membros estão online e a presença de "
        "cada membro na lista do grupo. A privacidade da "
        "presença e como desligá-la estão na página Amigos.",
    ),
    "aplicacoes": (
        "Aplicações da Loja — instalar e já adicionada",
        "As 89 aplicações da Loja instalam-se dentro do C_A OS "
        "com appstore install <id>, ou a partir do site, na "
        "página Aplicações, com o botão «Instalar no meu C_A OS». "
        "A instalação remota põe um pedido na tua conta e a "
        "aplicação aparece no C_A OS quando ele arrancar ou "
        "sincronizar. Quando uma aplicação já está instalada, o "
        "cartão dela diz «Já adicionada» e em que dispositivos — "
        "o C_A OS regista cada instalação na tua conta, uma por "
        "aplicação e por dispositivo. Se tens mais do que um "
        "dispositivo, podes escolher em qual instalar (ou "
        "«Qualquer dispositivo», e o primeiro a sincronizar "
        "instala-a); se já estiver em todos os teus dispositivos, "
        "não há botão de instalação. Com um só dispositivo, o "
        "botão instala nele como antes. Para desinstalar, escreve "
        "appstore uninstall <id> no terminal — o registo dessa "
        "aplicação nesse dispositivo é apagado e o site volta a "
        "mostrar o botão. Limite honesto: os registos de "
        "instalação e a escolha de dispositivo precisam das "
        "regras Firestore publicadas no Console do Firebase — "
        "até lá, o site mostra sempre o botão de instalação como "
        "antes e nunca bloqueia; e um pedido dirigido a um "
        "dispositivo fica à espera até esse dispositivo "
        "sincronizar.",
    ),
    "idioma": (
        "Idioma e tema por conta",
        "Muda o idioma da tua conta entre português e inglês: na app, "
        "no Perfil (Idioma); no site, "
        "no separador Conta, junto ao Centro de notificações; no terminal, "
        "com language (mostra o atual) ou language pt / language en; no "
        "ambiente de trabalho, em Definições, na opção Idioma. O idioma é "
        "português quando nunca mudaste nada, e segue a tua conta — mudas "
        "num sítio e os outros seguem: o SO lê a definição em cada início "
        "de sessão e em cada sincronização na nuvem, e o comando language "
        "lê-a de novo sem precisares de sair. A definição vive em "
        "users/{uid}/settings/preferences e só tu a lês e escreves. Se o "
        "SO ou o site não a conseguirem ler — sem ligação, ou as regras "
        "Firestore ainda não foram publicadas — continuam em português e "
        "nada bloqueia. As perguntas do início de sessão, antes de "
        "entrares, continuam em português, porque a conta ainda não é "
        "conhecida nessa altura; depois de entrares, tudo o que está "
        "traduzido muda para o teu idioma. O que está traduzido: a "
        "app inteira (separadores, ecrãs, avisos, erros, datas e a "
        "PAixel AI, que responde no teu idioma), a navegação e a "
        "página Conta no site, o início de sessão e os comandos do "
        "terminal, e o ambiente de trabalho com as Definições. As "
        "páginas de conteúdo do site (início, aplicações, descarregar "
        "e a wiki) continuam em português por agora. O tema também é "
        "da conta: escuro, claro ou automático (segue o dispositivo). "
        "Muda-se no Perfil da app ou na página Conta do site, e "
        "aplica-se à app inteira e a todas as páginas do site; o "
        "ambiente de trabalho do SO mantém o seu aspeto.",
    ),
    "premium": (
        "Premium e perfil",
        "O Premium ganha-se com contas ligadas ou com um registo do admin: "
        "uma conta ligada (USC ou Pixlet) dá Premium Starter, as duas dão "
        "Premium, e o Miguel pode atribuir Premium a qualquer conta; ele "
        "próprio é Premium Plus, a elevação máxima. O nível é calculado da "
        "mesma maneira no SO, no site e nas regras Firestore — nunca é um "
        "campo que tu escrevas. Um premium Pixlet ativo não conta para o "
        "Premium C_A: é um benefício Pixlet, e o SO não o consegue ler. "
        "O teu perfil vive em users/{uid}/profile/main: nome a mostrar "
        "(1 a 30 caracteres), bio (até 200 caracteres), cor de destaque, "
        "o nível e o @nick. O @nick é dado pelo site quando abres a "
        "página Conta (ou a app, ou o perfil no terminal): é gerado a "
        "partir do teu nome, é único, e é assim que as pessoas te "
        "encontram para pedidos de amizade e conversas — podes mudá-lo "
        "na secção Perfil do site, na app ou com perfil nick <nick> no "
        "terminal, se estiver livre. "
        "O Starter tem o perfil com nome e bio. O Premium e o Premium Plus "
        "têm ainda: cor de destaque à tua escolha (uma de 8 cores fixas), "
        "nome colorido com selo Premium no chat e na lista de amigos, e o "
        "jogo pedra-papel-tesoura no terminal. Qualquer pessoa com sessão "
        "iniciada pode ler um perfil — é assim que os amigos veem o teu "
        "nome e cor — mas só tu escreves o teu, e as regras recusam um "
        "nível que não seja o teu nível real. Edita o perfil no site, na "
        "página Conta, na secção Perfil; no terminal, com perfil (mostra), "
        "perfil nome <nome>, perfil bio <texto> e perfil cor <cor>; no "
        "ambiente de trabalho, em Definições, na opção Cor de destaque "
        "(só Premium e Premium Plus). Sem perfil, o nome é o início do "
        "teu email. A cor é guardada como o nome da cor (por exemplo "
        "azul), nunca como um código livre. O jogo: no terminal, "
        "ppt <pedra|papel|tesoura> joga uma ronda contra o computador; "
        "ppt sem argumentos mostra o placar da sessão. Só o vês na ajuda "
        "se fores Premium ou Premium Plus — os outros nem sabem que "
        "existe, e se tentarem jogar recebem uma mensagem a dizer que é "
        "só para Premium e como ganhar Premium.",
    ),
    "arranque-problemas": (
        'Problemas de arranque e recuperação',
        'Se o C_A OS não arrancar como devia, há passos simples para recuperar em qualquer PC. Esta secção junta os problemas mais comuns de arranque, passo a passo:\n1. Bootlogo fica muito tempo e o desktop não abre — página «bootlogo-preso».\n2. Entrar em recovery mode — página «recovery-mode».\n3. Desbloquear o disco encriptado — página «desbloquear-disco».\n4. Ecrã preto depois do bootlogo — página «ecra-preto-arranque».\n5. Letras estranhas ou caixas no ecrã de arranque — página «letras-estranhas-arranque».\n6. Atualizar a partir de recovery ou do terminal — página «atualizar-recovery».\n7. Desktop, janelas e apps minimizadas — página «desktop-janelas».\nRegra de ouro: não carregues em Esc a meio do arranque só porque está a demorar. Espera um pouco primeiro; se ficar preso vários minutos, reinicia e usa recovery mode.',
    ),
    "bootlogo-preso": (
        'Bootlogo fica muito tempo e o desktop não abre',
        'O bootlogo pode ficar no ecrã algum tempo enquanto o sistema arranca, e isso nem sempre é um erro. Faz assim, por ordem:\n1. Espera 2 a 3 minutos sem carregar em teclas. Em discos mais lentos o primeiro arranque depois de uma atualização pode demorar mais.\n2. Se te for pedida a palavra-passe do disco, escreve-a e prime Enter (ver «desbloquear-disco»).\n3. Não carregues em Esc a meio: o Esc só mostra os detalhes do arranque e pode deixar o ecrã confuso.\n4. Se passarem vários minutos sem desktop nem rato, prime o botão de ligar/desligar para desligar, espera uns segundos e volta a ligar.\n5. Se acontecer outra vez, entra em recovery mode (ver «recovery-mode») e atualiza o sistema (ver «atualizar-recovery») — muitas correções de arranque chegam por atualização.\nSe o desktop abrir, guarda o teu trabalho e atualiza logo: Definições → C_A Update.',
    ),
    "recovery-mode": (
        'Entrar em recovery mode',
        'O recovery mode é o modo de recuperação do C_A OS, para quando o arranque normal não abre o desktop. Passo a passo:\n1. Desliga o PC e volta a ligá-lo.\n2. Logo ao ligar, antes de aparecer o bootlogo, prime Shift ou Esc várias vezes para abrir o menu de arranque.\n3. Com as setas ↑ e ↓, escolhe «Advanced options» e prime Enter.\n4. Na lista, escolhe a entrada que diz «recovery mode» e prime Enter outra vez.\n5. Se for pedida a palavra-passe do disco, escreve-a e prime Enter (ver «desbloquear-disco»).\n6. Espera: em recovery o arranque mostra mais texto no ecrã, é normal. No fim deve abrir o desktop ou um menu de recuperação.\nSe o menu de arranque não aparecer, desliga e tenta outra vez, premindo Shift/Esc mais cedo, logo no momento em que ligas o PC.',
    ),
    "desbloquear-disco": (
        'Desbloquear o disco encriptado',
        'Se instalaste o C_A OS com o disco encriptado, o PC pede a palavra-passe do disco em cada arranque. Passo a passo:\n1. Quando aparecer o pedido, escreve a palavra-passe do disco que escolheste na instalação.\n2. Ao escrever não aparece nada no ecrã — nem letras nem asteriscos. É normal, continua a escrever.\n3. Prime Enter e espera: o arranque continua sozinho até ao bootlogo e depois ao desktop.\n4. Em recovery mode o pedido pode aparecer em texto no terminal: escreve a palavra-passe, prime Enter e espera.\n5. Se a palavra-passe for recusada, verifica o Caps Lock e o layout do teclado e tenta outra vez com calma.\nSem esta palavra-passe o disco não abre: guarda-a num sítio seguro, porque não há forma de a recuperar por ti.',
    ),
    "ecra-preto-arranque": (
        'Ecrã preto depois do bootlogo',
        'Se o bootlogo desaparecer e ficar só um ecrã preto, o desktop pode estar ainda a abrir ou ter ficado preso. Faz assim:\n1. Espera um minuto e mexe o rato: às vezes o desktop aparece logo a seguir, já com o cursor.\n2. Se continuar preto, prime Ctrl+Alt+F2 (ou Ctrl+Alt+F3) para abrir um terminal de texto.\n3. Se aparecer um pedido de início de sessão, entra com o teu utilizador e palavra-passe.\n4. Escreve startx e prime Enter para tentar abrir o desktop outra vez.\n5. Se não der, reinicia o PC e entra em recovery mode (ver «recovery-mode»), depois atualiza (ver «atualizar-recovery»).\nDepois de entrar, atualiza o sistema em Definições → C_A Update: as correções de ecrã preto chegam por atualização.',
    ),
    "letras-estranhas-arranque": (
        'Letras estranhas ou caixas no ecrã de arranque',
        'Se ao premir Esc durante o arranque vires letras estranhas, caixas ou texto partido, é o ecrã de detalhes do arranque a mostrar-se mal. Não é o disco avariado: é só a forma como esse ecrã desenha o texto.\n1. Reinicia o PC e desta vez não carregues em Esc durante o arranque.\n2. Deixa o bootlogo terminar e o desktop abrir normalmente.\n3. Já no desktop, atualiza o sistema: Definições → C_A Update. As versões novas corrigem a fonte desse ecrã para os detalhes se lerem bem.\n4. Se precisares mesmo dos detalhes do arranque, entra em recovery mode (ver «recovery-mode»), onde o texto aparece de forma legível.',
    ),
    "atualizar-recovery": (
        'Atualizar a partir de recovery ou do terminal',
        'Se o desktop não abrir, podes atualizar o C_A OS a partir de recovery mode ou de um terminal de texto. Passo a passo:\n1. Entra em recovery mode (ver «recovery-mode») ou prime Ctrl+Alt+F2 e inicia sessão no terminal.\n2. Guarda e fecha o teu trabalho se tiveres alguma coisa aberta: a atualização reinicia o PC sozinha no fim.\n3. Escreve sudo cao-update aplicar e prime Enter.\n4. Se for pedida a tua palavra-passe, escreve-a e prime Enter (não aparece nada ao escrever, é normal).\n5. Espera a atualização terminar sem desligar o PC. No fim ele reinicia sozinho.\n6. No arranque seguinte, desbloqueia o disco se for pedido (ver «desbloquear-disco») e confirma que o desktop abre.\nCom o desktop a funcionar, o caminho normal é gráfico: Definições → C_A Update.',
    ),
    "desktop-janelas": (
        'Desktop, janelas e apps minimizadas',
        'Se uma app desaparecer do ecrã, normalmente está minimizada ou atrás de outra janela — não fechou. Atalhos e gestos úteis:\n1. Alt+Tab troca entre janelas abertas: mantém Alt premido e prime Tab até à janela que queres, depois solta.\n2. As apps a correr aparecem na dock até serem fechadas. Clica no ícone na dock para restaurar e focar a janela, mesmo minimizada.\n3. No Launchpad, as apps abertas têm um selo «aberta» ou «minimizada»: clicar restaura a janela em vez de abrir outra cópia.\n4. Se o desktop parecer preso, espera um pouco e tenta Alt+Tab antes de reiniciar.\n5. Se uma app crashar, volta a abri-la pela dock ou pelo Launchpad; o resto do desktop continua a funcionar.',
    ),
}

PAGE_TAGS = {
    "inicio": ["início", "conta", "primeiros passos"],
    "instalar": ["instalar", "download", "python", "pip"],
    "terminal": ["terminal", "comandos"],
    "modo-seguro": ["segurança", "modo de segurança"],
    "pixlet-go": ["pixlet-go", "browser"],
    "sincronizacao": ["sincronização", "backup", "nuvem"],
    "terminal-admin": ["admin", "terminal", "premium", "reports"],
    "revogacao-imediata": ["segurança", "revogação", "dispositivo"],
    "registo-acessos": ["segurança", "acessos", "registo"],
    "bloqueio-automatico": ["segurança", "bloqueio", "inatividade"],
    "aprovacao-inicio-sessao": ["segurança", "aprovação", "2FA", "início de sessão"],
    "avisos-punicoes": ["segurança", "hack", "punições", "aviso"],
    "idioma": ["idioma", "língua", "inglês", "português", "conta", "tema", "claro", "escuro"],
    "fake-os": ["fake os", "ecrã principal", "home screen", "admin", "janelas"],
    "multijogador": ["multijogador", "jogos", "galo", "amigos", "realtime"],
    "amigos": ["amigos", "pedidos", "amizade", "uid", "firestore", "presença", "online", "descobrir", "minecraft", "foto"],
    "conversas": ["conversas", "chat", "mensagens", "amigos", "realtime"],
    "aplicacoes": ["aplicações", "loja", "instalar", "desinstalar", "dispositivo"],
    "premium": ["premium", "perfil", "cor", "jogo", "pedra-papel-tesoura"],
    "arranque-problemas": ['arranque', 'boot', 'recuperação', 'recovery', 'problemas', 'ajuda'],
    "bootlogo-preso": ['bootlogo', 'arranque', 'boot', 'desktop', 'preso', 'demora'],
    "recovery-mode": ['recovery', 'recuperação', 'menu de arranque', 'advanced options', 'grub'],
    "desbloquear-disco": ['disco', 'encriptado', 'luks', 'palavra-passe', 'desbloquear'],
    "ecra-preto-arranque": ['ecrã preto', 'preto', 'bootlogo', 'startx', 'terminal'],
    "letras-estranhas-arranque": ['esc', 'letras estranhas', 'caixas', 'detalhes', 'arranque'],
    "atualizar-recovery": ['atualizar', 'update', 'recovery', 'terminal', 'cao-update'],
    "desktop-janelas": ['desktop', 'janelas', 'alt+tab', 'dock', 'launchpad', 'minimizada', 'restaurar'],
    ERROR_FIRESTORE_PERMISSION_DENIED: ["erro", "firestore", "permissões"],
    ERROR_FIREBASE_CONFIG: ["erro", "firebase", "configuração"],
    ERROR_WIKI_PAGE_NOT_FOUND: ["erro", "wiki"],
}


@dataclass(frozen=True)
class ErrorPage:
    title: str
    cause: str
    solution: str


ERROR_PAGES: Dict[str, ErrorPage] = {
    ERROR_FIRESTORE_PERMISSION_DENIED: ErrorPage(
        "Acesso Firestore recusado",
        "As regras Firestore não permitem ao utilizador autenticado ler ou "
        "escrever os seus próprios dados.",
        "Confirma no Console do Firebase que as regras permitem a cada "
        "utilizador autenticado ler e escrever apenas os seus próprios "
        "documentos em users/{uid} e publica as regras.",
    ),
    ERROR_FIREBASE_CONFIG: ErrorPage(
        "Configuração Firebase inválida",
        "firebase_config.json está em falta, ilegível ou não contém apiKey e projectId.",
        "Confirma a configuração Firebase local e que o projectId corresponde ao "
        "projeto aberto no Console. Se quiseres usar apenas recursos locais, escolhe "
        "s para iniciar em modo offline; a sincronização fica indisponível.",
    ),
    ERROR_WIKI_PAGE_NOT_FOUND: ErrorPage(
        "Página wiki não encontrada",
        "O ID ou nome pedido não corresponde a uma página registada.",
        "Escreve wiki para listar as páginas e IDs disponíveis e volta a tentar.",
    ),
}


def _first_sentence(text: str) -> str:
    for end in (". ", ".\n"):
        cut = text.find(end)
        if cut != -1:
            return text[: cut + 1]
    return text


def bundled_pages() -> List[dict]:
    """The bundled wiki pages in the shared site/OS format.

    Each page has id, kind ("guia" or "erro"), title, summary, body,
    updated and tags — the same shape as site/wiki.json.
    """
    pages: List[dict] = []
    for page_id, (title, body) in GUIDE_PAGES.items():
        pages.append(
            {
                "id": page_id,
                "kind": "guia",
                "title": title,
                "summary": _first_sentence(body),
                "body": body,
                "updated": WIKI_SEED_DATE,
                "tags": list(PAGE_TAGS.get(page_id, [])),
            }
        )
    for error_id, page in ERROR_PAGES.items():
        pages.append(
            {
                "id": error_id,
                "kind": "erro",
                "title": page.title,
                "summary": page.cause,
                "body": "Causa: " + page.cause + "\nComo resolver: " + page.solution,
                "updated": WIKI_SEED_DATE,
                "tags": list(PAGE_TAGS.get(error_id, [])),
            }
        )
    return pages


def bundled_wiki_payload() -> dict:
    """The whole bundled wiki as the site/wiki.json payload."""
    return {
        "version": 1,
        "updated": WIKI_SEED_DATE,
        "pages": bundled_pages(),
    }


def format_error(error_id: str, message: str) -> str:
    return "Erro " + error_id + ": " + message


def render_wiki(page_id: Optional[str] = None, pages: Optional[List[dict]] = None) -> str:
    """Render the wiki index or one page.

    Pages come from the site sync when given (see wiki_sync.py);
    otherwise the bundled pages are used, so the wiki always works
    offline.
    """
    active = pages if pages is not None else bundled_pages()
    if not page_id:
        lines = ["C_A OS Wiki — guias e erros:"]
        lines.append("Guias:")
        lines.extend(
            "  " + page["id"] + " — " + page["title"]
            for page in active
            if page.get("kind") == "guia"
        )
        lines.append("Erros:")
        lines.extend(
            page["id"] + " — " + page["title"]
            for page in active
            if page.get("kind") == "erro"
        )
        lines.append("Consulta erros com: wiki <ID>; consulta guias com: wiki <guia>")
        return "\n".join(lines)

    requested_id = page_id.strip().casefold()
    page = next(
        (item for item in active if item["id"].casefold() == requested_id),
        None,
    )
    if page is None:
        return format_error(
            ERROR_WIKI_PAGE_NOT_FOUND,
            "Página desconhecida: " + page_id + ". Escreve wiki para listar guias e IDs.",
        )
    if page.get("kind") == "erro":
        return page["id"] + " — " + page["title"] + "\n" + page["body"]
    return "Wiki — " + page["title"] + "\n" + page["body"]
