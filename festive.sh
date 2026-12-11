#!/usr/bin/env bash
# festive.sh - Holiday CTF 2026 theme for the Player Kali VM.
#
# Run as root while you build the Kali template. It does not need the
# internet after the package install step.
#
# Changes:
#   1. Background     : generated wallpaper, set at the first Xfce login
#   2. Accent colours : GTK selection/check/progress colours, green panel
#   3. zsh prompt     : red, green and gold version of the Kali two-line prompt
#   4. Tree banner    : prints a tree on each new interactive shell
#   5. cowsay ghost   : "marley" command with a chained ghost cow
#   6. xsnow          : "snow" and "nosnow" commands (opt-in, CPU-limited)
#
# Usage:
#   sudo ./festive.sh                     install for root, all /home users, /etc/skel
#   sudo ./festive.sh --users "kali"      install for named users only (plus /etc/skel)
#   sudo ./festive.sh --wallpaper F.png   use your own image instead of the generated one
#   sudo ./festive.sh --no-install        skip apt (packages already in the template)
#   sudo ./festive.sh --uninstall         remove every change this script made
#
# Players can turn the tree off with:  touch ~/.hushtree
# Run it again at any time. It replaces its own blocks and files.

set -euo pipefail

SHARE=/usr/local/share/holiday-ctf
BIN=/usr/local/bin
COWDIR=/usr/share/cowsay/cows
AUTOSTART=/etc/xdg/autostart/holiday-ctf.desktop
WALLPAPER_SRC=""
USERS=""
DO_APT=1
UNINSTALL=0

# Palette
RED='#b3122e'
GREEN='#1e7b4f'
GOLD='#d4a017'

die()  { echo "festive.sh: $*" >&2; exit 1; }
info() { echo "[festive] $*"; }

while [ $# -gt 0 ]; do
  case "$1" in
    --wallpaper)  WALLPAPER_SRC="${2:-}"; shift 2 ;;
    --users)      USERS="${2:-}"; shift 2 ;;
    --no-install) DO_APT=0; shift ;;
    --uninstall)  UNINSTALL=1; shift ;;
    -h|--help)    sed -n '2,25p' "$0"; exit 0 ;;
    *)            die "unknown option: $1" ;;
  esac
done

[ "$(id -u)" -eq 0 ] || die "run as root"
if [ -n "$WALLPAPER_SRC" ] && [ ! -r "$WALLPAPER_SRC" ]; then
  die "cannot read wallpaper: $WALLPAPER_SRC"
fi
grep -qi kali /etc/os-release 2>/dev/null || info "warning: this does not look like Kali, continuing"

# Default targets: root plus every user with UID >= 1000 and a home under /home.
if [ -z "$USERS" ]; then
  USERS="root $(getent passwd | awk -F: '$3>=1000 && $3<65534 && $6 ~ /^\/home\// {print $1}' | tr '\n' ' ')"
fi

# ---------------------------------------------------------------------------
# Helpers for marker blocks in user files
# ---------------------------------------------------------------------------

# strip_block FILE BEGIN END : remove an existing block (literal match)
strip_block() {
  local f="$1" b="$2" e="$3"
  [ -f "$f" ] || return 0
  awk -v b="$b" -v e="$e" 'index($0,b){skip=1} !skip{print} index($0,e){skip=0}' "$f" > "$f.festive.tmp"
  cat "$f.festive.tmp" > "$f"
  rm -f "$f.festive.tmp"
}

# put_block FILE BEGIN END BODY : replace the block, then append it at the end
put_block() {
  local f="$1" b="$2" e="$3" body="$4"
  strip_block "$f" "$b" "$e"
  if [ -s "$f" ] && [ -n "$(tail -c1 "$f")" ]; then echo >> "$f"; fi
  printf '%s\n%s\n%s\n' "$b" "$body" "$e" >> "$f"
}

SH_BEGIN='# >>> holiday-ctf >>>'
SH_END='# <<< holiday-ctf <<<'
CSS_BEGIN='/* >>> holiday-ctf >>> */'
CSS_END='/* <<< holiday-ctf <<< */'

