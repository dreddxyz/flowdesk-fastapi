export const labels = {
  new: 'Новая', contacted: 'В работе', enrolled: 'Зачислена', declined: 'Отказ', waitlisted: 'В очереди',
};

export function statusLabel(row) {
  return row.status === 'waitlisted' ? `${labels.waitlisted} №${row.waitlist_position}` : labels[row.status];
}

export function queueSize(rows, course) {
  return rows.filter(r => r.course_id === course && r.status === 'waitlisted').length;
}

const normalize = text => String(text).toLowerCase().replaceAll('ё', 'е').replace(/\s+/g,' ').trim();

export function selectRows(rows, {course, source, status, search = '', oldest}) {
  const needle = normalize(search).replace(/^[№#]\s*/, '');
  const filtered = rows.filter(row =>
    (!course || course === row.course_id) &&
    (!source || source === row.source) &&
    (!status || status === row.status) &&
    (normalize(row.name).includes(needle) || String(row.id).includes(needle))
  );
  if (status === 'waitlisted') {
    return filtered.sort((a, b) => a.course_id.localeCompare(b.course_id) ||
      a.waitlist_position - b.waitlist_position);
  }
  return filtered.sort((a, b) => (oldest ? 1 : -1) * a.created_at.localeCompare(b.created_at));
}

export function enrollment(rows, course) {
  return rows.filter(r => r.course_id === course && r.status === 'enrolled').length;
}

export function csv(rows, courses) {
  const header = ['№', 'Ученик', 'Курс', 'Источник', 'Дата заявки', 'Статус'];
  const quote = value => '"' + String(value).replaceAll('"', '""') + '"';
  const lines = rows.map(r => [r.id, r.name, courses.find(c => c.id === r.course_id).title,
    r.source, r.created_at, statusLabel(r)]);
  return '\uFEFF' + [header, ...lines].map(row => row.map(quote).join(';')).join('\r\n');
}
