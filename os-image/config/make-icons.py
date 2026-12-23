#!/usr/bin/env python3
"""Gera o conjunto exclusivo de ícones do C_A OS (fase 17).

Os PNG não entram no git (publicação snapshot é só texto): este
script corre no build da imagem (chroot-setup.sh) e desenha, com
Pillow, um ícone por app/categoria/tipo de ficheiro em
/usr/share/cao/icons/<id>.png (+ manifest.json).

Identidade: quadrado arredondado de vidro (Liquid Glass), gradiente
quente laranja/âmbar/coral (com variantes escuras de vidro para
contraste), brilho diagonal, contorno interior claro e a "conta"
laranja C_A no canto inferior direito — a assinatura comum a todos.
Cada app tem um glifo próprio desenhado aqui (nenhum emoji, nenhum
ícone de terceiros copiado: o Chromium é um globo genérico, o
Lunar é uma lua + cubo, etc.).

Uso: make-icons.py <pasta-de-saida> [--size 256] [--grid grelha.png]
"""
import argparse
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# --- paleta -----------------------------------------------------------
W = (255, 248, 240, 255)        # branco quente (glifos)
SOFT = (255, 224, 196, 235)     # creme (detalhes)
DARK = (43, 20, 5, 255)         # castanho quase preto
ORANGE = (255, 122, 26, 255)    # laranja C_A
AMBER = (255, 176, 32, 255)
GLASS = (255, 255, 255, 46)     # vidro


def _rgb(hexcol):
    return tuple(int(hexcol[i:i + 2], 16) for i in (1, 3, 5))


# id: (nome, grupo, cor-topo, cor-fundo, glifo)
# Grupos: apps (dock/Launchpad/desktop), definicoes (barra lateral
# das Definições), ficheiros (Explorer/Ficheiros), sistema (extra).
ICONS = {
    # ----- apps -----
    "chrome": ("Chromium", "apps", "#2e6f8e", "#173a52", "globo"),
    "pixlet": ("Pixlet-Go", "apps", "#8b3dff", "#4a1491", "pixels"),
    "lunar": ("Lunar Client", "apps", "#3b3f8f", "#191b45", "lua_cubo"),
    "tlauncher": ("TLauncher", "apps", "#15803d", "#052e16", "t_cubo"),
    "terminal": ("Terminal C_A", "apps", "#2b2b30", "#101014", "terminal"),
    "desktop": ("Desktop C_A", "apps", "#ff7a1a", "#c24e02", "monitor"),
    "ficheiros": ("Ficheiros", "apps", "#ffb020", "#e07b00", "pasta_fechada"),
    "notas": ("Notas", "apps", "#ffd23f", "#f59e0b", "nota_lapis"),
    "loja": ("Loja", "apps", "#ff5a3c", "#c22e12", "saco"),
    "launchpad": ("Launchpad", "apps", "#4a4a52", "#232329", "grelha9"),
    "calculadora": ("Calculadora", "apps", "#374151", "#111827", "calculadora"),
    "relogio": ("Relógio", "apps", "#1c1c20", "#000000", "relogio"),
    "captura": ("Captura", "apps", "#6b7280", "#374151", "camara"),
    "editor": ("Editor de captura", "apps", "#0e7490", "#164e63",
               "cortar_anotar"),
    "shield": ("C_A Shield", "apps", "#0f766e", "#083f3a", "escudo_check"),
    "assistente": ("Assistente C_A", "apps", "#ff8a3d", "#d9480f", "orbe"),
    "atalhos": ("Atalhos", "apps", "#5b21b6", "#2e1065", "comando"),
    "feedback": ("Feedback", "apps", "#ec4899", "#9d174d", "balao_estrela"),
    "wiki": ("Wiki", "apps", "#b45309", "#78350f", "livro"),
    "mail": ("Mail", "apps", "#2563eb", "#1e3a8a", "envelope"),
    "mensagens": ("Mensagens", "apps", "#22c55e", "#15803d", "baloes"),
    "encrypter": ("Encrypter", "apps", "#7c2d12", "#431407", "cadeado"),
    "noter": ("Noter", "apps", "#f97316", "#9a3412", "caderno"),
    "explorer": ("Explorer", "apps", "#0ea5e9", "#075985", "bussola"),
    "memorias": ("Memórias", "apps", "#db2777", "#831843", "fotos_relogio"),
    "personalizacao": ("Personalisation", "apps", "#a855f7", "#6b21a8", "paleta"),
    "clipboard": ("Área de transferência", "apps", "#64748b", "#334155", "prancheta"),
    "foco": ("Foco", "apps", "#dc2626", "#7f1d1d", "alvo"),
    "disco": ("Analisador de disco", "apps", "#0369a1", "#0c2d48",
              "grafico_disco"),
    "partilha": ("Partilha local", "apps", "#0e7490", "#083344",
                 "partilha_lan"),
    "ocr": ("OCR — texto da imagem", "apps", "#7c3aed", "#2e1065",
            "ocr_texto"),
    "voz": ("Notas de voz", "apps", "#be123c", "#4c0519",
            "microfone"),
    "calendario": ("Calendário", "apps", "#dc2626", "#7f1d1d",
                   "calendario"),
    "tempo": ("Tempo", "apps", "#0284c7", "#0c4a6e", "sol_nuvem"),
    "monitor": ("Monitor do sistema", "apps", "#0f766e",
                "#042f2e", "grafico_cpu"),
    "pdf": ("PDF", "apps", "#b91c1c", "#450a0a", "pagina_pdf"),
    "arquivos": ("Arquivos", "apps", "#a16207", "#422006",
                 "caixa_zip"),
    "fontes": ("Fontes", "apps", "#7c3aed", "#2e1065", "letras_aa"),
    "arranque": ("Apps de arranque", "apps", "#15803d",
                 "#052e16", "ligar_play"),
    "musica-app": ("Música", "apps", "#db2777", "#500724",
                   "nota_play"),
    "imagem-app": ("Imagens", "apps", "#059669", "#022c22",
                   "foto_moldura"),
    "cofre": ("Cofre", "apps", "#b45309", "#451a03",
              "cofre_chave"),
    "pomodoro": ("Pomodoro e hábitos", "apps", "#dc2626",
                 "#450a0a", "tomate_relogio"),
    "video-app": ("Vídeo", "apps", "#4f46e5", "#1e1b4b",
                  "ecra_play"),
    "livros": ("Livros", "apps", "#0f766e", "#042f2e",
               "livro_marcador"),
    "conversor": ("Conversor", "apps", "#0891b2", "#164e63",
                  "setas_troca"),
    "codigo": ("Código", "apps", "#1f2937", "#030712",
               "colchetes_codigo"),
    "git": ("Git", "apps", "#ea580c", "#7c2d12", "ramos_git"),
    "markdown": ("Markdown", "apps", "#334155", "#0f172a",
                 "m_seta"),
    "qr": ("QR", "apps", "#111827", "#000000", "qr_modulos"),
    "desenho": ("Desenho", "apps", "#e64980", "#500724",
                "lapis_traco"),
    "mapamental": ("Mapa mental", "apps", "#0f766e",
                   "#042f2e", "nos_ligados"),
    "cartoes": ("Cartões", "apps", "#d97706", "#451a03",
                "cartoes_pilha"),
    "tradutor": ("Tradutor", "apps", "#2563eb", "#172554",
                 "letras_troca"),
    "jogos": ("Jogos", "apps", "#16a34a", "#052e16",
              "cobra_jogos"),
    "tarefas": ("Tarefas", "apps", "#ea580c", "#431407",
                "lista_check"),
    "lembretes": ("Lembretes", "apps", "#7c3aed", "#2e1065",
                  "sino_hora"),
    "saude": ("Saúde do sistema", "apps", "#059669", "#022c22",
              "pulso_saude"),
    "telefone": ("Telefone USB", "apps", "#0ea5e9", "#075985", "telemovel"),
    "seguranca": ("Segurança", "apps", "#b91c1c", "#450a0a", "escudo_chave"),
    "remoto": ("Remoto e Ethernet", "apps", "#0369a1", "#082f49", "remoto_ecras"),
    "agenda": ("Agenda", "apps", "#0f766e", "#042f2e", "agenda_lista"),
    "energia": ("Energia e Performance", "apps", "#eab308", "#713f12", "raio_bateria"),
    "lojareal": ("Loja Real", "apps", "#16a34a", "#052e16", "saco_loja"),
    "ficheirospro": ("Ficheiros Pro", "apps", "#2563eb", "#172554", "pasta_lupa"),
    "hardware": ("Hardware e Drivers", "apps", "#0f766e", "#042f2e", "chip"),
    "centro": ("Centro Fase 47", "apps", "#7c3aed", "#2e1065", "camadas"),
    "definicoes": ("Definições", "apps", "#6b7280", "#1f2937", "engrenagem"),
    "funcionalidades": ("Funcionalidades", "apps", "#f59e0b", "#b45309", "grelha_apps"),
    "ajuda": ("Ajuda", "apps", "#0891b2", "#164e63", "ajuda"),
    "autobuild": ("AutoBuild", "apps", "#111827", "#000000", "robo_engrenagem"),
    # ----- categorias das Definições -----
    "def-sistema": ("Sistema", "definicoes", "#ff7a1a", "#9a3412", "janela"),
    "def-bluetooth": ("Bluetooth e dispositivos", "definicoes",
                      "#2563eb", "#172554", "bluetooth"),
    "def-rede": ("Rede e Internet", "definicoes", "#0284c7", "#0c4a6e", "wifi"),
    "def-personalizacao": ("Personalização", "definicoes",
                           "#c026d3", "#701a75", "controlos"),
    "def-aplicacoes": ("Aplicações", "definicoes", "#ea580c", "#7c2d12", "grelha_mais"),
    "def-contas": ("Contas", "definicoes", "#0d9488", "#134e4a", "pessoa"),
    "def-hora": ("Hora e idioma", "definicoes", "#d97706", "#92400e", "ampulheta"),
    "def-acessibilidade": ("Acessibilidade", "definicoes",
                           "#2563eb", "#1e40af", "acessibilidade"),
    "def-parental": ("Controlos parentais", "definicoes",
                     "#be123c", "#4c0519", "familia_relogio"),
    "def-privacidade": ("Privacidade e segurança", "definicoes",
                        "#065f46", "#022c22", "cadeado_escudo"),
    "def-jogos": ("Jogos", "definicoes", "#7c3aed", "#3b0764", "comando_jogo"),
    "def-impressoras": ("Impressoras", "definicoes",
                        "#475569", "#0f172a", "impressora"),
    "def-scanner": ("Scanner", "definicoes", "#0891b2", "#083344", "scanner"),
    "def-backup": ("Backup e foco", "definicoes", "#b45309", "#451a03", "backup"),
    "def-firewall": ("Firewall e VPN", "definicoes",
                     "#b91c1c", "#450a0a", "parede_fogo"),
    "def-terminal": ("Terminal e touchpad", "definicoes",
                     "#334155", "#0f172a", "terminal_touchpad"),
    "def-bateria": ("Energia e bateria", "definicoes",
                    "#15803d", "#052e16", "bateria_saude"),
    "def-update": ("C_A Update", "definicoes", "#16a34a", "#052e16", "atualizar"),
    "def-tools": ("C_A Tools", "definicoes", "#ea580c", "#7c2d12", "pen_update"),
    # ----- tipos de ficheiro (Explorer / Ficheiros) -----
    "pasta": ("Pasta", "ficheiros", "#fbbf24", "#d97706", "pasta_aberta"),
    "ficheiro": ("Ficheiro", "ficheiros", "#e7e5e4", "#a8a29e", "documento"),
    "caonote": ("Nota .caonote", "ficheiros", "#ffedd5", "#fdba74", "caonote"),
    "caosys": ("Sistema .caosys", "ficheiros", "#292524", "#0c0a09", "caosys"),
    "caourl": ("Link .caourl", "ficheiros", "#38bdf8", "#0369a1", "link"),
    "imagem": ("Imagem", "ficheiros", "#34d399", "#065f46", "imagem"),
    "musica": ("Música", "ficheiros", "#f472b6", "#9d174d", "musica"),
    "video": ("Vídeo", "ficheiros", "#818cf8", "#3730a3", "video"),
    "arquivo": ("Arquivo", "ficheiros", "#a16207", "#713f12", "caixa"),
    # ----- sistema / extra -----
    "cao": ("C_A OS", "sistema", "#ff7a1a", "#7c2d12", "monograma"),
    "lixo": ("Lixo", "sistema", "#78716c", "#292524", "lixo"),
    "ext": ("App de terceiros", "sistema", "#57534e", "#1c1917", "puzzle"),
    "pesquisa": ("Pesquisa", "sistema", "#334155", "#0f172a", "lupa"),
    "notificacoes": ("Notificações", "sistema", "#e11d48", "#881337", "sino"),
    "som": ("Som", "sistema", "#7c2d12", "#431407", "altifalante"),
}


