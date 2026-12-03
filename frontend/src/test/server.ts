import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';

export const API = 'http://localhost:8000/api/v1';

/** MSW server; individual tests register handlers with `server.use(...)`. */
export const server = setupServer(http.get(`${API}/:kind/:id/image`, () => HttpResponse.json({ image: null, retry: false })));
