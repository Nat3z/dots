#!/usr/bin/env bash
# Lock screen power buttons. Sleep acts at once; reboot/poweroff need a second
# click on the same button within 4 seconds.
set -u
action=${1:?}; dir="${XDG_RUNTIME_DIR:?}/lockui"; mkdir -p "$dir"
if [[ $action == hint ]]; then   # text shown above the buttons
  prev=""; t=0; now=${EPOCHREALTIME/[.,]/}; now=${now:0:-3}
  [[ -f $dir/armed ]] && read -r prev t < "$dir/armed"
  if [[ -n $prev ]] && ((now - t <= 4000)); then
    [[ $prev == reboot ]] && name="Restart" || name="Shut Down"
    echo "Click $name again to confirm"
  else echo " "; fi
  exit 0
fi
case $action in
  suspend) exec systemctl suspend ;;
  reboot|poweroff) ;;
  *) exit 2 ;;
esac
now=$(date +%s%3N); prev=""; t=0
[[ -f $dir/armed ]] && read -r prev t < "$dir/armed"
age=$((now - ${t:-0}))
# an accidental double-click (under 400 ms) does not count as confirming
if [[ $prev == "$action" ]] && ((age >= 400 && age <= 4000)); then
  rm -f "$dir/armed"
  exec systemctl "$action"
fi
[[ $prev == "$action" ]] && ((age < 400)) && exit 0
echo "$action $now" > "$dir/armed"
