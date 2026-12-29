/*
 * C_A OS - setup.exe da ISO (preparacao dual-boot a partir do Windows)
 * ====================================================================
 * Porta de entrada honesta e pequena (Win32 puro, sem Python, sem rede):
 * mostra os avisos em portugues/ingles e abre o preparador oficial
 * (C_A-OS-Setup\Instalar-CA-OS.ps1, o prototipo sem-pen 0.1) nos modos
 * Verificar / Preparar / Desfazer. Quem mexe em particoes e o .ps1, com
 * as regras duras dele: preflight UEFI/GPT/ESP, recusa BitLocker,
 * copia BCD + ponto de restauro, encolhe o C: so com Resize-Partition,
 * particao CAO-INSTALL, arranque UEFI de uma so vez, Desfazer.
 *
 * Este .exe NAO faz progresso a fingir, NAO descarrega nada e NAO toca
 * em discos. Se o .ps1 nao estiver ao lado, diz isso e para.
 *
 * SmartScreen: enquanto nao houver assinatura SignPath + reputacao, o
 * Windows pode mostrar "O Windows protegeu o seu PC". Isto e dito na
 * janela e no README-SETUP.txt - nunca escondido. So correr a partir
 * da ISO oficial (SHA-256 conferido).
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <string.h>
#include <wchar.h>

static int g_en; /* 1 = ingles, 0 = portugues */

static const wchar_t *T(const wchar_t *pt, const wchar_t *en) {
    return g_en ? en : pt;
}

static void dir_of_self(wchar_t *out, size_t cap) {
    DWORD n = GetModuleFileNameW(NULL, out, (DWORD)cap);
    if (n == 0 || n >= cap) { out[0] = L'.'; out[1] = 0; return; }
    wchar_t *slash = wcsrchr(out, L'\\');
    if (slash) *slash = 0;
}

static int exists(const wchar_t *path) {
    return GetFileAttributesW(path) != INVALID_FILE_ATTRIBUTES;
}

/* Procura o preparador: <iso>\C_A-OS-Setup\Instalar-CA-OS.ps1 ou ao lado. */
static int find_ps1(wchar_t *out, size_t cap, wchar_t *root, size_t rcap) {
    wchar_t dir[MAX_PATH];
    dir_of_self(dir, MAX_PATH);
    wcsncpy(root, dir, rcap - 1); root[rcap - 1] = 0;
    _snwprintf(out, cap, L"%s\\C_A-OS-Setup\\Instalar-CA-OS.ps1", dir);
    if (exists(out)) return 1;
    _snwprintf(out, cap, L"%s\\Instalar-CA-OS.ps1", dir);
    if (exists(out)) return 1;
    return 0;
}

static void launch(const wchar_t *extra) {
    wchar_t ps1[MAX_PATH], root[MAX_PATH], args[2048];
    if (!find_ps1(ps1, MAX_PATH, root, MAX_PATH)) {
        MessageBoxW(NULL,
            T(L"Nao encontrei o preparador (C_A-OS-Setup\\Instalar-CA-OS.ps1) ao lado deste setup.exe.\r\n\r\n"
              L"Abre o setup.exe a partir da ISO oficial do C_A OS montada no Windows (ou da pasta completa da ISO), nao uma copia solta do setup.exe. Nada foi alterado.",
              L"I could not find the preparation script (C_A-OS-Setup\\Instalar-CA-OS.ps1) next to this setup.exe.\r\n\r\n"
              L"Run setup.exe from the official C_A OS ISO mounted in Windows (or from the full ISO folder), not from a lone copy of setup.exe. Nothing was changed."),
            L"C_A OS setup", MB_OK | MB_ICONERROR);
        return;
    }
    /* -FonteLocal: usar os ficheiros live/EFI desta ISO montada em vez de
       descarregar 1,5 GB outra vez. O .ps1 valida presenca/tamanho e
       confere hashes copia a copia; a integridade da ISO confere-se pelo
       SHA-256 oficial antes de montar (README-SETUP.txt). */
    wchar_t live[MAX_PATH];
    _snwprintf(live, MAX_PATH, L"%s\\live\\filesystem.squashfs", root);
    if (exists(live))
        _snwprintf(args, 2048,
            L"-NoProfile -ExecutionPolicy Bypass -File \"%s\" -FonteLocal \"%s\" %s",
            ps1, root, extra);
    else
        _snwprintf(args, 2048,
            L"-NoProfile -ExecutionPolicy Bypass -File \"%s\" %s", ps1, extra);
    HINSTANCE r = ShellExecuteW(NULL, L"open", L"powershell.exe", args, root,
                                SW_SHOWNORMAL);
    if ((INT_PTR)r <= 32)
        MessageBoxW(NULL,
            T(L"Nao consegui abrir o PowerShell do Windows. Nada foi alterado.",
              L"I could not open Windows PowerShell. Nothing was changed."),
            L"C_A OS setup", MB_OK | MB_ICONERROR);
}

