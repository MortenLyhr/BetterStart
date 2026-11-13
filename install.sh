#!/bin/sh
# Installs BetterStart into a BUG Mod folder (BUG 4.4, with or without BULL).
#
#   ./install.sh "/path/to/Mods/BUG Mod"
#
# Copies the files under Assets/ and adds BetterStart to Assets/Config/init.xml
# (a <load> line and an options tab). Running it again only refreshes the files.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
MOD="$1"
if [ -z "$MOD" ] || [ ! -f "$MOD/Assets/Config/init.xml" ]; then
	echo "usage: $0 \"/path/to/Mods/BUG Mod\"  (the folder with Assets/Config/init.xml)" >&2
	exit 1
fi
for f in Config/BetterStart.xml Python/Contrib/BetterStart.py \
		Python/BUG/Tabs/BetterStartOptionsTab.py XML/Text/BetterStart_CIV4GameText.xml; do
	mkdir -p "$(dirname "$MOD/Assets/$f")"
	cp "$HERE/Assets/$f" "$MOD/Assets/$f"
done
INIT="$MOD/Assets/Config/init.xml"
if ! grep -q 'load mod="BetterStart"' "$INIT"; then
	cp "$INIT" "$INIT.before-betterstart"
	perl -0pi -e 's|(\r?\n)([ \t]*<!-- Options Screen -->)|$1\t<load mod="BetterStart"/>$1$1$2|' "$INIT"
	perl -0pi -e 's|(\r?\n)([ \t]*)(<tab module="BugSystemOptionsTab"/>)|$1$2<tab module="BetterStartOptionsTab"/>$1$2$3|' "$INIT"
	grep -q 'load mod="BetterStart"' "$INIT" && grep -q 'BetterStartOptionsTab' "$INIT" || {
		echo "could not edit $INIT; add these two lines by hand (see README.md)" >&2; exit 1; }
	echo "init.xml updated (backup: init.xml.before-betterstart)"
fi
echo "BetterStart installed in $MOD"
