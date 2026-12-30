import assert from 'node:assert/strict';
import test from 'node:test';
import { selectRows, enrollment, csv } from '../public/model.js';

const rows = [
  { id: 2, name: 'Артём Белов', course_id: 'p', created_at: '2026-03-03', source: 'Сайт', status: 'new' },
  { id: 3, name: 'Кира Ким', course_id: 'p', created_at: '2026-03-04', source: 'Сайт', status: 'enrolled' },
  { id: 4, name: 'Анна Ким', course_id: 'd', created_at: '2026-03-05', source: 'VK', status: 'new' },
];

test('Search understands numbers, mixed case and е instead of ё', () => {
  for (const search of [' № 2', 'АРТЕМ', '  артём  белов ']) {
    assert.deepEqual(selectRows(rows, {search}), [rows[0]]);
  }
});

test('Filters intersect and sorting keeps the original list intact', () => {
  assert.deepEqual(selectRows(rows, {search:'Ким', source:'Сайт', course:'p'}), [rows[1]]);
  assert.deepEqual(selectRows(rows, {status:'new'}).map(r => r.id), [4,2]);
  assert.deepEqual(selectRows(rows, {oldest:true}), rows);
  assert.equal(enrollment(rows,'p'), 1);
  assert.equal(enrollment(rows,'d'), 0);
});

test('CSV includes the selection and handles quoted course names', () => {
  const text = csv([rows[1]], [{id:'p',title:'Курс "Python"'}]);
  assert.ok(text.startsWith('\uFEFF'));
  assert.ok(text.includes('Курс ""Python""'));
  assert.equal(text.split('\r\n').length, 2);
  assert.ok(text.includes('Зачислена'));
});

test('Filtering and exporting preserve the API position even if the first person is hidden', () => {
  const waiting = [
    { ...rows[1], status: 'waitlisted', waitlist_position: 2 },
    { ...rows[0], status: 'waitlisted', waitlist_position: 1 },
    { ...rows[2], status: 'waitlisted', waitlist_position: 1 },
  ];
  const selected = selectRows(waiting, {status: 'waitlisted', course: 'p'});
  assert.deepEqual(selected.map(r => r.id), [2, 3]);
  assert.equal(enrollment(waiting, 'p'), 0);
  const filtered = selectRows(waiting, {status: 'waitlisted', course: 'p', search: 'Ким'});
  assert.match(csv(filtered, [{id: 'p', title: 'Python'}]), /В очереди №2/);
});