#define IDC_CHECK 101
#define IDC_VERIFY 102
#define IDC_PREPARE 103
#define IDC_UNDO 104
#define IDC_LANG 105

static HWND g_check, g_prepare, g_text;
static wchar_t g_body_pt[4096], g_body_en[4096];

static void fill_texts(void) {
    wcscpy(g_body_pt,
        L"Instalar o C_A OS ao lado do Windows (dual-boot), a partir desta ISO.\r\n\r\n"
        L"O Windows NAO e apagado e continua a ser o arranque por defeito. "
        L"O preparador verifica primeiro o PC (UEFI, GPT, espaco, BitLocker) e para sem alterar nada se algo nao servir. "
        L"Com BitLocker/encriptacao ativa no C: ele RECUSA - nunca suspende nem desencripta por ti.\r\n\r\n"
        L"ANTES DE PREPARAR:\r\n"
        L"1. Copia de seguranca dos ficheiros importantes (fora deste PC).\r\n"
        L"2. Chave de recuperacao da conta Microsoft/BitLocker guardada.\r\n"
        L"3. PC ligado a corrente; guarda o trabalho e fecha programas.\r\n"
        L"4. Prototipo: primeiro numa VM ou PC de teste que possas recuperar. "
        L"Nunca estrear no PC da clinica, do trabalho ou de um amigo.\r\n\r\n"
        L"Comeca por \"Verificar o PC\": nao altera nada e diz se este PC serve. "
        L"Depois de preparar, ha um botao Desfazer que remove a preparacao e devolve o espaco ao C:.\r\n\r\n"
        L"SmartScreen: este setup ainda nao tem assinatura digital reconhecida, por isso o Windows pode mostrar "
        L"\"O Windows protegeu o seu PC\". So continua se esta ISO veio do link oficial do C_A OS e conferiste o SHA-256 "
        L"(README-SETUP.txt). Nesse caso: Mais informacoes -> Executar mesmo assim.");
    wcscpy(g_body_en,
        L"Install C_A OS next to Windows (dual-boot), from this ISO.\r\n\r\n"
        L"Windows is NOT erased and stays the default boot. "
        L"The preparation tool checks the PC first (UEFI, GPT, free space, BitLocker) and stops without changing anything if something does not fit. "
        L"If BitLocker/device encryption is on for C:, it REFUSES - it never suspends or decrypts for you.\r\n\r\n"
        L"BEFORE PREPARING:\r\n"
        L"1. Back up important files (outside this PC).\r\n"
        L"2. Save your Microsoft account / BitLocker recovery key.\r\n"
        L"3. Plug the PC into power; save work and close programs.\r\n"
        L"4. Prototype: first in a VM or a test PC you can recover. "
        L"Never first-try it on a clinic, work or a friend's PC.\r\n\r\n"
        L"Start with \"Check this PC\": it changes nothing and says whether this PC qualifies. "
        L"After preparing, an Undo button removes the preparation and gives the space back to C:.\r\n\r\n"
        L"SmartScreen: this setup does not yet have a recognized digital signature, so Windows may show "
        L"\"Windows protected your PC\". Only continue if this ISO came from the official C_A OS link and you checked its SHA-256 "
        L"(README-SETUP.txt). Then: More info -> Run anyway.\r\n\r\n"
        L"Note: the preparation window itself is currently in Portuguese; README-SETUP.txt translates every button.");
}

