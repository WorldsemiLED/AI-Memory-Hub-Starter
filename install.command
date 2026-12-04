#!/bin/sh
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd) || exit 1
"$here/install.sh" "$@"
status=$?
if [ "$status" -ne 0 ] && [ -t 0 ]; then
    printf '%s\n' '按回车键关闭 / Press Enter to close.'
    read -r ignored
fi
exit "$status"
