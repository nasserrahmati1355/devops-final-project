#!/bin/sh
# Fixed diagnostic responses only; never interpret a request path as a filename.
set -eu
IFS=' ' read -r request_method request_path request_version || exit 1
carriage_return=$(printf '\r')
header_count=0
while IFS= read -r request_header; do
    case "$request_header" in ''|"$carriage_return") break ;; esac
    header_count=$((header_count + 1))
    [ "$header_count" -le 128 ] || exit 1
done
case "$request_method:$request_path" in
    GET:/index.html) response_file=/tmp/www/index.html ;;
    GET:/payload.txt) response_file=/tmp/www/payload.txt ;;
    *) printf 'HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'; exit 0 ;;
esac
response_bytes=$(/bin/busybox wc -c < "$response_file")
printf 'HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: %s\r\nConnection: close\r\n\r\n' "$((response_bytes))"
/bin/busybox cat "$response_file"
