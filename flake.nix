{
  description = "m2m: MP3 in, rhythm-game chart out";

  inputs = {
    nixpkgs.url = "github:cachix/devenv-nixpkgs/rolling";
    systems.url = "github:nix-systems/default";
    devenv.url = "github:cachix/devenv";
    devenv.inputs.nixpkgs.follows = "nixpkgs";
    # workmux (parallel git worktrees + tmux) and claude-code. No `follows`: it keeps its own
    # CI-tested nixpkgs, so its packages come from Numtide's binary cache instead of being built here.
    llm-agents.url = "github:numtide/llm-agents.nix";
    # The m2m package (nix/package.nix): the core environment from uv.lock, PyPI's wheels.
    pyproject-nix = {
      url = "github:pyproject-nix/pyproject.nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    uv2nix = {
      url = "github:pyproject-nix/uv2nix";
      inputs.pyproject-nix.follows = "pyproject-nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
    pyproject-build-systems = {
      url = "github:pyproject-nix/build-system-pkgs";
      inputs.pyproject-nix.follows = "pyproject-nix";
      inputs.uv2nix.follows = "uv2nix";
      inputs.nixpkgs.follows = "nixpkgs";
    };
  };

  nixConfig = {
    extra-trusted-public-keys = [
      "devenv.cachix.org-1:w1cLUi8dv3hnoSPGAuibQv+f9TZLr6cv/Hm9XgU50cw="
      "niks3.numtide.com-1:DTx8wZduET09hRmMtKdQDxNNthLQETkc/yaX7M4qK0g="
    ];
    extra-substituters = [
      "https://devenv.cachix.org"
      "https://cache.numtide.com"
    ];
  };

  outputs =
    {
      self,
      nixpkgs,
      devenv,
      systems,
      pyproject-nix,
      uv2nix,
      pyproject-build-systems,
      ...
    }@inputs:
    let
      inherit (nixpkgs) lib;
      forEachSystem = lib.genAttrs (import systems);
      # devenv needs the checkout's directory, which only an impure evaluation sees (direnv runs
      # `use flake . --no-pure-eval`). A pure one (`nix flake check`, `nix run github:...`)
      # leaves the dev shell and its two helpers out instead of failing on them; the shell
      # itself is unchanged.
      impure = builtins.getEnv "PWD" != "";
      gitRev = self.shortRev or self.dirtyShortRev or "unknown";
      m2mFor =
        system:
        import ./nix/package.nix {
          inherit
            lib
            pyproject-nix
            uv2nix
            pyproject-build-systems
            gitRev
            ;
          pkgs = nixpkgs.legacyPackages.${system};
        };
    in
    {
      packages = forEachSystem (
        system:
        let
          m2m = m2mFor system;
        in
        {
          inherit m2m;
          default = m2m;
        }
        // lib.optionalAttrs impure {
          devenv-up = self.devShells.${system}.default.config.procfileScript;
          devenv-test = self.devShells.${system}.default.config.test;
        }
      );

      apps = forEachSystem (system: {
        default = {
          type = "app";
          program = "${self.packages.${system}.m2m}/bin/m2m";
          meta.description = "m2m: MP3 in, rhythm-game charts out";
        };
      });

      checks = forEachSystem (
        system:
        import ./nix/checks.nix {
          inherit lib;
          pkgs = nixpkgs.legacyPackages.${system};
          m2m = self.packages.${system}.m2m;
        }
      );

      devShells = lib.optionalAttrs impure (
        forEachSystem (
          system:
          let
            pkgs = nixpkgs.legacyPackages.${system};
          in
          {
            default = devenv.lib.mkShell {
              inherit inputs pkgs;
              modules = [ ./devenv.nix ];
            };
          }
        )
      );
    };
}
