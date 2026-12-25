# Development image: Vite serves the code and reloads it. The image for a server comes with the choice of hosting.
FROM node:24-slim

ENV CI=1
WORKDIR /repo
RUN corepack enable

COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
COPY apps/web/package.json apps/web/
RUN pnpm install --frozen-lockfile --filter @sample-hub/web

COPY tsconfig.base.json ./
COPY apps/web apps/web

WORKDIR /repo/apps/web
CMD ["node_modules/.bin/vite", "--host", "0.0.0.0", "--port", "5173", "--strictPort"]
