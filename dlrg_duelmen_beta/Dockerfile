FROM rust:1.97.0-alpine AS build
WORKDIR /src
COPY Cargo.toml Cargo.lock ./
COPY src ./src
RUN cargo build --release --locked

FROM alpine:3.23
RUN addgroup -S dlrg && adduser -S -D -H -G dlrg dlrg
COPY --from=build /src/target/release/dlrg-duelmen-service /usr/local/bin/dlrg-duelmen-service
COPY start.sh /usr/local/bin/dlrg-start
COPY LICENSE THIRD_PARTY_LICENSES.txt /usr/share/licenses/dlrg-duelmen/
RUN chmod 755 /usr/local/bin/dlrg-start
ARG BUILD_VERSION=0.4.0b1
ARG BUILD_ARCH=amd64
LABEL io.hass.type="app" io.hass.version="${BUILD_VERSION}" io.hass.arch="${BUILD_ARCH}"
EXPOSE 8099
CMD ["dlrg-start"]
