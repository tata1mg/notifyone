# The dashboard's development server, for the Compose stack. Not for production.
FROM node:20.4.0-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN --mount=type=secret,id=ca \
    if [ -s /run/secrets/ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/ca; fi; \
    npm ci --no-audit --no-fund
COPY . .
COPY --from=docker config/dashboard.json src/config.json
CMD ["npx", "webpack", "serve", "--config", "webpack/webpack.config.ts", "--env", "env=dev", "--no-open", "--no-client-overlay", "--host", "0.0.0.0"]
