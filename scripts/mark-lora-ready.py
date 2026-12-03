"""Run after a trainer exits successfully to publish the final artifact's SHA-256."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    path = parser.parse_args().file
    if path.suffix.lower() != ".safetensors" or not path.is_file():
        parser.error("Choose the final .safetensors file produced by training.")
    digest = sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024**2), b""):
            digest.update(block)
    marker = path.with_name(path.name + ".ready")
    staged = marker.with_name(marker.name + ".tmp")
    staged.write_text(digest.hexdigest() + "\n", encoding="ascii")
    staged.replace(marker)
    print(marker)


if __name__ == "__main__":
    main()