# Every home directory to touch, as "owner:group:path"
targets() {
  local u home
  echo "root:root:/etc/skel"
  for u in $USERS; do
    home="$(getent passwd "$u" | cut -d: -f6)" || true
    if [ -z "$home" ] || [ ! -d "$home" ]; then
      info "skipping $u: no home directory"
      continue
    fi
    echo "$u:$(id -gn "$u"):$home"
  done
}

# ---------------------------------------------------------------------------
# Uninstall
# ---------------------------------------------------------------------------
if [ "$UNINSTALL" -eq 1 ]; then
  targets | while IFS=: read -r owner group home; do
    strip_block "$home/.zshrc"  "$SH_BEGIN" "$SH_END"
    strip_block "$home/.bashrc" "$SH_BEGIN" "$SH_END"
    strip_block "$home/.config/gtk-3.0/gtk.css" "$CSS_BEGIN" "$CSS_END"
    strip_block "$home/.config/gtk-4.0/gtk.css" "$CSS_BEGIN" "$CSS_END"
    rm -rf "$home/.config/holiday-ctf"
  done
  rm -rf "$SHARE"
  rm -f "$BIN/holiday-tree" "$BIN/marley" "$BIN/snow" "$BIN/nosnow" \
        "$BIN/holiday-ctf-session" "$COWDIR/marley.cow" "$AUTOSTART"
  info "removed. Wallpaper and panel colours stay until a user changes them in Xfce settings."
  exit 0
fi

# ---------------------------------------------------------------------------
# Packages
# ---------------------------------------------------------------------------
if [ "$DO_APT" -eq 1 ]; then
  info "installing packages"
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends \
    cowsay xsnow librsvg2-bin x11-xserver-utils xfconf procps
fi

install -d -m 0755 "$SHARE" "$COWDIR"

# ---------------------------------------------------------------------------
# 1. Background
# ---------------------------------------------------------------------------
info "building wallpaper"

make_wallpaper_svg() {
  local snow
  # Fixed seed so every range gets the same picture
  snow="$(awk 'BEGIN{srand(2026);
    for(i=0;i<260;i++){
      x=int(rand()*1920); y=int(rand()*930);
      r=0.8+rand()*2.8; o=0.30+rand()*0.65;
      printf "    <circle cx=\"%d\" cy=\"%d\" r=\"%.1f\" fill-opacity=\"%.2f\"/>\n", x, y, r, o }}')"

  cat <<EOF
<svg xmlns="http://www.w3.org/2000/svg" width="1920" height="1080" viewBox="0 0 1920 1080">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="#050a1a"/>
      <stop offset="0.6" stop-color="#0b1d33"/>
      <stop offset="1" stop-color="#123326"/>
    </linearGradient>
    <radialGradient id="moonglow" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="#fdf6d8" stop-opacity="0.35"/>
      <stop offset="1" stop-color="#fdf6d8" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="starglow" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0" stop-color="${GOLD}" stop-opacity="0.55"/>
      <stop offset="1" stop-color="${GOLD}" stop-opacity="0"/>
    </radialGradient>
  </defs>

  <rect width="1920" height="1080" fill="url(#sky)"/>

  <!-- moon -->
  <circle cx="1640" cy="170" r="160" fill="url(#moonglow)"/>
  <circle cx="1640" cy="170" r="58" fill="#f4ecc8"/>
  <circle cx="1662" cy="156" r="56" fill="#0a1830"/>

  <!-- falling snow -->
  <g fill="#ffffff">
