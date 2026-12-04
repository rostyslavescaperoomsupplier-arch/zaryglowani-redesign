// Zaryglowani: zachowania strony
(function () {
  'use strict';
  var doc = document.documentElement;
  doc.classList.add('js');

  var ROOT = doc.dataset.root || '';
  var SITE = 'https://zaryglowani.erstech.eu';
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // Zapasowy plan godzin, gdy slots.json jest niedostępny (pon-pt / sob-ndz).
  var ROOMS = {
    '1': {
      name: 'Ucieczka z konwoju', players: '2-5', min: 75, slug: 'ucieczka-z-konwoju',
      img: 'assets/img/zaryglowani-konwoj-hero-300x300.webp',
      week: ['15:00', '17:00', '19:00', '21:00'],
      weekend: ['11:00', '13:00', '15:00', '17:00', '19:00', '21:00']
    },
    '2': {
      name: 'Zasypany tunel', players: '2-6', min: 90, slug: 'zasypany-tunel',
      img: 'assets/img/zaryglowani-tunel-hero-300x300.webp',
      week: ['14:30', '16:45', '19:00', '21:15'],
      weekend: ['10:00', '12:15', '14:30', '16:45', '19:00', '21:15']
    }
  };
  var DAY_NAMES = ['niedziela', 'poniedziałek', 'wtorek', 'środa', 'czwartek', 'piątek', 'sobota'];

  function warsawNow() {
    var o = {};
    new Intl.DateTimeFormat('en-CA', {
      timeZone: 'Europe/Warsaw', year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hour12: false
    }).formatToParts(new Date()).forEach(function (p) { o[p.type] = p.value; });
    return { date: new Date(+o.year, +o.month - 1, +o.day), minutes: (+o.hour % 24) * 60 + +o.minute };
  }
  function iso(d) {
    return d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
  }
  function toMin(t) { var a = t.split(':'); return +a[0] * 60 + +a[1]; }
  function bookUrl(room, date, t) { return SITE + '/book/?ers_room=' + room + '&ers_date=' + date + '&ers_time=' + t; }
  function plural(n) {
    var a = n % 10, b = n % 100;
    if (n === 1) return 'wolna';
    return a >= 2 && a <= 4 && (b < 12 || b > 14) ? 'wolne' : 'wolnych';
  }
  function dayLabel(d, i) { return i === 0 ? 'dziś' : i === 1 ? 'jutro' : DAY_NAMES[d.getDay()]; }

  var now = warsawNow();

  // Dostępność z kalendarza (odświeżana co 15 minut przez GitHub Actions).
  var slotsPromise = fetch(ROOT + 'slots.json', { cache: 'no-store' })
    .then(function (r) { return r.ok ? r.json() : null; })
    .then(function (data) {
      if (!data || !data.updated) return null;
      var age = (Date.now() - new Date(data.updated).getTime()) / 36e5;
      return age < 6 ? data : null; // starsze dane lepiej pominąć niż pokazać źle
    })
    .catch(function () { return null; });

  // Lista godzin dla pokoju i dnia: [{t, state}] state: free | taken | past | unknown
  function timesFor(data, roomId, d, dayIndex) {
    var date = iso(d);
    var known = data && data.days[date] && data.days[date][roomId];
    var list;
    if (known) {
      list = known.map(function (x) { return { t: x[0], state: x[1] ? 'free' : 'taken' }; });
    } else {
      var weekend = d.getDay() === 0 || d.getDay() === 6;
      list = (weekend ? ROOMS[roomId].weekend : ROOMS[roomId].week).map(function (t) { return { t: t, state: 'unknown' }; });
    }
    if (dayIndex === 0) {
      list.forEach(function (x) { if (toMin(x.t) <= now.minutes) x.state = 'past'; });
    }
    return list;
  }

  // ---------- Kalendarze ----------
  document.querySelectorAll('[data-booking]').forEach(function (card) {
    var daysEl = card.querySelector('.days');
    var slotsEl = card.querySelector('.slots');
    var rooms = card.dataset.rooms.split(',');
    var count = +card.dataset.days || 14;
    var note = card.querySelector('.book__note');
    var days = [];
    for (var i = 0; i < count; i++) {
      var d = new Date(now.date);
      d.setDate(d.getDate() + i);
      days.push(d);
    }
    var data = null;
    var current = 0;

    days.forEach(function (d, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.className = 'day';
      b.setAttribute('role', 'tab');
      b.innerHTML = '<b>' + dayLabel(d, i) + '</b><span>' + d.getDate() + '.' + (d.getMonth() + 1) + '</span><i></i>';
      b.addEventListener('click', function () { select(i, true); });
      daysEl.appendChild(b);
    });

    daysEl.addEventListener('keydown', function (e) {
      if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
      var next = Math.max(0, Math.min(days.length - 1, current + (e.key === 'ArrowRight' ? 1 : -1)));
      select(next, false);
      daysEl.children[next].focus();
      e.preventDefault();
    });

    function freeCount(i) {
      return rooms.reduce(function (n, r) {
        return n + timesFor(data, r, days[i], i).filter(function (x) { return x.state === 'free'; }).length;
      }, 0);
    }

    function markDays() {
      Array.prototype.forEach.call(daysEl.children, function (b, i) {
        if (!data) return;
        var n = freeCount(i);
        b.classList.toggle('is-full', n === 0);
        b.querySelector('i').textContent = n === 0 ? 'brak miejsc' : n + ' ' + plural(n);
      });
    }

    function render(i) {
      var d = days[i];
      var date = iso(d);
      var html = '';
      rooms.forEach(function (r) {
        var room = ROOMS[r];
        var times = timesFor(data, r, d, i).map(function (x) {
          if (x.state === 'past') return '<span class="time is-off" title="Godzina minęła"><s>' + x.t + '</s></span>';
          if (x.state === 'taken') return '<span class="time is-off" title="Zajęte"><s>' + x.t + '</s></span>';
          return '<a class="time" href="' + bookUrl(r, date, x.t) + '">' + x.t + '</a>';
        }).join('');
        var thumb = rooms.length > 1
          ? '<img src="' + ROOT + room.img + '" alt="" width="72" height="72">'
          : '';
        html +=
          '<div class="slot-row' + (rooms.length > 1 ? '' : ' slot-row--solo') + '">' + thumb +
            '<div><h3><a href="' + ROOT + 'pokoje/' + room.slug + '/">' + room.name + '</a></h3><p>' + room.players + ' graczy, ' + room.min + ' min</p></div>' +
            '<div class="times">' + times + '</div>' +
          '</div>';
      });
      slotsEl.innerHTML = html;
      if (note) {
        note.innerHTML = data
          ? 'Wolne godziny z kalendarza rezerwacji, stan na ' + data.updated.slice(11, 16) + '. Przekreślone są zajęte albo już minęły.'
          : 'Kliknijcie godzinę, a kalendarz rezerwacji od razu sprawdzi, czy jest wolna. <a class="link" href="' + SITE + '/?ers_day=' + date + '#terminy">Kalendarz na ' + d.getDate() + '.' + (d.getMonth() + 1) + '</a>';
      }
    }

    function select(i, animate) {
      current = i;
      Array.prototype.forEach.call(daysEl.children, function (t, j) {
        t.setAttribute('aria-selected', j === i ? 'true' : 'false');
        t.tabIndex = j === i ? 0 : -1;
      });
      var tab = daysEl.children[i];
      var left = tab.offsetLeft - daysEl.offsetLeft;
      if (left < daysEl.scrollLeft || left + tab.offsetWidth > daysEl.scrollLeft + daysEl.clientWidth) {
        daysEl.scrollTo({ left: left - 8, behavior: reduce ? 'auto' : 'smooth' });
      }
      if (!animate || reduce) { render(i); return; }
      slotsEl.classList.add('is-swapping');
      setTimeout(function () { render(i); slotsEl.classList.remove('is-swapping'); }, 140);
    }

    select(0, false);
    slotsPromise.then(function (d) {
      if (!d) return;
      data = d;
      markDays();
      // Dziś bez wolnych godzin: od razu pokaż pierwszy dzień z wolnymi.
      var start = 0;
      while (start < days.length - 1 && freeCount(start) === 0) start++;
      select(start, false);
    });
  });

  // ---------- Najbliższy wolny termin (strona główna) ----------
  var next = document.querySelector('.next-slot');
  if (next) {
    slotsPromise.then(function (data) {
      if (!data) return;
      for (var i = 0; i < 14; i++) {
        var d = new Date(now.date);
        d.setDate(d.getDate() + i);
        var best = null;
        ['1', '2'].forEach(function (r) {
          timesFor(data, r, d, i).forEach(function (x) {
            if (x.state === 'free' && (!best || toMin(x.t) < toMin(best.t))) best = { t: x.t, r: r };
          });
        });
        if (best) {
          next.href = bookUrl(best.r, iso(d), best.t);
          next.innerHTML = '<span>Najbliższy wolny</span> ' + dayLabel(d, i) + ', ' + best.t;
          next.setAttribute('aria-label', 'Najbliższy wolny termin: ' + ROOMS[best.r].name + ', ' + dayLabel(d, i) + ' ' + best.t);
          next.hidden = false;
          return;
        }
      }
    });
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

  // ---------- Nagłówek, menu, pasek rezerwacji ----------
  var top = document.getElementById('top');
  var mbar = document.querySelector('.mbar');
  var hero = document.querySelector('.hero, .rhero, .phead');
  if ('IntersectionObserver' in window) {
    if (hero) {
      new IntersectionObserver(function (entries) {
        var e = entries[0];
        top.classList.toggle('is-solid', e.intersectionRatio < 0.9 || !e.isIntersecting);
        if (mbar) mbar.classList.toggle('is-past-hero', !e.isIntersecting);
      }, { threshold: [0, 0.9], rootMargin: '-68px 0px 0px 0px' }).observe(hero);
    } else {
      top.classList.add('is-solid');
    }
    // Pasek chowa się, gdy kalendarz albo stopka są na ekranie.
    var hiders = document.querySelectorAll('[data-booking], .foot, .band');
    var visible = new Set();
    if (mbar && hiders.length) {
      var io2 = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) { e.isIntersecting ? visible.add(e.target) : visible.delete(e.target); });
        mbar.classList.toggle('is-hidden', visible.size > 0);
      });
      hiders.forEach(function (h) { io2.observe(h); });
    }
  }

  var burger = document.querySelector('.burger');
  var nav = document.getElementById('nav');
  if (burger && nav) {
    var setMenu = function (open) {
      burger.setAttribute('aria-expanded', open ? 'true' : 'false');
      nav.classList.toggle('is-open', open);
      top.classList.toggle('menu-open', open);
    };
    burger.addEventListener('click', function () { setMenu(burger.getAttribute('aria-expanded') !== 'true'); });
    nav.addEventListener('click', function (e) { if (e.target.closest('a')) setMenu(false); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setMenu(false); });
  }

  // ---------- Mapa po kliknięciu ----------
  document.querySelectorAll('.js-map button').forEach(function (b) {
    b.addEventListener('click', function () {
      var f = document.createElement('iframe');
      f.title = 'Mapa dojazdu: ul. Heyki, Szczecin';
      f.src = 'https://www.openstreetmap.org/export/embed.html?bbox=14.5421%2C53.4093%2C14.5661%2C53.4213&layer=mapnik&marker=53.4153%2C14.5541';
      b.closest('.js-map').appendChild(f);
    });
  });

  // ---------- Tabele: przewijanie w poziomie na telefonie ----------
  document.querySelectorAll('.prose table').forEach(function (t) {
    if (t.parentElement.classList.contains('table-wrap')) return;
    var w = document.createElement('div');
    w.className = 'table-wrap';
    t.parentNode.insertBefore(w, t);
    w.appendChild(t);
  });

  // ---------- Odsłanianie sekcji ----------
  if (!reduce && 'IntersectionObserver' in window) {
    var groups = [
      ['.sec__head', false], ['.room', true], ['.calc', false],
      ['.steps li', true], ['.occ__item', true], ['.faq details', true],
      ['.post', true], ['.card', true], ['.feature', false], ['.map', false], ['.where', false],
      ['.gallery figure', true], ['.band__in', false]
    ];
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (!e.isIntersecting) return;
        e.target.classList.add('is-in');
        io.unobserve(e.target);
      });
    }, { rootMargin: '0px 0px -8% 0px' });
    groups.forEach(function (g) {
      document.querySelectorAll(g[0]).forEach(function (el, i) {
        if (el.getBoundingClientRect().top < window.innerHeight) return; // co widać od razu, nie miga
        el.classList.add('reveal');
        if (g[1]) el.style.setProperty('--i', i % 4);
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
