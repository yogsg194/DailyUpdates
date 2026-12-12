(() => {
  const el = selector => document.querySelector(selector);
  const section = el('#broadcasts');
  const full = section.dataset.view === 'full';
  const list = el('#tv-list');
  const status = el('#tv-status');
  const empty = el('.tv-empty');
  const refresh = el('#tv-refresh');
  const search = el('#tv-search');
  const language = el('#tv-language');
  const stage = el('#tv-stage');
  let data = JSON.parse(el('#tv-data').textContent);
  let selected = new URLSearchParams(location.search).get('channel');
  let pending = false;
  let expiry;

  function piece(tag, value, style = '') {
    const node = document.createElement(tag);
    node.className = style;
    node.textContent = value;
    return node;
  }

  function flag(row) {
    const live = data.fresh && row.status === 'live' && Date.now()/1000 < data.checked + 90;
    const last = data.checked ? new Date(data.checked * 1000).toLocaleTimeString([], {
      hour:'2-digit',minute:'2-digit'
    }) : '';
    const label = last && Date.now()/1000 - data.checked < 3600 ? 'Live at ' + last : 'Previously live';
    return piece('span', live ? 'Live' : row.status ? label : 'Manual listing',
      live ? 'tv-flag live' : 'tv-flag');
  }

  function play(row) {
    if (!full) return;
    stage.hidden = !row;
    const screen = el('.tv-screen');
    if (!row) {
      screen.replaceChildren();
      return;
    }
    selected = row.key;
    const src = 'https://www.youtube-nocookie.com/embed/' +
      (row.video || 'live_stream?channel=' + row.channel);
    let player = screen.querySelector('iframe');
    if (player?.src !== src) {
      screen.classList.add('busy');
      player = document.createElement('iframe');
      player.title = row.name;
      player.allowFullscreen = true;
      player.allow = 'fullscreen; picture-in-picture';
      player.referrerPolicy = 'strict-origin-when-cross-origin';
      player.onload = () => screen.classList.remove('busy');
      player.src = src;
      screen.replaceChildren(player);
    }
    el('#tv-watch').href = 'https://www.youtube.com/' +
      (row.video ? 'watch?v=' + row.video : 'channel/' + row.channel + '/live');
    el('#tv-channel').replaceChildren(flag(row), '  ·  ' + row.name);
    el('#tv-title').textContent = row.title;
  }

  function card(row, index) {
    const link = piece('a', '', 'tv-card');
    link.href = '/live/?channel=' + encodeURIComponent(row.key);
    link.title = row.title;
    if (row.key === selected && full) link.setAttribute('aria-current', 'true');
    const image = document.createElement('img');
    image.alt = '';
    image.loading = index === 0 ? 'eager' : 'lazy';
    image.onerror = () => { image.onerror = null; image.src = '/static/cover.svg'; };
    image.src = row.thumbnail || (row.video ?
      'https://i.ytimg.com/vi/' + row.video + '/hqdefault.jpg' : '/static/cover.svg');
    const body = piece('div', '');
    const mark = flag(row);
    body.append(mark, piece('b', row.name), piece('small', row.language));
    if (!full) {
      if (index === 0) body.append(piece('small', row.title.slice(0,125)));
      body.append(piece('em', mark.classList.contains('live') ? 'Watch live →' : 'Open channel →'));
    }
    link.append(image, body);
    if (full) link.onclick = event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      history.replaceState(null, '', link.href);
      list.querySelector('[aria-current]')?.removeAttribute('aria-current');
      link.setAttribute('aria-current','true');
      play(row);
      if (stage.getBoundingClientRect().top < 0) stage.scrollIntoView({block:'start'});
    };
    return link;
  }

  function cards() {
    const term = search?.value.toLowerCase().trim() || '';
    const rows = full ? data.rows.filter(row =>
      (!language.value || language.value === row.language) &&
      (row.name + ' ' + row.title).toLowerCase().includes(term)) : data.rows.slice(0,4);
    const top = list.scrollTop;
    list.replaceChildren(...rows.map(card));
    list.scrollTop = top;
    empty.hidden = rows.length > 0;
    if (!rows.length) {
      empty.querySelector('strong').textContent = data.rows.length ?
        'No matching channels' : 'No broadcasts available';
      empty.querySelector('p').textContent = data.rows.length ?
        'Try a different name or language.' : 'Public streams appear here when available.';
    }
  }

  function render() {
    clearTimeout(expiry);
    const time = data.checked ? new Date(data.checked * 1000).toLocaleString() : '';
    el('#tv-time').textContent = time ? 'Last checked ' + time : '';
    status.textContent = data.notice || (time && !data.fresh ? 'Saved results · current status unconfirmed' : '');
    play(data.rows.find(row => row.key === selected) || data.rows[0]);
    cards();
    if (data.fresh) expiry = setTimeout(() => {
      data.fresh = false;
      render();
    }, Math.max(0,(data.checked + 90)*1000 - Date.now()));
  }

  async function update(manual = false) {
    if (pending) return;
    pending = true;
    if (refresh) refresh.disabled = true;
    status.textContent = 'Checking broadcasts…';
    status.classList.add('busy');
    try {
      const response = await fetch(section.dataset.update, {
        method:'POST', headers:{'X-CSRFToken':el('#ask input').value},
        body:new URLSearchParams({manual:manual ? '1':'0'})
      });
      if (!response.ok) throw Error();
      const next = await response.json();
      if (next.fresh || !data.fresh || next.checked !== data.checked || next.notice) data = next;
    } catch {
      data.fresh = false;
      data.notice = 'Unable to check broadcasts. Current status unconfirmed.';
    } finally {
      pending = false;
      if (refresh) refresh.disabled = false;
      status.classList.remove('busy');
      render();
    }
  }

  render();
  if (full) {
    refresh.hidden = el('.tv-tools').hidden = false;
    refresh.onclick = () => update(true);
    search.oninput = language.onchange = cards;
    update();
    setInterval(() => {
      if (!document.hidden && (!data.next_check || Date.now()/1000 >= data.next_check)) update();
    }, 30000);
    document.addEventListener('visibilitychange', () => {
      if (!document.hidden && Date.now()/1000 > data.checked + 90) update();
    });
  } else if ('IntersectionObserver' in window) {
    const observer = new IntersectionObserver(entries => {
      if (entries.some(entry => entry.isIntersecting)) {
        observer.disconnect();
        update();
      }
    }, {rootMargin:'250px'});
    observer.observe(section);
  } else update();
})();
