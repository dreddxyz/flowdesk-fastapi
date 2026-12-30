import { getBoard, changeStatus, resetBoard } from './api.js';
import { labels, statusLabel, selectRows, enrollment, queueSize, csv } from './model.js';

const $ = (selector) => document.querySelector(selector);
const icon = (name) => '<svg aria-hidden="true"><use href="#i-' + name + '"/></svg>';
const esc = (value) =>
  String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;');
const palette = ['#d3a9ff', '#88c1ff', '#f4acbe', '#84dfc9', '#fac091', '#aaa5ff'];
const pageSize = 8;
const blank = () => ({ course: '', status: '', search: '', source: '', oldest: false, page: 1 });
let state = blank();
let board,
  selected,
  saving = false,
  toastTimer;
const groups = () => location.hash === '#groups';
const courseOf = (row) => board.courses.find((c) => c.id === row.course_id);
const filtered = () =>
  selectRows(board.applications, { ...state, status: groups() ? 'enrolled' : state.status });

function formatDate(iso) {
  const local = new Date(iso);
  const day = local
    .toLocaleDateString('ru-RU', { day: 'numeric', month: 'short', timeZone: 'Europe/Moscow' })
    .replace('.', '');
  const time = local.toLocaleTimeString('ru-RU', {
    hour: '2-digit',
    minute: '2-digit',
    timeZone: 'Europe/Moscow',
  });
  return day + ' <span>' + time + '</span>';
}

function courseCard(course) {
  const used = enrollment(board.applications, course.id);
  const waiting = queueSize(board.applications, course.id);
  const segments = Array.from(
    { length: course.capacity },
    (_, i) => '<span class="' + (i < used ? 'filled' : '') + '"></span>',
  ).join('');
  return `<button class="course" data-course="${esc(course.id)}" aria-pressed="${course.id === state.course}"
    title="Фильтр по курсу «${esc(course.title)}»">
    <strong>${esc(course.title)}</strong>
    <div class="occupancy"><b>${used}</b> из ${course.capacity} мест</div>
    <div class="meter" aria-hidden="true">${segments}</div>
    ${waiting ? `<span class="queue-count">В очереди · ${waiting}</span>` : ''}
    <img alt="" src="/art/${esc(course.id)}.svg" width="148" height="148">
  </button>`;
}

function rowButton(row) {
  const initials = row.name
    .split(' ')
    .map((part) => part[0])
    .join('');
  const sourceIcon = { Telegram: 'tg', ВКонтакте: 'vk' }[row.source] || 'globe';
  return `<button class="row" data-id="${row.id}" aria-haspopup="dialog">
    <span class="id">${row.id}</span>
    <span class="student"><span class="avatar" aria-hidden="true" style="--avatar:${palette[row.id % palette.length]}">${esc(initials)}</span>${esc(row.name)}</span>
    <span class="course-name" data-course="${esc(row.course_id)}"><i></i>${esc(courseOf(row).title)}</span>
    <span class="source">${icon(sourceIcon)}${esc(row.source)}</span>
    <time class="date" datetime="${esc(row.created_at)}">${formatDate(row.created_at)}</time>
    <span class="pill ${row.status}"><i></i>${statusLabel(row)}</span>${icon('arrow')}
  </button>`;
}

