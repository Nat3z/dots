#!/usr/bin/env bash
# after-unlock.sh CMD [ARGS...]   run CMD once the login keyring is unlocked
# After an auto-login the keyring stays locked until the password is typed into
# hyprlock. Apps that want it sooner pop up their own "unlock keyring" prompt.
keyring_open() {
  [[ $(timeout 2 busctl --user get-property org.freedesktop.secrets \
    "${KEYRING_PATH:-/org/freedesktop/secrets/collection/login}" \
    org.freedesktop.Secret.Collection Locked 2>/dev/null) == "b false" ]]
}
screen_locked() { [[ $(timeout 1 hyprctl locked 2>/dev/null) == true ]]; }

# Give the lock screen time to appear (session-start.sh retries for ~9s).
for _ in {1..50}; do
  keyring_open && exec "$@"
  screen_locked && break
  sleep 0.2
done
# Then wait for the password. If the screen unlocks but the keyring doesn't
# (e.g. its password differs), start anyway and let the app ask.
while screen_locked; do
  keyring_open && exec "$@"
  sleep 0.3
done
exec "$@"
