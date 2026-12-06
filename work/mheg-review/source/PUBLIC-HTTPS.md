# Direct public HTTPS with automatic DNS-01 certificates

Network identifiers in this public document are anonymized examples; technical
results retain their original scope. Local operational originals are not tracked.

The optional host deployment uses Caddy in front of the existing TaoHub HTTP
listener. The public domain stays DNS-only at Cloudflare; TV traffic connects
to the home public IP and forwarded TCP port. No Cloudflare Tunnel or CDN carries
this traffic. The existing HTTP and Tailscale HTTPS listeners remain independent.
This is a host deployment, not a new application image or an automatic feature
of the current install.sh/source archive.

## Current home deployment

- Public HTTPS: https://tv.example.com:28788/
- Existing HTTP: http://tv.example.com:28787/
- Caddy listens on 192.0.2.12:28788 and proxies to 127.0.0.1:8787.
- Both layers of NAT must forward the HTTPS TCP port. The user completed this
  mapping and external strict TLS/HTTP checks passed on2026-12-06.
- The existing Tailscale URL and8788 remain unchanged.

Caddy automatically obtains and renews a publicly trusted certificate using
Cloudflare DNS-01. Public80/443 are unnecessary for DNS validation. The temporary
TXT record is separate from the unchanged A/AAAA records. An outbound proxy/exit
node's IP is not necessarily the inbound public IP; do not replace this DNS A
record with an ipify result from the server. The user confirmed the inbound IP.

Caddy2.11.9 and caddy-dns/cloudflare0.2.4 were downloaded from Caddy's official
custom-build endpoint, version/module checked, and SHA256 recorded on the host:
`a0f60a78aee2630708dafb10f724505a0b49f4c1a1125713643303263784a9fa`.
This is a recorded artifact hash, not a separate signature/legal certification.
The binary, exact configuration, runner, provenance and upstream license files
are under `/opt/taohub-direct-https`. They are not bundled in the TaoHub image.

## Persistence and credentials

`taohub-direct-https.service` is enabled at boot. Its runner reads the existing
single Cloudflare DNS credential from the host DDNS configuration into its process
environment without printing it or placing it in source/command arguments.
Caddy's certificate/account keys and configuration storage are under
`/var/lib/taohub-direct-https` with a root-only parent directory. Credentials and
storage must not be copied into a distributable package. If that existing DNS
credential is rotated, restart the Caddy service to load it. Certificate renewal
itself requires no TaoHub restart or manual certificate copying.

The host's system DNS returned NXDOMAIN while public DNS-over-HTTPS showed the
new challenge TXT; direct UDP resolver queries timed out. This deployment waits
30seconds and disables only Caddy's local propagation precheck. The ACME CA still
performs DNS-01 domain validation; browsers still verify the resulting certificate
chain/hostname. The final production certificate passed strict TLS verification.
The initial canceled attempts' two temporary records were backed up and removed
only after exact-host/type, matching creation timestamps and unchanged metadata
proved they belonged to this attempt; successful issuance cleaned its own TXT.

## Proxy, access and rollback

TaoHub adds only127.0.0.1/32 to trusted proxy peers, preserving accounts, guest
networks, limits and all other access fields, with an incremented revision. Caddy
replaces X-Forwarded-For with the connection peer and sets HTTPS protocol/host;
client-supplied forwarding values cannot select an allowed LAN guest identity.
The public endpoint requires normal TaoHub sign-in. Existing HTTP on LAN keeps
its original guest policy. The public negative tests returned401 for anonymous
and spoofed-LAN requests, and403 for cross-origin login attempts.

Inspect/start/stop the added service with normal systemctl commands. Stopping it
only removes the new HTTPS entry. Backups of the original Compose/environment,
access configuration and stable data are root-only at
`/root/harbour-tv-backups/direct-https-sz-20261206`. If reverting proxy trust,
merge only that added peer/revision change into the current access configuration;
do not overwrite later account edits or restore an entire old data volume.
Do not reset Tailscale Serve or the existing cloudflared service.

## Verification scope

External direct public TLS, HTML/manifest/helper/service-worker hashes, protected
API refusal and same-origin/cross-origin login routing passed. Real headless
Chrome on the public URL confirms secure context, manifest, active service worker
and retained Tailscale entry. A temporary localhost SSH forwarding test was also
used to verify the origin before public NAT was ready; it was removed afterwards
and was not counted as public reachability evidence. Actual account login,
physical mobile PWA installation, future renewal and long playback were not
forced/tested. No real TVH capture, paid translation call, new account or media
pipeline change was needed for this host-only proxy configuration.

Sources: [Caddy automatic HTTPS](https://caddyserver.com/docs/automatic-https),
[TLS/DNS propagation settings](https://caddyserver.com/docs/caddyfile/directives/tls),
[reverse proxy headers](https://caddyserver.com/docs/caddyfile/directives/reverse_proxy),
[Cloudflare DNS module](https://github.com/caddy-dns/cloudflare/tree/v0.2.4).
