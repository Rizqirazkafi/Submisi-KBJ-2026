# Setup O: the app as a plain Node server on a VPS in the database region.
# Build context is the repo root:  docker build -f deploy/vps/Dockerfile -t edge-breakeven .
FROM node:24-slim AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# The build context has no .git, so the commit comes in as a build argument.
ARG GIT_SHA=unknown
ENV BUILD_TARGET=vps NEXT_TELEMETRY_DISABLED=1 GIT_SHA=$GIT_SHA
RUN npm run build

FROM node:24-slim
WORKDIR /app
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000 HOSTNAME=0.0.0.0
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
EXPOSE 3000
CMD ["node", "server.js"]
