# Optional central management

Displays start in standalone mode. Each Pi keeps its local web interface,
media, playlists, and settings. Enrollment adds an outbound connection to a
manager and gives the manager control of the active playlist.

## Run the manager

On a Docker host with Docker Compose, run these commands from the repository
checkout.

```sh
cp .env.example .env
chmod 600 .env
openssl rand -hex 32
```

Set `LOBBY_SESSION_KEY` to the generated value and set
`LOBBY_STAFF_PASSWORD` to a separate password of at least 16 characters.
Use single quotes in `.env` if the password contains a literal dollar sign.
Set `LOBBY_STAFF_USER` if needed. Start the manager and check its health.

```sh
docker compose up -d --build
docker compose ps
```

The default host binding is `127.0.0.1:8080`. Set `LOBBY_HOST_PORT` to
change the port. Keep the HTTP port private. Terminate TLS at a reverse proxy
such as Caddy on the Docker host. For example, after setting DNS for your
hostname and configuring certificate issuance:

```caddyfile
lobby-manager.example.com {
    reverse_proxy 127.0.0.1:8080
}
```

Forward the dashboard and API paths, including the Authorization header.
Allow uploads of at least 33 MiB at the proxy. Use the HTTPS URL in the browser,
on the Pi, and in Companion. Certificates must be trusted by the clients.
Use the Pi's system trust store for a private CA and configure Companion's
host to trust the same CA. The manager uses HTTP Basic authentication for the
staff dashboard and sends the CSRF cookie over HTTPS.

## Back up and restore

The Compose `manager-data` volume holds the SQLite database and media. It
includes display records, assignments, and credential hashes. Protect
`.env` separately in your secrets backup. To make a consistent snapshot,
stop the manager briefly:

```sh
docker compose stop manager
umask 077
docker compose run --rm --no-deps -T manager tar -C /data -cf - . > manager-backup.tar
docker compose start manager
```

To restore, use a fresh, empty manager volume. For example, choose a new
Compose project name and stop any prior manager using the same host port.

```sh
docker compose -p lobby-restored run --rm --no-deps -T manager tar -C /data -xf - < manager-backup.tar
docker compose -p lobby-restored up -d
```

Keep the manager URL the same if existing displays should reconnect
automatically. Normal container recreation keeps the volume. `docker compose
down -v` removes it.

## Upgrade and enroll a Pi

On an existing Raspberry Pi OS Lite display, install version 1.1.0 or newer
over the existing Debian package. Use the architecture reported by
`dpkg --print-architecture`. The supported deployment baseline is a Pi 4
running Trixie Lite arm64. See the [standalone install guide](install.md) for
other intended OS and board combinations.

```sh
sudo apt install ./lobby-display_1.1.0_arm64.deb
```

1. In the staff dashboard, enter a display name and create an enrollment
   credential. Copy the credential when it appears.
2. On the Pi, run the command below and paste the credential at the prompt.
3. Upload images, publish a playlist, select one or more displays in the
   Displays table, and assign the playlist. Each selected display gets the
   published revision. To give displays different content, assign each set
   separately.

```sh
sudo -u lobby-display lobby-display --manage enroll https://lobby-manager.example.com
```

The local web dashboard at port 5000 shows sync status. Local uploads,
playlist editing, and display settings remain available. While enrolled,
only the manager changes which managed playlist plays. The Pi uses its local
playlist until its first managed revision is ready.

To remove the enrollment, revoke its credential in the staff dashboard and
run this command on the Pi. It resumes its local active playlist on the next
player refresh. If the Pi is offline, this command still works. Revocation
alone denies future check-ins and downloads. The last complete managed
playlist keeps playing until the Pi is unenrolled.

```sh
sudo -u lobby-display lobby-display --manage unenroll
```

## Offline behavior and troubleshooting

The Pi verifies the manifest, checks each image's SHA-256 and size, and
decodes new images before switching playlists. Failed or interrupted
transfers retry automatically. The last complete managed playlist is stored
under `/opt/lobby-display/managed` and survives a reboot without the manager
or LAN. Content is cached by hash and reused across revisions. The cache keeps
previous downloads, so monitor free space on displays that rotate through
many large assets. A full disk can block updates while leaving the current
playlist available.

The **Assigned** column shows what staff saved. **Applied** advances after the
player loads and renders an image from the revision and the Pi checks in again.
The manager shows the most recently reported sync error. If the manager is
unreachable, check the timestamp on the manager and the current error on the
local Pi. During normal operation the Pi checks in about every 15 seconds.
Publishing a new revision leaves existing assignments pinned until assigned
again.

```sh
sudo -u lobby-display lobby-display --manage status
sudo journalctl -u lobby-sync -u lobby-web -u lobby-display -b --no-pager
```

## Bitfocus Companion

In the dashboard, create an **Assignment API token** and copy it once. The
token can only save playlist assignments. Revoke it in the dashboard if it
is no longer needed. Use playlist and display IDs shown in the dashboard.

`POST /api/v1/assignments` accepts a JSON object with a numeric
`playlist_id` and an array of explicit numeric `display_ids`. Every display
must exist and have an active credential. If any target is invalid, the
request changes none of the assignments. The dashboard and API both assign
the latest published revision. Repeating a request while that revision is
current leaves the same assignment in place.

```sh
curl --fail-with-body https://lobby-manager.example.com/api/v1/assignments \
  -H "Authorization: Bearer ${LOBBY_ASSIGNMENT_TOKEN}" \
  -H 'Content-Type: application/json' \
  --data '{"playlist_id":3,"display_ids":[1,2]}'
```

A successful HTTP 200 response confirms the assignment was saved.

```json
{"saved":true,"playlist_id":3,"revision":7,"display_ids":[1,2]}
```

HTTP 401 indicates missing, invalid, or revoked credentials. HTTP 400
indicates an invalid request or target. Compare the Assigned and Applied
columns to see when playback switches on each display.

In Companion, add a **Generic HTTP Requests** connection with authentication
set to **None**. Add a **POST** action to the button press. Use the full
endpoint URL, select `application/json` for **Content Type**, enter
`{"Authorization":"Bearer <assignment-token>"}` in **Header**, and enter
`{"playlist_id":3,"display_ids":[1,2]}` in **Body**. Keep certificate
validation enabled. See the [Generic HTTP module documentation](https://github.com/bitfocus/companion-module-generic-http/blob/master/companion/HELP.md).

Scheduling, timed overrides, saved display groups, and prebuilt Pi images
are outside this phase.

The [acceptance checklist](acceptance-checklist.md#phase-2-hardware-acceptance)
covers the remaining checks on a Pi and a real Companion button.
