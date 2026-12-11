# osu-collect: a terminal downloader for osu!collector collections and osu! map searches
# (github.com/uwuclxdy/osu-collect, MIT OR Apache-2.0). The human downloads track H's osu!mania
# set with it (docs/DECISIONS.md, "human-made charts as the target", 2026-12-11). Agents never
# run it: osu!'s API terms refuse AI agents.
#
# The upstream release binary, pinned by the SHA-256 digest GitHub publishes for it. The
# coordinator read this tag's source before packaging it: the hosts it contacts (osu!collector,
# beatmap mirrors, osu.ppy.sh, GitHub), the one process it starts (`tmux display-message`), and
# the files it deletes (its own temporary and partial downloads).
# Built with dynamic links to libstdc++, libgcc_s and OpenSSL 3; autoPatchelfHook points them
# at the store.
{ lib, stdenv, fetchurl, autoPatchelfHook, openssl }:

stdenv.mkDerivation rec {
  pname = "osu-collect";
  version = "0.6.1";

  src = fetchurl {
    url = "https://github.com/uwuclxdy/osu-collect/releases/download/v${version}/osu-collect-linux-x64";
    hash = "sha256-diT7U9Zzehy0ia2eNv+pKR9aphU8g/vi7GW42eYgUnI=";
  };

  dontUnpack = true;

  nativeBuildInputs = [ autoPatchelfHook ];
  buildInputs = [ stdenv.cc.cc.lib openssl ];

  installPhase = ''
    runHook preInstall
    install -Dm755 $src $out/bin/osu-collect
    runHook postInstall
  '';

  meta = {
    description = "Terminal downloader for osu!collector collections and osu! beatmap searches";
    homepage = "https://github.com/uwuclxdy/osu-collect";
    license = with lib.licenses; [ mit asl20 ];
    sourceProvenance = [ lib.sourceTypes.binaryNativeCode ];
    platforms = [ "x86_64-linux" ];
    mainProgram = "osu-collect";
  };
}
