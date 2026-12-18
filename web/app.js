const $ = selector => document.querySelector(selector);
const search = $('input');
const results = $('section');
const statusLine = $('[role=status]');
const colors = ['#476fc4','#7655b2','#ce505b','#97701b','#317886','#4481ae',
                '#596582','#21836f','#a94866','#af5188','#5652be'];
const format = new Intl.DateTimeFormat('sv-SE', {
  timeZone:'Asia/Tokyo', year:'numeric', month:'2-digit', day:'2-digit',
  hour:'2-digit', minute:'2-digit'
});
let feed = [];
const kinds = {video:'動画', short:'ショート', live:'ライブ', unknown:'未判定'};
let activeType = 'video';

const loaded = new Set(['video', 'unknown']);
const loading = new Set();

async function loadType(type) {
  if (loading.has(type)) return;
  loading.add(type);
  try {
    const response = await fetch(type + '.json');
    if (!response.ok) throw Error(response.status);
    const groups = await response.json();
    for (const c of feed) c.videos.push(...(groups[c.handle] || []));
    loaded.add(type);
    if (type === activeType) render();
  } catch (error) {
    console.error(error);
    if (type === activeType) statusLine.textContent = '読み込めませんでした。種別をもう一度選んでください。';
  } finally {
    loading.delete(type);
  }
}

function setupTypes() {
  for (const [type, name] of Object.entries(kinds)) {
    if (type === 'unknown' && !feed.some(c => c.videos.some(v => v.type === type))) continue;
    const button = document.createElement('button');
    button.dataset.type = type;
    button.textContent = name;
    button.onclick = () => {
      if (detail && type !== activeType) {
        selected = detail.channel;
        exitDetail();
      }
      activeType = type;
      render();
    };
    $('#types').append(button);
  }
}

function channelLink({name, handle}) {
  const link = document.createElement('a');
  link.className = 'channel';
  link.href = 'https://www.youtube.com/@' + encodeURIComponent(handle.slice(1)) + '/videos';
  link.target = '_blank';
  link.rel = 'noopener';
  link.textContent = name;
  link.title = name + ' の動画一覧をYouTubeで開く';
  link.setAttribute('aria-label', link.title);
  return link;
}

function card({channel, video}) {
  const {name, color} = channel;
  const tile = $('template').content.firstElementChild.cloneNode(true);
  const id = encodeURIComponent(video.id);
  const watch = tile.querySelector('.video');
  watch.href = 'https://www.youtube.com/watch?v=' + id;
  tile.style.setProperty('--color', color);
  tile.querySelector('strong').textContent = name;
  const image = tile.querySelector('img');
  image.onerror = () => image.remove();
  image.src = 'https://i.ytimg.com/vi/' + id + '/hqdefault.jpg';
  tile.querySelector('b').append(channelLink(channel));
  watch.textContent = watch.title = video.title;
  const time = tile.querySelector('time');
  if (video.date) {
    time.dateTime = video.date;
    time.textContent = format.format(new Date(video.date)).replaceAll('-', '.')
      + (video.estimated ? '（推定）' : '');
    tile.querySelector('.recent').hidden = !isRecent(Date.parse(video.date), Date.now());
  } else if (video.day) {
    time.dateTime = video.day;
    time.textContent = video.day.replaceAll('-', '.') + '（米国太平洋時間）';
  } else {
    time.textContent = video.period ? video.period + '（推定）' : '公開日時不明';
  }
  return tile;
}

const normalize = value => value.normalize('NFKC').toLowerCase().trim();
const modes = ['', '#latest', '#games', '#series', '#characters'];
let selected = null;
let listView = false;

function badge(c) {
  const el = document.createElement('span');
  el.className = 'badge';
  el.style.backgroundColor = c.color;
  el.textContent = c.name.split('：').at(-1).slice(0, 2);
  if (c.icon) {
    const image = new Image();
    image.alt = '';
    image.onerror = () => image.remove();
    image.src = c.icon;
    el.append(image);
  }
  el.setAttribute('aria-hidden', 'true');
  return el;
}

