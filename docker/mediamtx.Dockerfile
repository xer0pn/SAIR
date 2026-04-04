# Use the official image to get the binary
FROM bluenviron/mediamtx:latest AS mediamtx-bin

# Use Alpine as the final base to support shell commands and FFmpeg
FROM alpine:3.19
RUN apk add --no-cache ffmpeg libc6-compat curl

# Copy the binary from the official image
COPY --from=mediamtx-bin /mediamtx /mediamtx

# Copy the config (handled by docker-compose volume, but good to have a default)
# COPY docker/mediamtx.yml /mediamtx.yml

EXPOSE 8554 9997 8888 8889
ENTRYPOINT ["/mediamtx"]
