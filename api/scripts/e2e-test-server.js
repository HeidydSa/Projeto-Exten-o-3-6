import cors from 'cors';
import express from 'express';
import fs from 'node:fs/promises';
import helmet from 'helmet';
import { PGlite } from '@electric-sql/pglite';
import { pool } from '../src/config/db.config.js';
import { createAndamentoTarefa } from '../src/composition/create_andamento_tarefa.js';
import { createAuth } from '../src/composition/create_auth.js';
import { createComentario } from '../src/composition/create_comentario.js';
import { createEquipe } from '../src/composition/create_equipe.js';
import { createFuncao } from '../src/composition/create_funcao.js';
import { createMembroEquipe } from '../src/composition/create_membro_equipe.js';
import { createProjeto } from '../src/composition/create_projeto.js';
import { createTarefa } from '../src/composition/create_tarefa.js';
import { createUsuario } from '../src/composition/create_usuario.js';
import { buildRoutes } from '../src/routes/index.js';

process.env.JWT_SECRET = 'sentinel-e2e-only-secret';
delete process.env.AUTH_KEY;

const database = new PGlite();
const runQuery = (sql, values = []) => {
  if (!values.length && /^(BEGIN|COMMIT|ROLLBACK)$/i.test(sql.trim())) {
    return database.exec(sql);
  }
  return database.query(sql, values);
};

let connectionQueue = Promise.resolve();
pool.connect = async () => {
  const previous = connectionQueue;
  let releaseConnection;
  connectionQueue = new Promise((resolve) => {
    releaseConnection = resolve;
  });
  await previous;
  let released = false;
  return {
    query: runQuery,
    release() {
      if (released) return;
      released = true;
      releaseConnection();
    },
  };
};
pool.query = runQuery;

async function initializeDatabase() {
  const schema = await fs.readFile(
    new URL('../src/create.sql', import.meta.url),
    'utf8'
  );
  await database.exec(
    schema.replace('CREATE EXTENSION IF NOT EXISTS "pgcrypto";', '')
  );
  await database.exec(
    await fs.readFile(
      new URL('../migrations/20261104_equipes.sql', import.meta.url),
      'utf8'
    )
  );
  await database.exec(
    "INSERT INTO funcao(id,tipo) VALUES(1,'Adm'),(2,'Gerente'),(3,'Desenvolvedor'),(4,'Analista')"
  );
}

await initializeDatabase();

const app = express();
app.use(express.json());
app.use(helmet());
app.use(cors({ origin: '*' }));
app.get('/__e2e/health', (_req, res) =>
  res.json({ service: 'sentinel-e2e-api' })
);
app.use(
  buildRoutes({
    controllers: {
      auth: createAuth(pool),
      funcao: createFuncao(pool),
      usuario: createUsuario(pool),
      equipe: createEquipe(pool),
      membroEquipe: createMembroEquipe(pool),
      projeto: createProjeto(pool),
      andamentoTarefa: createAndamentoTarefa(pool),
      tarefa: createTarefa(pool),
      comentario: createComentario(pool),
    },
  })
);

const port = Number(process.env.PORT || 9000);
const server = await new Promise((resolve, reject) => {
  const instance = app.listen(port, '127.0.0.1', () => resolve(instance));
  instance.once('error', reject);
});

async function shutdown() {
  server.close(async () => {
    await database.close();
    process.exit(0);
  });
}

process.on('SIGTERM', shutdown);
process.on('SIGINT', shutdown);
