# Build from the repository root, because the website uses contracts/:
#   docker build -f website/Dockerfile --build-arg NEXT_PUBLIC_API_BASE_URL=... .
FROM node:22-alpine AS builder
WORKDIR /app/website
COPY website/package*.json ./
RUN npm ci
COPY contracts /app/contracts
COPY website ./
ARG NEXT_PUBLIC_API_BASE_URL
RUN test -n "$NEXT_PUBLIC_API_BASE_URL" && npm run build && npm prune --omit=dev

FROM node:22-alpine
WORKDIR /app/website
ENV NODE_ENV=production
COPY --from=builder /app/website/package.json /app/website/next.config.mjs ./
COPY --from=builder /app/website/.next ./.next
COPY --from=builder /app/website/node_modules ./node_modules
USER node
EXPOSE 3000
CMD ["node_modules/.bin/next", "start"]
