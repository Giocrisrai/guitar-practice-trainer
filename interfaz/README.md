# interfaz

The React 19 + Vite interface of Guitar Practice Trainer. The Python server
(`uv run guitarra`) serves the built files from `interfaz/dist`, so build it
before starting the server:

```bash
pnpm install
pnpm build   # produces dist/, served by the Python server
pnpm test    # Vitest + Testing Library
pnpm lint    # oxlint
```

`pnpm dev` starts the Vite dev server, which proxies `/api` and `/ws` to the
Python server on `127.0.0.1:8420`. See the [main README](../README.md) for the rest.
