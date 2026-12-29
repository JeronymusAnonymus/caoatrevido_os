// Pixlet-Go 3.0 — native browser, no Python.
//
// The original Pixlet-Go (by Miguel / MCAI14) was Python + PySide6.
// This is the same idea rebuilt in C++ on Qt 6 WebEngine (Chromium):
// tabs, address/search bar, bookmarks, history, downloads, zoom,
// find-in-page, private windows and the pixgo:// shortcuts.
// It compiles to a normal native executable for Windows, Linux
// (including C_A OS) and macOS — the user never installs Python.
//
// User data (cookies, history, bookmarks) stays on the device.
// Pixlet-Go never stores passwords: logins live in the sites'
// own cookies inside the Qt WebEngine profile.

#include "url_utils.h"

#include <QAction>
#include <QAuthenticator>
#include <QHBoxLayout>
#include <cstdio>
#include <QApplication>
#include <QCloseEvent>
#include <QDesktopServices>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QFormLayout>
#include <QInputDialog>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QLabel>
#include <QLineEdit>
#include <QListWidget>
#include <QMainWindow>
#include <QMenu>
#include <QMenuBar>
#include <QMessageBox>
#include <QProgressBar>
#include <QPushButton>
#include <QSettings>
#include <QShortcut>
#include <QStandardPaths>
#include <QStatusBar>
#include <QTabWidget>
#include <QToolBar>
#include <QUrl>
#include <QVBoxLayout>
#include <QWebEngineDownloadRequest>
#include <QWebEngineFullScreenRequest>
#include <QWebEnginePage>
#include <QWebEngineProfile>
#include <QWebEngineSettings>
#include <QWebEngineView>
#include <QWidget>

static bool g_english = false;
static QString L(const char *pt, const char *en) {
    return QString::fromUtf8(g_english ? en : pt);
}

static const char *kVersion = "3.0.0";
static const char *kHome = "pixgo://home";

class BrowserWindow;

class BrowserPage : public QWebEnginePage {
    Q_OBJECT
public:
    BrowserPage(QWebEngineProfile *profile, BrowserWindow *window);
    QWebEngineView *createWindow(QWebEnginePage::WebWindowType type) override;

private:
    BrowserWindow *m_window;
};

class BrowserWindow : public QMainWindow {
    Q_OBJECT
public:
    BrowserWindow(QWebEngineProfile *profile, bool isPrivate,
                  const QString &startUrl = QString());

    QWebEngineView *newTab(const QString &url, bool foreground = true);
    QWebEngineView *newWindowView(bool isPrivate);

protected:
    void closeEvent(QCloseEvent *event) override;

private:
    QWebEngineView *currentView() const;
    void navigate(const QString &text);
    void loadAddress(const QString &url);
    QString homeHtml() const;
    void addHistory(const QString &url, const QString &title);
    void toggleBookmark();
    void showListDialog(bool bookmarks);
    void saveSession();
    QString dataFile(const QString &name) const;
    QJsonArray readJsonArray(const QString &name) const;
    void writeJsonArray(const QString &name, const QJsonArray &arr) const;
    void syncAddress();
    void setZoom(double factor);

    QWebEngineProfile *m_profile;
    bool m_private;
    QTabWidget *m_tabs;
    QLineEdit *m_address;
    QProgressBar *m_progress;
    QWidget *m_findBar;
    QLineEdit *m_findText;
    QAction *m_back;
    QAction *m_forward;
    QAction *m_star;
    double m_zoom = 1.0;
    QString m_searchTemplate =
        QStringLiteral("https://duckduckgo.com/?q=%s");
};

BrowserPage::BrowserPage(QWebEngineProfile *profile, BrowserWindow *window)
    : QWebEnginePage(profile, window), m_window(window) {}

QWebEngineView *BrowserPage::createWindow(QWebEnginePage::WebWindowType type) {
    if (type == QWebEnginePage::WebBrowserWindow ||
        type == QWebEnginePage::WebDialog)
        return m_window->newWindowView(false);
    return m_window->newTab(QString(), true);
}

