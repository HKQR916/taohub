# Optional Tailscale HTTPS / PWA access

TaoHub v0.32.7 keeps the existing HTTP listener and can add a separate private
HTTPS entry managed by Tailscale Serve. No TLS private key is copied into the
application/data volume. Serve obtains and renews its own certificate. This is
not Funnel and does not publish TaoHub to the public Internet.

The administrator must first install/sign in to Tailscale, enable MagicDNS and
HTTPS certificates for the tailnet. Certificate issuance publishes the device's
full DNS name in public certificate transparency logs; the service stays private.
The HTTPS name is `https://device.tailnet.ts.net`, possibly with a port. An IP
address such as `https://100.x.x.x` does not match that certificate.

## Automatic source installation

Both `sudo bash install.sh ...` and `sudo bash install-synology.sh ...` automatically
check the existing host Tailscale daemon after normal preparation. Host Python 3
is required for this optional step (DSM's package path is detected). Neither
installer installs/logs in to Tailscale or changes tailnet policy. If unavailable,
not authorized, certificate issuance disabled or existing routes conflict, the
installer reports the reason and retains HTTP. `--no-tailscale-https` opts out.
`--check` and `--prepare-only` do not enable Serve. Built-in `--https` is a separate
legacy mode and skips this HTTP-proxy setup; it does not provide dual listeners.

Generated host-only files are `compose.tailscale.yaml` and
`tailscale-https.state.json` (mode 600; excluded from Git and Docker build context).
Keep the overlay last in the normal Compose command. The helper never resets
Serve or replaces another service's route. It selects 443, 8443 or 10000 only
when unused by both Serve and ordinary host listeners; it refuses if all are busy.
TaoHub's dedicated loopback port defaults to HTTP port + 10000 (18787 for 8787).
This currently requires host networking, as used by both standard installers.

For an existing installation, retain its complete Compose file order and media
configuration, then run from its source directory:

```bash
sudo python3 tailscale-https.py check
sudo python3 tailscale-https.py prepare
# Add -f compose.tailscale.yaml LAST to the existing Compose up command.
# The running image must contain v0.32.7's dedicated-listener support.
sudo python3 tailscale-https.py enable
```

Use `--service NAME --http-port NUMBER --directory PATH` for non-default projects.
The helper does not upgrade an existing image, rebuild media or migrate accounts.
Review any existing non-owned overlay/state manually rather than replacing it.
After enabling, the helper prints the HTTPS URL. Serve persists across Tailscale
restarts; no application renewal cron or host certificate files are needed.
To undo, disable only this exact Serve HTTPS port with
`sudo tailscale serve --https=PORT off` and restart the existing Compose stack
without `compose.tailscale.yaml`. Never use `serve reset` on a shared host.

## Opening and installing

The HTTP sidebar and sign-in page show **Tailscale HTTPS · PWA** only when a
host-managed HTTPS origin is configured. The link is hidden on that HTTPS origin.
There is no forced redirect: LAN/Tailscale HTTP URLs remain usable. Open HTTPS
while connected to a permitted tailnet/device share, sign in, then use the browser's
Install app / Add to Home Screen command. Browser/OS PWA capabilities differ.
HTTP and HTTPS have independent cookies, local preferences and PWA storage, so
sign in/select device preferences once on the new origin. Account preferences
and server data remain shared. This does not enable offline TV playback.

## Proxy and access boundaries

Serve forwards only to `127.0.0.1:18787`. That separate listener requires matching
Host/X-Forwarded-Host, HTTPS protocol, one actual Tailscale IPv4/IPv6 source and no
Funnel marker before dispatching even media requests. It uses the actual source
for TaoHub ACL/guest checks, not the proxy's loopback identity. Serve-provided user
names are not application credentials. Only the host's own services can reach
this loopback listener; they remain part of the host trust boundary.

The ordinary HTTP listener does not gain trust in Tailscale headers. Existing
administrator proxy CIDRs, accounts, allowed sources/channels and limits are
unchanged. Do not add loopback or the whole Tailscale range to guest access just
to enable HTTPS. Secure and HTTP cookies remain separate. Protected HLS/session
revocation, BML sandbox, receiver storage and caption processing are unchanged.

Sources checked 2026-12-05: [Serve](https://tailscale.com/docs/features/tailscale-serve),
[CLI/persistence](https://tailscale.com/docs/reference/tailscale-cli/serve),
[HTTPS certificates](https://tailscale.com/docs/how-to/set-up-https-certificates),
[proxy header implementation](https://github.com/tailscale/tailscale/blob/main/ipn/ipnlocal/serve.go).
Tailscale is host-provided; no Tailscale binary/vendor source is bundled.