function gameButton(c) {
  const button = document.createElement('button');
  if (c) button.append(badge(c));
  button.append(c ? c.name : '全ゲーム');
  button.onclick = () => {
    if (detail && c !== detail.channel) exitDetail();
    selected = c;
    render();
  };
  $('#filters').append(button);
}

function gameTitle(c) {
  const title = document.createElement('h2');
  title.className = 'game-title';
  title.append(badge(c), channelLink(c));
  return title;
}

// Keep the searchable index in memory, but create cards only near the viewport.
const upcoming = new IntersectionObserver(entries => {
  for (const entry of entries) {
    const target = entry.target;
    if (!entry.isIntersecting || !target.isConnected) continue;
    upcoming.unobserve(target);
    target.loadBatch();
  }
}, {rootMargin:'600px 0px'});

function grid(items, container = results) {
  const pending = container.querySelector('.more');
  if (pending) upcoming.unobserve(pending);
  container.replaceChildren();
  let offset = 0;
  function appendBatch() {
    const batch = items.slice(offset, offset + 32);
    offset += batch.length;
    container.append(...batch.map(card));
    if (offset < items.length) {
      const more = document.createElement('button');
      more.className = 'more';
      more.textContent = '続きを表示';
      more.onclick = more.loadBatch = () => {
        if (!more.isConnected) return;
        more.remove();
        appendBatch();
      };
      container.append(more);
      upcoming.observe(more);
    }
  }
  appendBatch();
}

let detail = null;
let returnSearch = '';
const order = $('#detail select');

function groupURL(mode, channel, name) {
  return mode + '?' + new URLSearchParams({game:channel.handle, type:activeType, name});
}

function exitDetail() {
  history.replaceState(null, '', detail.mode);
  detail = null;
}

function navigate() {
  const [mode, query] = location.hash.split('?');
  const params = new URLSearchParams(query);
  const channel = feed.find(c => c.handle === params.get('game'));
  const type = params.get('type');
  const name = params.get('name');
  const validType = mode === '#characters' ? Object.hasOwn(kinds, type)
    : mode === '#series' && ['video','short'].includes(type);
  if (channel && name && validType) {
    if (!detail) returnSearch = search.value;
    detail = {channel, name, mode};
    activeType = type;
    search.value = '';
    order.value = 'new';
  } else {
    if (detail && mode === detail.mode) search.value = returnSearch;
    detail = null;
  }
  render();
}

function characterNames(video) {
  return video.characters?.length ? video.characters : ['未分類'];
}

function characterCounts(videos) {
  const counts = new Map();
  for (const video of videos) {
    for (const name of characterNames(video)) counts.set(name, (counts.get(name) || 0) + 1);
  }
  return [...counts].sort(([a], [b]) =>
    Number(a === '未分類') - Number(b === '未分類') || a.localeCompare(b, 'ja'));
}

function showDetailTabs() {
  const {channel, name, mode} = detail;
  const videos = channel.videos.filter(v => v.type === activeType);
  const byCharacter = mode === '#characters';
  const names = byCharacter ? characterCounts(videos).map(([key]) => key)
    : seriesNames(videos.map(v => v.series || 'その他'));
  const label = byCharacter ? 'キャラ' : 'シリーズ';
  $('.back').href = mode;
  $('.back').textContent = '‹ ' + label + '一覧に戻る';
  const tabs = $('#mini-tabs');
  tabs.classList.toggle('characters', byCharacter);
  tabs.setAttribute('aria-label', label + '選択');
  const left = tabs.scrollLeft;
  tabs.replaceChildren();
  for (const key of names) {
    const link = document.createElement('a');
    link.href = groupURL(mode, channel, key);
    link.textContent = key;
    if (key === name) link.setAttribute('aria-current', 'page');
    tabs.append(link);
  }
  tabs.scrollLeft = left;
  const current = tabs.querySelector('[aria-current]');
  if (current && (current.offsetLeft < left || current.offsetLeft + current.offsetWidth > left + tabs.clientWidth)) {
    tabs.scrollLeft = current.offsetLeft - (tabs.clientWidth - current.offsetWidth) / 2;
  }
  const title = document.createElement('span');
  title.textContent = channel.name + ' / ' + name;
  title.append(document.createElement('small'));
  $('#detail h2').replaceChildren(badge(channel), title);
}

