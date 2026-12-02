import { setupServer } from 'msw/node';

export const API = 'http://localhost:8000/api/v1';

/** MSW server; individual tests register handlers with `server.use(...)`. */
export const server = setupServer();
