# Sapka – web app

Vue 3 + TypeScript + Vite. Lists the pools and shows today's weather and
predicted attendance for each of them.

```sh
yarn install
yarn dev      # http://localhost:5173, expects the backend on http://127.0.0.1:8000
yarn build    # type-checks and builds into dist/
```

Copy `.env.example` to `.env` and change `VITE_API_URL` to use another backend.
Pages: `/` lists the pools, `/<id>` shows one pool (IDs in `src/helpers/pools.ts`).