function render() {
  if (!board) return;
  const list = filtered();
  const max = Math.max(1, Math.ceil(list.length / pageSize));
  state.page = Math.min(max, Math.max(state.page, 1));
  const offset = (state.page - 1) * pageSize;

  const focus = document.activeElement;
  const reusable = focus?.closest('#courses, #pages, #tabs');
  const index = reusable ? [...reusable.children].indexOf(focus) : -1;
  $('#title').textContent = groups() ? 'Группы' : 'Заявки';
  document.title = $('#title').textContent + ' · Flowdesk';
  $('#count').textContent = groups() ? board.courses.length : board.applications.length;
  for (const link of document.querySelectorAll('nav a')) {
    if ((link.hash === '#groups') === groups()) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  $('#courses').innerHTML = board.courses.map(courseCard).join('');
  $('#course').value = state.course;
  $('#source').value = state.source;
  $('#search').value = state.search;
  $('#sort').classList.toggle('oldest', state.oldest);
  $('#sort').disabled = state.status === 'waitlisted';
  $('#sort').title = $('#sort').disabled
    ? 'Сначала по курсу, затем по месту в очереди'
    : state.oldest ? 'Сначала новые' : 'Сначала старые';
  $('#filters').classList.toggle('active', Boolean(state.source || state.course));
  const totals = selectRows(board.applications, { ...state, status: '' });
  const tabs = {
    '': 'Все',
    new: 'Новые',
    contacted: 'В работе',
    enrolled: 'Зачислены',
    waitlisted: 'Очередь',
    declined: 'Отказы',
  };
  $('#tabs').innerHTML = groups()
    ? `<strong>Зачислено · ${list.length}</strong>`
    : Object.entries(tabs)
        .map(([key, text]) => {
          const n = key ? totals.filter((r) => r.status === key).length : totals.length;
          return `<button data-status="${key}" aria-pressed="${key === state.status}">${text} <span>${n}</span></button>`;
        })
        .join('');
  $('#rows').innerHTML =
    list
      .slice(offset, offset + pageSize)
      .map(rowButton)
      .join('') ||
    (state.status === 'waitlisted' && !state.course && !state.source && !state.search
      ? '<div class="empty">В очереди пока никого нет. Когда группа заполнится, откройте заявку и выберите «В очереди».</div>'
      : '<div class="empty">Ничего не найдено<button id="clear-empty">Сбросить фильтры</button></div>');
  $('#summary').textContent = list.length
    ? `${offset + 1}–${Math.min(offset + pageSize, list.length)} из ${list.length}`
    : '0 записей';
  $('#pages').innerHTML =
    max === 1
      ? ''
      : `<button class="back" data-page="${state.page - 1}" aria-label="Назад" ${state.page === 1 ? 'disabled' : ''}>${icon('arrow')}</button>` +
        Array.from(
          { length: max },
          (_, i) =>
            `<button data-page="${i + 1}" ${i + 1 === state.page ? 'aria-current="page"' : ''}>${i + 1}</button>`,
        ).join('') +
        `<button data-page="${state.page + 1}" aria-label="Вперёд" ${state.page === max ? 'disabled' : ''}>${icon('arrow')}</button>`;
  $('#export').disabled = !list.length;
  if (index >= 0) reusable.children[index]?.focus({ preventScroll: true });
}

function showBoard(data) {
  board = data;
  $('#notice').hidden = true;
  if ($('#course').options.length === 1) {
    for (const c of board.courses) $('#course').add(new Option(c.title, c.id));
    for (const s of new Set(board.applications.map((r) => r.source))) $('#source').add(new Option(s, s));
  }
  render();
}

async function load() {
  $('#retry').disabled = true;
  try {
    showBoard(await getBoard());
  } catch {
    $('#notice span').textContent = 'Не удалось получить заявки. Проверьте подключение и повторите запрос.';
    $('#notice').hidden = false;
    if (!board) $('#rows').innerHTML = '<div class="empty">Данные недоступны</div>';
  } finally {
    $('#retry').disabled = false;
  }
}

function toast(message) {
  clearTimeout(toastTimer);
  $('#toast').textContent = message;
  $('#toast').hidden = false;
  toastTimer = setTimeout(() => ($('#toast').hidden = true), 3200);
}
function filter(patch) {
  state = { ...state, page: 1, ...patch };
  render();
}
function closeMenus() {
  for (const button of document.querySelectorAll('[aria-expanded=true]')) {
    button.setAttribute('aria-expanded', 'false');
    document.getElementById(button.getAttribute('aria-controls')).hidden = true;
  }
}
document.addEventListener('click', (event) => {
  const toggle = event.target.closest('[aria-controls]');
  if (toggle) {
    const open = toggle.getAttribute('aria-expanded') === 'true';
    closeMenus();
    if (!open) {
      toggle.setAttribute('aria-expanded', 'true');
      document.getElementById(toggle.getAttribute('aria-controls')).hidden = false;
    }
  } else if (!event.target.closest('.popover')) closeMenus();
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') {
    const button = $('[aria-expanded=true]');
    closeMenus();
    button?.focus();
  }
});
window.addEventListener('hashchange', () => filter(blank()));
$('#retry').onclick = load;
$('#courses').onclick = (e) => {
  const card = e.target.closest('button');
  if (card) filter({ course: state.course === card.dataset.course ? '' : card.dataset.course });
};
$('#tabs').onclick = (e) => {
  const tab = e.target.closest('button');
  if (tab) filter({ status: tab.dataset.status });
};
$('#pages').onclick = (e) => {
  const page = e.target.closest('button');
  if (page) {
    filter({ page: Number(page.dataset.page) });
    if ($('.panel').getBoundingClientRect().top < 0) $('.panel').scrollIntoView();
  }
};
$('#sort').onclick = () => filter({ oldest: !state.oldest });
$('#search').oninput = (e) => filter({ search: e.target.value });
$('#course').onchange = (e) => filter({ course: e.target.value });
$('#source').onchange = (e) => filter({ source: e.target.value });
$('#clear').onclick = () => {
  closeMenus();
  filter(blank());
};
$('#export').onclick = () => {
  const text = csv(filtered(), board.courses);
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = groups() ? 'flowdesk-groups.csv' : 'flowdesk-applications.csv';
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
};

