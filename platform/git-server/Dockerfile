FROM alpine:3.23@sha256:469c9ea410b9215eaee7976ba6c0639039b444be8e5d638f7abbada189971eb2
RUN apk add --no-cache git-daemon
COPY start.sh /start.sh
USER 10001:10001
ENV HOME=/tmp
EXPOSE 9418
CMD ["sh", "/start.sh"]
