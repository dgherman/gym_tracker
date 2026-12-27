# Use official Python runtime as a parent image
FROM python:3.11-slim

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    default-libmysqlclient-dev \
  && rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Copy requirements and install
# CI provides requirements.lock with the exact versions it tested. A local build
# without that file installs the current versions from requirements.txt.
COPY requirements.txt requirements.loc[k] ./
RUN if [ -f requirements.lock ]; then \
      pip install --no-cache-dir --only-binary :all: --require-hashes -r requirements.lock; \
    else \
      pip install --no-cache-dir -r requirements.txt; \
    fi

# Copy application source
COPY . .

# Expose port for Uvicorn
EXPOSE 8000

# Run migrations then start the server
CMD ["sh", "-c", "alembic upgrade head && uvicorn main:app --host 0.0.0.0 --port 8000"]