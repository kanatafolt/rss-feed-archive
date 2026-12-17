const $ = selector => document.querySelector(selector);
const channel = $('select');
const search = $('input');
const results = $('section');
const statusLine = $('[role=status]');
const colors = ['#476fc4','#7655b2','#ce505b','#97701b','#317886','#4481ae',
                '#596582','#21836f','#af5188','#5652be','#a94866'];
const format = new Intl.DateTimeFormat('sv-SE', {
  timeZone:'Asia/Tokyo', year:'numeric', month:'2-digit', day:'2-digit',
  hour:'2-digit', minute:'2-digit'
});
let feed = [];
let showAll = false;

function card({name, color, video}) {
  const link = $('template').content.firstElementChild.cloneNode(true);
  const id = encodeURIComponent(video.id);
  link.href = 'https://www.youtube.com/watch?v=' + id;
  link.style.setProperty('--color', color);
  link.querySelector('strong').textContent = name;
  const image = link.querySelector('img');
  image.onerror = () => image.remove();
  image.src = 'https://i.ytimg.com/vi/' + id + '/hqdefault.jpg';
  link.querySelector('b').textContent = name;
  link.querySelector('h2').textContent = link.title = video.title;
  const time = link.querySelector('time');
  time.dateTime = video.date;
  time.textContent = format.format(new Date(video.date)).replaceAll('-', '.')
    + (video.estimated ? '（推定）' : '');
  return link;
}

const normalize = value => value.normalize('NFKC').toLowerCase().trim();
function render() {
  const query = normalize(search.value);
  const matches = feed.filter(c => !channel.value || c.handle === channel.value)
    .flatMap(({videos, handle, name, color}) => (showAll ? videos : videos.slice(0,1))
      .filter(v => normalize([name, handle, v.title].join(' ')).includes(query))
      .map(video => ({video, color, name})))
    .sort((a,b) => Date.parse(b.video.date) - Date.parse(a.video.date));
  results.replaceChildren(...matches.map(card));
  $('#count').textContent = showAll ? matches.length + ' 本' : matches.length + ' チャンネル';
  statusLine.textContent = matches.length ? '' : '該当する動画がありません。';
}

function buttons(selector, change) {
  const group = document.querySelectorAll(selector + ' button');
  group.forEach((button, i) => button.onclick = () => {
    group.forEach(item => item.setAttribute('aria-pressed', item === button));
    change(i);
  });
}

async function init() {
  const response = await fetch('feed.json');
  if (!response.ok) throw Error(response.status);
  feed = await response.json();
  feed.forEach((c,i) => {
    c.color = colors[i % colors.length];
    channel.add(new Option(c.name, c.handle));
  });
  buttons('#tabs', i => { showAll = i === 1; render(); });
  buttons('#views', i => results.classList.toggle('list', i === 1));
  channel.onchange = search.oninput = render;
  render();
}
init().catch(error => {
  console.error(error);
  statusLine.textContent = '動画一覧を読み込めませんでした。ページを再読み込みしてください。';
});
