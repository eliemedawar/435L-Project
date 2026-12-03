"""PyBuilder configuration for the Notification and Alert Management Service. Developed by: Zoulfikar Shokor.

Run from this folder (services/notifications):
    pyb                 clean + run the test suite + package (the default tasks)
    pyb run_tests       pytest only
    pyb coverage_check  pytest with coverage
The package (sdist + wheel source) is written to services/notifications/target/dist/.
"""
import shutil
import subprocess
import sys
from pathlib import Path

from pybuilder.core import Author, init, task, use_plugin, depends

use_plugin("python.core")
use_plugin("python.distutils")

SERVICE = "notifications"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                                # repository root (common/ and models/ live there)
STAGE = HERE / "build_src"                           # only the service's own source files get packaged
EXCLUDE = shutil.ignore_patterns("tests", "profiling", "target", "build_src", ".pybuilder", "__pycache__", "build.py",
                                 "Makefile", "Dockerfile", "*.pyc", "htmlcov", ".coverage")

name = "sidrms-notifications"
version = "2.0.0"
summary = "Notification and Alert Management Service: user alerts, read tracking, search and Critical e-mail delivery"
description = "Part of the Security Incident Detection and Response Management System backend (EECE 430L)."
authors = [Author("Zoulfikar Shokor", "")]
license = "Educational use"
url = "https://github.com/eliemedawar/435L-Project"
default_task = ["clean", "run_tests", "publish"]


# Developed by: Zoulfikar Shokor
@init
def set_properties(project):
    # Stage the service's source files (not its tests, profiling or build output) for packaging.
    shutil.rmtree(STAGE, ignore_errors=True)
    shutil.copytree(HERE, STAGE, ignore=EXCLUDE)
    project.set_property("dir_source_main_python", "build_src")
    project.set_property("dir_source_main_scripts", None)
    project.get_property("distutils_commands").clear()
    project.get_property("distutils_commands").append("sdist")
    project.set_property("distutils_readme_description", False)
    project.set_property("distutils_classifiers", ["Programming Language :: Python :: 3.13",
                                                   "Framework :: Flask", "Private :: Do Not Upload"])
    for requirement in (ROOT / "requirements.txt").read_text().split():
        if requirement and not requirement.startswith("#"):
            project.depends_on(*requirement.split("=="))
    for requirement in ("pytest", "pytest-cov"):
        project.build_depends_on(requirement)


# Developed by: Zoulfikar Shokor
def _pytest(logger, *extra):
    command = [sys.executable, "-m", "pytest", f"services/{SERVICE}/tests", "-q", *extra]
    logger.info("Running: %s (from %s)", " ".join(command[1:]), ROOT)
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True)
    for line in result.stdout.strip().splitlines()[-25:]:
        logger.info(line)
    if result.returncode != 0:
        raise Exception(f"pytest failed for the {SERVICE} service (exit code {result.returncode})")


# Developed by: Zoulfikar Shokor
@task(description="Run the pytest suite of this service against a temporary database")
def run_tests(project, logger):
    _pytest(logger)


# Developed by: Zoulfikar Shokor
@task(description="Run the pytest suite with line coverage of this service's code")
def coverage_check(project, logger):
    _pytest(logger, f"--cov=services/{SERVICE}", "--cov-report=term-missing",
            f"--cov-report=html:services/{SERVICE}/target/htmlcov")
