// A port nobody uses, so that several test runs fit on one computer.
import {createServer} from 'node:net';
export const freePort = () => new Promise((resolve, reject) => {
  const s = createServer().on('error', reject).listen(0, '127.0.0.1', () => { const {port} = s.address(); s.close(() => resolve(port)); });
});
