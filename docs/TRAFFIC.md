# Collect and read repository traffic

The [traffic workflow](../.github/workflows/traffic.yml) is scheduled for 04:27 UTC
and accepts manual runs on the `release` branch. It stores three CSVs as one
AES-256-GCM encrypted file on the public traffic-history branch. Commit dates
are public. Never commit plaintext exports or keys.

## Activation

1. Under Settings → Secrets and variables → Actions, add TRAFFIC_TOKEN.
   Use a fine-grained token for arelis-offlink restricted to this repo with
   Administration read (traffic) and Contents read/write (history branch).
   Track expiration and obtain organization approval if required.
2. Generate TRAFFIC_KEY with `openssl rand -hex 32`. Save it in a password
   manager and as an Actions secret. Losing it makes existing history unreadable.
3. After merging into release, run Daily repository traffic manually once.
   Verify a new traffic-history commit and decrypt it. A failed run leaves
   the previous commit intact. Investigate failures before 14 days elapse.
   Check that scheduled runs continue; a configured schedule alone does not prove collection.

## Export outside the checkout

From the release checkout with GitHub CLI and Node 22+ in Bash, choose a
private destination. The export replaces same-named files there.

```bash
(
  set -e
  test "$(gh api --hostname github.com user --jq .login)" = arelis-offlink
  umask 077
  dest=$(mktemp -d)
  gh api 'repos/offlink-labs/offline-kit/contents/traffic.enc?ref=traffic-history' \
    -H 'Accept: application/vnd.github.raw+json' > "$dest/traffic.enc"
  read -rsp 'Archive key: ' TRAFFIC_KEY
  printf '\n'
  export TRAFFIC_KEY
  node scripts/traffic.mjs export "$dest/traffic.enc" "$dest"
  echo "$dest"
)
```

## Read the exported counts

Daily and weekly dates are GitHub UTC bucket starts. The first and current
buckets may be partial. Blank cells mean missing data. The collector refreshes
overlaps and protects older buckets from partial replacements. Rolling-14-days
dates are observation dates. Never sum unique counts or overlapping windows.
For cumulative page views, sum daily views only. Lifetime unique visitors are
unavailable. Local tests use `node --test tests/traffic.test.mjs`.
