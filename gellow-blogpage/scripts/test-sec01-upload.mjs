import assert from 'node:assert/strict';
import test from 'node:test';
import handler from '../api/blob-upload.js';

for (const method of ['GET', 'HEAD', 'POST', 'PUT', 'DELETE', 'OPTIONS']) {
  test(`Blob endpoint refuses ${method} without reading input`, async () => {
    const request = {
      method,
      get body() { throw new Error('must not read body'); },
      json() { throw new Error('must not parse body'); },
      [Symbol.asyncIterator]() { throw new Error('must not consume stream'); },
    };
    const response = await handler(request);
    assert.equal(response.status, 403);
    assert.equal(response.headers.get('Cache-Control'), 'no-store');
    assert.deepEqual(await response.json(), { error: 'legacy upload endpoint disabled' });
  });
}

test('Vercel Node response path also refuses token and callback payloads', async () => {
  for (const type of ['blob.generate-client-token', 'blob.upload-completed']) {
    const headers = {};
    const response = {
      setHeader(name, value) { headers[name] = value; },
      status(code) { this.code = code; return this; },
      json(data) { this.data = data; return this; },
    };
    const result = await handler({method: 'POST', body: {type}}, response);
    assert.equal(result.code, 403);
    assert.equal(headers['Cache-Control'], 'no-store');
    assert.deepEqual(result.data, { error: 'legacy upload endpoint disabled' });
    assert(!('clientToken' in result.data));
  }
});
