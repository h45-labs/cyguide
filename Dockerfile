# Multi-arch compatible Debian image with pre-installed security tools
FROM python:3.11-slim-bookworm

LABEL org.opencontainers.image.title="CyGuide" \
      org.opencontainers.image.description="TUI-Based Guided Cybersecurity Learning and Terminal Tool Orchestration Platform" \
      org.opencontainers.image.url="https://github.com/h45-labs/cyguide" \
      org.opencontainers.image.source="https://github.com/h45-labs/cyguide"

# Prevent interactive prompts during apt installs
ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    TERM=xterm-256color \
    CYGUIDE_DATA_DIR=/home/cyguide/.cyguide

# Pinned upstream tool commits for reproducible builds
ARG NIKTO_COMMIT=312645d873478a77986627ab1fc8cffe595e85d4
ARG EXPLOITDB_COMMIT=fc12cfaa5857a4edbf153bfdd68ec878c8aa22e0

# Install core security tool dependencies:
# - nmap, gobuster, nikto, whois, ffuf: standard CLI tool adapters
# - libxml-writer-perl: required by nikto for XML output
# - ca-certificates, curl, unzip, git, tar: needed for asset downloading and tool installations
RUN apt-get update && apt-get install -y --no-install-recommends \
    nmap \
    gobuster \
    whois \
    ffuf \
    sqlmap \
    perl \
    libnet-ssleay-perl \
    libxml-writer-perl \
    ca-certificates \
    curl \
    unzip \
    tar \
    git \
    && git init /opt/nikto \
    && git -C /opt/nikto fetch --depth 1 https://github.com/sullo/nikto.git "${NIKTO_COMMIT}" \
    && git -C /opt/nikto checkout FETCH_HEAD \
    && rm -rf /opt/nikto/.git \
    && ln -s /opt/nikto/program/nikto.pl /usr/local/bin/nikto \
    && git init /opt/exploitdb \
    && git -C /opt/exploitdb fetch --depth 1 https://gitlab.com/exploit-database/exploitdb.git "${EXPLOITDB_COMMIT}" \
    && git -C /opt/exploitdb checkout FETCH_HEAD \
    && rm -rf /opt/exploitdb/.git \
    && ln -s /opt/exploitdb/searchsploit /usr/local/bin/searchsploit \
    && apt-get purge -y --auto-remove git \
    && rm -rf /var/lib/apt/lists/*

# Install subfinder binary from official ProjectDiscovery release
ARG SUBFINDER_VERSION=2.6.6
ARG SUBFINDER_SHA256_AMD64=6fda32fe1f5750e63fa07c112b1b615d033e425c6dc6659ed8ec61035eb8eba2
ARG SUBFINDER_SHA256_ARM64=3e3a08f7656e57824d7efc93703249ec46bbf5e716b0f287ec8947fa3a2bc9eb
RUN ARCH="$(dpkg --print-architecture)" && \
    case "${ARCH}" in \
        amd64) SUBFINDER_ARCH="amd64"; SUBFINDER_SHA256="${SUBFINDER_SHA256_AMD64}" ;; \
        arm64) SUBFINDER_ARCH="arm64"; SUBFINDER_SHA256="${SUBFINDER_SHA256_ARM64}" ;; \
        *) echo "Unsupported architecture for subfinder: ${ARCH}" && exit 1 ;; \
    esac && \
    curl -fsSL "https://github.com/projectdiscovery/subfinder/releases/download/v${SUBFINDER_VERSION}/subfinder_${SUBFINDER_VERSION}_linux_${SUBFINDER_ARCH}.zip" -o /tmp/subfinder.zip && \
    echo "${SUBFINDER_SHA256}  /tmp/subfinder.zip" | sha256sum -c - && \
    unzip -q /tmp/subfinder.zip -d /tmp/subfinder_bin && \
    mv /tmp/subfinder_bin/subfinder /usr/local/bin/subfinder && \
    chmod +x /usr/local/bin/subfinder && \
    rm -rf /tmp/subfinder*

# Install nuclei binary from official ProjectDiscovery release
ARG NUCLEI_VERSION=3.3.7
ARG NUCLEI_SHA256_AMD64=725ef892fcffd1b03ad4f0874942fc4b623c0419b6b6c6c91fe4a5a65671f77c
ARG NUCLEI_SHA256_ARM64=a07744736613c73fa2c3aef63e176941e3de95fa76feb4870551a1c444ce7704
RUN ARCH="$(dpkg --print-architecture)" && \
    case "${ARCH}" in \
        amd64) NUCLEI_ARCH="amd64"; NUCLEI_SHA256="${NUCLEI_SHA256_AMD64}" ;; \
        arm64) NUCLEI_ARCH="arm64"; NUCLEI_SHA256="${NUCLEI_SHA256_ARM64}" ;; \
        *) echo "Unsupported architecture for nuclei: ${ARCH}" && exit 1 ;; \
    esac && \
    curl -fsSL "https://github.com/projectdiscovery/nuclei/releases/download/v${NUCLEI_VERSION}/nuclei_${NUCLEI_VERSION}_linux_${NUCLEI_ARCH}.zip" -o /tmp/nuclei.zip && \
    echo "${NUCLEI_SHA256}  /tmp/nuclei.zip" | sha256sum -c - && \
    unzip -q /tmp/nuclei.zip -d /tmp/nuclei_bin && \
    mv /tmp/nuclei_bin/nuclei /usr/local/bin/nuclei && \
    chmod +x /usr/local/bin/nuclei && \
    rm -rf /tmp/nuclei*

# Set working directory for package installation
WORKDIR /app

# Copy packaging manifests, source code, and bundled assets
COPY pyproject.toml README.md LICENSE ./
COPY cyguide/ cyguide/
COPY content/ content/

# Install CyGuide in the container (requires ether-core==0.1.5 on PyPI)
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir .

# Create non-root runtime user and persistent storage directory
ARG CYGUIDE_UID=10001
ARG CYGUIDE_GID=10001
RUN groupadd --gid "${CYGUIDE_GID}" cyguide && \
    useradd --uid "${CYGUIDE_UID}" --gid "${CYGUIDE_GID}" --create-home --shell /bin/bash cyguide && \
    mkdir -p "${CYGUIDE_DATA_DIR}/checkpoints" \
             "${CYGUIDE_DATA_DIR}/exports" \
             "${CYGUIDE_DATA_DIR}/reports" \
             "${CYGUIDE_DATA_DIR}/logs" && \
    chown -R cyguide:cyguide /home/cyguide && \
    chmod 0700 "${CYGUIDE_DATA_DIR}"

VOLUME ["/home/cyguide/.cyguide"]

USER cyguide
WORKDIR /home/cyguide

ENTRYPOINT ["cyg"]
