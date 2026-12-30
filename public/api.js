// The demo uses a random browser ID. It is not a login or an access token.
function workspaceId() {
  const key = 'flowdesk.workspace';
  const id = localStorage.getItem(key) || crypto.randomUUID();
  localStorage.setItem(key, id);
  return id;
}

async function request(path, method = 'GET', body) {
  const headers = { 'X-Workspace': workspaceId() };
  if (body) headers['Content-Type'] = 'application/json';
  const response = await fetch('/api/' + path, {
    method,
    headers,
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(15000),
  });
  const result = await response.json();
  if (!response.ok) {
    const message = typeof result.detail === 'string' ? result.detail : 'Ошибка запроса';
    throw Object.assign(new Error(message), { status: response.status });
  }
  return { data: result, headers: response.headers };
}

export const getBoard = async () => (await request('board')).data;
export const resetBoard = async () => (await request('reset', 'POST')).data;

export async function changeStatus(id, status) {
  const { data, headers } = await request('applications/' + id, 'PATCH', { status });
  const promotedId = Number(headers.get('X-Promoted-Id'));
  return { data, promoted: data.applications.find(row => row.id === promotedId) };
}
