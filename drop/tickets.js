/* Кошелёк билетов 🎟 — общий для всех интерактивов.
 *
 * Все тренажёры живут на одном origin (GitHub Pages), поэтому localStorage
 * у них общий: билеты суммируются между интерактивами сами — прошёл один
 * квиз, потом другой, и в кошельке лежит сумма. Ребёнок бежит к папе,
 * показывает билеты, папа решает, сколько минут стоит один билет, и
 * добавляет время в Family Link. Обмен — только по секретному коду папы.
 *
 * Подключение в интерактиве (3 строки):
 *   1) <script src="tickets.js"></script> до основного <script>
 *   2) на финальном экране: earned = QRT.calc(acc, WEIGHT)  // acc = точность 0..1
 *   3) вставить в HTML финала: QRT.card({earned: earned, topic: TOPIC, weight: WEIGHT})
 *      card() сама начисляет earned в кошелёк (один раз за прохождение);
 *      если финал перерисовывается без нового прохождения — noEarn: true.
 *
 * Для папы (в консоли веб-вью или на странице):
 *   QRT.setPin('1234') — задать/сменить код, если забылся
 *   QRT.reset()        — обнулить кошелёк совсем (разобраться с балансом)
 *   QRT.balance()      — сколько билетов сейчас
 */