${snow}
  </g>

  <!-- snow drifts -->
  <path d="M0 905 C 260 850 520 935 820 892 C 1120 850 1380 930 1640 885 C 1780 862 1860 880 1920 872 L1920 1080 L0 1080 Z" fill="#dfe7ef"/>
  <path d="M0 960 C 300 925 640 990 980 955 C 1320 920 1620 985 1920 950 L1920 1080 L0 1080 Z" fill="#f5f8fb"/>

  <!-- tree -->
  <g transform="translate(1440 0)">
    <circle cx="0" cy="335" r="90" fill="url(#starglow)"/>
    <rect x="-26" y="830" width="52" height="70" fill="#4a2a17"/>
    <polygon points="0,360 -150,560 150,560" fill="#14532d"/>
    <polygon points="0,450 -200,700 200,700" fill="#166534"/>
    <polygon points="0,560 -250,850 250,850" fill="#15803d"/>
    <!-- snow on branches -->
    <path d="M-150 560 Q -75 540 0 556 Q 75 540 150 560 L 150 566 L -150 566 Z" fill="#eef3f7"/>
    <path d="M-200 700 Q -100 676 0 696 Q 100 676 200 700 L 200 706 L -200 706 Z" fill="#eef3f7"/>
    <path d="M-250 850 Q -125 822 0 846 Q 125 822 250 850 L 250 856 L -250 856 Z" fill="#eef3f7"/>
    <!-- garland -->
    <path d="M-95 500 Q 0 540 85 488" stroke="${GOLD}" stroke-width="4" fill="none"/>
    <path d="M-150 640 Q 0 690 140 620" stroke="${GOLD}" stroke-width="4" fill="none"/>
    <path d="M-205 790 Q 0 845 200 772" stroke="${GOLD}" stroke-width="4" fill="none"/>
    <!-- ornaments -->
    <circle cx="-40" cy="470" r="11" fill="${RED}"/>
    <circle cx="55"  cy="520" r="11" fill="#2563eb"/>
    <circle cx="-90" cy="590" r="12" fill="${GOLD}"/>
    <circle cx="20"  cy="610" r="12" fill="${RED}"/>
    <circle cx="110" cy="660" r="12" fill="#e5e7eb"/>
    <circle cx="-130" cy="735" r="13" fill="${RED}"/>
    <circle cx="-30" cy="760" r="13" fill="#2563eb"/>
    <circle cx="80"  cy="745" r="13" fill="${GOLD}"/>
    <circle cx="175" cy="815" r="13" fill="${RED}"/>
    <circle cx="-185" cy="830" r="13" fill="#e5e7eb"/>
    <!-- star -->
    <polygon points="0,300 11,326 39,327 17,344 25,371 0,355 -25,371 -17,344 -39,327 -11,326" fill="${GOLD}"/>
  </g>

  <!-- title -->
  <g font-family="DejaVu Serif, serif" fill="#f5f0e1">
    <text x="140" y="690" font-size="92" font-weight="bold" letter-spacing="4">HOLIDAY CTF 2026</text>
    <rect x="144" y="718" width="560" height="4" fill="${RED}"/>
    <rect x="704" y="718" width="250" height="4" fill="${GREEN}"/>
    <text x="144" y="780" font-size="38" font-style="italic" fill="#d8d2bf">Past  ·  Present  ·  Future</text>
  </g>
</svg>
EOF
}

if [ -n "$WALLPAPER_SRC" ]; then
  ext="${WALLPAPER_SRC##*.}"
  install -m 0644 "$WALLPAPER_SRC" "$SHARE/wallpaper.$ext"
  WALLPAPER="$SHARE/wallpaper.$ext"
else
  make_wallpaper_svg > "$SHARE/wallpaper.svg"
  if command -v rsvg-convert >/dev/null 2>&1; then
    rsvg-convert -w 1920 -h 1080 -o "$SHARE/wallpaper.png" "$SHARE/wallpaper.svg"
    WALLPAPER="$SHARE/wallpaper.png"
  else
    info "rsvg-convert not found, using the SVG directly"
    WALLPAPER="$SHARE/wallpaper.svg"
  fi
  chmod 0644 "$SHARE"/wallpaper.*
fi

# The session script runs once per user at Xfce login, because xfconf needs a
# running session. It sets the wallpaper on every monitor and workspace, and
# colours the panel. Bump VERSION to apply it again to existing users.
cat > "$BIN/holiday-ctf-session" <<EOF
#!/usr/bin/env bash
# Holiday CTF 2026: apply wallpaper and panel colour once per user.
# Run "holiday-ctf-session --force" to apply again.
set -u
VERSION=1
WALLPAPER="$WALLPAPER"
EOF
cat >> "$BIN/holiday-ctf-session" <<'EOF'
state="${XDG_CONFIG_HOME:-$HOME/.config}/holiday-ctf"
if [ "${1:-}" != "--force" ] && [ "$(cat "$state/applied" 2>/dev/null)" = "$VERSION" ]; then
  exit 0
