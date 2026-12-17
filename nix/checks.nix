# `nix flake check`: the package's tests, and the installed CLI run from the read-only store.
#
# Both run in the build sandbox: no network, no shared directory, no backend environments
# (those are `m2m setup`'s, outside the store). Tests that need them skip themselves, as in a
# fresh checkout (`-rs` lists each with its reason in the build log); none is deselected.
{
  lib,
  pkgs,
  m2m,
}:
let
  root = ../.;
  inherit (m2m) testVenv ffmpeg;
  env = ''
    export HOME=$TMPDIR/home XDG_DATA_HOME=$TMPDIR/xdg M2M_SHARED=$TMPDIR/shared
    export M2M_FFMPEG=${ffmpeg}/bin/ffmpeg M2M_FFPROBE=${ffmpeg}/bin/ffprobe
    mkdir -p $HOME $XDG_DATA_HOME
  '';
in
{
  # `pytest spec tests`, against the packaged code (the wheel in the test environment, not
  # src/): the source tree gives the tests, fixtures and documents they compare against.
  tests =
    pkgs.runCommand "m2m-tests"
      {
        nativeBuildInputs = [
          testVenv
          ffmpeg
          pkgs.git
          pkgs.nodejs
        ];
      }
      ''
        ${env}
        cp -r ${root} tree && chmod -R u+w tree && cd tree
        # The tests read the checkout's fixtures and documents: M2M_REPO names the copied tree
        # (paths.repo_root); the code under test is still the package's.
        export M2M_REPO=$PWD
        python -m pytest -q -rs -p no:cacheprovider spec tests
        touch $out
      '';

  # The CLI as `nix run` gives it, outside any checkout: profiles and calibration from the
  # package, the shared directory under XDG_DATA_HOME, a Tier A song through the core-only
  # profile (no backend environment), validated; `backends --check` names what is missing.
  cli =
    pkgs.runCommand "m2m-cli"
      {
        nativeBuildInputs = [ m2m ];
      }
      ''
        ${env}
        unset M2M_SHARED
        m2m --help > /dev/null
        m2m synth --cases click_120 --out $TMPDIR/tier_a
        cd $TMPDIR
        m2m run tier_a/click_120/mix.320.mp3 --out out --profile dsp_only
        m2m validate out/chart.json
        test -d $XDG_DATA_HOME/m2m/work
        m2m backends --check --profile dsp_only
        if m2m backends --check > check.txt 2>&1; then
          echo "backends --check passed without the default's environments" >&2
          exit 1
        fi
        grep -q "m2m setup" check.txt
        touch $out
      '';
}
