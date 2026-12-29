# The tag is for people, the digest makes sure every build uses the same image.
FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY kpi ./kpi

# Runs the tests inside the same image that ships: docker build --target test .
FROM base AS test
COPY tests ./tests
RUN python -m unittest

FROM base
ARG VERSION=development
ENV APP_VERSION=$VERSION
# A number, not a name, so Kubernetes can check that it is not root.
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "kpi.server"]
