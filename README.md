# MP-4-Cloud-Backend

Django + Gunicorn + Pillow cloud image utility backend for EE 471 Mini Project #4. It runs in Docker on `python:3.12-slim`, listens on `0.0.0.0:8000`, and is deployed to a low-tier GCP Compute Engine VM via GitHub Actions CI/CD.

## API

All endpoints accept `POST` with a multipart form field named `image`. Trailing slashes are optional (`/get/resolution` and `/get/resolution/`, `/convert/grayscale` and `/convert/grayscale/` both work without redirects).

### `POST /get/resolution`

Returns JSON metadata for the uploaded image.

```bash
curl -F image=@sample.png http://34.118.54.20:8000/get/resolution
```

```json
{
  "width": 1024,
  "height": 1024,
  "resolution": "1024x1024",
  "format": "PNG",
  "mode": "RGB"
}
```

Errors return `{"detail": "..."}` with an appropriate 4xx/5xx status.

### `POST /convert/grayscale`

Converts the uploaded image to an 8-bit grayscale PNG (`Image.convert("L")`) and returns the PNG bytes with `Content-Type: image/png` and an `X-Image-Resolution` header (`<width>x<height>`).

```bash
curl -D - -o grayscale.png -F image=@sample.png http://34.118.54.20:8000/convert/grayscale
```

```text
HTTP/1.1 200 OK
Content-Type: image/png
X-Image-Resolution: 1024x1024
```

Errors return `{"detail": "..."}` with an appropriate 4xx/5xx status.

## Local development

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt ruff pre-commit
python manage.py test
ruff check .
ruff format --check .
pre-commit run --all-files
```

Run the server locally:

```bash
python manage.py runserver 0.0.0.0:8000
```

## Docker

```bash
docker build -t backend-cloud:local .
docker run --rm -p 8000:8000 --env-file .env backend-cloud:local
```

Gunicorn writes both access and error logs to stdout (`--access-logfile - --error-logfile -`), and the `api` logger emits structured JSON lines (client IP, filename, resolution, byte size) for `docker logs`.

```bash
docker logs -f backend-cloud
```

## Configuration

Copy `.env.example` to `.env` for local Docker runs; never commit `.env`.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | dev fallback | Set a long random value in production |
| `DJANGO_DEBUG` | `false` | Enable Django debug mode |
| `DJANGO_ALLOWED_HOSTS` | `*` | Comma-separated allowed hosts |

Upload limits are set to 20 MB (`DATA_UPLOAD_MAX_MEMORY_SIZE` and `FILE_UPLOAD_MAX_MEMORY_SIZE`) to accept SDXL PNGs.

## CI/CD and releases

- **CI Linting** (`.github/workflows/ci_linting.yaml`): runs on pull requests to `main` with Python 3.12, `ruff check .`, `ruff format --check .`, `pre-commit run --all-files`, and Django tests.
- **CI Semantic Versioning** (`.github/workflows/ci_version.yaml`): runs on pushes to `main` with Node 22 and `npx semantic-release` using `@semantic-release/changelog`, `@semantic-release/exec`, and `@semantic-release/git` (config in `.releaserc.json`). Uses the `GH_TOKEN` repository secret so its release commits/tags trigger deployment.
- **CD Cloud** (`.github/workflows/cd_cloud.yaml`): triggered by a successful `CI Semantic Versioning` run on `main`. Builds and pushes `ghcr.io/<owner>/backend-cloud:<tag>` and `:latest`, then SSHes to the GCP VM, logs in to GHCR, pulls the image, and replaces the `backend-cloud` container with `--restart unless-stopped -p 8000:8000`.

### Required GitHub repository secrets

| Secret | Purpose |
| --- | --- |
| `GH_TOKEN` | Classic PAT (`repo`, `workflow`, `write:packages`, `read:packages`) used by semantic-release and VM GHCR login |
| `VM_HOST` | GCP VM external IP (`34.118.54.20`) |
| `VM_USER` | SSH user on the VM (`kemaloyuncu531`) |
| `VM_SSH_KEY` | Private SSH key whose public key is authorized on the VM |
| `VM_PORT` | Optional SSH port (defaults to `22`) |

Also enable **Settings → Actions → General → Workflow permissions → Read and write permissions** so the CD workflow can push images to GHCR.

### GCP VM prerequisites

- Ubuntu 24.04 LTS (e2-small, `europe-central2-a`) with a static external IP and firewall ingress rule for TCP port `8000`
- Docker installed and the SSH user able to run `docker` without an interactive prompt
- The SSH public key corresponding to `VM_SSH_KEY` added to the instance metadata / `~/.ssh/authorized_keys`

### Release flow

1. **Release 1 (`v1.0.0`)**: `feat:` commit on a feature branch → PR (`CI Linting`) → merge to `main` (`CI Semantic Versioning` creates `v1.0.0` → `CD Cloud` deploys) → verify `POST /get/resolution` on the VM.
2. **Release 2 (`v1.1.0`)**: add `/convert/grayscale` → `feat:` commit on a feature branch → PR (`CI Linting`) → merge to `main` (`v1.1.0` → `CD Cloud`) → verify `POST /convert/grayscale` on the VM.

Verify a deployment:

```bash
curl -F image=@sample.png http://34.118.54.20:8000/get/resolution
```
