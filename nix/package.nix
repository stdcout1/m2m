# The m2m package: `nix build .#m2m`, `nix run github:stdcout1/m2m -- run song.mp3 --out out`.
#
# - The core environment is pyproject.toml and uv.lock through uv2nix, from PyPI's binary
#   wheels: nothing is compiled, and every version is the dev shell's own (nixpkgs' Python 3.11
#   package set is not in the binary cache). The interpreter is nixpkgs' Python 3.11.
# - Wrapped onto its PATH: ffmpeg, stage 0's decoder ($M2M_FFMPEG), the same derivation as the
#   dev shell's (one flake.lock pin, so the same samples); and uv, for `m2m setup`.
# - $M2M_BACKEND_PYTHON: the Python 3.11 that `m2m setup` builds the heavy backends'
#   environments on, wrapped with the manylinux libraries their binary wheels (torch,
#   onnxruntime) load, as the dev shell's interpreter is (devenv `languages.python.manylinux`).
#   The environments stay outside the store, in the shared directory (docs/USAGE.md).
# - $M2M_WHEELS: wheels `m2m setup` installs that PyPI has no binary of: diffq 0.2.4 (one small
#   Cython extension, compiled here in seconds), which audio-separator imports on every
#   separation.
# - $M2M_GIT_SHA: the flake's revision, which the chart's provenance records where a checkout
#   would record `git rev-parse --short HEAD`.
{
  lib,
  pkgs,
  pyproject-nix,
  uv2nix,
  pyproject-build-systems,
  gitRev ? "unknown",
}:
let
  root = ../.;
  python = pkgs.python311;
  ffmpeg = pkgs.ffmpeg-headless;
  version = (lib.importTOML (root + "/pyproject.toml")).project.version;

  workspace = uv2nix.lib.workspace.loadWorkspace { workspaceRoot = root; };

  # Only what the wheel is built from, so documentation and tests do not rebuild it.
  wheelSrc = lib.fileset.toSource {
    inherit root;
    fileset = lib.fileset.unions [
      (root + "/pyproject.toml")
      (root + "/README.md")
      (root + "/LICENSE")
      (root + "/src")
      (root + "/profiles")
      (root + "/spec/FORMAT.md")
      (root + "/spec/canonical-chart.schema.json")
      (root + "/spec/example.chart.json")
      (root + "/spec/validate_chart.py")
    ];
  };

  # soundfile's pure-Python wheel (no libsndfile) and its platform wheels carry the same tags,
  # and pyproject-nix takes the first in uv.lock, the pure one. The dev venv has the platform
  # wheel, which bundles libsndfile: take it here too.
  soundfileWheel =
    let
      lock = lib.importTOML (root + "/uv.lock");
      soundfile = lib.findFirst (p: p.name == "soundfile") null lock.package;
      tag =
        {
          x86_64-linux = "manylinux_2_28_x86_64";
          aarch64-linux = "manylinux_2_28_aarch64";
          x86_64-darwin = "macosx_10_9_x86_64";
          aarch64-darwin = "macosx_11_0_arm64";
        }
        .${pkgs.stdenv.hostPlatform.system};
      wheel = lib.findFirst (w: lib.hasInfix tag w.url) null soundfile.wheels;
    in
    pkgs.fetchurl {
      inherit (wheel) url;
      sha256 = lib.removePrefix "sha256:" wheel.hash;
    };

  pythonSet =
    (pkgs.callPackage pyproject-nix.build.packages { inherit python; }).overrideScope
      (
        lib.composeManyExtensions [
          pyproject-build-systems.overlays.wheel
          (workspace.mkPyprojectOverlay { sourcePreference = "wheel"; })
          (_final: prev: {
            m2m = prev.m2m.overrideAttrs (_: { src = wheelSrc; });
            soundfile = prev.soundfile.overrideAttrs (_: { src = soundfileWheel; });
          })
        ]
      );

  venv = pythonSet.mkVirtualEnv "m2m-env-${version}" workspace.deps.default;
  # The tests' environment: the package plus the dev group (pytest, ruff).
  testVenv = pythonSet.mkVirtualEnv "m2m-test-env-${version}" workspace.deps.all;

  # audio-separator imports diffq (through its Demucs module) on every separation, and PyPI
  # has diffq 0.2.4 for CPython up to 3.10 only. Its extension is one Cython file with no
  # library beyond libc; the build tools are wheels from build-system-pkgs.
  diffqWheel =
    let
      buildEnv = pythonSet.mkVirtualEnv "diffq-build-env" {
        setuptools = [ ];
        wheel = [ ];
        cython = [ ];
      };
    in
    pkgs.stdenv.mkDerivation {
      pname = "diffq-wheel";
      version = "0.2.4";
      src = pkgs.fetchurl {
        url = "https://files.pythonhosted.org/packages/5a/fd/4c58807bf855c5929ffa6da55f26dd6b9ae462a4193f5e09cc49fbbfd451/diffq-0.2.4.tar.gz";
        sha256 = "049064861e974ebf00d0badab8b324c775037371419eda3150985b9d477b5bd2";
      };
      nativeBuildInputs = [ buildEnv ];
      buildPhase = ''
        runHook preBuild
        python setup.py -q bdist_wheel
        runHook postBuild
      '';
      installPhase = ''
        runHook preInstall
        mkdir -p $out
        cp dist/diffq-0.2.4-cp311-cp311-*.whl $out/
        runHook postInstall
      '';
      dontFixup = true; # a wheel file, not an installed tree
    };

  manylinuxLibs = lib.makeLibraryPath [
    pkgs.pythonManylinuxPackages.manylinux2014Package
    pkgs.stdenv.cc.cc.lib
  ];
  backendPython = python.buildEnv.override {
    makeWrapperArgs = [
      "--prefix"
      "LD_LIBRARY_PATH"
      ":"
      manylinuxLibs
    ];
  };

  m2m =
    pkgs.runCommand "m2m-${version}"
      {
        nativeBuildInputs = [ pkgs.makeBinaryWrapper ];
        passthru = {
          inherit
            venv
            testVenv
            backendPython
            diffqWheel
            ffmpeg
            pythonSet
            ;
          uv = pkgs.uv;
        };
        meta = {
          description = "MP3 in, rhythm-game charts out";
          homepage = "https://github.com/stdcout1/m2m";
          license = lib.licenses.mit;
          mainProgram = "m2m";
          platforms = lib.platforms.linux ++ lib.platforms.darwin;
        };
      }
      ''
        mkdir -p $out/bin $out/share/doc/m2m
        makeWrapper ${venv}/bin/m2m $out/bin/m2m \
          --prefix PATH : ${
            lib.makeBinPath [
              ffmpeg
              pkgs.uv
            ]
          } \
          --set-default M2M_FFMPEG ${ffmpeg}/bin/ffmpeg \
          --set-default M2M_FFPROBE ${ffmpeg}/bin/ffprobe \
          --set-default M2M_BACKEND_PYTHON ${backendPython}/bin/python3.11 \
          --set-default M2M_WHEELS ${diffqWheel} \
          --set M2M_GIT_SHA ${gitRev} \
          --unset PYTHONPATH \
          --unset PYTHONHOME
        d=$out/share/doc/m2m
        cp ${root + "/README.md"} $d/README.md
        cp ${root + "/LICENSE"} $d/LICENSE
        cp ${root + "/docs/USAGE.md"} $d/USAGE.md
        cp ${root + "/spec/FORMAT.md"} $d/m2m-chart.md
        cp ${root + "/docs/formats/m2m-beatmap.md"} $d/m2m-beatmap.md
        cp ${root + "/docs/formats/m2m-beatmap-integration.md"} $d/m2m-beatmap-integration.md
        cp ${root + "/docs/formats/m2m-beatmap-fields.md"} $d/m2m-beatmap-fields.md
      '';
in
m2m
