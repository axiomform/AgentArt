"""Keep direct Blender launcher calls to the original preview script working."""

import sys

from cli import main


if __name__ == "__main__":
    main(["preview", *sys.argv[1:]])