BrowserWindow::BrowserWindow(QWebEngineProfile *profile, bool isPrivate,
                             const QString &startUrl)
    : m_profile(profile), m_private(isPrivate) {
    setWindowTitle(isPrivate ? L("Pixlet-Go — janela privada",
                                 "Pixlet-Go — private window")
                             : QStringLiteral("Pixlet-Go"));
    resize(1180, 760);

    QSettings settings;
    m_searchTemplate = settings
                           .value("searchTemplate", m_searchTemplate)
                           .toString();
    m_zoom = settings.value("zoom", 1.0).toDouble();

    auto *central = new QWidget(this);
    auto *layout = new QVBoxLayout(central);
    layout->setContentsMargins(0, 0, 0, 0);
    layout->setSpacing(0);

    auto *bar = new QToolBar(this);
    bar->setMovable(false);
    m_back = bar->addAction(QStringLiteral("←"));
    m_forward = bar->addAction(QStringLiteral("→"));
    auto *reload = bar->addAction(QStringLiteral("⟳"));
    auto *home = bar->addAction(QStringLiteral("⌂"));
    m_address = new QLineEdit(this);
    m_address->setPlaceholderText(
        L("Escreve um endereço ou pesquisa… (pixgo://home)",
          "Type an address or search… (pixgo://home)"));
    m_address->setClearButtonEnabled(true);
    bar->addWidget(m_address);
    m_star = bar->addAction(QStringLiteral("☆"));
    auto *newTabBtn = bar->addAction(QStringLiteral("＋"));
    layout->addWidget(bar);

    m_tabs = new QTabWidget(this);
    m_tabs->setTabsClosable(true);
    m_tabs->setMovable(true);
    m_tabs->setDocumentMode(true);
    layout->addWidget(m_tabs, 1);

    m_findBar = new QWidget(this);
    auto *findLayout = new QHBoxLayout(m_findBar);
    findLayout->setContentsMargins(8, 4, 8, 4);
    m_findText = new QLineEdit(this);
    m_findText->setPlaceholderText(L("Procurar na página…", "Find in page…"));
    auto *findNext = new QPushButton(L("Seguinte", "Next"), this);
    auto *findClose = new QPushButton(QStringLiteral("✕"), this);
    findLayout->addWidget(m_findText, 1);
    findLayout->addWidget(findNext);
    findLayout->addWidget(findClose);
    m_findBar->hide();
    layout->addWidget(m_findBar);
    setCentralWidget(central);

    m_progress = new QProgressBar(this);
    m_progress->setMaximumWidth(160);
    m_progress->hide();
    statusBar()->addPermanentWidget(m_progress);
    statusBar()->showMessage(
        isPrivate
            ? L("Janela privada: nada fica guardado ao fechar.",
                "Private window: nothing is kept when you close it.")
            : L("Pixlet-Go nativo — sem Python.",
                "Native Pixlet-Go — no Python."));

    // Menus
    auto *fileMenu = menuBar()->addMenu(L("Ficheiro", "File"));
    fileMenu->addAction(L("Novo separador", "New tab"), QKeySequence::New,
                        this, [this] { newTab(QString()); });
    fileMenu->addAction(L("Nova janela privada", "New private window"),
                        QKeySequence("Ctrl+Shift+N"), this, [this] {
                            auto *w = new BrowserWindow(
                                new QWebEngineProfile(qApp), true);
                            w->show();
                        });
    fileMenu->addSeparator();
    fileMenu->addAction(L("Sair", "Quit"), QKeySequence::Quit, qApp,
                        &QApplication::quit);

    auto *goMenu = menuBar()->addMenu(L("Ir", "Go"));
    goMenu->addAction(L("Página inicial Pixlet", "Pixlet home"), this,
                      [this] { navigate(QString::fromLatin1(kHome)); });
    goMenu->addAction("Pixlet Login", this,
                      [this] { navigate("pixgo://login"); });
    goMenu->addAction("Search Motor", this,
                      [this] { navigate("pixgo://search-motor"); });
    goMenu->addAction(L("Favoritos", "Bookmarks"), QKeySequence("Ctrl+B"),
                      this, [this] { showListDialog(true); });
    goMenu->addAction(L("Histórico", "History"), QKeySequence("Ctrl+H"),
                      this, [this] { showListDialog(false); });

    auto *viewMenu = menuBar()->addMenu(L("Ver", "View"));
    viewMenu->addAction(L("Procurar na página", "Find in page"),
                        QKeySequence::Find, this, [this] {
                            m_findBar->show();
                            m_findText->setFocus();
                            m_findText->selectAll();
                        });
    viewMenu->addAction(L("Aumentar zoom", "Zoom in"),
                        QKeySequence::ZoomIn, this,
                        [this] { setZoom(m_zoom + 0.1); });
    viewMenu->addAction(L("Diminuir zoom", "Zoom out"),
                        QKeySequence::ZoomOut, this,
                        [this] { setZoom(m_zoom - 0.1); });
    viewMenu->addAction(L("Zoom normal", "Reset zoom"),
                        QKeySequence("Ctrl+0"), this,
                        [this] { setZoom(1.0); });
    viewMenu->addSeparator();
    viewMenu->addAction(L("Motor de pesquisa…", "Search engine…"), this,
                        [this] {
                            bool ok = false;
                            const QString t = QInputDialog::getText(
                                this, L("Motor de pesquisa", "Search engine"),
                                L("URL com %s no lugar da pesquisa:",
                                  "URL with %s where the query goes:"),
                                QLineEdit::Normal, m_searchTemplate, &ok);
                            if (ok && t.contains("%s")) {
                                m_searchTemplate = t;
                                QSettings().setValue("searchTemplate", t);
                            }
                        });

    auto *helpMenu = menuBar()->addMenu(L("Ajuda", "Help"));
    helpMenu->addAction(L("Sobre o Pixlet-Go", "About Pixlet-Go"), this,
                        [this] {
                            QMessageBox::information(
                                this, "Pixlet-Go",
                                L("Pixlet-Go %1 — navegador nativo em C++/Qt "
                                  "WebEngine, sem Python.\n\n"
                                  "Atalhos: pixgo://home, pixgo://login, "
                                  "pixgo://search-motor, "
                                  "pixgo://developer.\n"
                                  "Os dados ficam neste aparelho; o "
                                  "Pixlet-Go nunca guarda palavras-passe.",
                                  "Pixlet-Go %1 — native C++/Qt WebEngine "
                                  "browser, no Python.\n\n"
                                  "Shortcuts: pixgo://home, pixgo://login, "
                                  "pixgo://search-motor, "
                                  "pixgo://developer.\n"
                                  "Data stays on this device; Pixlet-Go "
                                  "never stores passwords.")
                                    .arg(QString::fromLatin1(kVersion)));
                        });

    connect(m_back, &QAction::triggered, this, [this] {
        if (auto *v = currentView()) v->back();
    });
    connect(m_forward, &QAction::triggered, this, [this] {
        if (auto *v = currentView()) v->forward();
    });
    connect(reload, &QAction::triggered, this, [this] {
        if (auto *v = currentView()) v->reload();
    });
    connect(home, &QAction::triggered, this,
            [this] { navigate(QString::fromLatin1(kHome)); });
    connect(newTabBtn, &QAction::triggered, this,
            [this] { newTab(QString()); });
    connect(m_star, &QAction::triggered, this,
            [this] { toggleBookmark(); });
    connect(m_address, &QLineEdit::returnPressed, this,
            [this] { navigate(m_address->text()); });
    connect(m_tabs, &QTabWidget::tabCloseRequested, this, [this](int i) {
        QWidget *w = m_tabs->widget(i);
        m_tabs->removeTab(i);
        delete w;
        if (m_tabs->count() == 0) newTab(QString());
    });
    connect(m_tabs, &QTabWidget::currentChanged, this,
            [this] { syncAddress(); });
    connect(findNext, &QPushButton::clicked, this, [this] {
        if (auto *v = currentView()) v->findText(m_findText->text());
    });
    connect(m_findText, &QLineEdit::returnPressed, this, [this] {
        if (auto *v = currentView()) v->findText(m_findText->text());
    });
    connect(findClose, &QPushButton::clicked, this, [this] {
        m_findBar->hide();
        if (auto *v = currentView()) v->findText(QString());
    });

    new QShortcut(QKeySequence("Ctrl+T"), this, [this] { newTab(QString()); });
    new QShortcut(QKeySequence("Ctrl+W"), this, [this] {
        if (m_tabs->count() > 1)
            emit m_tabs->tabCloseRequested(m_tabs->currentIndex());
    });
    new QShortcut(QKeySequence("Ctrl+L"), this, [this] {
        m_address->setFocus();
        m_address->selectAll();
    });
    new QShortcut(QKeySequence("Ctrl+D"), this,
                  [this] { toggleBookmark(); });
    new QShortcut(QKeySequence("Alt+Left"), this, [this] {
        if (auto *v = currentView()) v->back();
    });
    new QShortcut(QKeySequence("Alt+Right"), this, [this] {
        if (auto *v = currentView()) v->forward();
    });

    // Downloads go to the user's Downloads folder, with progress.
    // (Once per profile, even with several windows open.)
    if (!m_profile->property("pixletDownloadsWired").toBool()) {
    m_profile->setProperty("pixletDownloadsWired", true);
    connect(m_profile, &QWebEngineProfile::downloadRequested, this,
            [this](QWebEngineDownloadRequest *req) {
                const QString dir = QStandardPaths::writableLocation(
                    QStandardPaths::DownloadLocation);
                req->setDownloadDirectory(dir);
                req->accept();
                statusBar()->showMessage(
                    L("A descarregar %1…", "Downloading %1…")
                        .arg(req->downloadFileName()),
                    8000);
                connect(req, &QWebEngineDownloadRequest::isFinishedChanged,
                        this, [this, req, dir] {
                            if (!req->isFinished()) return;
                            const bool ok =
                                req->state() ==
                                QWebEngineDownloadRequest::DownloadCompleted;
                            statusBar()->showMessage(
                                ok ? L("Download concluído: %1",
                                       "Download finished: %1")
                                         .arg(req->downloadFileName())
                                   : L("Download falhou: %1",
                                       "Download failed: %1")
                                         .arg(req->downloadFileName()),
                                8000);
                            if (ok)
                                QDesktopServices::openUrl(
                                    QUrl::fromLocalFile(dir));
                        });
            });
    }

    if (!startUrl.isEmpty()) {
        newTab(startUrl);
    } else if (!isPrivate &&
               settings.value("restoreTabs", true).toBool()) {
        const QStringList urls =
            settings.value("sessionUrls").toStringList();
        if (urls.isEmpty())
            newTab(QString());
        else
            for (const QString &u : urls) newTab(u, false);
        m_tabs->setCurrentIndex(0);
    } else {
        newTab(QString());
    }
    syncAddress();
}

