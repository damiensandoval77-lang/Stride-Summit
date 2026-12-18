/* Storage operations only. Authentication stays in the Edge Function entrypoint. */
const SAVE_TIMEOUT_MS = 10000;

function validDate(value) {
  if (typeof value !== 'string' || !/^(?!0000)\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const parsed = new Date(value + 'T12:00:00Z');
  return Number.isFinite(parsed.valueOf()) && parsed.toISOString().slice(0, 10) === value;
}

function validTimestamp(value) {
  return typeof value === 'string'
    && /^\d{4}-\d{2}-\d{2}T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d{1,6})?(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)$/.test(value)
    && validDate(value.slice(0, 10))
    && Number.isFinite(Date.parse(value));
}

function objectData(value) {
  return value != null && typeof value === 'object' && !Array.isArray(value)
    && Object.prototype.toString.call(value) === '[object Object]';
}

const failure = (status, message, extra = {}) => ({ status, body: { message, ...extra } });
const conflict = () => failure(409, 'This day changed since you opened it. Refresh and try again.', { conflict: true });

/**
 * Save one journal day through PostgREST.
 * expected_updated_at string: compare-and-save; null: insert-only; absent: legacy upsert.
 * The caller supplies an already-authorized table URL and storage headers.
 */
export async function saveEntry(input, { table, headers, fetcher = fetch, now = () => new Date() }) {
  if (!objectData(input) || !validDate(input.date)) return failure(400, 'Provide a valid entry date in YYYY-MM-DD format.');
  if (!objectData(input.data)) return failure(400, 'Entry data must be a JSON object.');
  const hasVersion = Object.prototype.hasOwnProperty.call(input, 'expected_updated_at');
  const expected = hasVersion ? input.expected_updated_at : undefined;
  if (hasVersion && expected !== null && !validTimestamp(expected)) {
    return failure(400, 'Provide a valid entry update timestamp or null.');
  }

  let url, requestHeaders, body;
  const method = typeof expected === 'string' ? 'PATCH' : 'POST';
  try {
    url = new URL(table);
    if (!['https:', 'http:'].includes(url.protocol)) return failure(502, 'Journal storage is unavailable.');
    // The caller supplies a table endpoint. Do not carry over unrelated filters or selections.
    url.search = '';
    if (typeof expected === 'string') {
      url.searchParams.set('entry_date', 'eq.' + input.date);
      url.searchParams.set('updated_at', 'eq.' + expected);
    } else if (!hasVersion) {
      url.searchParams.set('on_conflict', 'entry_date');
    }
    requestHeaders = new Headers(headers);
    requestHeaders.set('Content-Type', 'application/json');
    requestHeaders.set('Prefer', hasVersion ? 'return=representation' : 'resolution=merge-duplicates,return=representation');
    const clock = new Date(now()).valueOf();
    if (!Number.isFinite(clock)) return failure(502, 'Journal storage is unavailable.');
    // One millisecond past the previous value also exceeds Postgres microsecond precision.
    const changedAt = new Date(typeof expected === 'string' ? Math.max(clock, Date.parse(expected) + 1) : clock).toISOString();
    if (!validTimestamp(changedAt)) return failure(502, 'Journal storage is unavailable.');
    try {
      body = JSON.stringify({ entry_date: input.date, data: input.data, updated_at: changedAt });
      if (!objectData(JSON.parse(body).data)) return failure(400, 'Entry data must be a JSON object.');
    } catch {
      return failure(400, 'Entry data must contain valid JSON values.');
    }
  } catch {
    return failure(502, 'Journal storage is unavailable.');
  }

  const controller = new AbortController();
  let deadline, timedOut = false;
  const timeout = new Promise(resolve => {
    deadline = setTimeout(() => {
      timedOut = true;
      controller.abort();
      resolve(failure(504, 'Saving timed out. Refresh to check whether this entry was saved before trying again.'));
    }, SAVE_TIMEOUT_MS);
  });

  const request = async () => {
    try {
      const response = await fetcher(url.toString(), { method, headers: requestHeaders, body, signal: controller.signal });
      if (response.status === 409) return conflict();
      if (!response.ok) return failure(502, 'Could not save this entry. Please try again.');
      const rows = await response.json();
      if (method === 'PATCH' && Array.isArray(rows) && rows.length === 0) return conflict();
      if (!Array.isArray(rows) || rows.length !== 1 || !objectData(rows[0]) || rows[0].entry_date !== input.date
          || !objectData(rows[0].data) || !validTimestamp(rows[0].updated_at)) {
        return failure(502, 'Could not confirm the saved entry. Refresh before trying again.');
      }
      return { status: 200, body: { saved: true, entry: rows[0] } };
    } catch (error) {
      return timedOut || error?.name === 'AbortError'
        ? failure(504, 'Saving timed out. Refresh to check whether this entry was saved before trying again.')
        : failure(502, 'Could not save this entry. Please try again.');
    }
  };
  try {
    return await Promise.race([request(), timeout]);
  } finally {
    clearTimeout(deadline);
  }
}