function characterGroup({c, items}) {
  const group = document.createElement('div');
  group.className = 'collection';
  const links = document.createElement('div');
  links.className = 'character-list';
  for (const [name, count] of characterCounts(items.map(item => item.video))) {
    const link = document.createElement('a');
    link.href = groupURL('#characters', c, name);
    const total = document.createElement('small');
    total.textContent = count + ' 本';
    link.append(name, total);
    if (name === '未分類') link.className = 'unassigned';
    links.append(link);
  }
  group.append(gameTitle(c), links);
  return group;
}

function seriesNames(names) {
  return [...new Set(names)].sort((a,b) => Number(a === 'その他') - Number(b === 'その他'));
}

function shelf(c, items, seriesName) {
  const group = document.createElement('article');
  const title = seriesName ? document.createElement('h3') : gameTitle(c);
  const label = seriesName ? c.name + '・' + seriesName : c.name;
  const row = document.createElement('div');
  row.className = 'row';
  row.tabIndex = 0;
  row.setAttribute('role', 'group');
  row.setAttribute('aria-label', label + 'の動画、新着順');
  // All scroll-snap targets exist from the start. Only visible slots need cards.
  for (const item of items) {
    const slot = document.createElement('div');
    slot.className = 'slot';
    slot.loadBatch = () => slot.append(card(item));
    row.append(slot);
    upcoming.observe(slot);
  }
  const controls = document.createElement('div');
  controls.className = 'controls';
  for (const direction of [-1, 1]) {
    const button = document.createElement('button');
    button.textContent = direction < 0 ? '‹' : '›';
    button.setAttribute('aria-label', label + (direction < 0 ? 'の前の動画' : 'の次の動画'));
    button.onclick = () => row.scrollBy({left: direction * row.clientWidth * .85});
    controls.append(button);
  }
  const update = () => {
    if (row.hidden) return;
    controls.hidden = row.scrollWidth <= row.clientWidth + 1;
    controls.firstChild.disabled = row.scrollLeft < 1;
    controls.lastChild.disabled = row.scrollLeft + row.clientWidth >= row.scrollWidth - 1;
  };
  row.onscroll = update;
  controls.hidden = true;
  observer.observe(row);
  group.append(title, controls, row);
  if (seriesName) {
    const link = document.createElement('a');
    link.className = 'series-link';
    link.href = groupURL('#series', c, seriesName);
    const count = document.createElement('small');
    count.textContent = items.length + ' 本';
    link.append(seriesName, count);
    title.append(link);
  }
  return group;
}

const observer = new ResizeObserver(entries => entries.forEach(e => e.target.onscroll()));
function mark(id, index) {
  [...$(id).children].forEach((button, i) => button.setAttribute('aria-pressed', i === index));
}

// 05:00 JST is 20:00 UTC on the preceding calendar day.
function isRecent(published, now) {
  const day = 86400000;
  const shift = 4 * 3600000;
  const yesterday = (Math.floor((now + shift) / day) - 1) * day - shift;
  return published >= yesterday && published <= now;
}

function updateRecent() {
  const now = Date.now();
  for (const tile of results.querySelectorAll('.card')) {
    const stamp = tile.querySelector('time').dateTime;
    if (!stamp.includes('T')) continue;
    const date = Date.parse(stamp);
    tile.querySelector('.recent').hidden = !isRecent(date, now);
  }
}