QWebEngineView *BrowserWindow::currentView() const {
    return qobject_cast<QWebEngineView *>(m_tabs->currentWidget());
}

QWebEngineView *BrowserWindow::newWindowView(bool isPrivate) {
    auto *w = new BrowserWindow(
        isPrivate ? new QWebEngineProfile(qApp) : m_profile, isPrivate,
        QStringLiteral("about:blank"));
    w->show();
    return w->currentView();
}

QWebEngineView *BrowserWindow::newTab(const QString &url, bool foreground) {
    auto *view = new QWebEngineView(this);
    auto *page = new BrowserPage(m_profile, this);
    view->setPage(page);
    view->setZoomFactor(m_zoom);
    const int idx =
        m_tabs->addTab(view, L("Novo separador", "New tab"));
    if (foreground) m_tabs->setCurrentIndex(idx);

    connect(view, &QWebEngineView::titleChanged, this,
            [this, view](const QString &title) {
                const int i = m_tabs->indexOf(view);
                if (i >= 0)
                    m_tabs->setTabText(
                        i, title.isEmpty()
                               ? L("Novo separador", "New tab")
                               : title.left(28));
                if (view == currentView() && !m_private)
                    setWindowTitle(title.isEmpty()
                                       ? QStringLiteral("Pixlet-Go")
                                       : title + " — Pixlet-Go");
            });
    connect(view, &QWebEngineView::iconChanged, this,
            [this, view](const QIcon &icon) {
                const int i = m_tabs->indexOf(view);
                if (i >= 0) m_tabs->setTabIcon(i, icon);
            });
    connect(view, &QWebEngineView::urlChanged, this,
            [this, view](const QUrl &) {
                if (view == currentView()) syncAddress();
            });
    connect(view, &QWebEngineView::loadProgress, this,
            [this, view](int p) {
                if (view != currentView()) return;
                m_progress->setValue(p);
                m_progress->setVisible(p > 0 && p < 100);
            });
    connect(view, &QWebEngineView::loadFinished, this,
            [this, view](bool ok) {
                if (view == currentView()) m_progress->hide();
                if (ok && !m_private)
                    addHistory(view->url().toString(), view->title());
            });
    connect(page, &QWebEnginePage::fullScreenRequested, this,
            [](QWebEngineFullScreenRequest req) { req.accept(); });
    connect(page, &QWebEnginePage::featurePermissionRequested, this,
            [this, page](const QUrl &origin,
                         QWebEnginePage::Feature feature) {
                const auto answer = QMessageBox::question(
                    this, L("Permissão", "Permission"),
                    L("%1 pede acesso a um recurso (câmara/microfone/"
                      "localização/notificações). Permitir?",
                      "%1 asks for a device feature (camera/microphone/"
                      "location/notifications). Allow?")
                        .arg(origin.host()));
                page->setFeaturePermission(
                    origin, feature,
                    answer == QMessageBox::Yes
                        ? QWebEnginePage::PermissionGrantedByUser
                        : QWebEnginePage::PermissionDeniedByUser);
            });
    connect(page, &QWebEnginePage::authenticationRequired, this,
            [this](const QUrl &url, QAuthenticator *auth) {
                bool ok = false;
                const QString user = QInputDialog::getText(
                    this, L("Início de sessão", "Sign in"),
                    L("Utilizador para %1:", "Username for %1:")
                        .arg(url.host()),
                    QLineEdit::Normal, QString(), &ok);
                if (!ok) return;
                const QString pass = QInputDialog::getText(
                    this, L("Início de sessão", "Sign in"),
                    L("Palavra-passe (não fica guardada):",
                      "Password (never stored):"),
                    QLineEdit::Password, QString(), &ok);
                if (!ok) return;
                auth->setUser(user);
                auth->setPassword(pass);
            });

    const QString target =
        url.isEmpty() ? QString::fromLatin1(kHome) : url;
    if (target == QString::fromLatin1(kHome))
        view->setHtml(homeHtml(), QUrl("pixgo://home"));
    else
        view->setUrl(QUrl(QString::fromStdString(pixlet::normalizeAddress(
            target.toStdString(), m_searchTemplate.toStdString()))));
    return view;
}