fi
command -v xfconf-query >/dev/null 2>&1 || exit 0

# Wait for xfdesktop to create its backdrop properties
for _ in $(seq 1 20); do
  xfconf-query -c xfce4-desktop -l 2>/dev/null | grep -q '/last-image$' && break
  sleep 1
done

props="$(xfconf-query -c xfce4-desktop -l 2>/dev/null | grep '/last-image$' || true)"

# Also cover the monitor names xrandr reports (vSphere console uses Virtual-1 or similar)
ws="$(xfconf-query -c xfwm4 -p /general/workspace_count 2>/dev/null || echo 4)"
if command -v xrandr >/dev/null 2>&1; then
  for mon in $(xrandr --listmonitors 2>/dev/null | awk 'NR>1 {print $NF}'); do
    for ((i = 0; i < ws; i++)); do
      props+=$'\n'"/backdrop/screen0/monitor${mon}/workspace${i}/last-image"
    done
  done
fi

printf '%s\n' "$props" | sort -u | while read -r p; do
  [ -n "$p" ] || continue
  xfconf-query -c xfce4-desktop -p "$p" -n -t string -s "$WALLPAPER"
  xfconf-query -c xfce4-desktop -p "${p%/last-image}/image-style" -n -t int -s 5   # zoomed
done

# Panel: solid dark green
for panel in $(xfconf-query -c xfce4-panel -l 2>/dev/null | sed -n 's#^/panels/\(panel-[0-9]*\)/.*#\1#p' | sort -u); do
  xfconf-query -c xfce4-panel -p "/panels/$panel/background-style" -n -t uint -s 1
  xfconf-query -c xfce4-panel -p "/panels/$panel/background-rgba" -n \
    -t double -s 0.071 -t double -s 0.239 -t double -s 0.149 -t double -s 1.0
done

mkdir -p "$state"
echo "$VERSION" > "$state/applied"
EOF
chmod 0755 "$BIN/holiday-ctf-session"

install -d -m 0755 "$(dirname "$AUTOSTART")"
cat > "$AUTOSTART" <<EOF
[Desktop Entry]
Type=Application
Name=Holiday CTF theme
Comment=Applies the Holiday CTF 2026 wallpaper and panel colour once
Exec=$BIN/holiday-ctf-session
OnlyShowIn=XFCE;
NoDisplay=true
X-GNOME-Autostart-enabled=true
EOF
chmod 0644 "$AUTOSTART"

# ---------------------------------------------------------------------------
# 2. Accent colours (GTK 3 and 4)
# ---------------------------------------------------------------------------
info "writing accent colours"
cat > "$SHARE/gtk.css" <<EOF
/* Holiday CTF 2026 accent colours. Each user's gtk.css imports this file. */
@define-color accent_color ${RED};
@define-color accent_bg_color ${RED};
@define-color accent_fg_color #ffffff;
@define-color theme_selected_bg_color ${RED};
@define-color theme_selected_fg_color #ffffff;
@define-color selected_bg_color ${RED};
@define-color selected_fg_color #ffffff;

selection,
*:selected,
row:selected,
treeview.view:selected,
menuitem:hover,
menu menuitem:hover,
.menu menuitem:hover {
  background-color: ${RED};
  color: #ffffff;
}

check:checked,
radio:checked,
switch:checked {
  background-color: ${GREEN};
  border-color: ${GREEN};
}

progressbar progress,
scale highlight,
levelbar block.filled {
  background-color: ${GREEN};
  border-color: ${GREEN};
}

entry:focus,
entry:focus-within {
  border-color: ${GOLD};
}

link,
*:link {
  color: ${GOLD};
}
EOF
chmod 0644 "$SHARE/gtk.css"

# ---------------------------------------------------------------------------
# 3. zsh prompt and 4. tree banner (shell hooks)
# ---------------------------------------------------------------------------
info "writing shell hooks"

cat > "$SHARE/shell.zsh" <<'EOF'
# Holiday CTF 2026: festive Kali prompt and tree banner.
[[ -o interactive ]] || return 0
setopt prompt_subst

