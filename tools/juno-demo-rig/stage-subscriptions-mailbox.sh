#!/bin/bash
# LAC-8035: builds a STAGED mailbox of fake billing emails for the "subscriptions" ad.
# Output: <outdir>/Subscriptions-Staged.mbox (import in Mail: File > Import Mailboxes > "Files in mbox format"),
# plus <outdir>/ground-truth.txt (what Juno should find, to check the take against).
# Everything is invented: made-up companies on example.com, persona "Sam Rivera", fake amounts, no card digits.
# Usage: bash stage-subscriptions-mailbox.sh [outdir]
set -euo pipefail
OUT="${1:-$HOME/.cache/juno-demo-rig/staged-subs}"; mkdir -p "$OUT"
MBOX="$OUT/Subscriptions-Staged.mbox"; TRUTH="$OUT/ground-truth.txt"; : > "$MBOX"; : > "$TRUTH"
# name|amount|day-of-month|kind   (kind: m = monthly, a = one annual charge, d = second copy of an existing service)
SUBS='Streamly|15.99|3|m
Tunebox|10.99|7|m
Tunebox Family|16.99|9|d
PageTurn Audio|14.95|12|m
CloudVault|9.99|15|m
DriveSafe Backup|9.99|16|d
Gymwell|39.00|1|m
FitPass|29.00|2|d
NewsDaily|8.00|20|m
Paperboy Digital|8.00|21|d
SketchPad Pro|12.00|25|m
CodeNest|20.00|28|m
Mapbird Plus|4.99|18|m
Photorama|2.99|11|m
Sleepwell Premium|69.99|5|a'
n=0
for back in 1 2 3; do
  while IFS='|' read -r name amt day kind; do
    [ "$kind" = a ] && [ "$back" != 2 ] && continue
    d=$(date -v-"${back}"m -v"${day}"d +"%a, %d %b %Y 09:%M:00 +0000" 2>/dev/null | sed "s/%M/$((10 + n % 49))/")
    n=$((n+1))
    printf 'From %s@example.com Mon Jan  1 00:00:00 2026\nFrom: %s Billing <billing@%s.example.com>\nTo: Sam Rivera <sam.rivera@example.com>\nSubject: Your %s receipt: $%s\nDate: %s\nMessage-ID: <staged-%s-%s@example.com>\nContent-Type: text/plain; charset=utf-8\n\nHi Sam,\n\nThanks for being a %s member. We charged $%s to your card on file today.\n\nPlan: %s\nAmount: $%s\nNext billing date: next month\n\nManage your plan any time from your account page.\n\n%s\n\n' \
      "$(echo "$name" | tr -d ' ')" "$name" "$(echo "$name" | tr -d ' ' | tr A-Z a-z)" "$name" "$amt" "$d" "$n" "$back" "$name" "$amt" "$name" "$amt" "$name" >> "$MBOX"
  done <<< "$SUBS"
done
cat > "$TRUTH" <<'T'
Planted duplicates Juno should flag (same job, two services):
  Tunebox $10.99 + Tunebox Family $16.99   (music)
  CloudVault $9.99 + DriveSafe Backup $9.99 (cloud storage)
  Gymwell $39.00 + FitPass $29.00          (gym)
  NewsDaily $8.00 + Paperboy Digital $8.00 (news)
Singles: Streamly 15.99, PageTurn Audio 14.95, SketchPad Pro 12.00, CodeNest 20.00, Mapbird Plus 4.99, Photorama 2.99
One annual charge: Sleepwell Premium 69.99
Monthly total (14 monthly services): 202.88 (check the sum in the take before using any figure on screen)
T
echo "$MBOX ($n messages)"; echo "$TRUTH"
