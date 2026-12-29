export const labels = {
  new: 'Новая', contacted: 'В работе', enrolled: 'Зачислена', declined: 'Отказ',
};

const normalize = text => String(text).toLowerCase().replaceAll('ё', 'е').replace(/\s+/g,' ').trim();

export function selectRows(rows, {course, source, status, search = '', oldest}) {
  const needle = normalize(search).replace(/^[№#]\s*/, '');
  const filtered = rows.filter(row =>
    (!course || course === row.course_id) &&
    (!source || source === row.source) &&
    (!status || status === row.status) &&
    (normalize(row.name).includes(needle) || String(row.id).includes(needle))
  );
  return filtered.sort((a, b) => (oldest ? 1 : -1) * a.created_at.localeCompare(b.created_at));
}

export function enrollment(rows, course) {
  return rows.filter(r => r.course_id === course && r.status === 'enrolled').length;
}

export function csv(rows, courses) {
  const header = ['№', 'Ученик', 'Курс', 'Источник', 'Дата заявки', 'Статус'];
  const quote = value => '"' + String(value).replaceAll('"', '""') + '"';
  const lines = rows.map(r => [r.id, r.name, courses.find(c => c.id === r.course_id).title,
    r.source, r.created_at, labels[r.status]]);
  return '\uFEFF' + [header, ...lines].map(row => row.map(quote).join(';')).join('\r\n');
}