function showFeedback(status) {
  const course = courseOf(selected);
  const next = board.applications.find(
    (r) => r.course_id === course.id && r.waitlist_position === 1,
  );
  const free = course.capacity - enrollment(board.applications, course.id);
  let message = `Свободных мест в группе — ${free} из ${course.capacity}.`;
  if (status === 'waitlisted') {
    message = selected.waitlist_position === 1
      ? 'При первом же свободном месте ученик будет зачислен автоматически.'
      : 'Как только подойдёт очередь, ученик будет зачислен автоматически.';
  } else if (selected.status === 'waitlisted') {
    message = 'Заявка выйдет из очереди. При повторной записи она попадёт в конец списка.';
  } else if (selected.status === 'enrolled' && next) {
    message = status === 'enrolled'
      ? `Следующее свободное место получит ${next.name} (№${next.id}).`
      : `После сохранения место автоматически получит ${next.name} (№${next.id}).`;
  } else if (!free && selected.status !== 'enrolled') {
    message = 'Группа заполнена. Выберите «В очереди», чтобы добавить заявку в лист ожидания.';
  }
  $('#feedback').textContent = message;
}

function showDetails(row) {
  selected = row;
  const course = courseOf(row);
  const free = course.capacity - enrollment(board.applications, course.id);
  const locked = !free && row.status !== 'enrolled';
  const position = row.waitlist_position ?? (queueSize(board.applications, course.id) + 1);
  $('#number').textContent = 'Заявка №' + row.id;
  $('#student').textContent = row.name;
  $('#meta').innerHTML = `${esc(course.title)} · ${esc(row.source)}<br>${formatDate(row.created_at)} МСК`;
  $('#choices').innerHTML = Object.entries(labels)
    .filter(([key]) => key !== 'waitlisted' || locked)
    .map(
      ([key, text]) =>
        `<label><input type="radio" name="status" value="${key}" ${row.status === key ? 'checked' : ''}
          ${locked && key === 'enrolled' ? 'disabled' : ''}>${text}${key === 'waitlisted' ? `<span>№${position}</span>` : ''}</label>`,
    )
    .join('');
  showFeedback(row.status);
  $('#save').disabled = true;
  $('#save').textContent = 'Сохранить';
  if (!$('#detail').open) $('#detail').showModal();
}
$('#rows').onclick = (e) => {
  if (e.target.closest('#clear-empty')) return filter(blank());
  const button = e.target.closest('[data-id]');
  if (button) showDetails(board.applications.find((r) => r.id === Number(button.dataset.id)));
};
$('#edit').onchange = (e) => {
  $('#save').disabled = e.target.value === selected.status;
  showFeedback(e.target.value);
};
for (const dialog of document.querySelectorAll('dialog')) {
  dialog.oncancel = (e) => {
    if (saving) e.preventDefault();
  };
  dialog.querySelector('.close').onclick = () => {
    if (!saving) dialog.close();
  };
  dialog.onclick = (e) => {
    if (saving || e.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (e.clientX < rect.left || e.clientY < rect.top || e.clientX > rect.right || e.clientY > rect.bottom)
      dialog.close();
  };
}
$('#edit').onsubmit = async (e) => {
  e.preventDefault();
  if (saving || $('#save').disabled) return;
  const status = new FormData(e.target).get('status');
  saving = true;
  $('#save').disabled = true;
  $('#save').textContent = 'Сохраняем…';
  $('fieldset').disabled = true;
  try {
    const { data, promoted } = await changeStatus(selected.id, status);
    $('#detail').close();
    showBoard(data);
    $(`[data-id="${selected.id}"]`)?.focus({ preventScroll: true });
    const updated = data.applications.find((r) => r.id === selected.id);
    toast(promoted
      ? `Заявка №${selected.id} · ${statusLabel(updated)}. Место получает ${promoted.name} из очереди.`
      : `Заявка №${selected.id} · ${statusLabel(updated)}`);
  } catch (error) {
    if (error.status === 409) {
      await load();
      showDetails(board.applications.find((r) => r.id === selected.id));
      $('#feedback').textContent = error.message;
    } else {
      $('#feedback').textContent = 'Не удалось подтвердить изменение. Можно повторить запрос.';
      $('#save').disabled = false;
    }
  } finally {
    $('fieldset').disabled = false;
    $('#save').textContent = 'Сохранить';
    saving = false;
  }
};
$('#reset').onclick = () => {
  closeMenus();
  $('#reset-box').showModal();
};
$('#confirm-reset').onclick = async () => {
  if (saving) return;
  saving = true;
  $('#confirm-reset').disabled = true;
  try {
    const data = await resetBoard();
    state = blank();
    $('#reset-box').close();
    showBoard(data);
    toast('Исходные заявки восстановлены');
  } catch {
    $('#reset-box').close();
    toast('Не удалось сбросить изменения. Попробуйте ещё раз.');
  } finally {
    saving = false;
    $('#confirm-reset').disabled = false;
  }
};
load();
