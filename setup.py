"""Shim so older pip/setuptools (Python 3.9 system install) can do an editable install.

All metadata lives in pyproject.toml.
"""

from setuptools import find_packages, setup

setup(package_dir={"": "src"}, packages=find_packages("src"))
