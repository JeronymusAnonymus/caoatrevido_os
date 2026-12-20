// Jogos offline da app C_A OS — sem rede, sem Firebase, sem conta.
// Ficheiro em cache do service worker (sw.js): depois da primeira
// abertura da app, jogam-se mesmo sem internet. Recordes ficam só
// neste aparelho (localStorage).
"use strict";
const $ = (s, r=document) => r.querySelector(s);
const store = {
  get(k, d) { try { const v = localStorage.getItem("cao-jogos-" + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("cao-jogos-" + k, JSON.stringify(v)); } catch {} },
};
function el(tag, cls, text) { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }

// ---------- Snake ----------
function snakeGame(box) {
  box.replaceChildren();
  const info = el("p", "muted small"); const cv = el("canvas", "jogos-canvas");
  cv.width = cv.height = 300; const ctx = cv.getContext("2d");
  const btn = el("button", "button button-primary", "Começar"); btn.type = "button";
  const pad = el("div", "jogos-pad");
  let snake, dir, next, food, timer = null, score = 0;
  const best = () => store.get("snake-best", 0);
  function draw() {
    ctx.fillStyle = "#101014"; ctx.fillRect(0, 0, 300, 300);
    ctx.fillStyle = "#ff7a1a"; ctx.fillRect(food[0]*20+2, food[1]*20+2, 16, 16);
    snake.forEach(([x,y], i) => { ctx.fillStyle = i ? "#37d67a" : "#b6ffd2"; ctx.fillRect(x*20+1, y*20+1, 18, 18); });
    info.textContent = `Pontos: ${score} · Recorde: ${best()}`;
  }
  function place() { do { food = [Math.floor(Math.random()*15), Math.floor(Math.random()*15)]; } while (snake.some(([x,y]) => x===food[0] && y===food[1])); }
  function step() {
    dir = next; const head = [snake[0][0]+dir[0], snake[0][1]+dir[1]];
    if (head[0]<0||head[1]<0||head[0]>14||head[1]>14||snake.some(([x,y])=>x===head[0]&&y===head[1])) {
      clearInterval(timer); timer = null; btn.textContent = "Jogar outra vez";
      if (score > best()) store.set("snake-best", score);
      info.textContent = `Fim do jogo! Pontos: ${score} · Recorde: ${best()}`; return;
    }
    snake.unshift(head);
    if (head[0]===food[0]&&head[1]===food[1]) { score += 10; place(); } else snake.pop();
    draw();
  }
  function turn(x, y) { if (dir && (dir[0] !== -x || dir[1] !== -y)) next = [x, y]; }
  btn.onclick = () => { snake = [[7,7],[6,7],[5,7]]; dir = next = [1,0]; score = 0; place(); draw();
    clearInterval(timer); timer = setInterval(step, 160); btn.textContent = "Recomeçar"; };
  [["↑",0,-1],["←",-1,0],["↓",0,1],["→",1,0]].forEach(([t,x,y]) => {
    const b = el("button", "button jogos-pad-btn", t); b.type = "button";
    b.onclick = () => turn(x, y); pad.append(b);
  });
  let tx=0, ty=0;
  cv.addEventListener("touchstart", e => { tx=e.touches[0].clientX; ty=e.touches[0].clientY; }, {passive:true});
  cv.addEventListener("touchend", e => { const dx=e.changedTouches[0].clientX-tx, dy=e.changedTouches[0].clientY-ty;
    if (Math.abs(dx)>Math.abs(dy)) turn(Math.sign(dx),0); else if (dy) turn(0,Math.sign(dy)); }, {passive:true});
  snake = [[7,7],[6,7],[5,7]]; dir = next = [1,0]; food = [10,7]; draw();
  box.append(info, cv, pad, btn);
}

// ---------- 2048 ----------
function game2048(box) {
  box.replaceChildren();
  const info = el("p", "muted small"); const grid = el("div", "jogos-2048");
  const btn = el("button", "button button-primary", "Novo jogo"); btn.type = "button";
  const pad = el("div", "jogos-pad");
  let cells, score;
  const best = () => store.get("2048-best", 0);
  function spawn() { const free = cells.map((v,i)=>v?null:i).filter(v=>v!==null);
    if (free.length) cells[free[Math.floor(Math.random()*free.length)]] = Math.random()<0.9?2:4; }
  function draw(msg="") { grid.replaceChildren(...cells.map(v => el("div", "jogos-cell" + (v?" v"+Math.min(v,2048):""), v?String(v):"")));
    info.textContent = msg || `Pontos: ${score} · Recorde: ${best()}`; }
  function slide(line) { const a = line.filter(Boolean); let gained = 0;
    for (let i=0;i<a.length-1;i++) if (a[i]===a[i+1]) { a[i]*=2; gained+=a[i]; a.splice(i+1,1); }
    while (a.length<4) a.push(0); return [a, gained]; }
  function move(dx, dy) {
    const before = cells.join(","); let gained = 0;
    for (let k=0;k<4;k++) {
      const idx = [0,1,2,3].map(i => dy ? (dy>0?3-i:i)*4+k : k*4+(dx>0?3-i:i));
      const [line, g] = slide(idx.map(i=>cells[i])); gained += g;
      idx.forEach((pos,i)=>{ cells[pos]=line[i]; });
    }
    if (cells.join(",") !== before) { score += gained; spawn();
      if (score>best()) store.set("2048-best", score);
      const stuck = !cells.includes(0) && ![0,1,2,3].some(r=>[0,1,2].some(c=>cells[r*4+c]===cells[r*4+c+1]||cells[c*4+r]===cells[(c+1)*4+r]));
      draw(stuck ? `Sem movimentos! Pontos: ${score} · Recorde: ${best()}` : "");
    }
  }
  btn.onclick = () => { cells = Array(16).fill(0); score = 0; spawn(); spawn(); draw(); };
  [["↑",0,-1],["←",-1,0],["↓",0,1],["→",1,0]].forEach(([t,x,y]) => {
    const b = el("button", "button jogos-pad-btn", t); b.type = "button";
    b.onclick = () => move(x,y); pad.append(b);
  });
  let tx=0, ty=0;
  grid.addEventListener("touchstart", e => { tx=e.touches[0].clientX; ty=e.touches[0].clientY; }, {passive:true});
  grid.addEventListener("touchend", e => { const dx=e.changedTouches[0].clientX-tx, dy=e.changedTouches[0].clientY-ty;
    if (Math.max(Math.abs(dx),Math.abs(dy))<24) return;
    if (Math.abs(dx)>Math.abs(dy)) move(Math.sign(dx),0); else move(0,Math.sign(dy)); }, {passive:true});
  btn.onclick(); box.append(info, grid, pad, btn);
}

// ---------- Memória ----------
function memoryGame(box) {
  box.replaceChildren();
  const info = el("p", "muted small"); const grid = el("div", "jogos-memoria");
  const btn = el("button", "button button-primary", "Baralhar e jogar"); btn.type = "button";
  let open = [], matched = 0, tries = 0, lock = false;
  function start() {
    const faces = ["🍎","🚀","🐱","⚽","🎸","🌙","🍕","🚗"];
    const deck = [...faces, ...faces].sort(() => Math.random()-0.5);
    open = []; matched = 0; tries = 0; lock = false;
    info.textContent = "Encontra os 8 pares!";
    grid.replaceChildren(...deck.map(face => {
      const c = el("button", "jogos-carta", "?"); c.type = "button"; c.dataset.face = face;
      c.onclick = () => {
        if (lock || c.disabled || open.includes(c)) return;
        c.textContent = face; c.classList.add("aberta"); open.push(c);
        if (open.length === 2) { tries++;
          if (open[0].dataset.face === open[1].dataset.face) {
            open.forEach(x => { x.disabled = true; x.classList.add("par"); });
            matched++; open = [];
            info.textContent = matched === 8 ? `Ganhaste em ${tries} tentativas! 🎉` : `Pares: ${matched}/8 · Tentativas: ${tries}`;
          } else { lock = true; const [a,b] = open; open = [];
            setTimeout(() => { [a,b].forEach(x => { x.textContent = "?"; x.classList.remove("aberta"); }); lock = false; }, 700);
            info.textContent = `Pares: ${matched}/8 · Tentativas: ${tries}`;
          } }
      };
      return c;
    }));
  }
  btn.onclick = start; start(); box.append(info, grid, btn);
}

// ---------- Galo vs computador ----------
function galoGame(box) {
  box.replaceChildren();
  const info = el("p", "muted small"); const grid = el("div", "jogos-galo");
  const btn = el("button", "button button-primary", "Novo jogo"); btn.type = "button";
  const LINES = [[0,1,2],[3,4,5],[6,7,8],[0,3,6],[1,4,7],[2,5,8],[0,4,8],[2,4,6]];
  let board, over;
  const winner = b => { for (const l of LINES) if (b[l[0]] && b[l[0]]===b[l[1]] && b[l[1]]===b[l[2]]) return b[l[0]]; return b.every(Boolean) ? "empate" : null; };
  function minimax(b, me) { const w = winner(b); if (w) return w==="O"?10:w==="X"?-10:0;
    let best = me ? -99 : 99;
    b.forEach((v,i) => { if (!v) { b[i] = me?"O":"X"; const s = minimax(b,!me); b[i]=""; best = me?Math.max(best,s):Math.min(best,s); } });
    return best; }
  function draw(msg) { grid.replaceChildren(...board.map((v,i) => {
      const c = el("button", "jogos-casa", v); c.type = "button"; c.disabled = over || !!v;
      c.onclick = () => { board[i] = "X"; let w = winner(board);
        if (!w) { let bi=-1, bs=-99; board.forEach((x,j)=>{ if(!x){ board[j]="O"; const s=minimax(board,false); board[j]=""; if(s>bs){bs=s;bi=j;} } });
          board[bi] = "O"; w = winner(board); }
        over = !!w;
        draw(w==="X" ? "Ganhaste! 🎉" : w==="O" ? "O computador ganhou. Tenta outra vez!" : w ? "Empate!" : "A tua vez (X)");
      };
      return c; }));
    info.textContent = msg; }
  btn.onclick = () => { board = Array(9).fill(""); over = false; draw("A tua vez (X) — o computador é o O."); };
  btn.onclick(); box.append(info, grid, btn);
}

// ---------- Simon (sequencia de cores) ----------
function simonGame(box) {
  box.replaceChildren();
  const info = el("p", "muted small", "Memoriza a sequencia e repete-a.");
  const grid = el("div", "jogos-simon");
  const btn = el("button", "button button-primary", "Comecar"); btn.type = "button";
  const CORES = ["#37d67a", "#ff5252", "#ffd23f", "#4da3ff"];
  let seq = [], pos = 0, aMostrar = false;
  const botoes = CORES.map((c, i) => { const b = el("button", "jogos-simon-btn"); b.type = "button";
    b.style.background = c; b.setAttribute("aria-label", "Cor " + (i + 1));
    b.onclick = () => { if (aMostrar || !seq.length) return; flash(i);
      if (i === seq[pos]) { pos++;
        if (pos === seq.length) { info.textContent = "Boa! Nivel " + seq.length + " feito.";
          if (seq.length > store.get("simon-best", 0)) store.set("simon-best", seq.length);
          setTimeout(proximo, 700); }
      } else { info.textContent = "Falhaste no nivel " + seq.length + ". Recorde: " + store.get("simon-best", 0);
        seq = []; btn.textContent = "Jogar outra vez"; } };
    grid.append(b); return b; });
  function flash(i) { botoes[i].classList.add("aceso"); setTimeout(() => botoes[i].classList.remove("aceso"), 320); }
  function mostrar() { aMostrar = true; info.textContent = "Observa... nivel " + seq.length;
    seq.forEach((c, i) => setTimeout(() => flash(c), 450 * (i + 1)));
    setTimeout(() => { aMostrar = false; pos = 0; info.textContent = "A tua vez! Repete " + seq.length + "."; }, 450 * seq.length + 500); }
  function proximo() { seq.push(Math.floor(Math.random() * 4)); mostrar(); }
  btn.onclick = () => { seq = []; btn.textContent = "Recomecar"; proximo(); };
  box.append(info, grid, btn);
}

// ---------- Reflexo ----------
function reflexoGame(box) {
  box.replaceChildren();
  const info = el("p", "muted small", "Espera pelo verde e toca o mais rapido que conseguires.");
  const alvo = el("button", "jogos-reflexo", "Toca para comecar"); alvo.type = "button";
  let estado = "parado", timer = null, inicio = 0;
  alvo.onclick = () => {
    if (estado === "parado" || estado === "feito") { estado = "espera";
      alvo.textContent = "Espera pelo verde..."; alvo.className = "jogos-reflexo espera";
      timer = setTimeout(() => { estado = "ja"; inicio = performance.now();
        alvo.textContent = "TOCA!"; alvo.className = "jogos-reflexo ja"; }, 900 + Math.random() * 2600);
    } else if (estado === "espera") { clearTimeout(timer); estado = "parado";
      alvo.textContent = "Cedo demais! Toca para tentar outra vez."; alvo.className = "jogos-reflexo";
    } else if (estado === "ja") { const ms = Math.round(performance.now() - inicio); estado = "feito";
      const best = store.get("reflexo-best", 0);
      if (!best || ms < best) store.set("reflexo-best", ms);
      alvo.textContent = ms + " ms! Recorde: " + store.get("reflexo-best", ms) + " ms. Toca outra vez.";
      alvo.className = "jogos-reflexo"; } };
  box.append(info, alvo);
}

const GAMES = [
  ["🐍 Snake", "Come e cresce, sem bater.", snakeGame],
  ["🔢 2048", "Junta números até ao 2048.", game2048],
  ["🃏 Memória", "Encontra os pares de cartas.", memoryGame],
  ["⭕ Galo vs PC", "Jogo do galo contra o computador.", galoGame],
  ["🎨 Simon", "Memoriza a sequencia de cores.", simonGame],
  ["⚡ Reflexo", "Toca quando ficar verde.", reflexoGame],
];
function init() {
  const host = $("#jogos-offline"); if (!host) return;
  const status = $("#jogos-offline-status");
  const update = () => { if (status) status.textContent = navigator.onLine
    ? "Estás online — os jogos ficam guardados na cache para quando não houver rede."
    : "Sem rede — a jogar da cache, como deve ser. 📴"; };
  addEventListener("online", update); addEventListener("offline", update); update();
  const menu = el("div", "jogos-menu"); const stage = el("div", "jogos-palco");
  GAMES.forEach(([name, desc, fn]) => {
    const b = el("button", "button jogos-opcao"); b.type = "button";
    b.append(el("strong", null, name), el("span", "muted small", desc));
    b.onclick = () => { menu.querySelectorAll("button").forEach(x => x.classList.remove("ativa"));
      b.classList.add("ativa"); fn(stage); stage.scrollIntoView({behavior:"smooth", block:"nearest"}); };
    menu.append(b);
  });
  host.append(menu, stage);
}
if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init); else init();