void BrowserWindow::navigate(const QString &text) {
    auto *view = currentView();
    if (!view) view = newTab(QString());
    const QString t = text.trimmed();
    if (t == QString::fromLatin1(kHome) || t.isEmpty()) {
        view->setHtml(homeHtml(), QUrl("pixgo://home"));
        syncAddress();
        return;
    }
    view->setUrl(QUrl(QString::fromStdString(pixlet::normalizeAddress(
        t.toStdString(), m_searchTemplate.toStdString()))));
}

void BrowserWindow::loadAddress(const QString &url) { navigate(url); }

QString BrowserWindow::homeHtml() const {
    QString cards;
    for (const QJsonValue &v : readJsonArray("bookmarks.json")) {
        const QJsonObject o = v.toObject();
        cards += QStringLiteral(
                     "<a class='card' href='%1'>%2</a>")
                     .arg(o.value("url").toString().toHtmlEscaped(),
                          o.value("title").toString().toHtmlEscaped());
    }
    if (cards.isEmpty())
        cards = QStringLiteral("<p class='hint'>") +
                L("Sem favoritos ainda — prime ☆ numa página.",
                  "No bookmarks yet — press ☆ on a page.") +
                QStringLiteral("</p>");
    return QStringLiteral(R"HTML(
<!doctype html><html><head><meta charset="utf-8">
<title>Pixlet-Go</title><style>
body{font-family:system-ui,sans-serif;margin:0;min-height:100vh;
background:linear-gradient(160deg,#0f172a,#1d4ed8 60%,#38bdf8);color:#fff;
display:flex;flex-direction:column;align-items:center;padding:8vh 20px}
h1{font-size:52px;margin:0} .sub{opacity:.85;margin:6px 0 28px}
form{display:flex;width:min(640px,92vw);background:rgba(255,255,255,.16);
border:1px solid rgba(255,255,255,.35);border-radius:999px;padding:6px;
backdrop-filter:blur(12px)}
input{flex:1;border:0;background:transparent;color:#fff;font-size:18px;
padding:10px 16px;outline:none} input::placeholder{color:#dbeafe}
button{border:0;border-radius:999px;background:#fff;color:#1d4ed8;
font-weight:700;padding:10px 22px;cursor:pointer}
.grid{display:flex;flex-wrap:wrap;gap:12px;justify-content:center;
margin-top:34px;max-width:760px}
.card{background:rgba(255,255,255,.16);border:1px solid rgba(255,255,255,.3);
color:#fff;text-decoration:none;padding:14px 20px;border-radius:16px}
.hint{opacity:.8}
</style></head><body>
<h1>Pixlet-Go</h1><p class="sub">%1</p>
<form action="https://duckduckgo.com/" method="get">
<input name="q" placeholder="%2" autofocus><button>%3</button></form>
<div class="grid">
<a class="card" href="https://pixlet.netlify.app">Pixlet</a>
<a class="card" href="https://pixlet.netlify.app/login">Pixlet Login</a>
<a class="card" href="https://pixlet.netlify.app/search-motor">Search Motor</a>
%4</div></body></html>)HTML")
        .arg(L("O navegador do Miguel — nativo, sem Python.",
               "Miguel's browser — native, no Python."),
             L("Pesquisar ou escrever um endereço…",
               "Search or type an address…"),
             L("Pesquisar", "Search"), cards);
}

QString BrowserWindow::dataFile(const QString &name) const {
    const QString dir =
        QStandardPaths::writableLocation(QStandardPaths::AppDataLocation);
    QDir().mkpath(dir);
    return dir + "/" + name;
}

QJsonArray BrowserWindow::readJsonArray(const QString &name) const {
    QFile f(dataFile(name));
    if (!f.open(QIODevice::ReadOnly)) return {};
    return QJsonDocument::fromJson(f.readAll()).array();
}

void BrowserWindow::writeJsonArray(const QString &name,
                                   const QJsonArray &arr) const {
    QFile f(dataFile(name));
    if (f.open(QIODevice::WriteOnly | QIODevice::Truncate))
        f.write(QJsonDocument(arr).toJson());
}

void BrowserWindow::addHistory(const QString &url, const QString &title) {
    if (url.isEmpty() || url.startsWith("pixgo://") ||
        url.startsWith("data:"))
        return;
    QJsonArray arr = readJsonArray("history.json");
    QJsonArray kept;
    for (const QJsonValue &v : arr)
        if (v.toObject().value("url").toString() != url) kept.append(v);
    QJsonObject entry;
    entry["url"] = url;
    entry["title"] = title.isEmpty() ? url : title;
    kept.prepend(entry);
    while (kept.size() > 500) kept.removeLast();
    writeJsonArray("history.json", kept);
}

void BrowserWindow::toggleBookmark() {
    auto *view = currentView();
    if (!view) return;
    const QString url = view->url().toString();
    if (url.isEmpty() || url.startsWith("pixgo://")) return;
    QJsonArray arr = readJsonArray("bookmarks.json");
    QJsonArray kept;
    bool removed = false;
    for (const QJsonValue &v : arr) {
        if (v.toObject().value("url").toString() == url)
            removed = true;
        else
            kept.append(v);
    }
    if (!removed) {
        QJsonObject entry;
        entry["url"] = url;
        entry["title"] = view->title().isEmpty() ? url : view->title();
        kept.append(entry);
    }
    writeJsonArray("bookmarks.json", kept);
    syncAddress();
    statusBar()->showMessage(
        removed ? L("Favorito removido.", "Bookmark removed.")
                : L("Guardado nos favoritos ☆", "Saved to bookmarks ☆"),
        3000);
}

void BrowserWindow::showListDialog(bool bookmarks) {
    QDialog dlg(this);
    dlg.setWindowTitle(bookmarks ? L("Favoritos", "Bookmarks")
                                 : L("Histórico", "History"));
    dlg.resize(560, 420);
    auto *layout = new QVBoxLayout(&dlg);
    auto *list = new QListWidget(&dlg);
    const QJsonArray arr =
        readJsonArray(bookmarks ? "bookmarks.json" : "history.json");
    for (const QJsonValue &v : arr) {
        const QJsonObject o = v.toObject();
        auto *item = new QListWidgetItem(
            o.value("title").toString() + "\n" +
                o.value("url").toString(),
            list);
        item->setData(Qt::UserRole, o.value("url").toString());
    }
    if (arr.isEmpty())
        list->addItem(L("(vazio)", "(empty)"));
    layout->addWidget(list);
    auto *row = new QHBoxLayout();
    auto *open = new QPushButton(L("Abrir", "Open"), &dlg);
    auto *clear = new QPushButton(L("Limpar tudo", "Clear all"), &dlg);
    row->addWidget(open);
    row->addWidget(clear);
    layout->addLayout(row);
    auto openSelected = [this, list, &dlg] {
        if (auto *item = list->currentItem()) {
            const QString url = item->data(Qt::UserRole).toString();
            if (!url.isEmpty()) {
                dlg.accept();
                navigate(url);
            }
        }
    };
    connect(open, &QPushButton::clicked, &dlg, openSelected);
    connect(list, &QListWidget::itemDoubleClicked, &dlg,
            [openSelected](QListWidgetItem *) { openSelected(); });
    connect(clear, &QPushButton::clicked, &dlg, [this, bookmarks, &dlg] {
        writeJsonArray(bookmarks ? "bookmarks.json" : "history.json", {});
        dlg.accept();
    });
    dlg.exec();
}

void BrowserWindow::syncAddress() {
    auto *view = currentView();
    if (!view) return;
    const QString url = view->url().toString();
    if (!m_address->hasFocus())
        m_address->setText(url == "pixgo://home" ? QString() : url);
    m_back->setEnabled(view->history()->canGoBack());
    m_forward->setEnabled(view->history()->canGoForward());
    bool starred = false;
    for (const QJsonValue &v : readJsonArray("bookmarks.json"))
        if (v.toObject().value("url").toString() == url) starred = true;
    m_star->setText(starred ? QStringLiteral("★") : QStringLiteral("☆"));
}

void BrowserWindow::setZoom(double factor) {
    m_zoom = qBound(0.3, factor, 3.0);
    for (int i = 0; i < m_tabs->count(); ++i)
        if (auto *v = qobject_cast<QWebEngineView *>(m_tabs->widget(i)))
            v->setZoomFactor(m_zoom);
    QSettings().setValue("zoom", m_zoom);
    statusBar()->showMessage(
        L("Zoom %1%", "Zoom %1%").arg(qRound(m_zoom * 100)), 2000);
}

void BrowserWindow::saveSession() {
    if (m_private) return;
    QStringList urls;
    for (int i = 0; i < m_tabs->count(); ++i)
        if (auto *v = qobject_cast<QWebEngineView *>(m_tabs->widget(i))) {
            const QString u = v->url().toString();
            if (!u.isEmpty() && !u.startsWith("data:"))
                urls.append(u);
        }
    QSettings().setValue("sessionUrls", urls);
}

void BrowserWindow::closeEvent(QCloseEvent *event) {
    saveSession();
    QMainWindow::closeEvent(event);
}

int main(int argc, char *argv[]) {
    QApplication app(argc, argv);
    QApplication::setOrganizationName("C_A Studios");
    QApplication::setApplicationName("Pixlet-Go");
    QApplication::setApplicationVersion(QString::fromLatin1(kVersion));

    const QStringList args = app.arguments().mid(1);
    QString startUrl;
    bool isPrivate = false;
    for (int i = 0; i < args.size(); ++i) {
        const QString &a = args[i];
        if (a == "--version" || a == "-v") {
            printf("Pixlet-Go %s (native, C++/Qt WebEngine, no Python)\n",
                   kVersion);
            return 0;
        }
        if (a == "--help" || a == "-h") {
            printf("Uso: Pixlet-Go [--private] [--lang pt|en] [URL]\n");
            return 0;
        }
        if (a == "--private") isPrivate = true;
        else if (a == "--lang" && i + 1 < args.size())
            g_english = args[++i].startsWith("en");
        else if (!a.startsWith("-"))
            startUrl = a;
    }
    if (qEnvironmentVariable("PIXLET_LANG").startsWith("en"))
        g_english = true;

    QWebEngineProfile *profile = nullptr;
    if (isPrivate) {
        profile = new QWebEngineProfile(&app); // off-the-record
    } else {
        profile = new QWebEngineProfile("PixletGo", &app);
        const QString data =
            QStandardPaths::writableLocation(QStandardPaths::AppDataLocation);
        profile->setPersistentStoragePath(data + "/profile");
        profile->setCachePath(data + "/cache");
        profile->setPersistentCookiesPolicy(
            QWebEngineProfile::ForcePersistentCookies);
    }
    // Identify as Pixlet-Go; on C_A OS also carry its identity token
    // (CA_OS_USER_AGENT is set by cao-chromium/cao-pixlet-go there).
    QString ua = profile->httpUserAgent() + " Pixlet-Go/" +
                 QString::fromLatin1(kVersion);
    const QString caUa = qEnvironmentVariable("CA_OS_USER_AGENT");
    if (!caUa.isEmpty() && !ua.contains("C_A OS")) ua += " " + caUa;
    profile->setHttpUserAgent(ua);
    profile->settings()->setAttribute(
        QWebEngineSettings::FullScreenSupportEnabled, true);
    profile->settings()->setAttribute(
        QWebEngineSettings::JavascriptCanOpenWindows, true);
    profile->settings()->setAttribute(
        QWebEngineSettings::LocalStorageEnabled, true);
    profile->settings()->setAttribute(
        QWebEngineSettings::PluginsEnabled, true);

    BrowserWindow window(profile, isPrivate, startUrl);
    window.show();
    return app.exec();
}

#include "main.moc"
