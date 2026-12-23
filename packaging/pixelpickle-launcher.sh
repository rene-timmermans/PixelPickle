#!/bin/sh
# Start PixelPickle. -I: never import Python files from the folder of the opened image
exec /usr/bin/python3 -I -c "import sys; sys.path.insert(0, '/usr/share/pixelpickle'); from pixelpickle.__main__ import main; main()" "$@"
