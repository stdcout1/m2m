{ pkgs, lib, config, inputs, ... }:
let
  system = pkgs.stdenv.hostPlatform.system;
  agents = inputs.llm-agents.packages.${system};

  # Stage 0's decoder (handoff, "Stage notes"): flake.lock pins it, so the same input decodes
  # to the same samples on every machine. Headless build: no X11/SDL, still has libmp3lame for
  # the Tier A encodes.
  ffmpeg = pkgs.ffmpeg-headless;

  # The human's osu!mania download for track H (nix/osu-collect.nix). Its starting settings: a
  # few parallel downloads (no mass fetching), no videos, and no self-update (the binary is in
  # the read-only store; flake.lock pins it). Copied to a writable file on shell entry, because
  # the app saves its settings there.
  osu-collect = pkgs.callPackage ./nix/osu-collect.nix { };
  osuCollectConfig = pkgs.writeText "osu-collect-config.toml" ''
    # Seeded by devenv.nix on first shell entry; edit freely (the app's config tab saves here).
    [download]
    concurrent = 4
    video = false

    [update]
    auto_update = false
  '';
in
{
  # https://devenv.sh/basics/
  env = {
    # The exact binary stage 0 runs. The pipeline records its version string in provenance.
    M2M_FFMPEG = "${ffmpeg}/bin/ffmpeg";
    M2M_FFPROBE = "${ffmpeg}/bin/ffprobe";
    # osu-collect reads its settings from here instead of ~/.config/osu-collect/.
    OSU_COLLECT_CONFIG = "${config.devenv.state}/osu-collect/config.toml";
  };

  # https://devenv.sh/packages/
  packages = [
    ffmpeg
    pkgs.git
    pkgs.jq

    # Parallel worktrees: workmux (from numtide/llm-agents.nix), its tmux backend, and the agent
    # it launches in each window.
    agents.workmux
    agents.claude-code
    pkgs.tmux

    # Dev only: the human's osu! beatmap downloads (track H's held-out set).
    osu-collect
  ];

  # https://devenv.sh/languages/
  # Core package `m2m`: Python 3.11 (handoff decision 10). `uv sync` runs on shell entry into
  # .devenv/state/venv (the dev group, with pytest and ruff, included), and that venv is active.
  # Heavy backends get their own uv environments under shared/envs/ and talk to the core through
  # files.
  languages.python = {
    enable = true;
    package = pkgs.python311;
    # Binary wheels (numpy, scipy, soundfile, torch, onnxruntime) need these on NixOS.
    manylinux.enable = true;
    venv.enable = true;
    uv = {
      enable = true;
      sync.enable = true;
    };
  };

  enterShell = ''
    if [ ! -f "$OSU_COLLECT_CONFIG" ]; then
      mkdir -p "$(dirname "$OSU_COLLECT_CONFIG")"
      install -m 644 ${osuCollectConfig} "$OSU_COLLECT_CONFIG"
    fi
    # Datasets, model weights, backend environments, caches and benchmark results live in
    # shared/: a real folder in the main checkout, a symlink to it in every worktree.
    if [ -d "$DEVENV_ROOT/shared" ]; then
      export M2M_SHARED="$(cd "$DEVENV_ROOT/shared" && pwd -P)"
      export HF_HOME="$M2M_SHARED/models/huggingface"
      export TORCH_HOME="$M2M_SHARED/models/torch"
    fi
    echo "m2m: $(python --version) | $(${ffmpeg}/bin/ffmpeg -version | head -n1 | cut -d' ' -f1-3) | workmux $(workmux --version 2>/dev/null | awk '{print $NF}')"
  '';

  # See full reference at https://devenv.sh/reference/options/
}