class G:
    """Desenho em coordenadas 0..100 sobre o canvas supersampled."""

    def __init__(self, draw, unit):
        self.d = draw
        self.u = unit

    def p(self, x, y):
        return (x * self.u, y * self.u)

    def line(self, pts, w=6.5, col=W):
        xy = [self.p(x, y) for x, y in pts]
        self.d.line(xy, fill=col, width=max(1, round(w * self.u)),
                    joint="curve")
        for x, y in (pts[0], pts[-1]):  # pontas redondas
            self.dot(x, y, w / 2, col)

    def dot(self, x, y, r, col=W):
        self.d.ellipse([self.p(x - r, y - r), self.p(x + r, y + r)],
                       fill=col)

    def circle(self, cx, cy, r, fill=None, outline=W, w=6.5):
        self.d.ellipse([self.p(cx - r, cy - r), self.p(cx + r, cy + r)],
                       fill=fill, outline=outline,
                       width=max(1, round(w * self.u)))

    def rect(self, x0, y0, x1, y1, r=6, fill=None, outline=W, w=6.5):
        self.d.rounded_rectangle(
            [self.p(x0, y0), self.p(x1, y1)], radius=r * self.u,
            fill=fill, outline=outline, width=max(1, round(w * self.u)))

    def poly(self, pts, fill=None, outline=None, w=6.5):
        xy = [self.p(x, y) for x, y in pts]
        self.d.polygon(xy, fill=fill)
        if outline:
            self.line(list(pts) + [pts[0]], w, outline)

    def arc(self, cx, cy, r, start, end, w=6.5, col=W):
        self.d.arc([self.p(cx - r, cy - r), self.p(cx + r, cy + r)],
                   start, end, fill=col, width=max(1, round(w * self.u)))
        for ang in (start, end):
            a = math.radians(ang)
            self.dot(cx + r * math.cos(a), cy + r * math.sin(a), w / 2, col)

    def star(self, cx, cy, r, col=W):
        pts = []
        for i in range(10):
            ang = -math.pi / 2 + i * math.pi / 5
            rad = r if i % 2 == 0 else r * 0.45
            pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
        self.poly(pts, fill=col)

    def spark(self, cx, cy, r, col=W):
        pts = [(cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
               (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
               (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
               (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)]
        self.poly(pts, fill=col)

    def gear(self, cx, cy, r, col=W, hole=None):
        for i in range(8):
            a = i * math.pi / 4
            x0, y0 = cx + (r * 0.72) * math.cos(a), cy + (r * 0.72) * math.sin(a)
            x1, y1 = cx + r * math.cos(a), cy + r * math.sin(a)
            self.line([(x0, y0), (x1, y1)], w=r * 0.42, col=col)
        self.circle(cx, cy, r * 0.78, fill=col, outline=None)
        if hole:
            self.circle(cx, cy, r * 0.34, fill=hole, outline=None)

    def shield(self, cx, cy, wdt, hgt, fill=None, outline=W, w=6):
        x0, x1 = cx - wdt / 2, cx + wdt / 2
        y0, y1 = cy - hgt / 2, cy + hgt / 2
        pts = [(x0, y0 + 4), (cx, y0), (x1, y0 + 4), (x1, cy + 2),
               (cx, y1), (x0, cy + 2)]
        # lados curvos aproximados com pontos extra
        pts = [(x0, y0 + 5), (cx, y0), (x1, y0 + 5), (x1, cy),
               (x1 - 4, cy + hgt * 0.28), (cx, y1),
               (x0 + 4, cy + hgt * 0.28), (x0, cy)]
        self.poly(pts, fill=fill, outline=outline, w=w)


# --- glifos (um por ícone, todos diferentes) --------------------------
def _globo(g):
    g.circle(50, 50, 26)
    g.d.ellipse([g.p(38, 24), g.p(62, 76)], outline=W,
                width=round(5 * g.u))
    g.line([(24, 50), (76, 50)], 5)
    g.arc(50, 50, 33, 200, 340, 5, AMBER)
    g.dot(76, 38, 5, ORANGE)


def _pixels(g):
    cells = [(32, 32), (50, 32), (32, 50), (68, 50), (50, 68), (68, 68)]
    for x, y in cells:
        g.rect(x - 8, y - 8, x + 8, y + 8, 4, fill=SOFT, outline=None)
    g.spark(63, 35, 13, AMBER)


def _lua_cubo(g):
    g.d.pieslice([g.p(20, 18), g.p(72, 70)], 100, 260, fill=SOFT)
    g.d.ellipse([g.p(36, 12), g.p(82, 58)], fill=(0, 0, 0, 0))
    # cubo (bloco) em baixo à direita
    g.poly([(52, 58), (72, 48), (88, 58), (68, 68)], fill=AMBER)
    g.poly([(52, 58), (68, 68), (68, 86), (52, 76)], fill=ORANGE)
    g.poly([(68, 68), (88, 58), (88, 76), (68, 86)], fill=(194, 78, 2, 255))
    g.spark(76, 28, 8)


def _t_cubo(g):
    # cubo (bloco) generico + T, sem copiar o logotipo do TLauncher
    g.poly([(28, 34), (50, 22), (72, 34), (50, 46)], fill=AMBER)
    g.poly([(28, 34), (50, 46), (50, 78), (28, 66)], fill=ORANGE)
    g.poly([(50, 46), (72, 34), (72, 66), (50, 78)], fill=(21, 128, 61, 255))
    g.line([(38, 52), (62, 52)], 7, W)
    g.line([(50, 52), (50, 70)], 7, W)


def _terminal(g):
    g.rect(20, 26, 80, 74, 8, fill=(0, 0, 0, 90))
    g.line([(32, 40), (46, 50), (32, 60)], 7, AMBER)
    g.line([(52, 62), (68, 62)], 7, SOFT)


def _monitor(g):
    g.rect(22, 28, 78, 66, 7, fill=(0, 0, 0, 70))
    for i, x in enumerate((36, 50, 64)):
        g.dot(x, 58, 4, AMBER if i == 1 else SOFT)
    g.line([(50, 66), (50, 76)], 6)
    g.line([(36, 79), (64, 79)], 6)


def _pasta_fechada(g):
    g.poly([(22, 34), (42, 34), (50, 42), (78, 42), (78, 74), (22, 74)],
           fill=SOFT, outline=None)
    g.rect(22, 46, 78, 74, 5, fill=W, outline=None)
    g.line([(22, 54), (78, 54)], 4, (217, 119, 6, 255))


def _nota_lapis(g):
    g.rect(28, 22, 66, 78, 6, fill=W, outline=None)
    for y in (38, 50, 62):
        g.line([(37, y), (57, y)], 5, (217, 119, 6, 255))
    g.line([(58, 78), (80, 56)], 9, DARK)
    g.poly([(80, 56), (86, 50), (72, 50)], fill=ORANGE)


def _saco(g):
    g.poly([(30, 38), (70, 38), (76, 80), (24, 80)], fill=W, outline=None)
    g.arc(50, 42, 13, 180, 360, 7)
    g.dot(50, 60, 7, ORANGE)


def _grelha9(g):
    for row in range(3):
        for col in range(3):
            x, y = 32 + col * 18, 32 + row * 18
            colr = ORANGE if (row, col) == (1, 1) else SOFT
            g.rect(x - 7, y - 7, x + 7, y + 7, 4, fill=colr, outline=None)


def _calculadora(g):
    g.rect(30, 20, 70, 80, 8, fill=(0, 0, 0, 80))
    g.rect(37, 28, 63, 40, 3, fill=SOFT, outline=None)
    for row, y in enumerate((52, 64, 76)):
        for col, x in enumerate((40, 50, 60)):
            if y == 76 and col == 2:
                continue
            g.dot(x, y - 4, 3.4, AMBER if (row, col) == (2, 0) else W)
    g.line([(60, 68), (60, 76)], 4, ORANGE)
    g.line([(56, 72), (64, 72)], 4, ORANGE)


def _telemovel(g):
    g.rect(34, 14, 66, 86, r=8, w=7)
    g.line([(44, 24), (56, 24)], w=5)
    g.dot(50, 76, 4)


def _relogio(g):
    g.circle(50, 50, 28, fill=(0, 0, 0, 70))
    for i in range(12):
        a = i * math.pi / 6
        g.dot(50 + 22 * math.cos(a), 50 + 22 * math.sin(a), 1.8, SOFT)
    g.line([(50, 50), (50, 34)], 6.5)
    g.line([(50, 50), (62, 56)], 6.5, AMBER)
    g.dot(50, 50, 4, ORANGE)


def _camara(g):
    g.rect(20, 36, 80, 74, 9, fill=(0, 0, 0, 70))
    g.rect(38, 26, 62, 38, 5, fill=SOFT, outline=None)
    g.circle(50, 55, 14, fill=None, w=7)
    g.dot(50, 55, 6, AMBER)
    g.dot(72, 44, 3, ORANGE)


def _escudo_check(g):
    g.shield(50, 50, 48, 58, fill=(255, 255, 255, 36))
    g.line([(38, 51), (47, 60), (64, 40)], 8, AMBER)


def _orbe(g):
    g.circle(50, 48, 24, fill=(255, 255, 255, 40))
    g.dot(42, 45, 4)
    g.dot(58, 45, 4)
    g.arc(50, 50, 13, 25, 155, 6)
    g.spark(74, 26, 10, AMBER)
    g.line([(34, 76), (66, 76)], 6, SOFT)


def _comando(g):
    # ⌘ desenhado: quatro laços ligados por um quadrado
    for cx, cy in ((34, 34), (66, 34), (34, 66), (66, 66)):
        g.circle(cx, cy, 10, w=6)
    g.rect(34, 34, 66, 66, 2, outline=W, w=6)


def _balao_estrela(g):
    g.rect(24, 28, 76, 64, 12, fill=W, outline=None)
    g.poly([(38, 64), (38, 80), (56, 64)], fill=W)
    g.star(50, 46, 13, ORANGE)


def _livro(g):
    g.poly([(50, 32), (34, 26), (24, 28), (24, 72), (34, 70), (50, 76)],
           fill=W, outline=None)
    g.poly([(50, 32), (66, 26), (76, 28), (76, 72), (66, 70), (50, 76)],
           fill=SOFT, outline=None)
    g.line([(50, 32), (50, 76)], 5, (146, 64, 14, 255))
    for y in (42, 52, 62):
        g.line([(31, y), (43, y - 2)], 4, (180, 83, 9, 255))
        g.line([(57, y - 2), (69, y)], 4, (180, 83, 9, 255))


def _envelope(g):
    g.rect(20, 32, 80, 70, 7, fill=W, outline=None)
    g.line([(22, 36), (50, 56), (78, 36)], 6, (37, 99, 235, 255))
    g.dot(72, 62, 6, ORANGE)


def _baloes(g):
    g.rect(20, 26, 64, 58, 12, fill=W, outline=None)
    g.poly([(32, 58), (32, 72), (48, 58)], fill=W)
    g.rect(42, 44, 82, 72, 11, fill=AMBER, outline=None)
    g.poly([(66, 72), (66, 84), (54, 72)], fill=AMBER)
    for x in (34, 44, 54):
        g.dot(x, 42, 3.6, (21, 128, 61, 255))


def _cadeado(g):
    g.arc(50, 46, 16, 180, 360, 8, SOFT)
    g.rect(28, 44, 72, 80, 9, fill=AMBER, outline=None)
    g.dot(50, 59, 7, DARK)
    g.line([(50, 62), (50, 72)], 7, DARK)


def _caderno(g):
    g.rect(30, 22, 74, 80, 7, fill=W, outline=None)
    for y in (34, 47, 60, 73):
        g.circle(30, y, 5, outline=SOFT, w=4.5)
        g.line([(42, y), (64, y)], 4.5, (234, 88, 12, 255))


def _bussola(g):
    g.circle(50, 50, 29, fill=(255, 255, 255, 36))
    g.poly([(50, 30), (58, 50), (50, 70), (42, 50)], fill=SOFT)
    g.poly([(50, 30), (58, 50), (42, 50)], fill=ORANGE)
    g.dot(50, 50, 4.5, DARK)


def _fotos_relogio(g):
    g.rect(26, 30, 66, 70, 7, fill=SOFT, outline=None)
    g.rect(36, 22, 76, 62, 7, fill=W, outline=None)
    g.dot(48, 36, 5, AMBER)
    g.poly([(40, 58), (54, 44), (63, 52), (70, 46), (72, 58)],
           fill=(219, 39, 119, 255))
    g.circle(68, 70, 13, fill=DARK, outline=W, w=5)
    g.line([(68, 70), (68, 62)], 4.5)
    g.line([(68, 70), (74, 73)], 4.5, AMBER)


def _paleta(g):
    g.d.pieslice([g.p(22, 24), g.p(78, 80)], 40, 400, fill=W)
    g.circle(63, 65, 8, fill=(168, 85, 247, 255), outline=None)
    for (x, y), col in zip(((40, 38), (58, 34), (34, 56), (48, 52)),
                           (ORANGE, (34, 197, 94, 255),
                            (59, 130, 246, 255), (236, 72, 153, 255))):
        g.dot(x, y, 6, col)


def _prancheta(g):
    g.rect(30, 26, 70, 82, 8, fill=W, outline=None)
    g.rect(40, 18, 60, 32, 6, fill=AMBER, outline=None)
    for y in (46, 58, 70):
        g.line([(39, y), (44, y + 4)], 4.5, (22, 163, 74, 255))
        g.line([(48, y + 1), (62, y + 1)], 4.5, (100, 116, 139, 255))


def _alvo(g):
    g.circle(50, 52, 27, fill=W, outline=None)
    g.circle(50, 52, 18, fill=(220, 38, 38, 255), outline=None)
    g.circle(50, 52, 9, fill=W, outline=None)
    g.dot(50, 52, 4, ORANGE)
    g.line([(66, 36), (82, 20)], 6, SOFT)
    g.poly([(82, 20), (72, 20), (82, 30)], fill=AMBER)


def _engrenagem(g):
    g.gear(50, 50, 29, col=SOFT, hole=(55, 65, 81, 255))
    g.dot(50, 50, 5, ORANGE)


def _camadas(g):
    g.poly([(50, 22), (80, 38), (50, 54), (20, 38)], fill=W)
    g.line([(24, 52), (50, 66), (76, 52)], 8, AMBER)
    g.line([(24, 64), (50, 78), (76, 64)], 8, SOFT)
    g.spark(74, 26, 9, SOFT)


def _ajuda(g):
    g.circle(50, 50, 29, fill=(255, 255, 255, 36))
    g.arc(50, 42, 11, 180, 430, 8)
    g.line([(50, 53), (50, 60)], 8)
    g.dot(50, 71, 4.5, AMBER)


def _chip(g):
    g.rect(32, 32, 68, 68, 8, fill=(255, 255, 255, 30))
    g.rect(43, 43, 57, 57, 4, fill=AMBER, outline=None)
    for v in (40, 50, 60):
        g.line([(v, 32), (v, 22)], 5, SOFT)
        g.line([(v, 68), (v, 78)], 5, SOFT)
        g.line([(32, v), (22, v)], 5, SOFT)
        g.line([(68, v), (78, v)], 5, SOFT)
    g.spark(72, 26, 8, ORANGE)


def _janela(g):
    g.rect(22, 26, 78, 74, 8, fill=(0, 0, 0, 60))
    g.line([(22, 40), (78, 40)], 5, SOFT)
    for i, x in enumerate((30, 40, 50)):
        g.dot(x, 33, 3.2, AMBER if i == 0 else SOFT)
    g.rect(30, 48, 52, 66, 4, fill=SOFT, outline=None)
    g.line([(59, 52), (70, 52)], 5)
    g.line([(59, 62), (70, 62)], 5)


def _bluetooth(g):
    g.line([(50, 20), (50, 80)], 7)
    g.line([(50, 20), (70, 36), (38, 58)], 7)
    g.line([(50, 80), (70, 64), (38, 42)], 7)


def _wifi(g):
    for r in (34, 23, 13):
        g.arc(50, 70, r, 215, 325, 8, SOFT if r != 23 else W)
    g.dot(50, 72, 6.5, AMBER)


def _controlos(g):
    for y, x in ((34, 62), (50, 38), (66, 56)):
        g.line([(26, y), (74, y)], 6, SOFT)
        g.circle(x, y, 8, fill=W, outline=None)
        g.dot(x, y, 3.5, ORANGE)


def _grelha_mais(g):
    for x, y in ((36, 36), (64, 36), (36, 64)):
        g.rect(x - 11, y - 11, x + 11, y + 11, 6, fill=SOFT, outline=None)
    g.line([(64, 54), (64, 74)], 7, AMBER)
    g.line([(54, 64), (74, 64)], 7, AMBER)


def _pessoa(g):
    g.circle(50, 38, 14, fill=W, outline=None)
    g.d.pieslice([g.p(26, 52), g.p(74, 96)], 180, 360, fill=SOFT)
    g.dot(68, 30, 6, AMBER)


def _ampulheta(g):
    g.line([(32, 22), (68, 22)], 7)
    g.line([(32, 78), (68, 78)], 7)
    g.poly([(38, 24), (62, 24), (50, 48)], fill=SOFT)
    g.poly([(38, 76), (62, 76), (50, 52)], fill=(255, 255, 255, 70),
           outline=W, w=5)
    g.dot(50, 68, 4, ORANGE)


def _acessibilidade(g):
    g.dot(50, 28, 8)
    g.line([(28, 42), (72, 42)], 7)
    g.line([(50, 42), (50, 60)], 7)
    g.line([(50, 60), (36, 80)], 7)
    g.line([(50, 60), (64, 80)], 7)


def _escudo_chave(g):
    g.shield(50, 50, 48, 58, fill=(255, 255, 255, 30))
    g.circle(50, 44, 9, outline=AMBER, w=6)
    g.line([(50, 52), (50, 68)], 7, AMBER)
    g.line([(50, 62), (59, 62)], 6, AMBER)


def _comando_jogo(g):
    g.rect(16, 34, 84, 72, 18, fill=(0, 0, 0, 70))
    g.line([(34, 45), (34, 61)], 7)
    g.line([(26, 53), (42, 53)], 7)
    for (x, y), col in zip(((62, 47), (71, 55), (62, 63), (53, 55)),
                           (ORANGE, AMBER, (34, 197, 94, 255),
                            (59, 130, 246, 255))):
        g.dot(x, y, 4, col)


def _impressora(g):
    g.rect(34, 20, 66, 42, 4, fill=W, outline=None)
    g.line([(40, 30), (60, 30)], 4.5, (100, 116, 139, 255))
    g.rect(22, 40, 78, 64, 8, fill=SOFT, outline=None)
    g.rect(34, 58, 66, 82, 4, fill=W, outline=None)
    g.line([(40, 68), (60, 68)], 4.5, ORANGE)
    g.line([(40, 76), (54, 76)], 4.5, (100, 116, 139, 255))
    g.dot(70, 48, 3.5, (34, 197, 94, 255))


def _scanner(g):
    g.rect(34, 28, 66, 72, 5, fill=W, outline=None)
    for y in (42, 54, 66):
        g.line([(41, y), (59, y)], 4.5, (100, 116, 139, 255))
    for pts in ([(22, 34), (22, 22), (34, 22)], [(66, 22), (78, 22), (78, 34)],
                [(78, 66), (78, 78), (66, 78)], [(34, 78), (22, 78), (22, 66)]):
        g.line(pts, 6, AMBER)
    g.line([(28, 50), (72, 50)], 5, ORANGE)


def _backup(g):
    g.arc(50, 52, 29, 35, 315, 8, SOFT)
    g.poly([(82, 30), (66, 30), (78, 44)], fill=AMBER)
    g.rect(36, 40, 64, 64, 6, fill=W, outline=None)
    g.dot(50, 52, 5.5, ORANGE)


def _atualizar(g):
    g.circle(50, 50, 29, fill=(255, 255, 255, 30))
    g.line([(50, 68), (50, 36)], 8)
    g.line([(36, 48), (50, 33), (64, 48)], 8, AMBER)


def _pen_update(g):
    g.rect(38, 22, 62, 58, 6, fill=W, outline=None)
    g.rect(44, 58, 56, 76, 4, fill=AMBER, outline=None)
    g.line([(50, 48), (50, 32)], 7, ORANGE)
    g.line([(41, 39), (50, 30), (59, 39)], 7, ORANGE)


def _pasta_aberta(g):
    g.poly([(20, 36), (40, 36), (48, 44), (80, 44), (80, 52), (20, 52)],
           fill=(255, 224, 196, 255))
    g.poly([(20, 52), (80, 52), (74, 78), (26, 78)], fill=W)
    g.line([(28, 64), (72, 64)], 5, (217, 119, 6, 255))


def _documento(g):
    g.poly([(32, 20), (58, 20), (70, 32), (70, 80), (32, 80)],
           fill=W, outline=None)
    g.poly([(58, 20), (58, 32), (70, 32)], fill=(168, 162, 158, 255))
    for y in (46, 58, 70):
        g.line([(40, y), (62, y)], 4.5, (120, 113, 108, 255))


def _caonote(g):
    g.poly([(32, 20), (58, 20), (70, 32), (70, 80), (32, 80)],
           fill=W, outline=None)
    g.poly([(58, 20), (58, 32), (70, 32)], fill=AMBER)
    g.star(51, 50, 11, ORANGE)
    g.line([(40, 70), (62, 70)], 4.5, (217, 119, 6, 255))


def _caosys(g):
    g.poly([(32, 20), (58, 20), (70, 32), (70, 80), (32, 80)],
           fill=SOFT, outline=None)
    g.poly([(58, 20), (58, 32), (70, 32)], fill=(120, 113, 108, 255))
    g.gear(51, 55, 16, col=DARK, hole=SOFT)


def _link(g):
    g.arc(38, 62, 16, 0, 270, 9)
    g.arc(62, 38, 16, 180, 90, 9, SOFT)
    g.line([(43, 57), (57, 43)], 8, AMBER)


def _imagem(g):
    g.rect(22, 28, 78, 72, 8, fill=W, outline=None)
    g.dot(38, 42, 6, AMBER)
    g.poly([(26, 68), (44, 50), (56, 60), (64, 52), (74, 68)],
           fill=(5, 150, 105, 255))


def _musica(g):
    g.line([(62, 24), (62, 62)], 7)
    g.line([(38, 32), (38, 70)], 7)
    g.poly([(38, 32), (62, 24), (62, 36), (38, 44)], fill=AMBER)
    g.d.ellipse([g.p(24, 62), g.p(44, 78)], fill=W)
    g.d.ellipse([g.p(48, 54), g.p(68, 70)], fill=SOFT)


def _video(g):
    g.rect(20, 30, 80, 70, 9, fill=(0, 0, 0, 70))
    for x in (28, 72):
        for y in (38, 50, 62):
            g.dot(x, y, 2.6, SOFT)
    g.poly([(44, 40), (44, 60), (62, 50)], fill=AMBER)


def _caixa(g):
    g.poly([(24, 38), (50, 26), (76, 38), (50, 50)], fill=AMBER)
    g.poly([(24, 38), (50, 50), (50, 78), (24, 66)], fill=SOFT)
    g.poly([(50, 50), (76, 38), (76, 66), (50, 78)], fill=W)
    g.line([(50, 50), (50, 78)], 5, (146, 64, 14, 255))


def _monograma(g):
    # C aberto + ponto A: a marca C_A sem letras pequenas.
    g.arc(40, 50, 23, 55, 305, 11)
    g.line([(56, 72), (68, 30), (80, 72)], 9, AMBER)
    g.line([(61, 58), (75, 58)], 7, AMBER)


def _lixo(g):
    g.line([(26, 34), (74, 34)], 7)
    g.line([(42, 34), (42, 26), (58, 26), (58, 34)], 6, SOFT)
    g.poly([(32, 38), (68, 38), (64, 80), (36, 80)],
           fill=(255, 255, 255, 40), outline=W, w=6)
    for x in (44, 56):
        g.line([(x, 48), (x, 70)], 5, SOFT)


def _puzzle(g):
    g.rect(26, 38, 68, 80, 8, fill=SOFT, outline=None)
    g.circle(47, 38, 10, fill=SOFT, outline=None)
    g.circle(68, 59, 10, fill=SOFT, outline=None)
    g.dot(45, 59, 7, ORANGE)


def _lupa(g):
    g.circle(44, 44, 20, fill=(255, 255, 255, 36), w=8)
    g.line([(58, 58), (78, 78)], 10, AMBER)


def _sino(g):
    g.d.pieslice([g.p(28, 22), g.p(72, 74)], 180, 360, fill=W)
    g.rect(28, 46, 72, 66, 6, fill=W, outline=None)
    g.line([(22, 68), (78, 68)], 7, SOFT)
    g.dot(50, 78, 6, AMBER)
    g.dot(50, 24, 5, SOFT)


def _altifalante(g):
    g.poly([(24, 42), (38, 42), (56, 28), (56, 72), (38, 58), (24, 58)],
           fill=W)
    g.arc(58, 50, 14, 300, 60, 6, AMBER)
    g.arc(58, 50, 24, 305, 55, 6, SOFT)


def _cortar_anotar(g):
    # Moldura de captura com cantos de corte + lapis de anotacao.
    for pts in ([(24, 38), (24, 24), (38, 24)],
                [(62, 24), (76, 24), (76, 38)],
                [(76, 62), (76, 76), (62, 76)],
                [(38, 76), (24, 76), (24, 62)]):
        g.line(pts, 6, SOFT)
    g.line([(34, 66), (62, 38)], 8, AMBER)
    g.poly([(62, 38), (70, 30), (66, 46)], fill=W)
    g.dot(34, 66, 5, ORANGE)


def _familia_relogio(g):
    # Adulto + crianca sob um relogio (tempo de ecra).
    g.circle(50, 34, 17, outline=AMBER, w=6)
    g.line([(50, 34), (50, 24)], 6, AMBER)
    g.line([(50, 34), (58, 38)], 6, AMBER)
    g.dot(36, 62, 7)
    g.line([(36, 70), (36, 84)], 7)
    g.dot(62, 68, 5, SOFT)
    g.line([(62, 74), (62, 84)], 6, SOFT)


def _grafico_disco(g):
    # Disco com fatia ocupada + barras do que pesa mais.
    g.d.pieslice([g.p(18, 22), g.p(66, 70)], 90, 360, fill=SOFT)
    g.d.pieslice([g.p(18, 22), g.p(66, 70)], -60, 90, fill=AMBER)
    g.dot(42, 46, 7, ORANGE)
    for x, h in ((72, 34), (82, 22)):
        g.rect(x - 4, 78 - h, x + 4, 78, 3, fill=W, outline=None)
    g.line([(66, 78), (90, 78)], 5, AMBER)


def _parede_fogo(g):
    # Parede de tijolos (firewall) com chama por cima.
    for row, y in enumerate((46, 60, 74)):
        offset = 11 if row % 2 else 0
        for x in (22 + offset, 44 + offset):
            g.rect(x, y - 6, x + 20, y + 6, 3, fill=SOFT,
                   outline=None)
    g.poly([(50, 14), (62, 32), (56, 44), (44, 44), (38, 32)],
           fill=AMBER)
    g.poly([(50, 26), (56, 36), (52, 44), (46, 40)],
           fill=ORANGE)


def _bateria_saude(g):
    # Bateria com nivel + coracao (saude) no meio.
    g.rect(18, 34, 76, 68, 8, fill=(255, 255, 255, 36), w=6)
    g.rect(78, 44, 86, 58, 3, fill=W, outline=None)
    g.rect(24, 40, 58, 62, 5, fill=AMBER, outline=None)
    g.poly([(46, 60), (36, 50), (40, 43), (46, 47), (52, 43),
            (56, 50)], fill=(21, 128, 61, 255))



def _partilha_lan(g):
    # Pasta com ondas Wi-Fi: ficheiros para a rede local.
    g.poly([(18, 46), (40, 46), (46, 54), (82, 54), (82, 82),
            (18, 82)], fill=AMBER)
    g.rect(18, 54, 82, 82, 5, fill=SOFT, outline=None)
    g.arc(50, 40, 10, 215, 325, 6, W)
    g.arc(50, 40, 19, 215, 325, 6, SOFT)
    g.dot(50, 42, 5, ORANGE)


def _ocr_texto(g):
    # Documento com linhas de texto e linha de leitura (scan).
    g.rect(30, 16, 70, 84, 5, fill=SOFT, outline=None)
    for y, x1 in ((32, 62), (44, 62), (68, 54)):
        g.line([(38, y), (x1, y)], 5, DARK)
    g.line([(24, 56), (76, 56)], 6, ORANGE)
    g.dot(24, 56, 5, AMBER)
    g.dot(76, 56, 5, AMBER)


def _microfone(g):
    # Microfone com ondas de som: notas de voz.
    g.rect(42, 14, 58, 52, 8, fill=SOFT, outline=None)
    g.line([(42, 30), (58, 30)], 5, ORANGE)
    g.arc(50, 48, 17, 20, 160, 6, W)
    g.line([(50, 65), (50, 80)], 6)
    g.line([(36, 82), (64, 82)], 6, AMBER)
    g.arc(50, 36, 24, 300, 60, 5, SOFT)


def _raio_bateria(g):
    g.rect(20, 34, 74, 68, 8, fill=SOFT, outline=None)
    g.rect(74, 44, 82, 58, 4, fill=SOFT, outline=None)
    g.poly([(52, 38), (38, 56), (48, 56), (42, 68), (62, 48),
            (52, 48)], fill=ORANGE)


def _saco_loja(g):
    g.poly([(28, 36), (72, 36), (78, 84), (22, 84)], fill=SOFT)
    g.arc(50, 36, 14, 180, 360, 6, W)
    g.dot(50, 60, 8, ORANGE)


def _pasta_lupa(g):
    g.poly([(16, 30), (42, 30), (50, 40), (84, 40), (84, 78),
            (16, 78)], fill=AMBER)
    g.circle(62, 62, 13, fill=None, outline=DARK, w=6)
    g.line([(72, 72), (84, 84)], 7, DARK)


def _agenda_lista(g):
    g.rect(24, 18, 76, 84, 6, fill=SOFT, outline=None)
    g.rect(24, 18, 76, 34, 6, fill=ORANGE, outline=None)
    for y in (46, 60, 74):
        g.dot(36, y, 4, ORANGE)
        g.line([(46, y), (68, y)], 5, DARK)


def _remoto_ecras(g):
    g.rect(14, 24, 58, 62, 5, fill=DARK, outline=W, w=5)
    g.rect(44, 40, 86, 76, 5, fill=SOFT, outline=None)
    g.line([(30, 72), (30, 82)], 5, W)
    g.line([(20, 84), (42, 84)], 5, AMBER)
    g.dot(65, 58, 6, ORANGE)


def _grelha_apps(g):
    for x in (24, 44, 64):
        for y in (24, 44, 64):
            g.rect(x, y, x + 14, y + 14, 4, fill=SOFT, outline=None)
    g.rect(44, 44, 58, 58, 4, fill=ORANGE, outline=None)


def _robo_engrenagem(g):
    g.rect(26, 34, 74, 78, 10, fill=SOFT, outline=None)
    g.line([(50, 34), (50, 20)], 6, W)
    g.dot(50, 16, 6, AMBER)
    g.dot(40, 54, 6, DARK)
    g.dot(60, 54, 6, DARK)
    g.line([(40, 68), (60, 68)], 5, ORANGE)


def _cadeado_escudo(g):
    g.poly([(50, 14), (76, 24), (76, 52), (50, 86), (24, 52),
            (24, 24)], fill=SOFT)
    g.arc(50, 48, 13, 180, 360, 6, DARK)
    g.rect(38, 48, 62, 70, 5, fill=ORANGE, outline=None)
    g.dot(50, 59, 5, DARK)


def _calendario(g):
    # Folha de calendario com argolas e dias marcados.
    g.rect(22, 26, 78, 82, 6, fill=SOFT, outline=None)
    g.rect(22, 26, 78, 42, 6, fill=ORANGE, outline=None)
    g.line([(36, 18), (36, 32)], 6, W)
    g.line([(64, 18), (64, 32)], 6, W)
    for x in (34, 50, 66):
        for y in (54, 68):
            g.dot(x, y, 4, DARK)
    g.dot(50, 54, 5, ORANGE)


def _terminal_touchpad(g):
    # Janela de terminal sobre um touchpad com dedos.
    g.rect(18, 16, 82, 56, 6, fill=DARK, outline=W, w=5)
    g.line([(28, 30), (38, 38), (28, 46)], 6, AMBER)
    g.line([(44, 46), (62, 46)], 6, SOFT)
    g.rect(28, 64, 72, 86, 6, fill=SOFT, outline=None)
    g.dot(42, 75, 4, ORANGE)
    g.dot(58, 75, 4, DARK)


def _sol_nuvem(g):
    # Sol atras de nuvem com gotas: meteorologia.
    g.dot(34, 34, 15, AMBER)
    for x1, y1, x2, y2 in ((34, 10, 34, 16), (12, 34, 18, 34),
                           (18, 18, 22, 22), (50, 18, 46, 22)):
        g.line([(x1, y1), (x2, y2)], 5, AMBER)
    g.dot(42, 58, 16, SOFT)
    g.dot(62, 52, 19, SOFT)
    g.rect(30, 56, 82, 72, 8, fill=SOFT, outline=None)
    for x in (42, 58, 74):
        g.line([(x, 78), (x - 4, 88)], 5, (125, 211, 252, 255))


def _grafico_cpu(g):
    # Grafico de atividade com pulso: monitor do sistema.
    g.rect(16, 20, 84, 80, 6, fill=DARK, outline=W, w=5)
    for y in (36, 50, 64):
        g.line([(22, y), (78, y)], 3, (255, 255, 255, 70))
    g.line([(22, 62), (36, 62), (42, 38), (50, 70), (56, 48),
            (62, 56), (78, 56)], 6, AMBER)
    g.dot(42, 38, 4, ORANGE)


def _pagina_pdf(g):
    # Pagina com canto dobrado, faixa e linhas de texto.
    g.poly([(30, 16), (58, 16), (72, 30), (72, 84), (30, 84)],
           fill=SOFT)
    g.poly([(58, 16), (58, 30), (72, 30)], fill=AMBER)
    g.rect(30, 58, 72, 72, 2, fill=(185, 28, 28, 255), outline=None)
    for y in (38, 47):
        g.line([(38, y), (64, y)], 4, DARK)
    g.line([(38, 65), (56, 65)], 5, W)


def _caixa_zip(g):
    # Caixa de arquivo com fecho (zip) ao centro.
    g.rect(20, 30, 80, 82, 6, fill=SOFT, outline=None)
    g.rect(16, 20, 84, 34, 5, fill=AMBER, outline=None)
    for y in (40, 48, 56, 64):
        g.rect(45, y, 55, y + 5, 2, fill=DARK, outline=None)
    g.circle(50, 76, 5, fill=ORANGE, outline=None)


def _letras_aa(g):
    # "Aa": A grande geometrico + a pequeno.
    g.line([(22, 78), (38, 26), (54, 78)], 7, W)
    g.line([(29, 60), (47, 60)], 6, AMBER)
    g.circle(68, 62, 13, outline=SOFT, w=6)
    g.line([(81, 50), (81, 78)], 6, SOFT)


def _ligar_play(g):
    # Simbolo de ligar com triangulo play: apps de arranque.
    g.arc(50, 54, 27, -55, 235, 7, W)
    g.line([(50, 18), (50, 44)], 7, AMBER)
    g.poly([(44, 58), (44, 76), (60, 67)], fill=SOFT)

def _nota_play(g):
    # Nota musical com triangulo play: leitor de musica.
    g.line([(62, 18), (62, 62)], 7, W)
    g.poly([(62, 18), (84, 26), (84, 40), (62, 32)], fill=AMBER)
    g.dot(50, 66, 13, SOFT)
    g.line([(36, 30), (36, 66)], 6, SOFT)
    g.poly([(20, 38), (20, 58), (36, 48)], fill=ORANGE)


def _foto_moldura(g):
    # Moldura de foto com montanhas, sol e lapis de edicao.
    g.rect(16, 20, 76, 80, 6, fill=SOFT, outline=None)
    g.dot(32, 36, 7, AMBER)
    g.poly([(20, 76), (40, 48), (54, 64), (64, 52),
            (72, 76)], fill=(5, 150, 105, 255))
    g.line([(66, 84), (86, 64)], 7, ORANGE)
    g.poly([(86, 64), (90, 56), (82, 60)], fill=W)


def _cofre_chave(g):
    # Cofre redondo com roda de combinacao e chave.
    g.rect(18, 18, 82, 82, 10, fill=DARK, outline=W, w=6)
    g.circle(50, 50, 19, outline=AMBER, w=7)
    for x1, y1, x2, y2 in ((50, 31, 50, 40), (50, 60, 50, 69),
                           (31, 50, 40, 50), (60, 50, 69, 50)):
        g.line([(x1, y1), (x2, y2)], 6, SOFT)
    g.dot(50, 50, 6, ORANGE)


def _tomate_relogio(g):
    # Tomate pomodoro com relogio e folha.
    g.dot(50, 58, 30, (220, 38, 38, 255))
    g.poly([(50, 30), (38, 18), (50, 24), (62, 18)],
           fill=(22, 163, 74, 255))
    g.circle(50, 58, 17, fill=SOFT, outline=None)
    g.line([(50, 58), (50, 46)], 5, DARK)
    g.line([(50, 58), (59, 63)], 5, DARK)
    g.dot(50, 58, 3, ORANGE)

def _ecra_play(g):
    # Ecra de video com triangulo play e barra de progresso.
    g.rect(14, 22, 86, 72, 8, fill=DARK, outline=W, w=6)
    g.poly([(42, 34), (42, 60), (64, 47)], fill=ORANGE)
    g.line([(20, 80), (80, 80)], 6, SOFT)
    g.line([(20, 80), (52, 80)], 6, AMBER)
    g.dot(52, 80, 5, W)


def _livro_marcador(g):
    # Livro aberto com marcador laranja: leitor de ebooks.
    g.poly([(50, 30), (28, 22), (28, 76), (50, 84)],
           fill=SOFT)
    g.poly([(50, 30), (72, 22), (72, 76), (50, 84)],
           fill=W)
    g.line([(50, 30), (50, 84)], 5, DARK)
    for y in (40, 52, 64):
        g.line([(34, y), (45, y + 3)], 4, (120, 113, 108, 255))
        g.line([(55, y + 3), (66, y)], 4, (120, 113, 108, 255))
    g.poly([(62, 22), (70, 22), (70, 44), (66, 38),
            (62, 44)], fill=ORANGE)


def _setas_troca(g):
    # Duas setas de troca + moeda: conversor unidades/moeda.
    g.line([(24, 36), (68, 36)], 8, W)
    g.poly([(64, 24), (84, 36), (64, 48)], fill=AMBER)
    g.line([(76, 64), (32, 64)], 8, SOFT)
    g.poly([(36, 52), (16, 64), (36, 76)], fill=ORANGE)
    g.circle(50, 50, 9, fill=DARK, outline=AMBER, w=5)
    g.dot(50, 50, 3, AMBER)


def _colchetes_codigo(g):
    # </> de editor de codigo com linhas coloridas.
    g.line([(38, 28), (20, 50), (38, 72)], 8, W)
    g.line([(62, 28), (80, 50), (62, 72)], 8, W)
    g.line([(56, 24), (44, 76)], 7, ORANGE)


def _ramos_git(g):
    # Grafo de ramos/commits do Git.
    g.line([(34, 20), (34, 80)], 7, W)
    g.line([(34, 44), (62, 30), (62, 62)], 7, SOFT)
    g.dot(34, 22, 9, AMBER)
    g.dot(34, 78, 9, W)
    g.dot(62, 64, 9, ORANGE)
    g.dot(62, 30, 8, SOFT)


def _m_seta(g):
    # M de Markdown com seta para baixo (a marca classica).
    g.rect(14, 24, 86, 76, 8, fill=None, outline=W, w=6)
    g.line([(26, 64), (26, 38), (38, 54), (50, 38),
            (50, 64)], 7, W)
    g.line([(66, 38), (66, 58)], 7, ORANGE)
    g.poly([(56, 54), (76, 54), (66, 68)], fill=AMBER)


def _qr_modulos(g):
    # Tres finders + modulos de um codigo QR.
    for x, y in ((20, 20), (62, 20), (20, 62)):
        g.rect(x, y, x + 18, y + 18, 3, fill=W, outline=None)
        g.rect(x + 5, y + 5, x + 13, y + 13, 2, fill=DARK,
               outline=None)
    for x, y in ((62, 62), (74, 62), (62, 74), (50, 50),
                 (74, 74), (50, 26), (26, 50)):
        g.rect(x, y, x + 8, y + 8, 1, fill=SOFT, outline=None)
    g.dot(78, 78, 4, ORANGE)


def _lapis_traco(g):
    # Lapis diagonal + traco ondulado de desenho livre.
    g.line([(30, 70), (68, 32)], 13, AMBER)
    g.poly([(68, 32), (82, 18), (74, 40)], fill=W)
    g.line([(18, 84), (36, 74), (52, 84), (70, 74), (86, 84)],
           6, ORANGE)


def _nos_ligados(g):
    # No central ligado a tres nos: mapa mental.
    g.line([(50, 50), (24, 26)], 6, SOFT)
    g.line([(50, 50), (78, 30)], 6, SOFT)
    g.line([(50, 50), (66, 78)], 6, SOFT)
    g.dot(50, 50, 13, ORANGE)
    g.dot(24, 26, 10, W)
    g.dot(78, 30, 10, AMBER)
    g.dot(66, 78, 10, W)


def _cartoes_pilha(g):
    # Pilha de cartoes de estudo com estrela.
    g.rect(24, 30, 78, 76, 8, fill=SOFT, outline=None)
    g.rect(16, 22, 70, 68, 8, fill=W, outline=None)
    g.line([(26, 36), (60, 36)], 6, DARK)
    g.line([(26, 48), (50, 48)], 6, ORANGE)
    g.dot(58, 58, 7, AMBER)


def _letras_troca(g):
    # A e simbolo de lingua com setas de troca: tradutor.
    g.line([(22, 68), (36, 30), (50, 68)], 8, W)
    g.line([(28, 54), (44, 54)], 6, W)
    g.rect(58, 30, 84, 44, 4, fill=None, outline=AMBER, w=6)
    g.line([(71, 44), (71, 62)], 6, AMBER)
    g.line([(60, 76), (82, 76)], 6, ORANGE)
    g.poly([(76, 68), (88, 76), (76, 84)], fill=ORANGE)



def _cobra_jogos(g):
    # Cobra do Snake em S + maca: pacote de jogos.
    g.line([(24, 30), (58, 30), (58, 54), (34, 54),
            (34, 76), (66, 76)], 13, W)
    g.dot(24, 30, 9, AMBER)
    g.dot(78, 24, 8, ORANGE)


def _lista_check(g):
    g.rect(24, 18, 76, 84, 8, fill=W, outline=None)
    for y in (34, 52, 70):
        g.line([(32, y), (38, y + 6), (48, y - 6)], 6, ORANGE)
        g.line([(54, y), (68, y)], 6, DARK)


def _sino_hora(g):
    g.poly([(50, 18), (70, 42), (74, 68), (26, 68), (30, 42)], fill=AMBER)
    g.dot(50, 78, 8, W)
    g.line([(50, 34), (50, 52), (62, 58)], 6, DARK)


def _pulso_saude(g):
    g.line([(16, 54), (36, 54), (46, 30), (58, 76), (68, 54),
            (86, 54)], 8, W)
    g.dot(86, 54, 6, ORANGE)


GLYPHS = {name[1:]: fn for name, fn in list(globals().items())
          if name.startswith("_") and callable(fn)
          and name not in ("_rgb",)}


def _gradient(size, top, bottom):
    small = Image.new("RGB", (64, 64))
    px = small.load()
    a, b = _rgb(top), _rgb(bottom)
    for y in range(64):
        for x in range(64):
            f = (x + y) / 126.0
            px[x, y] = tuple(int(a[i] + (b[i] - a[i]) * f)
                             for i in range(3))
    return small.resize((size, size), Image.BICUBIC).convert("RGBA")


def make_icon(icon_id, size=256):
    label, _group, top, bottom, glyph = ICONS[icon_id]
    ss = 3
    canvas = size * ss
    unit = canvas / 100.0
    img = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))

    # sombra suave
    shadow = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([7 * unit, 9 * unit, 93 * unit, 95 * unit],
                         radius=22 * unit, fill=(0, 0, 0, 110))
    img.alpha_composite(shadow.filter(
        ImageFilter.GaussianBlur(3.2 * unit)))

    # corpo de vidro com gradiente, recortado no quadrado arredondado
    body = _gradient(canvas, top, bottom)
    mask = Image.new("L", (canvas, canvas), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [6 * unit, 6 * unit, 94 * unit, 94 * unit], radius=22 * unit,
        fill=255)
    img.paste(body, (0, 0), mask)

    overlay = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    # brilho diagonal do vidro + sheen superior
    od.polygon([(6 * unit, 6 * unit), (62 * unit, 6 * unit),
                (30 * unit, 94 * unit), (6 * unit, 94 * unit)],
               fill=(255, 255, 255, 34))
    od.ellipse([-30 * unit, -46 * unit, 74 * unit, 30 * unit],
               fill=(255, 255, 255, 52))
    # escurecer a base para o glifo assentar
    od.rectangle([6 * unit, 72 * unit, 94 * unit, 94 * unit],
                 fill=(0, 0, 0, 36))
    # compor o vidro respeitando a mascara (paste substituiria o
    # gradiente pelos pixeis transparentes/pretos do overlay)
    overlay.putalpha(Image.composite(
        overlay.getchannel("A"),
        Image.new("L", (canvas, canvas), 0), mask))
    img.alpha_composite(overlay)

    d = ImageDraw.Draw(img, "RGBA")
    GLYPHS[glyph](G(d, unit))

    # contorno interior claro + conta laranja C_A (assinatura)
    d.rounded_rectangle([7.2 * unit, 7.2 * unit, 92.8 * unit, 92.8 * unit],
                        radius=21 * unit, outline=(255, 255, 255, 110),
                        width=max(1, round(1.4 * unit)))
    d.ellipse([82.5 * unit, 82.5 * unit, 90.5 * unit, 90.5 * unit],
              fill=ORANGE, outline=(255, 255, 255, 235),
              width=max(1, round(1.6 * unit)))
    return img.resize((size, size), Image.LANCZOS)


def _font(size, bold=False):
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    for path in ("/usr/share/fonts/truetype/dejavu/" + name, name):
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            continue
    return ImageFont.load_default()


def make_grid(path, cols=8, icon=128):
    """Folha de contacto com todos os ícones e nomes (foto da fase)."""
    items = list(ICONS.items())
    rows = (len(items) + cols - 1) // cols
    cell_w, cell_h = icon + 36, icon + 58
    img = Image.new("RGB", (cols * cell_w + 32, rows * cell_h + 96),
                    (24, 14, 8))
    d = ImageDraw.Draw(img)
    d.text((32, 26), "C_A OS — ícones exclusivos (fase 17)",
           font=_font(30, bold=True), fill=(255, 248, 240))
    d.text((32, 62), "%d ícones gerados no build · vidro laranja C_A"
           % len(items), font=_font(18), fill=(255, 179, 122))
    for i, (icon_id, (label, _g, _t, _b, _gl)) in enumerate(items):
        x = 16 + (i % cols) * cell_w
        y = 96 + (i // cols) * cell_h
        ic = make_icon(icon_id, icon)
        img.paste(ic, (x + 18, y), ic)
        d.text((x + cell_w // 2, y + icon + 10), label,
               font=_font(15), fill=(255, 248, 240), anchor="ma")
        d.text((x + cell_w // 2, y + icon + 30), icon_id,
               font=_font(12), fill=(201, 201, 209), anchor="ma")
    img.save(path, "PNG")
    return img.size


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("outdir")
    parser.add_argument("--size", type=int, default=256)
    parser.add_argument("--grid", default=None,
                        help="também escreve a folha de contacto PNG")
    args = parser.parse_args()
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    manifest = {}
    for icon_id, (label, group, _top, _bottom, glyph) in ICONS.items():
        make_icon(icon_id, args.size).save(out / (icon_id + ".png"), "PNG")
        manifest[icon_id] = {"name": label, "group": group,
                             "glyph": glyph, "file": icon_id + ".png",
                             "size": args.size}
    (out / "manifest.json").write_text(
        json.dumps({"version": 1, "icons": manifest},
                   ensure_ascii=False, indent=2, sort_keys=True))
    print("icones:", len(manifest), "->", out)
    if args.grid:
        print("grelha:", args.grid, make_grid(args.grid))


if __name__ == "__main__":
    main()
