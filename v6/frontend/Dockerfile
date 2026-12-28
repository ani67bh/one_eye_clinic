# ── Stage 1: Build ───────────────────────────────────────────────────────────
# This stage installs dependencies and compiles the React app into static files.
# The final image won't contain Node.js at all — this stage is thrown away after
# the build, keeping the production image small (~25 MB instead of ~150 MB).
FROM node:20-slim AS build

WORKDIR /app

# Copy package files first so Docker caches the npm ci layer.
# If only source code changes (not package.json), this layer is reused.
COPY package.json package-lock.json ./
RUN npm ci

# VITE_API_BASE_URL is baked into the compiled JS at build time.
# Vite replaces import.meta.env.VITE_API_BASE_URL with the literal string
# during the build — there is no runtime substitution.
# Pass it with --build-arg at docker build time.
# Default: local dev backend. Override for Kubernetes (see commands below).
ARG VITE_API_BASE_URL=http://localhost:8001
ENV VITE_API_BASE_URL=$VITE_API_BASE_URL

# Copy the rest of the source and build
COPY . .
RUN npm run build
# Output lands in /app/dist — a folder of plain HTML, CSS, JS files


# ── Stage 2: Serve ───────────────────────────────────────────────────────────
# nginx is a high-performance static file server.
# We copy only the /app/dist output from the build stage — nothing else.
# The final image has no Node.js, no source code, no node_modules.
FROM nginx:alpine

# Copy compiled React app into nginx's default web root
COPY --from=build /app/dist /usr/share/nginx/html

# Replace nginx's default config with ours.
# The key addition: `try_files` for SPA client-side routing.
# Without it, refreshing any page other than / gives nginx a 404 because
# the file literally doesn't exist on disk — the router is in JavaScript.
COPY nginx.conf /etc/nginx/conf.d/default.conf

# Document the port nginx listens on
EXPOSE 80

# nginx starts automatically — no CMD needed (the base image provides it)
