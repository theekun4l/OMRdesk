# OMRdesk hosting

The image runs one password-protected workspace for a single administrator. It includes two sample exams. Your local Windows database and scans stay on the PC.

## Deploy the Docker image

1. Use the included Dockerfile on a Linux container host with HTTPS. Select a single replica and provide a persistent disk at `/data` writable by UID 10001. Without the disk, exams may disappear on redeployment.
2. Set `OMR_ADMIN_PASSWORD` as a private runtime secret of at least 16 characters. Set `OMR_HOSTS` to the allowed domain name or a comma-separated list of domain names when known. Keep the password out of the repository and the image.
3. Route HTTPS traffic to the container's `PORT` (default 8080). Set the health check path to `/healthz`. Configure the host to forward the Authorization header and accept uploads of 25 MB.
4. Sign in as `admin` using the configured password. Select **New exam** or try the 80-question Maths demo. A successful save should survive a container restart.

## Local container check

With `OMR_ADMIN_PASSWORD` already set in the shell, run

```sh
docker build -t omrdesk .
docker run --rm -p 127.0.0.1:8080:8080 -e OMR_ADMIN_PASSWORD -v omrdesk-data:/data omrdesk
```

Open [OMRdesk](http://127.0.0.1:8080) locally. Keep the public endpoint behind HTTPS. The SQLite file is `/data/omr.sqlite3`. Stop the service before copying the file for a backup.
