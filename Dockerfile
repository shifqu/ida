# Stage 1: Base build stage
FROM python:3.13-alpine AS builder

WORKDIR /app

# Set environment variables to optimize Python
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Install gettext because it is required for django's compilemessages
RUN apk add --no-cache gettext

# Copy only requirements files first for better caching
COPY requirements/ /app/requirements/

# Upgrade pip, install pip-tools, and install Python dependencies
RUN pip install --upgrade pip && \
    pip install -r requirements/main.txt

# Stage 2: Development stage
FROM builder AS development

COPY docker/entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh
ENTRYPOINT ["/entrypoint.sh"]

# Install development dependencies
RUN pip install -r requirements/dev.txt

# Run the application
CMD ["manage", "runserver", "0.0.0.0:38080"]

# Stage 3: Production stage, for Softllama Platform. It meets the parts of Moment's docs/runtime-contract.md that the platform
# relies on: a read-only root filesystem with /data and /tmp writable, secrets in /run/secrets, port 38080, /healthz, logs on
# the console, and nothing that is migrated or collected at start-up.
FROM builder AS production

# Create a non-privileged user
ARG UID=10001
ARG GID=10001
RUN addgroup -g "${GID}" appuser && \
    adduser -D -H -s "/sbin/nologin" -u "${UID}" -G appuser appuser && \
    install -d -o appuser -g appuser /data

# The commit, for the platform.
ARG APP_RELEASE=dev
ENV APP_RELEASE=${APP_RELEASE} \
    DJANGO_DEBUG=0 \
    DJANGO_DATABASE_NAME=/data/db.sqlite3 \
    DJANGO_MEDIA_ROOT=/data/media \
    DJANGO_PROJECT_STATIC_DIR=/app/static \
    DJANGO_STATIC_ROOT=/opt/ida/static \
    WEB_CONCURRENCY=2

# The code stays owned by root: the application cannot change it.
COPY static/ static/
COPY src/ src/
COPY pyproject.toml README.md ./

# Compile translations
RUN cd src/apps && django-admin compilemessages

# Install the application, and collect the static files that WhiteNoise serves
RUN pip install . --no-deps && \
    DJANGO_SECRET_KEY=build-only-not-a-secret manage collectstatic --noinput && \
    chmod -R a+rX /app /opt/ida

USER ${UID}:${GID}

EXPOSE 38080

# The access log has no query strings.
CMD ["gunicorn", "--bind", "0.0.0.0:38080", "--access-logfile", "-", "--access-logformat", "%({x-forwarded-for}i)s \"%(m)s %(U)s\" %(s)s %(M)sms", "ida.wsgi:application"]