static LRESULT CALLBACK wndproc(HWND hwnd, UINT msg, WPARAM wp, LPARAM lp) {
    switch (msg) {
    case WM_COMMAND:
        switch (LOWORD(wp)) {
        case IDC_CHECK:
            EnableWindow(g_prepare,
                SendMessageW(g_check, BM_GETCHECK, 0, 0) == BST_CHECKED);
            return 0;
        case IDC_VERIFY: launch(L"-Verificar"); return 0;
        case IDC_PREPARE: launch(L""); return 0;
        case IDC_UNDO: launch(L"-Desfazer"); return 0;
        case IDC_LANG:
            g_en = !g_en;
            SetWindowTextW(g_text, g_en ? g_body_en : g_body_pt);
            return 0;
        }
        break;
    case WM_DESTROY:
        PostQuitMessage(0);
        return 0;
    }
    return DefWindowProcW(hwnd, msg, wp, lp);
}

/* -municode (build-setup.sh) liga o arranque wWinMainCRTStartup, que
   chama wWinMain: com WinMain o link falha ("undefined reference to
   wWinMain") e a ISO #7 morreu aqui, depois de instalar o mingw. */
int WINAPI wWinMain(HINSTANCE inst, HINSTANCE prev, LPWSTR cmd, int show) {
    (void)prev; (void)cmd;
    LANGID lang = GetUserDefaultUILanguage();
    g_en = (PRIMARYLANGID(lang) != LANG_PORTUGUESE);
    fill_texts();

    WNDCLASSW wc = {0};
    wc.lpfnWndProc = wndproc;
    wc.hInstance = inst;
    wc.hCursor = LoadCursorW(NULL, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.lpszClassName = L"CAOSSetup";
    RegisterClassW(&wc);

    HWND hwnd = CreateWindowExW(0, L"CAOSSetup",
        L"C_A OS - setup (dual-boot)",
        WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX,
        CW_USEDEFAULT, CW_USEDEFAULT, 680, 560, NULL, NULL, inst, NULL);
    if (!hwnd) return 1;

    HFONT font = (HFONT)GetStockObject(DEFAULT_GUI_FONT);
    g_text = CreateWindowExW(WS_EX_CLIENTEDGE, L"EDIT",
        g_en ? g_body_en : g_body_pt,
        WS_CHILD | WS_VISIBLE | WS_VSCROLL | ES_MULTILINE | ES_READONLY,
        16, 16, 632, 360, hwnd, NULL, inst, NULL);
    SendMessageW(g_text, WM_SETFONT, (WPARAM)font, TRUE);

    g_check = CreateWindowExW(0, L"BUTTON",
        T(L"Fiz copia de seguranca e percebi: prototipo, primeiro num PC de teste/VM.",
          L"I made a backup and I understand: prototype, test PC/VM first."),
        WS_CHILD | WS_VISIBLE | BS_AUTOCHECKBOX,
        16, 388, 632, 28, hwnd, (HMENU)IDC_CHECK, inst, NULL);
    SendMessageW(g_check, WM_SETFONT, (WPARAM)font, TRUE);

    struct { int id; const wchar_t *pt; const wchar_t *en; int x; int w; } btns[] = {
        { IDC_VERIFY,  L"Verificar o PC (nao altera nada)", L"Check this PC (changes nothing)", 16, 230 },
        { IDC_PREPARE, L"Preparar dual-boot...",           L"Prepare dual-boot...",             256, 190 },
        { IDC_UNDO,    L"Desfazer preparacao",             L"Undo preparation",                 456, 192 },
        { IDC_LANG,    L"English",                         L"Portugues",                        556, 92 },
    };
    for (size_t i = 0; i < sizeof(btns) / sizeof(btns[0]); i++) {
        int y = (btns[i].id == IDC_LANG) ? 472 : 428;
        HWND b = CreateWindowExW(0, L"BUTTON", T(btns[i].pt, btns[i].en),
            WS_CHILD | WS_VISIBLE | BS_PUSHBUTTON,
            btns[i].x, y, btns[i].w, 36, hwnd, (HMENU)(INT_PTR)btns[i].id,
            inst, NULL);
        SendMessageW(b, WM_SETFONT, (WPARAM)font, TRUE);
        if (btns[i].id == IDC_PREPARE) {
            g_prepare = b;
            EnableWindow(b, FALSE); /* so depois da caixa de copia */
        }
    }
    ShowWindow(hwnd, show);
    UpdateWindow(hwnd);
    MSG m;
    while (GetMessageW(&m, NULL, 0, 0) > 0) {
        TranslateMessage(&m);
        DispatchMessageW(&m);
    }
    return 0;
}