# Redefine Kali's configure_prompt so Ctrl+P (toggle_oneline_prompt) keeps the theme.
configure_prompt() {
  local sym="${HOLIDAY_PROMPT_SYMBOL:-❄}"
  local frame name
  if (( EUID == 0 )); then
    frame=160; name=220   # root: red frame, gold name
  else
    frame=34;  name=160   # user: green frame, red name
  fi
  case "${PROMPT_ALTERNATIVE:-twoline}" in
    oneline)
      PROMPT='${debian_chroot:+($debian_chroot)}${VIRTUAL_ENV:+($(basename $VIRTUAL_ENV))}%B%F{'$name'}%n%F{220}'$sym'%F{'$name'}%m%b%F{reset}:%B%F{'$frame'}%~%b%F{reset}%(#.#.$) '
      RPROMPT=
      ;;
    *)
      PROMPT='%F{'$frame'}┌──${debian_chroot:+($debian_chroot)─}${VIRTUAL_ENV:+($(basename $VIRTUAL_ENV))─}(%B%F{'$name'}%n%F{220}'$sym'%F{'$name'}%m%b%F{'$frame'})-[%B%F{reset}%(6~.%-1~/…/%4~.%5~)%b%F{'$frame'}]'$'\n''%F{'$frame'}└─%B%F{'$name'}%(#.#.$)%b%F{reset} '
      RPROMPT=$'%(?.. %? %F{red}%B⨯%b%F{reset})%(1j. %j %F{220}%B⚙%b%F{reset}.)'
      ;;
  esac
}
configure_prompt

if [[ -t 1 && ! -e $HOME/.hushtree && ${HOLIDAY_TREE:-1} != 0 ]]; then
  holiday-tree
fi
EOF

cat > "$SHARE/shell.bash" <<'EOF'
# Holiday CTF 2026: tree banner for bash.
case $- in *i*) ;; *) return 0 ;; esac
if [ -t 1 ] && [ ! -e "$HOME/.hushtree" ] && [ "${HOLIDAY_TREE:-1}" != 0 ]; then
  holiday-tree
fi
EOF
chmod 0644 "$SHARE/shell.zsh" "$SHARE/shell.bash"

cat > "$BIN/holiday-tree" <<'EOF'
#!/usr/bin/env bash
# Holiday CTF 2026: print a tree with random ornament colours.
# Turn it off with: touch ~/.hushtree
[ -t 1 ] || exit 0

E=$'\e'
R="${E}[0m"; G="${E}[32m"; Y="${E}[1;33m"; B="${E}[33m"; W="${E}[1;37m"
colors=("${E}[1;31m" "${E}[1;33m" "${E}[1;34m" "${E}[1;35m" "${E}[1;36m" "${E}[1;37m")

# O = ornament, + = twinkle
body=(
'         /O\'
'        / + \'
'       /O   +\'
'      / +  O  \'
'     /O   +   O\'
'    /  +  O   + \'
'   /O   +   O   +\'
'  / +  O    +   O \'
' /_________________\'
)

