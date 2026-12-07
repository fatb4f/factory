"""Synthetic package used only for Factory packaging qualification."""

import idna


def main() -> None:
    print(idna.encode("factory.example").decode("ascii"))
