#!/bin/zsh
export NVM_DIR="$HOME/.nvm"
. "$NVM_DIR/nvm.sh"
nvm use 22 >/dev/null
exec npm run dev -- --host --port 4331