printf '%s\n' "          ${Y}★${R}"
for line in "${body[@]}"; do
  while [[ $line == *O* ]]; do
    line=${line/O/${colors[RANDOM % ${#colors[@]}]}o${G}}
  done
  while [[ $line == *+* ]]; do
    line=${line/+/${Y}*${G}}
  done
  printf '%s\n' "${G}${line}${R}"
done
printf '%s\n' "         ${B}|||${R}"

today=$(date +%-j)
xmas=$(date -d "$(date +%Y)-12-25" +%-j)
left=$(( xmas - today ))
if (( left > 1 )); then
  msg="${left} sleeps until Christmas"
elif (( left == 1 )); then
  msg="Christmas Eve"
elif (( left == 0 )); then
  msg="Merry Christmas"
else
  msg="Happy holidays"
fi
printf '%s\n\n' "  ${W}Holiday CTF 2026${R} ${G}·${R} ${msg}"
EOF
chmod 0755 "$BIN/holiday-tree"

# Hook the files into each user's rc files and GTK config
targets | while IFS=: read -r owner group home; do
  info "configuring $home"

  [ -f "$home/.zshrc" ] || install -o "$owner" -g "$group" -m 0644 /dev/null "$home/.zshrc"
  put_block "$home/.zshrc" "$SH_BEGIN" "$SH_END" \
    "[ -r $SHARE/shell.zsh ] && source $SHARE/shell.zsh"

  if [ -f "$home/.bashrc" ]; then
    put_block "$home/.bashrc" "$SH_BEGIN" "$SH_END" \
      "[ -r $SHARE/shell.bash ] && . $SHARE/shell.bash"
  fi

  for v in 3.0 4.0; do
    d="$home/.config/gtk-$v"
    install -d -o "$owner" -g "$group" -m 0755 "$home/.config" "$d"
    [ -f "$d/gtk.css" ] || install -o "$owner" -g "$group" -m 0644 /dev/null "$d/gtk.css"
    put_block "$d/gtk.css" "$CSS_BEGIN" "$CSS_END" "@import url(\"file://$SHARE/gtk.css\");"
  done
done

# ---------------------------------------------------------------------------
# 5. cowsay ghost
# ---------------------------------------------------------------------------
info "installing marley cow"
cat > "$COWDIR/marley.cow" <<'EOF'
##
## Marley's ghost, wrapped in the chain he forged in life.
## Holiday CTF 2026
##
$the_cow = <<"EOC";
   $thoughts
    $thoughts     .-''''-.
         /  .--.  \\
        |  ( $eyes )  |
        |   '  '   |
     o-o|  \\____/  |o-o
    o   | o-o-o-o-o|   o
   o    |          |    o
  []    |o-o-o-o-o-|    []
        /\\/\\/\\/\\/\\
EOC
EOF
chmod 0644 "$COWDIR/marley.cow"

cat > "$BIN/marley" <<'EOF'
#!/usr/bin/env bash
# Holiday CTF 2026: Marley's ghost says something.
#   marley              random line from A Christmas Carol (1843)
#   marley "text"       says your text
#   echo text | marley  says stdin
cowsay="$(command -v cowsay || echo /usr/games/cowsay)"
quotes=(
  "I wear the chain I forged in life."
  "Mankind was my business."
  "Bah! Humbug!"
  "You will be haunted by Three Spirits."
  "Expect the first to-morrow, when the bell tolls One."
  "I made it link by link, and yard by yard."
  "God bless us, every one!"
  "Old Marley was as dead as a door-nail."
)
if [ $# -gt 0 ]; then
  exec "$cowsay" -f marley -e "oo" -- "$*"
elif [ ! -t 0 ]; then
  exec "$cowsay" -f marley -e "oo"
else
  exec "$cowsay" -f marley -e "oo" -- "${quotes[RANDOM % ${#quotes[@]}]}"
fi
EOF
chmod 0755 "$BIN/marley"

# ---------------------------------------------------------------------------
# 6. xsnow (opt-in)
# ---------------------------------------------------------------------------
info "installing snow and nosnow"
cat > "$BIN/snow" <<'EOF'
#!/usr/bin/env bash
# Holiday CTF 2026: start or stop xsnow on the desktop.
#   snow     start it (light settings, sized for a shared vSphere host)
#   nosnow   stop it
xsnow="$(command -v xsnow || echo /usr/games/xsnow)"

if [ "$(basename "$0")" = "nosnow" ]; then
  pkill -u "$(id -u)" -x xsnow && echo "The snow stops." || echo "No snow is falling."
  exit 0
fi

[ -n "${DISPLAY:-}" ] || { echo "snow: no X display. Run it from a terminal on the desktop." >&2; exit 1; }
if pgrep -u "$(id -u)" -x xsnow >/dev/null; then
  echo "Snow is already falling. Run nosnow to stop it."
  exit 0
fi

nohup "$xsnow" -nomenu -noconfig -cpuload 50 -snowflakes 60 \
  -aurora 0 -nometeors -nokeepsnowonwindows \
  >/dev/null 2>&1 &
echo "Let it snow. Run nosnow to stop it."
EOF
chmod 0755 "$BIN/snow"
ln -sf snow "$BIN/nosnow"

info "done. Log out and back in to the Xfce session to see the wallpaper and panel."
