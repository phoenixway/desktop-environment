# SDDM invokes zsh --login with its session script and the desktop command.
if [[ ${ZSH_ARGZERO:t} == wayland-session &&
      ( $ZSH_ARGZERO == /etc/sddm/wayland-session ||
        $ZSH_ARGZERO == /usr/share/sddm/scripts/wayland-session ) ]]; then
    case ${1-} in
        /usr/bin/start-hyprland|"$HOME/.local/bin/start-hyprland-egl-bootdiag")
            "$HOME/.local/bin/desktopprofile" apply-at-login || exit 1
            ;;
    esac
fi
