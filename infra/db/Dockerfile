FROM debian:13-slim

RUN apt-get update && apt-get install -y --no-install-recommends curl ca-certificates gnupg \
    && curl -fsSLO https://packages.microsoft.com/config/debian/13/packages-microsoft-prod.deb \
    && dpkg -i packages-microsoft-prod.deb && rm packages-microsoft-prod.deb \
    && apt-get update \
    && ACCEPT_EULA=Y apt-get install -y --no-install-recommends mssql-tools18 unixodbc-dev \
    && apt-get clean && rm -rf /var/lib/apt/lists/*

ENV PATH="$PATH:/opt/mssql-tools18/bin"

WORKDIR /db-init
COPY db/ /db-init/db/
COPY infra/db/init.sh /db-init/init.sh
RUN sed -i 's/\r$//' /db-init/init.sh && chmod +x /db-init/init.sh

ENTRYPOINT ["/db-init/init.sh"]
