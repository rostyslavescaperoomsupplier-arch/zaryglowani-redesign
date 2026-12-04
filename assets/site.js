// Zaryglowani: zachowania strony
(function () {
  'use strict';
  document.documentElement.classList.add('js');

  var SITE = 'https://zaryglowani.erstech.eu';
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Godziny sesji z systemu rezerwacji (pon-pt / sob-ndz).
  var ROOMS = [
    {
      id: 1, name: 'Ucieczka z konwoju', players: '2-5', min: 75,
      img: 'assets/img/zaryglowani-konwoj-hero-300x300.webp',
      url: SITE + '/pokoje/ucieczka-z-konwoju/',
      week: ['15:00', '17:00', '19:00', '21:00'],
      weekend: ['11:00', '13:00', '15:00', '17:00', '19:00', '21:00']
    },
    {
      id: 2, name: 'Zasypany tunel', players: '2-6', min: 90,
      img: 'assets/img/zaryglowani-tunel-hero-300x300.webp',
      url: SITE + '/pokoje/zasypany-tunel/',
      week: ['14:30', '16:45', '19:00', '21:15'],
      weekend: ['10:00', '12:15', '14:30', '16:45', '19:00', '21:15']
    }
  ];
  var DAY_NAMES = ['niedziela', 'poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota'];

  // Czas w Szczecinie, niezależnie od strefy odwiedzającego.
  function warsawNow() {
    var parts = new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Europe/Warsaw', year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hour12: false
    }).formatToParts(new Date());
    var o = {};
    parts.forEach(function (p) { o[p.type] = p.value; });
    return { date: new Date(+o.year, +o.month - 1, +o.day), minutes: (+o.hour % 24) * 60 + +o.minute };
  }
  function iso(d) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
  function toMin(t) { var a = t.split(':'); return +a[0] * 60 + +a[1]; }

  // ---------- Terminy ----------
  var daysEl = document.getElementById('days');
  var slotsEl = document.getElementById('slots');
  if (daysEl && slotsEl) {
    var now = warsawNow();
    var days = [];
    for (var i = 0; i < 14; i++) {
      var d = new Date(now.date);
      d.setDate(d.getDate() + i);
      days.push(d);
    }

    days.forEach(function (d, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'day';
      b.setAttribute('role', 'tab');
      b.setAttribute('aria-selected', i === 0 ? 'true' : 'false');
      b.innerHTML = '<b>' + (i === 0 ? 'dziś' : i === 1 ? 'jutro' : DAY_NAMES[d.getDay()]) + '</b><span>' + d.getDate() + '.' + (d.getMonth() + 1) + '</span>';
      b.addEventListener('click', function () { select(i, true); });
      daysEl.appendChild(b);
    });

    daysEl.addEventListener('keydown', function (e) {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      var tabs = Array.prototype.slice.call(daysEl.children);
      var cur = tabs.findIndex(function (t) { return t.getAttribute('aria-selected') === 'true'; });
      var next = Math.max(0, Math.min(tabs.length - 1, cur + (e.key === 'ArrowRight' ? 1 : -1)));
      select(next, false);
      tabs[next].focus();
      e.preventDefault();
    });

    function render(i) {
      var d = days[i];
      var weekend = d.getDay() === 0 || d.getDay() === 6;
      var date = iso(d);
      var html = '';
      ROOMS.forEach(function (r) {
        var times = (weekend ? r.weekend : r.week).map(function (t) {
          var past = i === 0 && toMin(t) <= now.minutes;
          return past
            ? '<span class="time is-past" aria-label="' + t + ', minęła">' + t + '</span>'
            : '<a class="time" href="' + SITE + '/book/?ers_room=' + r.id + '&ers_date=' + date + '&ers_time=' + t + '">' + t + '</a>';
        }).join('');
        html +=
          '<div class="slot-row">' +
            '<img src="' + r.img + '" alt="" width="72" height="72">' +
            '<div><h3><a href="' + r.url + '">' + r.name + '</a></h3><p>' + r.players + ' graczy, ' + r.min + ' min</p></div>' +
            '<div class="times">' + times + '</div>' +
          '</div>';
      });
      html += '<p class="book__note">Przekreślone godziny już minęły. Wolne miejsca potwierdzicie w następnym kroku, a jeśli godzina jest zajęta, kalendarz od razu pokaże inne. <a class="link day-link" href="' + SITE + '/?ers_day=' + date + '#terminy">Kalendarz na ' + d.getDate() + '.' + (d.getMonth() + 1) + '</a></p>';
      slotsEl.innerHTML = html;
    }

    function select(i, animate) {
      Array.prototype.forEach.call(daysEl.children, function (t, j) {
        t.setAttribute('aria-selected', j === i ? 'true' : 'false');
        t.tabIndex = j === i ? 0 : -1;
      });
      if (!animate || reduce) { render(i); return; }
      slotsEl.classList.add('is-swapping');
      setTimeout(function () { render(i); slotsEl.classList.remove('is-swapping'); }, 140);
    }

    var old = document.querySelector('.book__card > .book__note');
    if (old) old.remove();
    select(0, false);
  }

  // ---------- Kalkulator ceny ----------
  var calc = document.getElementById('calc');
  if (calc) {
    var out = document.getElementById('players');
    var totalEl = document.getElementById('total');
    var perEl = document.getElementById('per');
    var minus = calc.querySelector('[data-step="-1"]');
    var plus = calc.querySelector('[data-step="1"]');
    var players = 2;
    var BASE = { 1: 240, 2: 260 };
    var MAX = { 1: 5, 2: 6 };

    function update() {
      var room = calc.querySelector('input[name="room"]:checked').value;
      var weekend = calc.querySelector('input[name="when"]:checked').value === '1';
      players = Math.min(players, MAX[room]);
      var total = BASE[room] + (players - 2) * 30 + (weekend ? 30 : 0);
      out.textContent = players;
      totalEl.textContent = total;
      perEl.textContent = Math.round(total / players) + ' zł na osobę';
      minus.disabled = players <= 2;
      plus.disabled = players >= MAX[room];
    }
    calc.addEventListener('change', update);
    calc.addEventListener('click', function (e) {
      var b = e.target.closest('[data-step]');
      if (!b) return;
      players += +b.dataset.step;
      update();
    });
    update();
  }

  // ---------- Nagłówek i menu ----------
  var top = document.getElementById('top');
  var hero = document.querySelector('.hero');
  var mbar = document.querySelector('.mbar');
  if (hero && 'IntersectionObserver' in window) {
    new IntersectionObserver(function (entries) {
      var e = entries[0];
      var past = !e.isIntersecting;
      top.classList.toggle('is-solid', e.intersectionRatio < 0.85);
      if (mbar) mbar.classList.toggle('is-on', past);
    }, { threshold: [0, 0.85] }).observe(hero);
  }

  var burger = document.querySelector('.burger');
  var nav = document.getElementById('nav');
  if (burger && nav) {
    function setMenu(open) {
      burger.setAttribute('aria-expanded', open ? 'true' : 'false');
      nav.classList.toggle('is-open', open);
      top.classList.toggle('menu-open', open);
    }
    burger.addEventListener('click', function () { setMenu(burger.getAttribute('aria-expanded') !== 'true'); });
    nav.addEventListener('click', function (e) { if (e.target.closest('a')) setMenu(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setMenu(false); });
  }

  // ---------- Mapa po kliknięciu ----------
  var mapBtn = document.getElementById('mapBtn');
  if (mapBtn) {
    mapBtn.addEventListener('click', function () {
      var f = document.createElement('iframe');
      f.title = 'Mapa dojazdu: ul. Heyki, Szczecin';
      f.loading = 'lazy';
      f.src = 'https://www.openstreetmap.org/export/embed.html?bbox=14.5421%2C53.4093%2C14.5661%2C53.4213&layer=mapnik&marker=53.4153%2C14.5541';
      document.getElementById('map').appendChild(f);
    });
  }

  // ---------- Odsłanianie sekcji ----------
  if (!reduce && 'IntersectionObserver' in window) {
    var groups = [
      ['.sec__head', false], ['.room', true], ['.calc', false],
      ['.steps li', true], ['.occ__item', true], ['.faq details', true],
      ['.post', true], ['.map', false], ['.where', false]
    ];
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        e.target.classList.add('is-in');
        io.unobserve(e.target);
      });
    }, { rootMargin: '0px 0px -10% 0px' });
    groups.forEach(function (g) {
      document.querySelectorAll(g[0]).forEach(function (el, i) {
        el.classList.add('reveal');
        if (g[1]) el.style.setProperty('--i', i % 6);
        io.observe(el);
      });
    });
    var steps = document.querySelector('.steps');
    if (steps) io.observe(steps);
  } else {
    var s = document.querySelector('.steps');
    if (s) s.classList.add('is-in');
  }
})();
