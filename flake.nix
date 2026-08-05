{
  description = "Dataflow analysis in Python";

  inputs = {
    nixpkgs.url = "github:NixOS/nixpkgs/nixos-unstable";
    flake-utils.url = "github:numtide/flake-utils";
  };

  outputs = { self, nixpkgs, flake-utils }:
    flake-utils.lib.eachDefaultSystem (system:
      let
        pkgs = nixpkgs.legacyPackages.${system};

        makeDataflowPackage = pythonPkgs: pythonPkgs.buildPythonPackage {
          pname = "dataflow";
          version = "0.1.0";
          src = self;
          pyproject = true;
          nativeBuildInputs = [ pythonPkgs.setuptools ];
          propagatedBuildInputs = [ pythonPkgs.rustworkx ];
          doCheck = false;
        };
      in
      {
        packages = {
          python313 = makeDataflowPackage pkgs.python313Packages;
          python314 = makeDataflowPackage pkgs.python314Packages;
          default = self.packages.${system}.python313;
        };

        devShells = {
          python314 = pkgs.mkShell {
            packages = [ (pkgs.python314.withPackages (ps: [ ps.rustworkx ])) ];
          };
          default = self.devShells.${system}.python314;
        };
      });
}
