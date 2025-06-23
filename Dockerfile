FROM python:3.8.18-slim-bullseye AS api_server

# Set non-interactive frontend
ARG DEBIAN_FRONTEND=noninteractive

# Update and install system dependencies
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
    ffmpeg \
    libsm6 \
    libxext6 \
    vim \
    tzdata \
    procps && \
    apt-get clean && \
    rm -rf /var/lib/apt/lists/*

# Set working directory
WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# Copy application files
COPY ./app/ /app/
COPY ./entrypoint.sh /app/entrypoint.sh
COPY ./app/dashboard/ /app/dashboard/

# Expose port
EXPOSE 9990

# Set entrypoint
CMD ["sh", "entrypoint.sh"]
