# syntax=docker/dockerfile:1.7
# Permitnear website (AGPL-3.0)

FROM node:26-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --ignore-scripts
COPY . .
RUN npx svelte-kit sync && npm run build && npm prune --omit=dev --ignore-scripts

FROM node:26-alpine
ARG VERSION=0.0.0
ARG BUILD=dev
ARG REVISION=unknown
LABEL org.opencontainers.image.title="permitnear-web" \
      org.opencontainers.image.description="Website for alerts about air permits proposed near you" \
      org.opencontainers.image.source="https://github.com/lobojoel2003/Permitnear" \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.version="${VERSION}" \
      org.opencontainers.image.revision="${REVISION}"
ENV NODE_ENV=production \
    PORT=3000 \
    PERMITNEAR_BUILD=${BUILD}
WORKDIR /app
COPY --from=build /app/build ./build
COPY --from=build /app/node_modules ./node_modules
COPY --from=build /app/package.json ./package.json
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD wget -qO- http://127.0.0.1:3000/api/health >/dev/null || exit 1
CMD ["node", "build"]
