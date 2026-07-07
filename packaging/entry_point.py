"""PyInstaller entry point.

PyInstaller executes the script passed on its command line as the
top-level ``__main__`` module rather than as part of a package, so
pointing it directly at ``rebate_tool/__main__.py`` (which uses a
package-relative import) fails with "attempted relative import with no
known parent package". This standalone script uses an absolute import
instead and is only used for building the frozen executable; normal
usage still goes through ``python -m rebate_tool`` / the ``rebate-tool``
console script.
"""

from rebate_tool.app import main

if __name__ == "__main__":
    main()