function seriesGroup({c, items}) {
  const group = document.createElement('div');
  group.className = 'collection';
  group.append(gameTitle(c));
  const categories = new Map();
  for (const item of items) {
    const name = item.video.series || 'その他';
    if (!categories.has(name)) categories.set(name, []);
    categories.get(name).push(item);
  }
  const names = seriesNames(categories.keys());
  for (const name of names) group.append(shelf(c, categories.get(name), name));
  return group;
}

function render() {
  const mode = location.hash.split('?')[0];
  const game = detail ? detail.channel : selected;
  const panel = $('#detail');
  panel.hidden = !detail;
  if (!detail) delete panel.dataset.route;
  document.title = detail ? detail.name + ' | ' + game.name + ' | Reel Shelf' : '最新動画 | Reel Shelf';
  const byCharacter = mode === '#characters';
  const grouped = mode === '#games' || mode === '#series' || byCharacter;
  const series = mode === '#series' && ['video', 'short'].includes(activeType);
  for (const button of $('#types').children) {
    button.setAttribute('aria-pressed', button.dataset.type === activeType);
  }
  const query = normalize(search.value);
  mark('#tabs', Math.max(0, modes.indexOf(mode)));
  mark('#filters', feed.indexOf(game) + 1);
  mark('#views', Number(listView));
  $('#views').hidden = grouped;
  results.className = detail ? 'detail-grid' : series || byCharacter ? 'series' : grouped ? 'shelves' : listView ? 'list' : '';
  observer.disconnect();
  upcoming.disconnect();
  if (!loaded.has(activeType)) {
    results.replaceChildren();
    $('#count').textContent = '…';
    statusLine.textContent = '読み込み中…';
    panel.hidden = true;
    loadType(activeType);
    return;
  }
  const groups = feed.filter(c => !game || game === c).map(c => {
    const filtered = c.videos.filter(v => v.type === activeType && (!detail ||
      (byCharacter ? characterNames(v).includes(detail.name) : (v.series || 'その他') === detail.name)))
      .filter(v => normalize([c.name, c.handle, v.title, v.series, ...(byCharacter ? characterNames(v) : [])].join(' ')).includes(query));
    const items = (mode === '#latest' ? filtered.slice(0,1) : filtered)
      .map(video => ({video, channel:c}));
    return {c, items};
  }).filter(group => group.items.length);
  const matches = groups.flatMap(group => group.items);
  if (detail) {
    grid(order.value === 'old' ? [...matches].reverse() : matches);
    if (panel.dataset.route !== location.hash) {
      panel.dataset.route = location.hash;
      showDetailTabs();
    }
    $('#detail h2 small').textContent = matches.length + ' 本';
  } else if (byCharacter) {
    results.replaceChildren(...groups.map(characterGroup));
  } else if (series) {
    results.replaceChildren(...groups.map(seriesGroup));
  } else if (grouped) {
    results.replaceChildren(...groups.map(({c, items}) => shelf(c, items)));
  } else {
    matches.sort((a,b) => b.video.order - a.video.order);
    grid(matches);
  }
  updateRecent();
  $('#count').textContent = matches.length + ' 本';
  statusLine.textContent = matches.length ? '' : '該当する動画がありません。';
}

async function init() {
  const response = await fetch('feed.json');
  if (!response.ok) throw Error(response.status);
  feed = await response.json();
  setupTypes();
  gameButton(null);
  feed.forEach((c,i) => {
    c.color = colors[i % colors.length];
    gameButton(c);
  });
  [...$('#tabs').children].forEach((button,i) => button.onclick = () => {
    if (location.hash === modes[i]) return;
    history.pushState(null, '', modes[i] || location.pathname + location.search);
    navigate();
  });
  [...$('#views').children].forEach((button,i) => button.onclick = () => {
    listView = i === 1;
    render();
  });
  setInterval(updateRecent, 30000);
  document.addEventListener('visibilitychange', updateRecent);
  window.onhashchange = navigate;
  order.onchange = search.oninput = render;
  navigate();
}
init().catch(error => {
  console.error(error);
  statusLine.textContent = '動画一覧を読み込めませんでした。ページを再読み込みしてください。';
});