(function () {
  'use strict';

  var KEY = 'qrTickets.v1';      // сам кошелёк
  var PIN_KEY = 'qrTickets.pin'; // секретный код папы
  var MAX_LOG = 40;

  /* ---------- хранилище (localStorage с запасным вариантом в памяти) ---------- */

  var memStore = {};
  var storageOk = (function () {
    try {
      window.localStorage.setItem('qrTickets.probe', '1');
      window.localStorage.removeItem('qrTickets.probe');
      return true;
    } catch (e) { return false; }
  })();

  function rawGet(k) { return storageOk ? window.localStorage.getItem(k) : (memStore[k] || null); }
  function rawSet(k, v) { if (storageOk) { window.localStorage.setItem(k, v); } else { memStore[k] = v; } }

  function load() {
    try {
      var w = JSON.parse(rawGet(KEY) || 'null');
      if (w && typeof w.balance === 'number') {
        w.earned = w.earned || 0;
        w.cashed = w.cashed || 0;
        w.log = w.log || [];
        w.lastKey = w.lastKey || null;
        return w;
      }
    } catch (e) {}
    return { balance: 0, earned: 0, cashed: 0, log: [], lastKey: null };
  }

  function save(w) {
    try { rawSet(KEY, JSON.stringify(w)); } catch (e) {}
  }

  function loadPin() {
    try {
      var p = JSON.parse(rawGet(PIN_KEY) || 'null');
      if (p && p.code) return String(p.code);
    } catch (e) {}
    return null;
  }

  function savePin(code) {
    try { rawSet(PIN_KEY, JSON.stringify({ code: String(code), set: Date.now() })); } catch (e) {}
  }

  function log(w, entry) {
    w.log.unshift({ ts: Date.now(), text: entry });
    if (w.log.length > MAX_LOG) w.log.length = MAX_LOG;
  }

  function fmtDate(ts) {
    var d = new Date(ts);
    var p = function (n) { return (n < 10 ? '0' : '') + n; };
    return p(d.getDate()) + '.' + p(d.getMonth() + 1) + ' ' + p(d.getHours()) + ':' + p(d.getMinutes());
  }

  /* ---------- публичное API ---------- */

  /* Билеты за прохождение: 10 × вес сложности × точность.
     Вес — «значимость» интерактива: 1 = обычный тренажёр, 2 = урок-квест,
     3 = самый сложный. Идеальное прохождение урока с весом 2 = 20 билетов.
     Хоть что-то за сам факт финиша: минимум 1 билет. */
  function calc(acc, weight) {
    var a = Math.max(0, Math.min(1, Number(acc) || 0));
    var w = Math.max(0.5, Number(weight) || 1);
    return Math.max(1, Math.round(10 * w * a));
  }

  function balance() { return load().balance; }

  function earn(n, topic, weight) {
    n = Math.max(0, Math.round(Number(n) || 0));
    if (!n) return load().balance;
    var w = load();
    w.balance += n;
    w.earned += n;
    var chip = weight && weight > 1 ? ' (×' + weight + ')' : '';
    log(w, '+' + n + ' 🎟 · ' + (topic || 'тренажёр') + chip);
    save(w);
    return w.balance;
  }

  function setPin(code) {
    savePin(String(code).replace(/\D/g, '').slice(0, 4) || '0000');
  }

  function reset() {
    save({ balance: 0, earned: 0, cashed: 0, log: [], lastKey: null });
  }

  /* ---------- стили (инъекция один раз, префикс qrT- чтобы не мешать стилям страниц) ---------- */

  var CSS = [
    '.qrT-card{margin-top:10px;background:#FEF08A;border:3px solid #000;border-radius:16px;',
    'box-shadow:5px 5px 0 #000;padding:12px;text-align:center;font-family:ui-rounded,"SF Pro Rounded","Segoe UI",system-ui,sans-serif;color:#000}',
    '.qrT-stub{display:flex;align-items:stretch;background:#fff;border:3px solid #000;border-radius:12px;overflow:hidden}',
    '.qrT-stubL{flex:1;padding:10px 8px;border-right:3px dashed #000}',
    '.qrT-stubL b{font-size:34px;font-weight:900;letter-spacing:-1px;line-height:1.05;display:block}',
    '.qrT-stubL span{display:block;font-size:10px;font-weight:800;opacity:.55;margin-top:2px;letter-spacing:.5px}',
    '.qrT-stubR{flex:0 0 auto;display:flex;flex-direction:column;justify-content:center;gap:4px;padding:10px 12px}',
    '.qrT-chip{font-size:11px;font-weight:900;background:#DDD6FE;border:2px solid #000;border-radius:8px;padding:2px 8px}',
    '.qrT-wallet{margin-top:8px;font-size:13px;font-weight:800}',
    '.qrT-wallet b{font-size:16px}',
    '.qrT-hint{margin-top:4px;font-size:10.5px;font-weight:700;opacity:.55;line-height:1.45}',
    '.qrT-btn{display:block;width:100%;margin-top:9px;background:#fff;border:3px solid #000;border-radius:14px;',
    'box-shadow:4px 4px 0 #000;padding:11px 10px;font:inherit;font-size:15px;font-weight:900;cursor:pointer;',
    '-webkit-tap-highlight-color:transparent;transition:transform .07s ease,box-shadow .07s ease}',
    '.qrT-btn:active{transform:translate(3px,3px);box-shadow:1px 1px 0 #000}',
    '.qrT-mini{background:transparent;border:none;padding:2px 6px;font:inherit;font-size:11px;font-weight:800;opacity:.6;text-decoration:underline;cursor:pointer}',
    /* модалка обмена */
    '.qrT-ov{position:fixed;inset:0;z-index:2147483000;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center;padding:18px;',
    'font-family:ui-rounded,"SF Pro Rounded","Segoe UI",system-ui,sans-serif;color:#000}',
    '.qrT-panel{width:100%;max-width:340px;background:#FFFDF7;border:3px solid #000;border-radius:20px;box-shadow:6px 6px 0 #000;',
    'padding:16px;text-align:center;position:relative;animation:qrTpop .18s ease}',
    '@keyframes qrTpop{from{transform:scale(.92);opacity:0}to{transform:none;opacity:1}}',
    '.qrT-x{position:absolute;top:8px;right:10px;border:none;background:transparent;font:inherit;font-size:18px;font-weight:900;cursor:pointer;opacity:.45;padding:2px 6px}',
    '.qrT-title{font-size:17px;font-weight:900;letter-spacing:-.3px;margin-bottom:4px}',
    '.qrT-sub{font-size:12px;font-weight:700;opacity:.6;line-height:1.45;margin-bottom:12px}',
    '.qrT-digits{display:flex;justify-content:center;gap:8px;margin-bottom:14px}',
    '.qrT-digit{width:42px;height:52px;border:3px solid #000;border-radius:12px;background:#fff;display:flex;align-items:center;justify-content:center;',
    'font-size:26px;font-weight:900}',
    '.qrT-digit.on{background:#FEF08A}',
    '.qrT-pad{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}',
    '.qrT-key{border:3px solid #000;border-radius:12px;background:#DDD6FE;box-shadow:3px 3px 0 #000;padding:12px 0;',
    'font:inherit;font-size:22px;font-weight:900;cursor:pointer;-webkit-tap-highlight-color:transparent;transition:transform .06s ease,box-shadow .06s ease}',
    '.qrT-key:active{transform:translate(2px,2px);box-shadow:1px 1px 0 #000}',
    '.qrT-key.fn{background:#A7F3D0;font-size:16px}',
    '.qrT-shake{animation:qrTshake .3s ease}',
    '@keyframes qrTshake{0%,100%{transform:translateX(0)}25%{transform:translateX(-8px)}75%{transform:translateX(8px)}}',
    '.qrT-big{font-size:52px;font-weight:900;letter-spacing:-2px;margin:6px 0}',
    '.qrT-hist{max-height:210px;overflow:auto;text-align:left;background:#fff;border:3px solid #000;border-radius:12px;padding:8px 10px;margin-bottom:10px}',
    '.qrT-hrow{font-size:11.5px;font-weight:700;padding:3px 0;border-bottom:1px solid rgba(0,0,0,.08)}',
    '.qrT-hrow:last-child{border-bottom:none}',
    '.qrT-hrow .ts{opacity:.45;font-weight:800;font-size:10px;margin-right:6px}',
    '.qrT-ok{display:inline-block;margin-bottom:8px;font-size:40px}'
  ].join('');

  function injectCss() {
    if (document.getElementById('qrT-css')) return;
    var s = document.createElement('style');
    s.id = 'qrT-css';
    s.textContent = CSS;
    document.head.appendChild(s);
  }

  /* ---------- HTML карточки на финальном экране ---------- */

  function esc(s) {
    return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  /* opts: {earned, topic, weight, noEarn, runKey}
     runKey — защита от двойного начисления: финальный экран может
     перерисовываться в рамках одного прохождения (например, после
     «работы над ошибками»). Один runKey = одно начисление. */
  function card(opts) {
    injectCss();
    opts = opts || {};
    var earned = Math.max(0, Math.round(Number(opts.earned) || 0));
    var shouldEarn = !!earned && !opts.noEarn;
    if (shouldEarn && opts.runKey != null) {
      shouldEarn = load().lastKey !== String(opts.runKey);
    }
    if (shouldEarn) {
      earn(earned, opts.topic, opts.weight);
      var w = load();
      w.lastKey = opts.runKey != null ? String(opts.runKey) : null;
      save(w);
    }
    var w = load();

    var h = '<div class="qrT-card">';
    if (earned) {
      h += '<div class="qrT-stub">';
      h += '<div class="qrT-stubL"><b>+' + earned + ' 🎟</b><span>ЗАРАБОТАНО ЗДЕСЬ</span></div>';
      h += '<div class="qrT-stubR">' +
        (opts.weight > 1 ? '<span class="qrT-chip">СЛОЖНОСТЬ ×' + opts.weight + '</span>' : '') +
        '<span class="qrT-chip">ВСЕГО: ' + (w.earned) + ' 🎟</span></div>';
      h += '</div>';
    }
    h += '<div class="qrT-wallet">КОШЕЛЁК: <b>' + load().balance + ' 🎟</b></div>';
    h += '<div class="qrT-hint">Билеты копятся со всех тренажёров.<br>Покажи папе — обменяешь на время в телефоне 😉</div>';
    h += '<button class="qrT-btn" data-qrt="open">🎟 ОБМЕНЯТЬ У ПАПЫ</button>';
    h += '</div>';
    return h;
  }

  /* ---------- модалка: код папы -> обмен ---------- */

  var modal = null;

  function openModal() {
    injectCss();
    if (modal) return;
    modal = document.createElement('div');
    modal.className = 'qrT-ov';
    modal.innerHTML = '<div class="qrT-panel" id="qrT-panel"></div>';
    document.body.appendChild(modal);
    state = { view: loadPin() ? 'enter' : 'setup1', entry: '', first: '' };
    render();
  }

  function closeModal() {
    if (modal && modal.parentNode) modal.parentNode.removeChild(modal);
    modal = null;
    state = null;
    forgotArmed = 0;
  }

  var state = null;

  function digitsHtml(entry) {
    var h = '<div class="qrT-digits">';
    for (var i = 0; i < 4; i++) {
      h += '<div class="qrT-digit' + (entry.length > i ? ' on' : '') + '">' + (entry[i] ? '•' : '') + '</div>';
    }
    return h + '</div>';
  }

  function padHtml() {
    return '<div class="qrT-pad">' +
      [1, 2, 3, 4, 5, 6, 7, 8, 9].map(function (n) {
        return '<button class="qrT-key" data-qrt="key" data-k="' + n + '">' + n + '</button>';
      }).join('') +
      '<button class="qrT-key fn" data-qrt="hist">📄</button>' +
      '<button class="qrT-key" data-qrt="key" data-k="0">0</button>' +
      '<button class="qrT-key fn" data-qrt="del">⌫</button>' +
      '</div>';
  }

  function histHtml() {
    var w = load();
    var rows = w.log.map(function (e) {
      return '<div class="qrT-hrow"><span class="ts">' + fmtDate(e.ts) + '</span>' + esc(e.text) + '</div>';
    }).join('');
    return '<button class="qrT-x" data-qrt="back">×</button>' +
      '<div class="qrT-title">История билетов 📄</div>' +
      '<div class="qrT-sub">Заработано: ' + w.earned + ' 🎟 · обменяно: ' + w.cashed + ' 🎟</div>' +
      '<div class="qrT-hist">' + (rows || '<div class="qrT-hrow">Пока пусто</div>') + '</div>' +
      '<button class="qrT-btn" data-qrt="back">НАЗАД</button>';
  }

  function render() {
    if (!modal) return;
    var panel = modal.querySelector('#qrT-panel');
    var h = '<button class="qrT-x" data-qrt="close">×</button>';
    var v = state.view;

    if (v === 'hist') {
      panel.innerHTML = histHtml();
      return;
    }
    if (v === 'enter') {
      h += '<div class="qrT-title">Позови папу! 📣</div>';
      h += '<div class="qrT-sub">Обмен ' + load().balance + ' 🎟 на время в телефоне.<br>Папа, введи свой секретный код:</div>';
      h += digitsHtml(state.entry) + padHtml();
      h += '<button class="qrT-mini" data-qrt="forgot">не помню кода</button>';
    } else if (v === 'setup1' || v === 'setup2') {
      h += '<div class="qrT-title">' + (v === 'setup1' ? 'Первый запуск 🎟' : 'Ещё разок 🙌') + '</div>';
      h += '<div class="qrT-sub">' + (v === 'setup1'
        ? 'Папа, придумай секретный код из 4 цифр —<br>он понадобится для обмена билетов на время.'
        : 'Повтори код ещё раз, чтобы не забылся:') + '</div>';
      h += digitsHtml(state.entry) + padHtml();
    } else if (v === 'done') {
      h += '<span class="qrT-ok">🎉</span>';
      h += '<div class="qrT-title">Обменяно!</div>';
      h += '<div class="qrT-big">' + state.cashed + ' 🎟</div>';
      h += '<div class="qrT-sub">Билеты переданы папе. Папа решает, сколько минут<br>стоит каждый билет, и добавит время в телефоне ⏰</div>';
      h += '<button class="qrT-btn" data-qrt="close">ГОТОВО ✔</button>';
    }
    panel.innerHTML = h;
  }

  function onKey(k) {
    var v = state.view;
    if (v === 'done') return;
    if (state.entry.length >= 4) return;
    state.entry += String(k);
    if (state.entry.length === 4) {
      setTimeout(function () { submitEntry(); }, 180);
    }
    render();
  }

  function submitEntry() {
    var v = state.view;
    if (v === 'setup1') {
      state.first = state.entry;
      state.entry = '';
      state.view = 'setup2';
      render();
    } else if (v === 'setup2') {
      if (state.entry === state.first) {
        savePin(state.entry);
        state.entry = '';
        state.view = 'enter';
        render();
      } else {
        failShake('Коды не совпали — начнём заново');
        state.entry = '';
        state.view = 'setup1';
        setTimeout(render, 320);
      }
    } else if (v === 'enter') {
      if (state.entry === loadPin()) {
        cashout();
      } else {
        failShake('Не тот код');
        state.entry = '';
        setTimeout(render, 320);
      }
    }
  }

  function failShake(msg) {
    var panel = modal.querySelector('#qrT-panel');
    var d = panel.querySelector('.qrT-digits');
    if (d) {
      d.classList.add('qrT-shake');
      setTimeout(function () { d.classList.remove('qrT-shake'); }, 320);
    }
    try { toast(msg); } catch (e) {}
  }

  function toast(msg) {
    var t = document.createElement('div');
    t.className = 'qrT-toast';
    t.textContent = msg;
    var css = 'position:fixed;left:50%;top:18px;transform:translateX(-50%);z-index:2147483600;' +
      'background:#000;color:#FFFDF7;font:800 12px/1.4 ui-rounded,"Segoe UI",system-ui,sans-serif;' +
      'padding:8px 14px;border-radius:12px;opacity:.92;transition:opacity .3s;';
    t.style.cssText = css;
    document.body.appendChild(t);
    setTimeout(function () { t.style.opacity = '0'; }, 1400);
    setTimeout(function () { if (t.parentNode) t.parentNode.removeChild(t); }, 1800);
  }

  /* «Не помню кода»: первый тап ставит 5-секундный арминг, второй тап
     в это окно — сброс. Случайным тапом код не убить, а при следующем
     обмене папа придумает новый. */
  var forgotArmed = 0;

  function forgotTap() {
    var now = Date.now();
    if (now < forgotArmed) {
      forgotArmed = 0;
      try { window.localStorage.removeItem(PIN_KEY); } catch (e) {}
      if (memStore[PIN_KEY]) delete memStore[PIN_KEY];
      state.view = 'setup1';
      state.entry = '';
      toast('Код сброшен — придумай новый');
      render();
      return;
    }
    forgotArmed = now + 5000;
    var iv = setInterval(function () {
      var b = modal && modal.querySelector('[data-qrt="forgot"]');
      if (!modal || !state || state.view !== 'enter' || Date.now() >= forgotArmed) {
        clearInterval(iv);
        forgotArmed = 0;
        if (modal && state && state.view === 'enter') render();
        return;
      }
      if (b) b.textContent = 'точно сбросить? (' + Math.ceil((forgotArmed - Date.now()) / 1000) + ')';
    }, 400);
    render();
    var b = modal.querySelector('[data-qrt="forgot"]');
    if (b) b.textContent = 'точно сбросить? (5)';
  }

  function cashout() {
    var w = load();
    var n = w.balance;
    if (n <= 0) { state.view = 'done'; state.cashed = 0; render(); return; }
    w.balance = 0;
    w.cashed += n;
    log(w, '🎟→⏰ обменяно ' + n + ' билетов у папы');
    save(w);
    state.cashed = n;
    state.view = 'done';
    render();
  }

  /* ---------- события: один делегированный слушатель на документ ---------- */

  document.addEventListener('click', function (ev) {
    var el = ev.target;
    while (el && el !== document) {
      if (el.getAttribute && el.getAttribute('data-qrt')) break;
      el = el.parentNode;
    }
    if (!el || !el.getAttribute) return;
    var act = el.getAttribute('data-qrt');
    if (!act) return;
    ev.preventDefault();

    if (act === 'open') { openModal(); return; }
    if (!modal) return;
    if (act === 'close') { closeModal(); return; }
    if (act === 'hist') { state.view = 'hist'; render(); return; }
    if (act === 'forgot') { forgotTap(); return; }
    if (act === 'back') { state.view = loadPin() ? 'enter' : 'setup1'; state.entry = ''; render(); return; }
    if (act === 'del') {
      state.entry = state.entry.slice(0, -1);
      render();
      return;
    }
    if (act === 'key') { onKey(el.getAttribute('data-k')); return; }
  }, true);

  /* ---------- экспорт ---------- */

  window.QRT = {
    calc: calc,
    earn: earn,
    balance: balance,
    card: card,
    open: openModal,
    setPin: setPin,
    reset: reset
  };
})();
