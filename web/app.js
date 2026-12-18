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
const key = 'reel-shelf.hidden-types';
let hidden = new Set(['short']);
try {
  const saved = JSON.parse(localStorage.getItem(key));
  if (Array.isArray(saved)) hidden = new Set(saved);
} catch { /* Storage may be disabled. */ }

function setupTypes() {
  for (const [type, name] of Object.entries(kinds)) {
    if (type === 'unknown' && !feed.some(c => c.videos.some(v => v.type === type))) continue;
    const label = document.createElement('label');
    const box = document.createElement('input');
    box.type = 'checkbox';
    box.value = type;
    box.checked = !hidden.has(type);
    box.onchange = () => {
      if (box.checked) hidden.delete(type);
      else hidden.add(type);
      try { localStorage.setItem(key, JSON.stringify([...hidden])); } catch {}
      render();
    };
    label.append(box, name);
    $('#types').append(label);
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
  tile.querySelector('.kind').textContent = kinds[video.type];
  const image = tile.querySelector('img');
  image.onerror = () => image.remove();
  image.src = 'https://i.ytimg.com/vi/' + id + '/hqdefault.jpg';
  tile.querySelector('b').append(channelLink(channel));
  watch.textContent = watch.title = video.title;
  const time = tile.querySelector('time');
  time.dateTime = video.date;
  time.textContent = format.format(new Date(video.date)).replaceAll('-', '.')
    + (video.estimated ? '（推定）' : '');
  return tile;
}

const normalize = value => value.normalize('NFKC').toLowerCase().trim();
const modes = ['', '#latest', '#games', '#series'];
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
    selected = c;
    render();
  };
  $('#filters').append(button);
}

function shelf(c, items) {
  const group = document.createElement('article');
  const title = document.createElement('h2');
  title.append(badge(c), channelLink(c));
  const row = document.createElement('div');
  row.className = 'row';
  row.tabIndex = 0;
  row.setAttribute('role', 'group');
  row.setAttribute('aria-label', c.name + 'の動画、新着順');
  row.append(...items.map(card));
  const controls = document.createElement('div');
  controls.className = 'controls';
  for (const direction of [-1, 1]) {
    const button = document.createElement('button');
    button.textContent = direction < 0 ? '‹' : '›';
    button.setAttribute('aria-label', c.name + (direction < 0 ? 'の前の動画' : 'の次の動画'));
    button.onclick = () => row.scrollBy({left: direction * row.clientWidth * .85});
    controls.append(button);
  }
  const update = () => {
    controls.firstChild.disabled = row.scrollLeft < 1;
    controls.lastChild.disabled = row.scrollLeft + row.clientWidth >= row.scrollWidth - 1;
  };
  row.onscroll = update;
  observer.observe(row);
  group.append(title, controls, row);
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
    const date = Date.parse(tile.querySelector('time').dateTime);
    tile.querySelector('.recent').hidden = !isRecent(date, now);
  }
}

let seriesType = 'video';

function updateExpand() {
  $('#expand').textContent = results.querySelector('details:not([open])') ? 'すべて開く' : 'すべて閉じる';
}

function seriesGroup({c, items}, index) {
  const group = document.createElement('div');
  group.className = 'collection';
  const title = document.createElement('h2');
  title.append(badge(c), channelLink(c));
  group.append(title);
  const categories = new Map();
  for (const item of items) {
    const name = item.video.series || 'その他';
    if (!categories.has(name)) categories.set(name, []);
    categories.get(name).push(item);
  }
  const names = [...categories.keys()].sort((a,b) => Number(a === 'その他') - Number(b === 'その他'));
  names.forEach((name, i) => {
    const details = document.createElement('details');
    const summary = document.createElement('summary');
    const count = document.createElement('small');
    const videos = categories.get(name);
    count.textContent = videos.length + ' 本';
    summary.append(name, count);
    const grid = document.createElement('section');
    grid.setAttribute('aria-label', c.name + '・' + name);
    grid.append(...videos.map(card));
    details.append(summary, grid);
    details.open = Boolean(selected || search.value.trim() || (!index && !i));
    details.ontoggle = updateExpand;
    group.append(details);
  });
  return group;
}

$('#expand').onclick = () => {
  const open = Boolean(results.querySelector('details:not([open])'));
  results.querySelectorAll('details').forEach(d => d.open = open);
};
for (const button of document.querySelectorAll('[data-type]')) {
  button.onclick = () => {
    seriesType = button.dataset.type;
    render();
  };
}

function render() {
  const mode = location.hash;
  const grouped = mode === '#games';
  const series = mode === '#series';
  $('#types').hidden = series;
  $('#series-tools').hidden = !series;
  $('h1').textContent = series ? 'シリーズ別' : '最新動画';
  search.placeholder = series ? 'シリーズ・動画・ゲームを検索' : '動画・チャンネルを検索';
  mark('#series-tools div', seriesType === 'video' ? 0 : 1);
  const query = normalize(search.value);
  mark('#tabs', Math.max(0, modes.indexOf(mode)));
  mark('#filters', feed.indexOf(selected) + 1);
  mark('#views', Number(listView));
  $('#views').hidden = grouped || series;
  results.className = series ? 'series' : grouped ? 'shelves' : listView ? 'list' : '';
  observer.disconnect();
  const groups = feed.filter(c => !selected || selected === c).map(c => {
    const filtered = c.videos.filter(v => series ? v.type === seriesType : !hidden.has(v.type))
      .filter(v => normalize([c.name, c.handle, v.title, series ? v.series : ''].join(' ')).includes(query));
    const items = (mode === '#latest' ? filtered.slice(0,1) : filtered)
      .map(video => ({video, channel:c}));
    return {c, items};
  }).filter(group => group.items.length);
  const matches = groups.flatMap(group => group.items);
  if (series) {
    results.replaceChildren(...groups.map(seriesGroup));
    $('#expand').hidden = !matches.length;
    updateExpand();
  } else if (grouped) {
    results.replaceChildren(...groups.map(({c, items}) => shelf(c, items)));
  } else {
    matches.sort((a,b) => Date.parse(b.video.date) - Date.parse(a.video.date));
    results.replaceChildren(...matches.map(card));
  }
  updateRecent();
  $('#count').textContent = matches.length + ' 本';
  statusLine.textContent = matches.length ? '' : series || $('#types :checked')
    ? '該当する動画がありません。' : '表示する動画の種類を選んでください。';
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
    location.hash = modes[i];
  });
  [...$('#views').children].forEach((button,i) => button.onclick = () => {
    listView = i === 1;
    render();
  });
  setInterval(updateRecent, 30000);
  document.addEventListener('visibilitychange', updateRecent);
  window.onhashchange = search.oninput = render;
  render();
}
init().catch(error => {
  console.error(error);
  statusLine.textContent = '動画一覧を読み込めませんでした。ページを再読み込みしてください。';
});
