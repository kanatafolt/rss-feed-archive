// Only the explicit save action sends data. Keep drafts and credentials off disk.
function openEditor(initial, characters, initialName) {
  const editor = $('#editor'), auth = $('#auth');
  const game = $('#edit-game'), list = $('#edit-list'), rank = $('#rank');
  const entries = $('#entries'), find = $('#find'), scope = $('#scope');
  const key = characters ? 'characters' : activeType;
  const original = Object.fromEntries(feed.map(c => [c.handle, c.tables]));
  const draft = structuredClone(original);
  const history = [];
  let table, videos, visible;
  const dirty = () => history.length > 0;
  const warn = e => { if (dirty()) e.preventDefault(); };
  window.addEventListener('beforeunload', warn);
  editor.onclose = () => window.removeEventListener('beforeunload', warn);
  editor.oncancel = e => { e.preventDefault(); $('#dismiss').click(); };
  $('#dismiss').onclick = () => {
    if (!dirty() || confirm('未保存の変更をすべて破棄して閉じますか？')) editor.close();
  };
  $('#editor-title').textContent = (characters ? 'キャラ別' : 'シリーズ別') + 'の編集 ・ ' + kinds[activeType];
  $('#guide').textContent = characters
    ? 'チェックで複数のキャラに登録できます。名前と削除は全種別に反映されます。'
    : 'チェックで選択中のシリーズへ移動し、外すと「その他」に戻ります。';
  $('#position').hidden = characters;
  game.replaceChildren(...feed.map(c => new Option(c.name, c.handle)));
  game.value = initial.handle;

  function selectGame(id) {
    table = draft[game.value][key];
    videos = feed.find(c => c.handle === game.value).videos.filter(v => v.type === activeType);
    find.value = '';
    scope.value = 'all';
    refresh(id);
  }

  function record() {
    history.push({handle:game.value, id:list.value, before:structuredClone(table)});
  }

  function refresh(id = list.value, keepPosition = false) {
    visible = table.lists.filter(([,name]) => name);
    const counts = new Map();
    for (const v of videos) {
      for (const k of assignments(table, v, characters)) counts.set(k, (counts.get(k) || 0) + 1);
    }
    list.replaceChildren(...visible.map(([k,name]) => new Option(name + '（' + (counts.get(k) || 0) + ' 本）', k)));
    if (visible.some(([k]) => k === id)) list.value = id;
    const index = list.selectedIndex;
    rank.replaceChildren(...visible.map((_, i) => new Option((i+1) + ' 番目', i)));
    rank.selectedIndex = index;
    $('#up').disabled = index <= 0;
    $('#down').disabled = index >= visible.length - 1;
    $('#rename').disabled = $('#remove').disabled = !list.value || list.value === 'その他';
    $('#undo').disabled = $('#publish').disabled = !dirty();
    $('#changes').textContent = dirty() ? '未保存 ' + history.length + ' 件' : '変更なし';
    drawVideos(keepPosition);
  }

  function drawVideos(keepPosition = false) {
    const scroll = keepPosition ? entries.scrollTop : 0;
    const query = normalize(find.value);
    const names = new Map(visible);
    const fragment = document.createDocumentFragment();
    const results = [];
    for (const v of videos) {
      if (query && !normalize(v.title + ' ' + v.id).includes(query)) continue;
      const ids = assignments(table, v, characters);
      const member = ids.includes(list.value);
      const manual = Object.hasOwn(table.overrides, v.id);
      if (scope.value === 'in' && !member || scope.value === 'manual' && !manual ||
          scope.value === 'none' && (characters ? ids.length : ids[0] !== 'その他')) continue;
      results.push({v, ids, member, manual});
    }
    if (!results.length) fragment.append('該当する動画がありません。');
    function more() {
      for (const {v, ids, member, manual} of results.splice(0, 80)) {
        const row = document.createElement('div');
        const label = document.createElement('label');
        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.checked = member;
        checkbox.disabled = !list.value || (member && list.value === 'その他');
        checkbox.onchange = () => {
          record();
          const next = characters ? (member ? ids.filter(k => k !== list.value) : [...ids, list.value])
                                  : [member ? 'その他' : list.value];
          Object.defineProperty(table.overrides, v.id, {value:next, enumerable:true, configurable:true});
          refresh(list.value, true);
        };
        const text = document.createElement('span');
        const sub = document.createElement('small');
        sub.textContent = (v.day || v.date?.slice(0,10) || '') + '  ' +
          (ids.map(id => names.get(id)).join('・') || '未分類');
        text.append(v.title, sub);
        const thumb = new Image();
        thumb.alt = '';
        thumb.loading = 'lazy';
        thumb.decoding = 'async';
        const base = 'https://i.ytimg.com/vi/' + encodeURIComponent(v.id);
        thumb.onerror = () => {
          thumb.onerror = () => { thumb.style.visibility = 'hidden'; };
          thumb.src = base + '/hqdefault.jpg';
        };
        thumb.src = base + '/mqdefault.jpg';
        label.append(checkbox, thumb, text);
        row.append(label);
        if (manual) {
          const reset = document.createElement('button');
          reset.textContent = '自動に戻す';
          reset.onclick = () => {
            record();
            delete table.overrides[v.id];
            refresh(list.value, true);
          };
          row.append(reset);
        }
        const watch = document.createElement('a');
        watch.href = 'https://www.youtube.com/watch?v=' + encodeURIComponent(v.id);
        watch.target = '_blank';
        watch.rel = 'noopener';
        watch.textContent = '再生';
        row.append(watch);
        fragment.append(row);
      }
    }
    more();
    entries.replaceChildren(fragment);
    function append() {
      more();
      entries.append(fragment);
    }
    while (results.length && entries.scrollHeight < scroll + entries.clientHeight + 200) append();
    entries.scrollTop = scroll;
    entries.onscroll = () => {
      if (results.length && entries.scrollTop + entries.clientHeight > entries.scrollHeight - 300) append();
    };
  }

  game.onchange = () => selectGame();
  list.onchange = () => refresh();
  find.oninput = scope.onchange = () => drawVideos();
  $('#undo').onclick = () => {
    const {handle, id, before} = history.pop();
    draft[handle][key] = before;
    game.value = handle;
    selectGame(id);
  };

  function changeName(create) {
    const current = visible[list.selectedIndex];
    const name = prompt(create ? '新しいリスト名' : 'リスト名を変更', create ? '' : current[1])?.trim();
    if (!name || !create && name === current[1]) return;
    if (name.length > 80 || ['未分類','その他'].includes(name) ||
        visible.some(([, n]) => normalize(n) === normalize(name))) {
      alert('予約名・重複を避け、80文字以内で入力してください。');
      return;
    }
    record();
    const row = create ? [crypto.randomUUID(), name] : current;
    if (create) table.lists.push(row);
    else row[1] = name;
    refresh(row[0]);
  }
  $('#create').onclick = () => changeName(true);
  $('#rename').onclick = () => changeName(false);
  $('#remove').onclick = () => {
    const row = visible[list.selectedIndex];
    const message = characters ? '全種別からこのキャラの登録を外します。' : '登録動画は「その他」に移動します。';
    if (!confirm('「' + row[1] + '」を削除しますか？ ' + message)) return;
    record();
    row[1] = null;
    refresh();
  };

  function move(target) {
    const item = visible[list.selectedIndex];
    const dest = visible[target];
    if (item === dest) return;
    record();
    const index = table.lists.indexOf(dest);
    table.lists.splice(table.lists.indexOf(item), 1);
    table.lists.splice(index, 0, item);
    refresh();
  }
  $('#up').onclick = () => move(list.selectedIndex - 1);
  $('#down').onclick = () => move(list.selectedIndex + 1);
  rank.onchange = () => move(rank.selectedIndex);

  $('#publish').onclick = () => {
    $('#save-status').textContent = '';
    auth.showModal();
  };
  $('#cancel').onclick = () => auth.close();
  auth.onclose = () => { $('#token').value = ''; };
  auth.oncancel = e => { if ($('#commit').disabled) e.preventDefault(); };
  $('#commit').onclick = async () => {
    const token = $('#token').value.trim();
    $('#token').value = '';
    const status = $('#save-status');
    if (!token.startsWith('github_pat_')) {
      status.textContent = 'Fine-grained token を入力してください。';
      return;
    }
    $('#commit').disabled = $('#cancel').disabled = true;
    status.textContent = '保存中…';
    let sha;
    try {
      sha = await saveCatalog(draft, feed[0].catalogSha, token);
    } catch (error) {
      status.textContent = error.message;
      return;
    } finally {
      $('#commit').disabled = $('#cancel').disabled = false;
    }
    for (const c of feed) {
      c.tables = draft[c.handle];
      c.catalogSha = sha;
    }
    applyCatalog();
    if (detail) {
      const id = original[detail.channel.handle][key].lists.find(([,n]) => n === detail.name)?.[0];
      const name = detail.channel.tables[key].lists.find(([k]) => k === id)?.[1];
      if (name) {
        detail.name = name;
        window.history.replaceState(null, '', groupURL(detail.mode, detail.channel, name));
      } else if (id) exitDetail();
      delete $('#detail').dataset.route;
    }
    history.length = 0;
    auth.close();
    editor.close();
    render();
    statusLine.textContent = 'GitHub に保存しました。公開ページの更新には数分かかります。';
  };
  editor.showModal();
  selectGame(initial.tables[key].lists.find(([,name]) => name === initialName)?.[0]);
}

async function saveCatalog(data, sha, token) {
  const bytes = new TextEncoder().encode(JSON.stringify(data, null, 2) + '\n');
  let binary = '';
  for (const byte of bytes) binary += String.fromCharCode(byte);
  const response = await fetch('https://api.github.com/repos/kanatafolt/rss-feed-archive/contents/catalog.json', {
    method:'PUT', credentials:'omit', redirect:'error', referrerPolicy:'no-referrer',
    headers:{Authorization:'Bearer ' + token, 'Content-Type':'application/json'},
    body:JSON.stringify({message:'Update Reel Shelf lists and video assignments', branch:'main',
                         content:btoa(binary), sha})
  }).catch(() => { throw Error('通信に失敗しました。GitHub の保存状況を確認してください。'); });
  if ([409,422].includes(response.status)) {
    throw Error('保存できませんでした。別の更新がある場合は、公開後に再読み込みして編集し直してください。');
  }
  if (!response.ok) throw Error('保存失敗（' + response.status + '）。トークンと書き込み権限を確認してください。');
  return (await response.json()).content.sha;
}
