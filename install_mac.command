#!/bin/sh
cd "$(dirname "$0")" || exit 1
EXT="$HOME/Library/Application Support/Adobe/CEP/extensions"
RES="$HOME/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Utility"
mkdir -p "$EXT" "$RES"
cp -R premiere/com.colorroundtrip.panel "$EXT/"
cp "resolve/Color Roundtrip.py" "$RES/"
for v in 11 12; do defaults write com.adobe.CSXS.$v PlayerDebugMode 1; done
echo "Done. Restart Premiere and Resolve."
